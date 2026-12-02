#!/usr/bin/env python3
"""reminders_prep.py - turn a reminders spreadsheet into JSON for an Apple Shortcut.

Reads a .csv or .xlsx (header row required), expands recurring rows into dated
one-off reminders, and writes reminders.json. A Shortcut then loops over the JSON
and runs "Add New Reminder" for each item.

Columns (case-insensitive; only `title` and `date` are required):
  active    blank/yes = include, no/n/false/0 = skip
  list      Reminders list name, e.g. "Sam"  (default: --default-list)
  title     reminder text
  date      first (or only) date: 2026-12-03, 12/3/2026, or an Excel date
  time      07:30, 7:30 AM, or an Excel time  (default: --default-time)
  repeat    blank/none | daily | weekdays | weekends | weekly | biweekly | monthly | mon,wed,fri | mon-fri
  until     last date for repeating rows (required when repeat is set)
  notes     free text
  priority  none | low | medium | high
  flagged   yes/no
  url       optional link

Each run adds only reminders due in the next week (--days, default 7), and a ledger beside the output
remembers every reminder already sent, so running it again (daily, weekly, after editing the sheet) never adds
the same reminder twice. Reminders already added are never changed or removed; edit those in Reminders.

Usage:
  python3 reminders_prep.py reminders.xlsx                 # writes reminders.json: next 7 days, new ones only
  python3 reminders_prep.py reminders.csv --dry-run        # preview, write nothing
  python3 reminders_prep.py reminders.xlsx --from 2027-01-11   # plan the week starting 11 January
  python3 reminders_prep.py reminders.xlsx --days all      # every date in the sheet, not just next week
  python3 reminders_prep.py reminders.xlsx -o ~/Library/Mobile\\ Documents/com~apple~CloudDocs/Reminders/reminders.json
  python3 reminders_prep.py reminders.xlsx --run-shortcut  # write, then import with the Shortcut (macOS)

xlsx support needs:  pip3 install openpyxl   (CSV needs nothing)
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_OCCURRENCES = 400
DAY_NAMES = {name: i for i, names in enumerate([
    ("mon", "monday"),
    ("tue", "tues", "tuesday"),
    ("wed", "weds", "wednesday"),
    ("thu", "thur", "thurs", "thursday"),
    ("fri", "friday"),
    ("sat", "saturday"),
    ("sun", "sunday"),
]) for name in names}
FALSY = {"n", "no", "false", "0", "off", "skip"}
TRUTHY = {"y", "yes", "true", "1", "on", "x"}
PRIORITIES = {"": "None", "none": "None", "low": "Low", "medium": "Medium", "med": "Medium", "high": "High"}
SCHEMA_KEYS = ["list", "title", "due", "notes", "priority", "flagged", "url"]
SHORTCUT_NAME = "Add Reminders from JSON"


class RowError(Exception):
    pass


def read_rows(path: Path):
    """Return a list of dicts keyed by lower-cased header, with row numbers."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = [{(k or "").strip().lower(): v for k, v in r.items()} for r in reader]
    elif suffix in (".xlsx", ".xlsm"):
        try:
            import openpyxl
        except ImportError:
            sys.exit("xlsx input needs openpyxl:  pip3 install openpyxl  (or export the sheet as CSV)")
        wb = openpyxl.load_workbook(path, data_only=True)
        ws = wb.worksheets[0]
        it = ws.iter_rows(values_only=True)
        headers = [str(h).strip().lower() if h is not None else "" for h in next(it, [])]
        rows = [dict(zip(headers, r)) for r in it]
    else:
        sys.exit(f"Unsupported input type {suffix!r}; use .csv or .xlsx")
    for i, r in enumerate(rows, start=2):  # row 1 is the header
        r["_row"] = i
    return rows


def s(v) -> str:
    return "" if v is None else str(v).strip()


def parse_date(v) -> dt.date:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    t = s(v)
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%b %d %Y", "%B %d %Y"):
        try:
            return dt.datetime.strptime(t, fmt).date()
        except ValueError:
            pass
    raise RowError(f"can't read date {t!r} (use YYYY-MM-DD)")


def parse_time(v, default: dt.time) -> dt.time:
    if isinstance(v, dt.datetime):
        return v.time().replace(second=0, microsecond=0)
    if isinstance(v, dt.time):
        return v.replace(second=0, microsecond=0)
    t = s(v)
    if not t:
        return default
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p", "%I %p", "%I%p"):
        try:
            return dt.datetime.strptime(t.upper(), fmt).time().replace(second=0)  # like Excel times above
        except ValueError:
            pass
    raise RowError(f"can't read time {t!r} (use 07:30 or 7:30 AM)")


