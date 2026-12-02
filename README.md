# reminders

[![CI](https://github.com/nickhart/reminders/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhart/reminders/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)

Keep a family's Apple Reminders in a spreadsheet. Edit rows in Excel, Numbers or Google Sheets, run one command, and an
Apple Shortcut adds the new reminders to a shared list that syncs to an iPhone, iPad or Apple Watch.

```mermaid
flowchart LR
    A[Spreadsheet<br/>.csv / .xlsx] -->|reminders_prep.py| B[reminders.json]
    B -->|"Add Reminders" Shortcut| C[Shared Reminders list]
    C --> D[iPad / iPhone / Watch]
```

## Why

Reminders is good at nagging and bad at bulk editing. A school term of "pack your bag" on weekdays, music practice on
Mondays and Wednesdays and a few one-off due dates is tedious to enter by hand on a phone, and impossible to review at
a glance. A spreadsheet is easy to review, share and change; this tool turns it into reminders.

## Features

- **Spreadsheet as the source of truth.** CSV needs nothing beyond Python; `.xlsx` needs `openpyxl`.
- **Repeats written out in full.** `daily`, `weekdays`, `weekends`, `weekly`, `biweekly`, `monthly`, or days such as
  `mon,wed,fri` and `mon-fri` become individual dated reminders, so nothing depends on the Shortcut's repeat support.
- **A week at a time, never twice.** Each run adds only the reminders due in the next 7 days, and a ledger
  remembers every reminder already added. Run it daily or weekly, re-run it, or edit the sheet: the same reminder
  (list, title and due time) is never added twice, and edits apply to every reminder not yet added.
- **One command on macOS.** `--run-shortcut` writes the JSON and imports it with the bundled, signed Shortcut.
- **Safe to re-run.** Running twice before the Shortcut imports adds to the pending file instead of replacing it.
- **Strict validation.** Any bad row stops the run with a row-numbered error and writes nothing. Typos are errors,
  never guesses.
- **No dependencies** for CSV, and runs on the Python 3.9 that ships with macOS.

## Requirements

- macOS with Shortcuts and Reminders (for the import step)
- Python 3.9 or later (`/usr/bin/python3` on macOS is fine)
- Optional: [`openpyxl`](https://pypi.org/project/openpyxl/) to read `.xlsx` files

## Quick start

```bash
git clone https://github.com/nickhart/reminders.git
cd reminders
python3 reminders_prep.py sample.csv --dry-run --from 2026-12-01
```

`--dry-run` prints what would be added and writes nothing. Normally the week starts today; `--from` picks a date so
this example shows the sample's first week:

```text
2026-12-02 07:30:00  [Sam] Pack backpack + water bottle
2026-12-02 16:00:00  [Sam] Trumpet practice
2026-12-03 07:30:00  [Sam] Pack backpack + water bottle
...
8 reminder(s) would be added for 2026-12-01 to 2026-12-08 (0 already added, 15 later, 1 inactive row(s)).
```

Drop `--dry-run` to write `reminders.json`. Once the Shortcut is installed (see
[Setting up the Shortcut](#setting-up-the-shortcut)), add `--run-shortcut` to write and import in one step:

```bash
python3 reminders_prep.py sample.csv --run-shortcut
```

To read `.xlsx` files you need openpyxl. Either run the tool through uv, which installs it into the project's own
environment (see [Development](#development)):

```bash
uv sync
uv run python reminders_prep.py ~/path/to/reminders.xlsx
```

or install it for macOS's built-in Python (Homebrew's Python refuses global `pip install`):

```bash
/usr/bin/python3 -m pip install --user openpyxl
```

## Spreadsheet format

The first row is a header. Column names are case-insensitive and can be in any order; only `title` and `date` are
required. [`sample.csv`](sample.csv) is a working example.

| Column     | Example                       | Notes                                                                  |
|------------|-------------------------------|------------------------------------------------------------------------|
| `active`   | `yes`                         | Blank or `yes` includes the row; `no`, `n`, `false`, `0`, `off` or `skip` leaves it out. |
| `list`     | `Sam`                         | Reminders list name. Defaults to `--default-list`.                     |
| `title`    | `Trumpet practice`            | **Required.**                                                          |
| `date`     | `2026-12-02`, `12/2/2026`, `Dec 2 2026` | **Required.** The only date, or the first date of a repeat. Excel dates work too. |
| `time`     | `16:00`, `4:00 PM`, `4pm`     | Defaults to `--default-time`.                                          |
| `repeat`   | `mon,wed`                     | See [Repeats](#repeats). Blank means once.                             |
| `until`    | `2026-12-18`                  | Last date for a repeat. Required when `repeat` is set.                 |
| `notes`    | `15 minutes`                  | Free text.                                                             |
| `priority` | `high`                        | `none`, `low`, `medium` (or `med`) or `high`.                          |
| `flagged`  | `yes`                         | `yes`, `y`, `true`, `1`, `on` or `x` flags the reminder.               |
| `url`      | `https://…`                   | Optional link.                                                         |

### Repeats

| Value                                  | Meaning                                                   |
|----------------------------------------|-----------------------------------------------------------|
| *(blank)*, `none`, `once`              | A single reminder on `date`.                              |
| `daily`                                | Every day from `date` to `until`.                         |
| `weekdays`                             | Monday to Friday.                                         |
| `weekends`                             | Saturday and Sunday.                                      |
| `weekly`, `biweekly`                   | Every 7 or 14 days, counted from `date`.                  |
| `monthly`                              | Same day each month; the 31st becomes the 30th, 29th or 28th in shorter months. |
| `mon,wed,fri`, `Mon/Wed`, `Mondays and Wednesdays` | The listed days. Separate with commas, slashes, semicolons, spaces, `&` or `and`. |
| `mon-fri`, `fri-mon`                   | A range of days; ranges can wrap past Sunday.             |

Day names can be written out or abbreviated (`mon`, `tues`, `weds`, `thurs`…). Anything else is an error. A single
row can produce at most 400 reminders.

### Build the CSV with Claude

[`skills/reminders-csv`](skills/reminders-csv/SKILL.md) is a Claude skill that plans a schedule with you and
writes it in this format: it asks about term dates, breaks and routines, splits repeats around holidays, keeps
alerts sparse, and validates the result with `--dry-run`. It contains no personal data, and tells Claude to keep
yours out of any repository.

- **Claude Code:** copy or symlink the folder into `~/.claude/skills/`:
  ```bash
  ln -s "$PWD/skills/reminders-csv" ~/.claude/skills/reminders-csv
  ```
- **Claude apps:** zip the `reminders-csv` folder and upload it in Claude's skills settings.

Keep the CSV it makes outside this repository (for example in iCloud Drive), so your schedule never gets
committed.

## Usage

```text
python3 reminders_prep.py INPUT [-o OUTPUT] [--default-list NAME] [--default-time TIME]
                          [--days N|all] [--from DATE] [--all] [--dry-run] [--run-shortcut [NAME]]
```

| Option                 | Default                       | Description                                         |
|------------------------|-------------------------------|-----------------------------------------------------|
| `INPUT`                |                               | The `.csv` or `.xlsx` file.                         |
| `-o`, `--output`       | `reminders.json` beside INPUT | Where to write the JSON. The ledger goes beside it. |
| `--default-list`       | `Reminders`                   | List for rows with a blank `list`.                  |
| `--default-time`       | `08:00`                       | Time for rows with a blank `time`.                  |
| `--days N\|all`        | `7`                           | Add reminders due from now through N days from today. `all` means every date in the sheet. |
| `--from DATE`          | now                           | Start the window at the beginning of DATE instead, e.g. to plan next week on Friday. |
| `--all`                |                               | Ignore the ledger: add every reminder in the window, even ones already added. |
| `--dry-run`            |                               | Print what would be added; write nothing.           |
| `--run-shortcut [NAME]`| `Add Reminders from JSON`     | After writing, import the JSON with the Shortcut, then delete it. macOS only. |

The exit status is `0` on success and `1` if any row has an error or the Shortcut fails. If the Shortcut fails,
`reminders.json` is left in place; fix the problem and run again with `--run-shortcut` to import it.

A typical setup keeps the spreadsheet in iCloud Drive and runs this once a week (or every day; nothing is added
twice):

```bash
python3 reminders_prep.py ~/Library/Mobile\ Documents/com~apple~CloudDocs/Reminders/reminders.xlsx --run-shortcut
```

Run it from one Mac. The ledger lives beside the spreadsheet, so a second Mac using its own copy of the files
wouldn't know what the first one added.

## How syncing works

`reminders_prep.py` writes two files next to each other:

- **`reminders.json`** holds the reminders waiting to be imported. Once they're imported the file is deleted (by
  `--run-shortcut`, or by the Shortcut itself when you run it from the Shortcuts app).
  If the file is still there on the next run, new reminders are added to it instead of replacing it.
- **`reminders.ledger.json`** records every reminder already added, by list, title and due time. Those are skipped
  on later runs, so overlapping windows, re-runs and edits to notes, priority, flag or link never add a copy.
  Entries more than a month in the past are dropped.

Every run still validates the whole sheet, so a bad row far in the future is caught now.

The tool only **adds** reminders. Editing the sheet changes the reminders it hasn't added yet; ones already in
Reminders stay as they are, so change or delete those by hand. For example, if piano moves from Tuesday to Monday
from 22 February, end the old row on 21 February, add a new row from the 22nd, and delete any Tuesday piano
reminders already added for after the change.

### JSON format

`reminders.json` is a list of objects with these keys. The Shortcut depends on them, so they're kept stable.

```json
{
  "list": "Sam",
  "title": "Trumpet practice",
  "due": "2026-12-02T16:00:00",
  "notes": "15 minutes",
  "priority": "Low",
  "flagged": false,
  "url": ""
}
```

`due` is ISO 8601 local time with no time zone. `priority` is one of `None`, `Low`, `Medium` or `High`.

## Setting up the Shortcut

The repo ships a ready-made, signed Shortcut:
[`shortcut/Add Reminders from JSON.shortcut`](shortcut/Add%20Reminders%20from%20JSON.shortcut). It has been tested
end to end on macOS 26: reminders land in the right list with their due time, priority, flag, notes and link, and the
alert fires at the due time.

### Install

1. In Reminders, create each list your spreadsheet names (for example "Sam"). The Shortcut adds to existing lists
   by exact name; it doesn't create them. To have reminders show up on someone else's devices, share the list with
   their Apple Account (**File → Share List**) and accept the invitation on their device.
2. Double-click `shortcut/Add Reminders from JSON.shortcut` and click **Add Shortcut**.

To update it later, **delete the old one first**, then add the new file. Choosing "Replace" on import adds a
numbered copy ("Add Reminders from JSON 2") instead of replacing it.

### Run

From the command line (recommended):

```bash
python3 reminders_prep.py ~/path/to/reminders.xlsx --run-shortcut
```

From the Shortcuts app: run **Add Reminders from JSON** and pick `reminders.json` when it asks. The Shortcut deletes
the file after importing it, so the next prep run starts a new batch.

Calling the Shortcut yourself with `shortcuts run` works too, but pass a **`.txt` copy** of the file: given a `.json`
input path, `shortcuts run` hands the Shortcut already-parsed data instead of a file, and it fails.
`--run-shortcut` does this for you.

### What it does

1. Takes the JSON file as its input (or asks for one when it has none).
2. Reads it as text, wraps it as `{"items": …}` and reads that as a dictionary. (A top-level JSON list read directly
   becomes a single item, which makes **Get Dictionary Value** crash.)
3. For each item: **Get Dictionary Value** for each key, **Get Dates from Input** on `due`, then **Add New Reminder**
   to the list named by `list`, alerting at the due time, with notes, priority, flag and URL.
4. **Delete Files** on the input, then **Show Notification** "Added N reminder(s)".

### Building it from source

The Shortcut is generated by [`shortcut/build_shortcut.py`](shortcut/build_shortcut.py), which writes the readable
`Add Reminders from JSON.plist` (review and diff this) and signs it into the `.shortcut` file with
`shortcuts sign --mode anyone`. Signing sends the Shortcut to Apple, so it needs a Mac signed in to iCloud.

```bash
python3 shortcut/build_shortcut.py
```

> [!NOTE]
> Not yet tested: alerts on someone else's devices through a **shared** list. The tests so far used the
> installer's own account.

## Development

This project uses [uv](https://docs.astral.sh/uv/) to manage the development environment. If you know Node:
`pyproject.toml` is `package.json`, `uv.lock` is `package-lock.json`, `.venv/` is `node_modules`, and `uv sync` is
`npm install`.

```bash
brew install uv     # or see https://docs.astral.sh/uv/getting-started/installation/
uv sync             # creates .venv with pytest and openpyxl
uv run pytest       # runs the tests
```

Without uv, plain `venv` and pip 25.1 or later work too:

```bash
python3 -m venv .venv
.venv/bin/pip install --group dev
.venv/bin/python -m pytest
```

The script itself must stay standard-library only (openpyxl is optional) and compatible with Python 3.9. CI runs the
tests on 3.9 and the latest Python.

### Project layout

```text
reminders_prep.py         the tool: read, validate, expand repeats, write JSON and ledger, run the Shortcut
shortcut/                 the "Add Reminders from JSON" Shortcut: generator, readable .plist, signed .shortcut
skills/reminders-csv/     Claude skill for planning a schedule and writing the CSV
sample.csv                example spreadsheet
tests/                    pytest suite
pyproject.toml, uv.lock   project metadata and pinned dev dependencies
```

## Roadmap

- [x] A ready-made Shortcut, tested on macOS 26, and `--run-shortcut` to import from the command line
- [ ] Confirm alerts on other people's devices through a shared list
- [ ] Easier for non-technical users: drag a file onto the Shortcut (Dock or Finder Quick Action), or a default
      file location so it doesn't ask each time
- [x] Add a week at a time, without ever adding the same reminder twice
- [ ] A launchd job that runs it every day or week
- [ ] Check for an existing reminder in the Shortcut itself, so duplicates are avoided even across Macs
- [ ] Skip school holidays from a `skip_dates` file when expanding repeats
- [ ] A Swift/EventKit writer that creates reminders directly, without the Shortcut

## Contributing

Issues and pull requests are welcome. Please work on a branch, add or update tests for any behavior change, and make
sure `uv run pytest` passes. Keep the JSON format stable, since existing Shortcuts depend on it.

## License

[MIT](LICENSE) © 2026 Nick Hart
