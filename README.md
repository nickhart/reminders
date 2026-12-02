# Reminders pipeline

Spreadsheet (source of truth) → `reminders_prep.py` → `reminders.json` → "Add Reminders" Shortcut → a shared Apple Reminders list → son's iPad + Watch.

## One-time setup

1. On your Mac, create a Reminders list (e.g. "Sam") and share it with his Apple Account (list → Share). Accept on his iPad.
   Send one test reminder with a time alert and confirm it fires on the iPad/Watch.
2. Put the spreadsheet and JSON somewhere both Macs see, e.g. iCloud Drive → `Reminders/`.
3. `pip3 install openpyxl` (only needed for .xlsx; CSV needs nothing).
4. Build the Shortcut (below) on one Mac. Share it to your wife's Mac via iCloud link, or Shortcuts syncs it if she uses your Apple Account.

## Spreadsheet columns

`active, list, title, date, time, repeat, until, notes, priority, flagged, url`
Only `title` and `date` are required. See `sample.csv`. `repeat` accepts `daily`, `weekdays`, `weekends`, `weekly`,
`biweekly`, `monthly`, or days like `mon,wed,fri`, `Mon/Wed`, `Mondays and Wednesdays`, `mon-fri` or `fri-mon`.
Day names must be spelled out or abbreviated (`mon`, `tues`, `thurs`…); anything else is an error, not a guess.
Repeating rows need `until`.

## Each time

```
python3 reminders_prep.py ~/path/reminders.xlsx --dry-run    # preview
python3 reminders_prep.py ~/path/reminders.xlsx              # write reminders.json (new/changed rows only)
```
Then run the Shortcut on either Mac.

Notes:
- Recurring rows are expanded into individual dated reminders, so the Shortcut doesn't depend on repeat support.
- A ledger (`reminders.ledger.json`) remembers which rows were already emitted. Use `--all` to re-emit everything.
  It goes by what a row means, not how it's typed: reformatting a cell (`12/10/2026` → `2026-12-10`, `7:30` → `07:30`,
  `mon/wed` → `Mon, Wed`, `med` → `medium`) doesn't re-send it. Changing `--default-list` or `--default-time` does
  re-send rows that leave that column blank, since their reminders would change.
- If `reminders.json` is still there (the Shortcut hasn't run and deleted it), new reminders are added to it
  rather than replacing it, so running the script twice before importing loses nothing. Exact duplicates are dropped.
  If you edit a row before importing, both the old and new versions will be in the file; delete the old one from
  `reminders.json` (or from Reminders afterwards).
- Editing or deleting a row already synced does not change the reminder in Apple Reminders. Do that by hand (or delete the list items and use `--all`).
- Any bad row stops the run with a row-numbered error and writes nothing.

## Building the Shortcut ("Add Reminders from JSON")

1. **Get File**: `iCloud Drive/Reminders/reminders.json` (turn off "Error if not found" if you like).
2. **Get Dictionary from Input** (the file).
3. **Repeat with Each** item in the result:
   1. **Get Dictionary Value** for `title`, `due`, `notes`, `priority`, `flagged`, `url`, `list`. Name each result.
   2. **Get Date from Input** on `due` (ISO 8601 parses cleanly).
   3. **Find Reminder Lists** where Name is the `list` value.
   4. **Add New Reminder**: title = `title`, list = the found list, Due Date and Alert = the date, notes, priority, flagged, URL from the values above. Use "Show More" to reveal Alert, Priority and Flagged.
4. **Delete Files**: the `reminders.json` from step 1, after the loop. Turn off "Confirm Before Deleting".
   This step matters: the prep script treats an existing `reminders.json` as "not imported yet" and adds to it.
   Without it, every later run of the Shortcut re-adds everything already imported.
5. Optional: **Show Notification** "Added N reminders" after the loop.

Things to verify on your first run (from memory, Shortcuts' UI shifts between OS releases):
- Whether Add New Reminder accepts the list from "Find Reminder Lists". If not, make one Shortcut per list and pick the list in the action.
- Whether time alerts fire on his devices for a shared list.
