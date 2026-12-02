import csv
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import reminders_prep as m

ROOT = Path(__file__).resolve().parent.parent
HEADER = ["active", "list", "title", "date", "time", "repeat", "until", "notes", "priority", "flagged", "url"]

# Calendar anchors used below: 2026-12-02 is a Wednesday, 2026-12-07 a Monday.
WED = dt.date(2026, 12, 2)


# ---------------------------------------------------------------- helpers

def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HEADER, restval="")
        w.writeheader()
        w.writerows(rows)
    return path


def row(**kw):
    base = {"title": "Brush teeth", "date": "2026-12-02", "time": "07:30"}
    base.update(kw)
    return base


@pytest.fixture
def sheet(tmp_path):
    """sheet(rows) writes reminders.csv in a temp dir and returns its path."""
    return lambda rows: write_csv(tmp_path / "reminders.csv", rows)


@pytest.fixture
def run(monkeypatch, capsys):
    """run(*argv) runs main() and returns (exit_code, stdout, stderr)."""
    def _run(*argv):
        monkeypatch.setattr(sys, "argv", ["reminders_prep.py", *map(str, argv)])
        code = 0
        try:
            m.main()
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            if isinstance(e.code, str):
                print(e.code, file=sys.stderr)
        out = capsys.readouterr()
        return code, out.out, out.err
    return _run


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def output(csv_path):
    return csv_path.with_name("reminders.json")


def ledger(csv_path):
    return csv_path.with_name("reminders.ledger.json")


def import_and_delete(csv_path):
    """What the Shortcut does: read reminders.json, then delete it."""
    items = load(output(csv_path))
    output(csv_path).unlink()
    return items


# ---------------------------------------------------------------- dates and times

@pytest.mark.parametrize("text", ["2026-12-02", "12/2/2026", "12/02/26", "Dec 2 2026", "December 2 2026", " 2026-12-02 "])
def test_parse_date_formats(text):
    assert m.parse_date(text) == WED


def test_parse_date_accepts_excel_values():
    assert m.parse_date(dt.datetime(2026, 12, 2, 9, 15)) == WED
    assert m.parse_date(WED) == WED


@pytest.mark.parametrize("text", ["", "2026-13-01", "2/30/2026", "tomorrow", "46000"])
def test_parse_date_rejects(text):
    with pytest.raises(m.RowError, match="can't read date"):
        m.parse_date(text)


@pytest.mark.parametrize("text, expected", [
    ("07:30", dt.time(7, 30)),
    ("7:30", dt.time(7, 30)),
    ("16:00", dt.time(16, 0)),
    ("7:30 AM", dt.time(7, 30)),
    ("7:30 pm", dt.time(19, 30)),
    ("7:30pm", dt.time(19, 30)),
    ("12:00 AM", dt.time(0, 0)),
    ("7 PM", dt.time(19, 0)),
    ("7am", dt.time(7, 0)),
    ("16:00:45", dt.time(16, 0)),  # seconds dropped, like Excel times
])
def test_parse_time_formats(text, expected):
    assert m.parse_time(text, dt.time(8, 0)) == expected


def test_parse_time_blank_uses_default():
    assert m.parse_time("", dt.time(6, 45)) == dt.time(6, 45)
    assert m.parse_time(None, dt.time(6, 45)) == dt.time(6, 45)


def test_parse_time_accepts_excel_values():
    assert m.parse_time(dt.time(7, 30, 59), None) == dt.time(7, 30)
    assert m.parse_time(dt.datetime(1899, 12, 30, 7, 30, 12), None) == dt.time(7, 30)


@pytest.mark.parametrize("text", ["25:00", "7:75", "noon", "7.30"])
def test_parse_time_rejects(text):
    with pytest.raises(m.RowError, match="can't read time"):
        m.parse_time(text, dt.time(8, 0))


# ---------------------------------------------------------------- repeat values

DAY = {d: i for i, d in enumerate(["mon", "tue", "wed", "thu", "fri", "sat", "sun"])}


def days(*names):
    return {DAY[n] for n in names}