def parse_repeat(v):
    """Return (kind, weekday_set). kind in none/daily/weekdays/weekly/biweekly/monthly/days.

    Day lists are matched strictly (a typo is an error, never a guess): "mon,wed,fri", "Mon/Wed",
    "Mondays and Wednesdays", "mon wed fri", ranges "mon-fri" and wrapping ranges "fri-mon".
    """
    raw = s(v)
    t = raw.lower()
    compact = re.sub(r"[\s\-]", "", t)
    if compact in ("", "none", "no", "once"):
        return "none", set()
    if compact in ("daily", "weekdays", "weekday"):
        return ("daily" if compact == "daily" else "weekdays"), set()
    if compact in ("weekly", "biweekly", "monthly"):
        return compact, set()
    if compact in ("weekends", "weekend"):
        return "days", {5, 6}

    def day(name):
        if name in DAY_NAMES:
            return DAY_NAMES[name]
        if name.endswith("s") and name[:-1] in DAY_NAMES:  # "mondays"
            return DAY_NAMES[name[:-1]]
        raise RowError(f"unknown repeat value {raw!r}: {name!r} isn't a day "
                       "(try daily, weekdays, weekends, weekly, biweekly, monthly, mon,wed,fri or mon-fri)")

    t = re.sub(r"\s*[-–]\s*", "-", t)  # "mon - fri" -> "mon-fri"
    wanted = set()
    for token in re.split(r"[,/;&\s]+", t):
        if token in ("", "and"):
            continue
        ends = token.split("-")
        if len(ends) == 1:
            wanted.add(day(token))
        elif len(ends) == 2 and all(ends):
            d, last = day(ends[0]), day(ends[1])
            wanted.add(d)
            while d != last:  # wraps past Sunday, so fri-mon is fri,sat,sun,mon
                d = (d + 1) % 7
                wanted.add(d)
        else:
            raise RowError(f"unknown repeat value {raw!r}: can't read range {token!r} (use e.g. mon-fri)")
    if not wanted:
        raise RowError(f"unknown repeat value {raw!r}")
    # Same dates either way; normalizing keeps the ledger fingerprint the same too.
    if wanted == set(range(7)):
        return "daily", set()
    if wanted == set(range(5)):
        return "weekdays", set()
    return "days", wanted


def add_months(d: dt.date, n: int) -> dt.date:
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    m += 1
    for day in (d.day, 30, 29, 28):  # clamp to month length
        try:
            return dt.date(y, m, day)
        except ValueError:
            continue
    raise AssertionError


def occurrences(start: dt.date, until, kind: str, weekdays: set):
    if kind == "none":
        return [start]
    if until is None:
        raise RowError("repeating rows need an `until` date")
    if until < start:
        raise RowError("`until` is before `date`")
    out = []
    if kind == "monthly":
        n = 0
        while (d := add_months(start, n)) <= until:
            out.append(d)
            n += 1
    else:
        step = {"biweekly": 14, "weekly": 7}.get(kind, 1)
        d = start
        while d <= until:
            if kind == "weekdays" and d.weekday() >= 5:
                pass
            elif kind == "days" and d.weekday() not in weekdays:
                pass
            else:
                out.append(d)
            d += dt.timedelta(days=step)
    if len(out) > MAX_OCCURRENCES:
        raise RowError(f"{len(out)} occurrences is over the {MAX_OCCURRENCES} cap; shorten `until`")
    if not out:
        raise RowError("repeat rule produces no dates between `date` and `until`")
    return out


LEDGER_KEEP_DAYS = 31  # forget sent reminders this long before the window, so the ledger stays small


