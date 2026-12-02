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
- **Only sends what's new.** A ledger remembers what was already sent. Reformatting a cell (`12/10/2026` →
  `2026-12-10`, `7:30 AM` → `07:30`) doesn't count as a change; editing a value does.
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
python3 reminders_prep.py sample.csv --dry-run
```

`--dry-run` prints what would be added and writes nothing:

```text
2026-12-02 07:30:00  [Sam] Pack backpack + water bottle
2026-12-02 16:00:00  [Sam] Trumpet practice
2026-12-03 07:30:00  [Sam] Pack backpack + water bottle
...
23 reminder(s) would be added (0 row(s) already synced, 1 inactive).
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
python3 reminders_prep.py INPUT [-o OUTPUT] [--default-list NAME] [--default-time TIME] [--all] [--dry-run]
                          [--run-shortcut [NAME]]
```

| Option                 | Default                       | Description                                         |
|------------------------|-------------------------------|-----------------------------------------------------|
| `INPUT`                |                               | The `.csv` or `.xlsx` file.                         |
| `-o`, `--output`       | `reminders.json` beside INPUT | Where to write the JSON. The ledger goes beside it. |
| `--default-list`       | `Reminders`                   | List for rows with a blank `list`.                  |
| `--default-time`       | `08:00`                       | Time for rows with a blank `time`.                  |
| `--all`                |                               | Ignore the ledger and send every active row again.  |
| `--dry-run`            |                               | Print what would be added; write nothing.           |
| `--run-shortcut [NAME]`| `Add Reminders from JSON`     | After writing, import the JSON with the Shortcut, then delete it. macOS only. |

The exit status is `0` on success and `1` if any row has an error or the Shortcut fails. If the Shortcut fails,
`reminders.json` is left in place; fix the problem and run again with `--run-shortcut` to import it.

A typical setup keeps the spreadsheet and the JSON in iCloud Drive so any Mac in the family can run the Shortcut:

```bash
python3 reminders_prep.py ~/Library/Mobile\ Documents/com~apple~CloudDocs/Reminders/reminders.xlsx
```

## How syncing works

`reminders_prep.py` writes two files next to each other:

- **`reminders.json`** holds the reminders waiting to be imported. Once they're imported the file is deleted (by
  `--run-shortcut`, or by the Shortcut itself when you run it from the Shortcuts app).
  If the file is still there on the next run, new reminders are added to it instead of replacing it, and exact
  duplicates are dropped.
- **`reminders.ledger.json`** records a fingerprint of every row already sent. Rows whose fingerprint is in the ledger
  are skipped. The fingerprint is taken from parsed values, so reformatting a cell doesn't re-send a row, but changing
  `--default-list` or `--default-time` re-sends rows that rely on them.

Things the tool does **not** do:

- **Edits and deletions aren't synced.** Changing a row that was already sent adds the new version; it doesn't change
  or remove the old reminder. Tidy those up in Reminders by hand, or clear the list and run with `--all`.
- **Changing a repeating row re-sends all of its dates,** including ones already imported.
- **If you edit a row before importing,** both versions will be in `reminders.json`. Delete the old one from the file.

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
- [ ] Watch mode or a launchd job that re-runs when the spreadsheet changes
- [ ] Skip school holidays from a `skip_dates` file when expanding repeats
- [ ] A Swift/EventKit writer that creates reminders directly, without the Shortcut

## Contributing

Issues and pull requests are welcome. Please work on a branch, add or update tests for any behavior change, and make
sure `uv run pytest` passes. Keep the JSON format stable, since existing Shortcuts depend on it.

## License

[MIT](LICENSE) © 2026 Nick Hart