@pytest.mark.parametrize("text, kind, wanted", [
    ("", "none", set()),
    ("none", "none", set()),
    ("Once", "none", set()),
    ("daily", "daily", set()),
    ("Weekdays", "weekdays", set()),
    ("weekday", "weekdays", set()),
    ("Weekly", "weekly", set()),
    ("bi-weekly", "biweekly", set()),
    ("monthly", "monthly", set()),
    ("weekends", "days", days("sat", "sun")),
    ("mon/wed", "days", days("mon", "wed")),
    ("Mon, Wed, Fri", "days", days("mon", "wed", "fri")),
    ("mon wed fri", "days", days("mon", "wed", "fri")),
    ("mon;thu", "days", days("mon", "thu")),
    ("Mondays and Wednesdays", "days", days("mon", "wed")),
    ("Monday & Thursday", "days", days("mon", "thu")),
    ("tues,thurs", "days", days("tue", "thu")),
    ("weds", "days", days("wed")),
    ("Mon–Wed", "days", days("mon", "tue", "wed")),
    ("fri-mon", "days", days("fri", "sat", "sun", "mon")),  # wraps past Sunday
    ("tue-thu,sat", "days", days("tue", "wed", "thu", "sat")),
    # the same dates as a named rule are normalized to it
    ("Mon-Fri", "weekdays", set()),
    ("mon - fri", "weekdays", set()),
    ("mon,tue,wed,thu,fri", "weekdays", set()),
    ("mon-sun", "daily", set()),
])
def test_parse_repeat(text, kind, wanted):
    assert m.parse_repeat(text) == (kind, wanted)


@pytest.mark.parametrize("text", [
    "monxyz", "mo,we", "m", "every other day", "and",
    "Mon-Fri-ignored", "mon-wed-fri", "mon-", "-fri", "fortnightly",
])
def test_parse_repeat_rejects_instead_of_guessing(text):
    with pytest.raises(m.RowError, match="unknown repeat value"):
        m.parse_repeat(text)


# ---------------------------------------------------------------- month arithmetic

@pytest.mark.parametrize("start, n, expected", [
    (dt.date(2027, 1, 31), 1, dt.date(2027, 2, 28)),   # clamp, non-leap year
    (dt.date(2028, 1, 31), 1, dt.date(2028, 2, 29)),   # clamp, leap year
    (dt.date(2027, 3, 31), 1, dt.date(2027, 4, 30)),   # 30-day month
    (dt.date(2027, 1, 30), 1, dt.date(2027, 2, 28)),
    (dt.date(2026, 12, 15), 1, dt.date(2027, 1, 15)),  # year rollover
    (dt.date(2026, 11, 30), 14, dt.date(2028, 1, 30)),
    (dt.date(2027, 5, 9), 0, dt.date(2027, 5, 9)),
])
def test_add_months(start, n, expected):
    assert m.add_months(start, n) == expected


def test_monthly_counts_from_start_not_from_clamped_date():
    got = m.occurrences(dt.date(2027, 1, 31), dt.date(2027, 5, 31), "monthly", set())
    assert got == [dt.date(2027, 1, 31), dt.date(2027, 2, 28), dt.date(2027, 3, 31),
                   dt.date(2027, 4, 30), dt.date(2027, 5, 31)]


# ---------------------------------------------------------------- occurrences

def test_one_off_ignores_until():
    assert m.occurrences(WED, None, "none", set()) == [WED]
    assert m.occurrences(WED, dt.date(2026, 12, 31), "none", set()) == [WED]


def test_daily_includes_both_ends():
    got = m.occurrences(WED, dt.date(2026, 12, 8), "daily", set())
    assert got == [WED + dt.timedelta(days=i) for i in range(7)]


def test_weekdays_skips_weekends():
    got = m.occurrences(WED, dt.date(2026, 12, 9), "weekdays", set())
    assert [d.day for d in got] == [2, 3, 4, 7, 8, 9]
    assert all(d.weekday() < 5 for d in got)


def test_weekly_and_biweekly_step_from_start():
    until = dt.date(2026, 12, 30)
    assert [d.day for d in m.occurrences(WED, until, "weekly", set())] == [2, 9, 16, 23, 30]
    assert [d.day for d in m.occurrences(WED, until, "biweekly", set())] == [2, 16, 30]