def reminder_key(item) -> str:
    """What makes two reminders the same one: list, title and due time. Notes, priority, flag and link
    don't count, so changing those in the sheet never adds a second copy of a reminder."""
    blob = json.dumps([item["list"], item["title"], item["due"]], ensure_ascii=False)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def load_ledger(path: Path) -> dict:
    """{reminder_key: due} for every reminder already sent."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        sys.exit(f"Can't read {path} ({e}); nothing written. Fix or remove it and re-run.")
    if isinstance(data, list):
        sys.exit(f"{path} is from an older version that tracked rows, not reminders. Delete it to start a new "
                 "one; reminders already in the Reminders app may then be added again, so check for duplicates.")
    if not isinstance(data, dict) or not isinstance(data.get("sent"), dict):
        sys.exit(f"{path} isn't a reminders ledger; nothing written. Fix or remove it and re-run.")
    return data["sent"]


def window(days, from_date, now):
    """The [start, end) span to add reminders for; either end may be None (no limit).

    By default it's today (from now, so nothing already in the past) through `days` days from today.
    --from moves the start to the beginning of that date. --days all removes the end, and with no --from
    the start too, so every date in the sheet counts."""
    if from_date:
        try:
            start = dt.datetime.combine(parse_date(from_date), dt.time())
        except RowError as e:
            sys.exit(f"--from: {e}")
    elif days is None:
        start = None
    else:
        start = now.replace(second=0, microsecond=0)
    end = None if days is None else dt.datetime.combine(start.date() + dt.timedelta(days=days + 1), dt.time())
    return start, end


def build(rows, args, start, end, sent):
    """Validate every row and return the reminders to add: those inside [start, end) not already sent."""
    default_time = parse_time(args.default_time, dt.time(8, 0))
    items, errors, already, later, inactive = [], [], 0, 0, 0
    seen = set()
    for r in rows:
        if not s(r.get("title")) and not s(r.get("date")):
            continue  # blank line
        if s(r.get("active")).lower() in FALSY:
            inactive += 1
            continue
        try:
            if not s(r.get("title")):
                raise RowError("missing title")
            first = parse_date(r.get("date"))
            t = parse_time(r.get("time"), default_time)
            kind, wd = parse_repeat(r.get("repeat"))
            until = parse_date(r["until"]) if s(r.get("until")) else None
            prio = PRIORITIES.get(s(r.get("priority")).lower())
            if prio is None:
                raise RowError(f"unknown priority {r.get('priority')!r}")
            dates = occurrences(first, until, kind, wd)  # validates the whole row, not just this week
        except RowError as e:
            errors.append(f"row {r['_row']}: {e}")
            continue
        for d in dates:
            due = dt.datetime.combine(d, t)
            if start and due < start:
                continue
            if end and due >= end:
                later += 1
                continue
            item = {
                "list": s(r.get("list")) or args.default_list,
                "title": s(r.get("title")),
                "due": due.strftime("%Y-%m-%dT%H:%M:%S"),
                "notes": s(r.get("notes")),
                "priority": prio,
                "flagged": s(r.get("flagged")).lower() in TRUTHY,
                "url": s(r.get("url")),
            }
            key = reminder_key(item)
            if key in seen:
                continue  # two rows describe the same reminder
            seen.add(key)
            if key in sent and not args.all:
                already += 1
                continue
            items.append(item)
    items.sort(key=sort_key)
    return items, errors, {"already": already, "later": later, "inactive": inactive}


def sort_key(i):
    return (s(i.get("due")), s(i.get("list")), s(i.get("title")))


def load_pending(path: Path):
    """Items in an existing reminders.json that the Shortcut hasn't imported (and deleted) yet."""
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        sys.exit(f"Can't read pending {path} ({e}); nothing written. Fix or remove it and re-run.")
    if not isinstance(data, list) or not all(isinstance(i, dict) for i in data):
        sys.exit(f"Pending {path} isn't a list of reminders; nothing written. Fix or remove it and re-run.")
    return data


def merge(pending, new):
    """Pending items first, then new ones; drop any that are the same reminder (list, title, due)."""
    seen, out = set(), []
    for i in pending + new:
        k = reminder_key({key: i.get(key) for key in ("list", "title", "due")})
        if k not in seen:
            seen.add(k)
            out.append(i)
    out.sort(key=sort_key)
    return out


def write_atomic(path: Path, text: str):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def parse_days(v: str):
    if v.strip().lower() == "all":
        return None
    try:
        n = int(v)
    except ValueError:
        n = 0
    if n < 1:
        raise argparse.ArgumentTypeError("use a whole number of days (1 or more) or 'all'")
    return n


def describe(start, end) -> str:
    if start and end:
        return f"{start:%Y-%m-%d} to {end - dt.timedelta(days=1):%Y-%m-%d}"
    if start:
        return f"{start:%Y-%m-%d} onward"
    return "all dates"


