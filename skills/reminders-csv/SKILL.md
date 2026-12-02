---
name: reminders-csv
description: Plan a schedule with someone and write it as the reminders CSV used by the nickhart/reminders tool (reminders_prep.py), which turns spreadsheet rows into Apple Reminders on a shared list (iPhone, iPad, Apple Watch). Use this whenever someone wants to turn a child's or family's routine, school-day schedule, chores, practice times, term dates or one-off due dates into Apple Reminders; build, edit or fix a reminders.csv or reminders spreadsheet; split repeating reminders around school holidays; or understand row errors like "row 7 can't read date" or "unknown repeat value" from reminders_prep.py. Use it even if they never say "CSV", for example "help me set up my kid's school-week reminders on his iPad".
---

# Reminders CSV

You help someone plan a schedule and write it as a CSV that `reminders_prep.py` (from
https://github.com/nickhart/reminders) turns into Apple Reminders. Each row is one reminder or one repeating
series; the script validates every row, expands repeats into individual dated reminders, and a Shortcut adds them
to a Reminders list that syncs to the person's devices.

The script adds **one week at a time**: each run adds only the reminders due in the next 7 days, and remembers
every reminder it has added, so it never adds the same one twice. The CSV can therefore describe a whole term or
year, and the person runs the script daily or weekly.

The script is strict on purpose: **one bad row rejects the whole file**, with a row-numbered error. So the job is
to get the format exactly right, and to design a schedule that is pleasant to live with, not just valid.

## Privacy first

A schedule says a lot about a family: names, school, routines, when the house is empty. Treat it as private.

- Write the CSV wherever the person keeps their own files (for example `iCloud Drive/Reminders/reminders.csv`),
  **never inside the reminders repo or any other code repository**, where it could be committed and published.
- Don't put their details into code, commit messages, issues or anything shared. Use real details only in the CSV.

## Workflow

1. **Interview.** Ask for what you need, a few questions at a time, rather than guessing:
   - the exact name of the Reminders list (it must already exist; the Shortcut adds to it by name)
   - the date range: term or school-year start and end, and every holiday or break in between
   - routines: what happens on which days, and at what time the reminder should go off
   - one-off dates: due dates, appointments, events
   - which few items truly matter (for `high` priority or `flagged`)
2. **Draft the rows** following the format and design guidance below.
3. **Show the CSV** in one code block, then list every assumption you made (dates, times, days, the list name)
   so they can be checked at a glance.
4. **Validate.** If you can run commands and have the repo, save the file and run:
   ```bash
   python3 path/to/reminders_prep.py path/to/reminders.csv --dry-run
   ```
   Otherwise ask the person to run it and paste back the output. `--dry-run` writes nothing; it either lists every
   reminder that would be added or prints row-numbered errors (see the table at the end).
   A plain `--dry-run` shows only the next 7 days. To check a particular week add `--from YYYY-MM-DD`, and to
   see every date in the sheet add `--days all`. Every run validates the whole sheet either way.
5. **Iterate** until the dry run is clean and the person is happy with the listed reminders. Then they run it
   without `--dry-run` (add `--run-shortcut` on macOS to import straight into Reminders), and again each week.

## Format

The first row is exactly this header:

```text
active,list,title,date,time,repeat,until,notes,priority,flagged,url
```

Quote any value that contains a comma (`"Pack bag, water bottle"`). Save as UTF-8.

| Column | Required | Write it as | Notes |
|---|---|---|---|
| `active` | no | blank, `yes` or `no` | `no` keeps the row in the sheet but skips it. |
| `list` | yes, in practice | the exact list name | Blank falls back to the script's `--default-list` ("Reminders"); always fill it in. |
| `title` | yes | short text | Shown on the Watch: aim for under ~30 characters. |
| `date` | yes | `YYYY-MM-DD` | The only date, or the first date of a repeat. |
| `time` | no | 24-hour `HH:MM` | When the alert fires. Blank means the script's `--default-time` (08:00). |
| `repeat` | no | see below | Blank means once. |
| `until` | with `repeat` | `YYYY-MM-DD` | Last possible date, inclusive. |
| `notes` | no | free text | |
| `priority` | no | blank, `low`, `medium` or `high` | |
| `flagged` | no | `yes` or blank | |
| `url` | no | a full `https://` link | |

The script also accepts looser forms (`12/3/2026`, `Dec 3 2026`, `7:30 AM`, `med`), but write the canonical forms
above: they are unambiguous and easy to review.

### Repeat values

| Value | Meaning |
|---|---|
| blank | once, on `date` |
| `daily` | every day from `date` to `until` |
| `weekdays` / `weekends` | Monday to Friday / Saturday and Sunday |
| `weekly`, `biweekly` | every 7 or 14 days **counted from `date`**, so start on the right weekday |
| `monthly` | the same day each month; the 31st becomes the last day of shorter months |
| `mon,wed,fri` | listed days (also `Mon/Wed`, `mon wed`, `Mondays and Wednesdays`; `tues`, `thurs` are fine) |
| `mon-thu` | a range of days; `fri-mon` wraps past Sunday |

Anything else is an error: the script never guesses at a typo.

### Rules the script enforces

- Dates must be real calendar dates, and `until` can't be before `date`.
- Every repeating row needs `until`, and must produce at least one date (for example `sat` between a Monday and
  the following Friday produces none, which is an error).
- One row may produce at most 400 reminders; split longer series into several rows.

## Designing a good schedule

- **Different times on different days need separate rows.** A row has one time, so if something happens at 08:40
  on Monday, Tuesday and Thursday but 08:30 on Wednesday, write one row with `mon,tue,thu` and another with `wed`.
  School bell schedules often work like this (a short day on Wednesday, a different Friday). Group the days that
  share a time and give each group its own row, all with the same title.
- **Special one-day schedules** (early release, exam days, a late start) need two steps: split the regular rows
  around that date, the same way as for a holiday, then add one-off rows with that day's times. Otherwise the
  regular reminder still fires at its usual time that day as well.
- **Repeats don't skip holidays.** Split a series around each break: one row ending the last school day before it,
  another starting the first school day after, both with the same title. This is the most common mistake.
- **Alert sparingly.** A watch that buzzes ten times a day gets ignored. Prefer one well-timed reminder per routine,
  and keep `high` priority and `flagged` for the few things that really matter.
- **Time it for action.** Set the time when the person can act on it (pack the bag before leaving, not at bedtime).
- **No duplicates.** The same title, date and time twice creates two identical reminders.
- **Use `active=no`** for rows that are paused or seasonal instead of deleting them, so they're easy to bring back.

## Changing the schedule later

The script only ever **adds** reminders; it never changes or removes one it has already added. That makes edits
simple:

- **Edit the sheet freely.** Changes apply to every reminder not added yet. To change a routine from a date, end
  the old row the day before and start a new row on that date.
- **Fix already-added reminders by hand** in the Reminders app: with a weekly window, that's at most a week's worth.
- **The same reminder is never added twice.** A reminder is identified by its list, title and due time, so
  reformatting a cell or changing notes, priority, flag or link adds nothing new; changing the title, date, time or
  list makes a new reminder (and the old one, if already added, stays until deleted by hand).
- **To pause something,** set `active=no`.

## Example

A term from 4 January to 26 March with a mid-February break, split around the break:

```csv
active,list,title,date,time,repeat,until,notes,priority,flagged,url
yes,Kids,Pack school bag,2027-01-04,07:15,weekdays,2027-02-12,"Lunch, water bottle, homework",medium,,
yes,Kids,Pack school bag,2027-02-22,07:15,weekdays,2027-03-26,"Lunch, water bottle, homework",medium,,
yes,Kids,Music practice,2027-01-04,16:30,mon/wed,2027-02-10,15 minutes,low,,
yes,Kids,Music practice,2027-02-22,16:30,mon/wed,2027-03-24,15 minutes,low,,
yes,Kids,Recycling out,2027-01-07,18:00,weekly,2027-03-25,,,,
yes,Kids,Library books due,2027-01-20,15:00,,,,high,yes,
no,Kids,Swim lessons,2027-04-06,17:00,tue,2027-06-01,Starts next term,,,
```

## Errors from `--dry-run`

| Message | Fix |
|---|---|
| `row N: can't read date '…'` | Use `YYYY-MM-DD` and a real date (no 30 February). |
| `row N: can't read time '…'` | Use 24-hour `HH:MM`. |
| `row N: unknown repeat value '…'` | Use a value from the repeat table; check day-name spelling. |
| ``row N: repeating rows need an `until` date`` | Add `until`. |
| ``row N: `until` is before `date` `` | Swap or correct the dates. |
| `row N: repeat rule produces no dates …` | The days never fall in the range; widen it or fix the days. |
| `row N: … occurrences is over the 400 cap` | Split the series into shorter date ranges. |
| `row N: missing title` | Add a title. |
| `row N: unknown priority '…'` | Use blank, `low`, `medium` or `high`. |
| `Can't read pending …` | The output JSON beside the CSV is damaged; fix or delete it. |
| `… is from an older version that tracked rows, not reminders …` | Delete the old `reminders.ledger.json`, then check Reminders for duplicates after the next run. |

Row numbers count the header as row 1, so `row 2` is the first reminder row.