def test_named_days():
    got = m.occurrences(WED, dt.date(2026, 12, 14), "days", days("mon", "wed"))
    assert [d.day for d in got] == [2, 7, 9, 14]


def test_repeat_needs_until():
    with pytest.raises(m.RowError, match="need an `until`"):
        m.occurrences(WED, None, "daily", set())


def test_until_before_start():
    with pytest.raises(m.RowError, match="before `date`"):
        m.occurrences(WED, dt.date(2026, 12, 1), "daily", set())


def test_rule_with_no_dates_in_range():
    with pytest.raises(m.RowError, match="no dates"):
        m.occurrences(WED, dt.date(2026, 12, 4), "days", days("sat"))


def test_occurrence_cap():
    assert len(m.occurrences(WED, WED + dt.timedelta(days=m.MAX_OCCURRENCES - 1), "daily", set())) == m.MAX_OCCURRENCES
    with pytest.raises(m.RowError, match="over the"):
        m.occurrences(WED, WED + dt.timedelta(days=m.MAX_OCCURRENCES), "daily", set())


# ---------------------------------------------------------------- end to end: output

def test_sample_csv(tmp_path, run):
    src = shutil.copy(ROOT / "sample.csv", tmp_path / "sample.csv")
    code, out, _ = run(src)
    assert code == 0
    items = load(tmp_path / "reminders.json")
    assert len(items) == 23
    assert "1 inactive" in out


def test_json_schema_is_stable(sheet, run):
    src = sheet([row(list="Sam", notes="n", priority="med", flagged="yes", url="https://example.com")])
    run(src)
    [item] = load(output(src))
    assert list(item) == ["list", "title", "due", "notes", "priority", "flagged", "url"]
    assert item == {
        "list": "Sam", "title": "Brush teeth", "due": "2026-12-02T07:30:00", "notes": "n",
        "priority": "Medium", "flagged": True, "url": "https://example.com",
    }


def test_defaults_for_list_and_time(sheet, run):
    src = sheet([row(time="")])
    run(src, "--default-list", "Kids", "--default-time", "6:45 AM")
    [item] = load(output(src))
    assert (item["list"], item["due"]) == ("Kids", "2026-12-02T06:45:00")


@pytest.mark.parametrize("value, expected", [
    ("", "None"), ("none", "None"), ("low", "Low"), ("Med", "Medium"), ("medium", "Medium"), ("HIGH", "High"),
])
def test_priority(sheet, run, value, expected):
    src = sheet([row(priority=value)])
    run(src)
    assert load(output(src))[0]["priority"] == expected


@pytest.mark.parametrize("value, expected", [("yes", True), ("Y", True), ("x", True), ("TRUE", True), ("", False), ("no", False)])
def test_flagged(sheet, run, value, expected):
    src = sheet([row(flagged=value)])
    run(src)
    assert load(output(src))[0]["flagged"] is expected


@pytest.mark.parametrize("value", ["no", "N", "false", "0", "off", "skip"])
def test_inactive_rows_skipped(sheet, run, value):
    src = sheet([row(title="On"), row(title="Off", active=value)])
    code, out, _ = run(src)
    assert [i["title"] for i in load(output(src))] == ["On"]
    assert "1 inactive" in out


def test_blank_lines_skipped(sheet, run):
    src = sheet([row(), {}, row(title="Second", date="2026-12-03")])
    code, _, _ = run(src)
    assert code == 0
    assert len(load(output(src))) == 2


def test_output_sorted_by_due_then_list_then_title(sheet, run):
    src = sheet([
        row(title="b", date="2026-12-03"),
        row(title="z", date="2026-12-02", list="B"),
        row(title="y", date="2026-12-02", list="A"),
        row(title="a", date="2026-12-02", list="A"),
    ])
    run(src)
    assert [i["title"] for i in load(output(src))] == ["a", "y", "z", "b"]


def test_custom_output_path_puts_ledger_beside_it(sheet, run, tmp_path):
    src = sheet([row()])
    out_path = tmp_path / "out" / "today.json"
    out_path.parent.mkdir()
    run(src, "-o", out_path)
    assert load(out_path)[0]["title"] == "Brush teeth"
    assert (tmp_path / "out" / "today.ledger.json").exists()
    assert not output(src).exists()