def main():
    ap = argparse.ArgumentParser(description="Spreadsheet -> JSON for the Add Reminders shortcut")
    ap.add_argument("input", type=Path)
    ap.add_argument("-o", "--output", default=None, help="output JSON (default: reminders.json next to input)")
    ap.add_argument("--default-list", default="Reminders")
    ap.add_argument("--default-time", default="08:00")
    ap.add_argument("--days", type=parse_days, default=7, metavar="N|all",
                    help="add reminders due from now through N days from today (default 7); 'all' for every date")
    ap.add_argument("--from", dest="from_date", metavar="DATE",
                    help="start the window at the beginning of DATE instead of now (e.g. to plan next week)")
    ap.add_argument("--all", action="store_true",
                    help="ignore the ledger: add every reminder in the window, even ones already added")
    ap.add_argument("--dry-run", action="store_true", help="print a preview; write nothing")
    ap.add_argument("--run-shortcut", nargs="?", const=SHORTCUT_NAME, metavar="NAME",
                    help=f"after writing, import the JSON with the Shortcut (default {SHORTCUT_NAME!r}) and delete it")
    args = ap.parse_args()
    args.output = args.output or str(args.input.with_name("reminders.json"))
    out_path = Path(args.output)
    ledger_path = out_path.with_suffix(".ledger.json")

    start, end = window(args.days, args.from_date, dt.datetime.now())
    rows = read_rows(args.input)
    sent = load_ledger(ledger_path)
    items, errors, counts = build(rows, args, start, end, sent)

    for e in errors:
        print("ERROR", e, file=sys.stderr)
    if errors:
        print(f"{len(errors)} row(s) had errors; nothing written. Fix the sheet and re-run.", file=sys.stderr)
        sys.exit(1)

    # An existing reminders.json means the Shortcut hasn't imported it yet (it deletes the file when done).
    # Its reminders are already in the ledger, so merge into it rather than replace it, or they'd be lost.
    pending = load_pending(out_path)
    merged = merge(pending, items)
    added = len(merged) - len(pending)
    span = describe(start, end)
    detail = f"{counts['already']} already added, {counts['later']} later, {counts['inactive']} inactive row(s)"
    if pending:
        detail += f"; {len(pending)} still waiting in {out_path.name} for the Shortcut"

    if args.dry_run:
        for i in items:
            flag = " !" if i["flagged"] else ""
            print(f'{i["due"].replace("T", " ")}  [{i["list"]}] {i["title"]}{flag}')
        print(f"\n{added} reminder(s) would be added for {span} ({detail}).")
        return

    # Remember what's sent, and forget reminders long past so the ledger doesn't grow forever.
    new_sent = dict(sent)
    new_sent.update({reminder_key(i): i["due"] for i in items})
    if start:
        cutoff = (start - dt.timedelta(days=LEDGER_KEEP_DAYS)).strftime("%Y-%m-%dT%H:%M:%S")
        new_sent = {k: due for k, due in new_sent.items() if due >= cutoff}

    if not items:
        # Leave any pending JSON alone so a stray re-run can't wipe reminders the Shortcut hasn't imported yet.
        print(f"Nothing new to add for {span} ({detail}); {args.output} left untouched.")
    else:
        # JSON before ledger: if the ledger write fails, reminders are offered again next run (and
        # de-duplicated against the pending file) instead of being marked sent without reaching the Shortcut.
        write_atomic(out_path, json.dumps(merged, indent=2, ensure_ascii=False) + "\n")
        print(f"Added {added} reminder(s) for {span} to {args.output} ({detail}).")
    if new_sent != sent:
        write_atomic(ledger_path, json.dumps({"version": 3, "sent": new_sent}, indent=1, sort_keys=True) + "\n")

    if args.run_shortcut:
        run_shortcut(args.run_shortcut, out_path)


def run_shortcut(name: str, json_path: Path):
    """Import the pending JSON with the Shortcut, then delete it. Leaves it in place if the Shortcut fails."""
    if not json_path.exists():
        print(f"No {json_path.name} waiting; nothing to import.")
        return
    if shutil.which("shortcuts") is None:
        sys.exit("--run-shortcut needs macOS's `shortcuts` command; run the Shortcut by hand instead.")
    count = len(load_pending(json_path))
    with tempfile.TemporaryDirectory() as tmp:
        # `shortcuts run` hands a .json input to the Shortcut as already-parsed data, which the Shortcut
        # can't read as a file. Pass a .txt copy so it arrives as plain text, like a file picked in the app.
        copy = Path(tmp) / "reminders.txt"
        shutil.copyfile(json_path, copy)
        r = subprocess.run(["shortcuts", "run", name, "--input-path", str(copy)], capture_output=True, text=True)
    if r.returncode != 0:
        detail = (r.stderr or r.stdout).strip()
        sys.exit(f"The {name!r} Shortcut failed ({detail or r.returncode}); {json_path.name} left in place. "
                 "Fix the problem and re-run with --run-shortcut.")
    json_path.unlink()
    print(f"Imported {count} reminder(s) with the {name!r} Shortcut and removed {json_path.name}.")


if __name__ == "__main__":
    main()