def test_xlsx_with_excel_dates_and_times(tmp_path, run):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Title", "Date", "Time", "Repeat", "Until"])  # headers are case-insensitive
    ws.append(["Pack bag", dt.datetime(2026, 12, 2), dt.time(7, 30), "mon-fri", dt.datetime(2026, 12, 4)])
    src = tmp_path / "reminders.xlsx"
    wb.save(src)
    code, _, err = run(src)
    assert code == 0, err
    assert [i["due"] for i in load(output(src))] == [
        "2026-12-02T07:30:00", "2026-12-03T07:30:00", "2026-12-04T07:30:00"]


def test_unsupported_file_type(tmp_path, run):
    src = tmp_path / "reminders.numbers"
    src.write_text("x")
    code, _, err = run(src)
    assert code == 1
    assert "Unsupported input type" in err


# ---------------------------------------------------------------- end to end: errors

def test_bad_rows_stop_the_run_and_write_nothing(sheet, run):
    src = sheet([
        row(),
        row(date="31/12/2026"),            # row 3
        row(title=""),                     # row 4
        row(priority="urgent"),            # row 5
        row(repeat="daily"),               # row 6: no until
        row(repeat="mon-fri-sat", until="2026-12-31"),  # row 7
        row(time="25:00"),                 # row 8
    ])
    code, _, err = run(src)
    assert code == 1
    for n, msg in [(3, "can't read date"), (4, "missing title"), (5, "unknown priority"),
                   (6, "repeating rows need an `until`"), (7, "unknown repeat value"), (8, "can't read time")]:
        assert f"row {n}: {msg}" in err
    assert "6 row(s) had errors; nothing written" in err
    assert not output(src).exists()
    assert not ledger(src).exists()


def test_bad_row_leaves_pending_json_and_ledger_untouched(sheet, run):
    src = sheet([row()])
    run(src)
    before = output(src).read_bytes(), ledger(src).read_bytes()
    sheet([row(), row(title="New", date="nope")])
    code, _, _ = run(src)
    assert code == 1
    assert (output(src).read_bytes(), ledger(src).read_bytes()) == before


def test_corrupt_pending_json_stops_the_run(sheet, run):
    src = sheet([row()])
    output(src).write_text("{oops")
    code, _, err = run(src)
    assert code == 1
    assert "Can't read pending" in err
    assert output(src).read_text() == "{oops"
    assert not ledger(src).exists()


def test_pending_json_that_is_not_a_list_stops_the_run(sheet, run):
    src = sheet([row()])
    output(src).write_text('{"title": "x"}')
    code, _, err = run(src)
    assert code == 1
    assert "isn't a list" in err


# ---------------------------------------------------------------- end to end: ledger

def test_rerun_after_import_sends_nothing(sheet, run):
    src = sheet([row()])
    run(src)
    import_and_delete(src)
    code, out, _ = run(src)
    assert code == 0
    assert "Nothing new (1 row(s) already synced" in out
    assert not output(src).exists()


def test_nothing_new_never_overwrites_pending_json(sheet, run):
    src = sheet([row()])
    run(src)
    before = output(src).read_bytes()
    code, out, _ = run(src)
    assert "left untouched" in out
    assert output(src).read_bytes() == before


def test_second_run_before_import_keeps_first_batch(sheet, run):
    src = sheet([row(title="First")])
    run(src)
    sheet([row(title="First"), row(title="Second")])
    code, out, _ = run(src)
    assert "Added 1 reminder(s)" in out and "1 still waiting" in out
    assert sorted(i["title"] for i in import_and_delete(src)) == ["First", "Second"]


def test_all_reemits_everything_without_duplicating_pending(sheet, run):
    src = sheet([row(title="A"), row(title="B")])
    run(src)
    run(src, "--all")
    assert len(load(output(src))) == 2
    import_and_delete(src)
    run(src, "--all")
    assert len(load(output(src))) == 2


def test_dry_run_writes_nothing(sheet, run):
    src = sheet([row(repeat="weekdays", until="2026-12-04")])
    code, out, _ = run(src, "--dry-run")
    assert code == 0
    assert "2026-12-04 07:30:00  [Reminders] Brush teeth" in out
    assert "3 reminder(s) would be added" in out
    assert not output(src).exists() and not ledger(src).exists()


@pytest.mark.parametrize("field, before, after", [
    ("date", "12/2/2026", "2026-12-02"),
    ("date", "2026-12-02", "Dec 2 2026"),
    ("time", "7:30 AM", "07:30"),
    ("time", "", "08:00"),             # blank means the default time
    ("repeat", "mon/wed", "Mondays and Wednesdays"),
    ("repeat", "mon-fri", "weekdays"),
    ("until", "12/31/2026", "2026-12-31"),
    ("priority", "med", "Medium"),
    ("priority", "", "none"),
    ("flagged", "yes", "x"),
    ("flagged", "", "no"),
    ("title", "Brush teeth", "  Brush teeth  "),
])
def test_reformatting_a_cell_does_not_resend(sheet, run, field, before, after):
    base = {"repeat": "mon/wed", "until": "2026-12-31"}
    src = sheet([row(**{**base, field: before})])
    run(src)
    import_and_delete(src)
    sheet([row(**{**base, field: after})])
    code, out, _ = run(src)
    assert "Nothing new" in out, out


def test_until_on_a_one_off_does_not_resend(sheet, run):
    src = sheet([row()])
    run(src)
    import_and_delete(src)
    sheet([row(until="2026-12-31")])
    assert "Nothing new" in run(src)[1]


@pytest.mark.parametrize("field, after", [
    ("title", "Brush teeth!"),
    ("date", "2026-12-03"),
    ("time", "07:45"),
    ("list", "Sam"),
    ("notes", "both sides"),
    ("priority", "high"),
    ("flagged", "yes"),
    ("url", "https://example.com"),
])
def test_real_edits_are_sent(sheet, run, field, after):
    src = sheet([row()])
    run(src)
    import_and_delete(src)
    sheet([row(**{field: after})])
    code, out, _ = run(src)
    assert "Added 1 reminder(s)" in out, out


def test_changing_default_time_resends_only_rows_that_use_it(sheet, run):
    src = sheet([row(title="Uses default", time=""), row(title="Has a time")])
    run(src)
    import_and_delete(src)
    run(src, "--default-time", "07:00")
    assert [(i["title"], i["due"]) for i in load(output(src))] == [("Uses default", "2026-12-02T07:00:00")]


def test_old_format_ledger_is_recognised_and_upgraded(sheet, run):
    rows = [row(title="A", date="12/2/2026"), row(title="B", repeat="mon/wed", until="2026-12-16")]
    src = sheet(rows)
    legacy = sorted(m.legacy_row_hash(r) for r in m.read_rows(src))
    ledger(src).write_text(json.dumps(legacy))

    code, out, _ = run(src)
    assert "Nothing new (2 row(s) already synced" in out
    assert not output(src).exists()
    upgraded = set(load(ledger(src)))
    assert set(legacy) < upgraded and len(upgraded) == 4

    # and now that the new fingerprints are saved, reformatting is safe too
    rows[0]["date"] = "2026-12-02"
    rows[1]["repeat"] = "Mondays and Wednesdays"
    sheet(rows)
    assert "Nothing new" in run(src)[1]


# ---------------------------------------------------------------- --run-shortcut

@pytest.fixture
def fake_shortcuts(monkeypatch):
    """Stand-in for macOS's `shortcuts` command. Records each call and what the Shortcut was given."""
    calls = []
    state = {"returncode": 0, "stderr": ""}

    def fake_run(cmd, capture_output, text):
        input_path = Path(cmd[cmd.index("--input-path") + 1])
        calls.append({"cmd": cmd, "suffix": input_path.suffix, "items": json.loads(input_path.read_text())})
        return subprocess.CompletedProcess(cmd, state["returncode"], "", state["stderr"])

    monkeypatch.setattr(m.shutil, "which", lambda name: "/usr/bin/shortcuts")
    monkeypatch.setattr(m.subprocess, "run", fake_run)
    state["calls"] = calls
    return state


def test_run_shortcut_imports_then_removes_json(sheet, run, fake_shortcuts):
    src = sheet([row(), row(title="Second", date="2026-12-03")])
    code, out, _ = run(src, "--run-shortcut")
    assert code == 0
    [call] = fake_shortcuts["calls"]
    assert call["cmd"][:3] == ["shortcuts", "run", "Add Reminders from JSON"]
    assert call["suffix"] == ".txt"  # a .json input would reach the Shortcut as parsed data, not a file
    assert [i["title"] for i in call["items"]] == ["Brush teeth", "Second"]
    assert "Imported 2 reminder(s)" in out
    assert not output(src).exists()
    assert ledger(src).exists()


def test_run_shortcut_with_custom_name(sheet, run, fake_shortcuts):
    src = sheet([row()])
    run(src, "--run-shortcut", "My Importer")
    assert fake_shortcuts["calls"][0]["cmd"][2] == "My Importer"


def test_run_shortcut_failure_keeps_json(sheet, run, fake_shortcuts):
    fake_shortcuts["returncode"], fake_shortcuts["stderr"] = 1, "Error: There was a problem running the shortcut"
    src = sheet([row()])
    code, _, err = run(src, "--run-shortcut")
    assert code == 1
    assert "There was a problem running the shortcut" in err and "left in place" in err
    assert len(load(output(src))) == 1


def test_run_shortcut_imports_pending_even_when_nothing_new(sheet, run, fake_shortcuts):
    src = sheet([row()])
    run(src)                      # written, but the Shortcut never ran
    code, out, _ = run(src, "--run-shortcut")
    assert "Nothing new" in out and "Imported 1 reminder(s)" in out
    assert len(fake_shortcuts["calls"]) == 1
    assert not output(src).exists()


def test_run_shortcut_with_nothing_to_import(sheet, run, fake_shortcuts):
    src = sheet([row()])
    run(src, "--run-shortcut")
    code, out, _ = run(src, "--run-shortcut")
    assert code == 0 and "nothing to import" in out
    assert len(fake_shortcuts["calls"]) == 1


def test_dry_run_never_runs_the_shortcut(sheet, run, fake_shortcuts):
    src = sheet([row()])
    run(src, "--dry-run", "--run-shortcut")
    assert fake_shortcuts["calls"] == []


def test_bad_row_never_runs_the_shortcut(sheet, run, fake_shortcuts):
    src = sheet([row(date="nope")])
    code, _, _ = run(src, "--run-shortcut")
    assert code == 1 and fake_shortcuts["calls"] == []


def test_run_shortcut_without_shortcuts_command(sheet, run, monkeypatch):
    monkeypatch.setattr(m.shutil, "which", lambda name: None)
    src = sheet([row()])
    code, _, err = run(src, "--run-shortcut")
    assert code == 1 and "needs macOS's `shortcuts` command" in err
    assert output(src).exists()


# ---------------------------------------------------------------- skills/reminders-csv stays in step with the script

SKILL = ROOT / "skills" / "reminders-csv" / "SKILL.md"


def test_skill_example_csv_passes_the_real_validator(tmp_path, run):
    text = SKILL.read_text(encoding="utf-8")
    example = text.split("```csv\n", 1)[1].split("```", 1)[0]
    src = tmp_path / "example.csv"
    src.write_text(example, encoding="utf-8")
    code, out, err = run(src, "--dry-run")
    assert code == 0, err
    assert "1 inactive" in out
    assert "Library books due !" in out              # flagged one-off
    assert "2027-02-15" not in out                   # nothing during the mid-February break


def test_skill_error_table_quotes_real_messages():
    source = (ROOT / "reminders_prep.py").read_text(encoding="utf-8").replace(
        "{MAX_OCCURRENCES}", str(m.MAX_OCCURRENCES))
    table = SKILL.read_text(encoding="utf-8").split("## Errors from `--dry-run`", 1)[1]
    messages = [line.split("|")[1].strip().strip("`").strip() for line in table.splitlines()
                if line.startswith("| `")]
    assert len(messages) >= 9
    for msg in messages:
        for piece in msg.removeprefix("row N: ").split("…"):
            piece = piece.strip().strip("'").strip()
            if len(piece) > 3:
                assert piece in source, f"SKILL.md quotes {piece!r}, which reminders_prep.py no longer says"
