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

Drop `--dry-run` to write `reminders.json`, then run the Shortcut (see [Setting up the Shortcut](#setting-up-the-shortcut)).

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

## Usage

```text
python3 reminders_prep.py INPUT [-o OUTPUT] [--default-list NAME] [--default-time TIME] [--all] [--dry-run]
```

| Option                 | Default                       | Description                                         |
|------------------------|-------------------------------|-----------------------------------------------------|
| `INPUT`                |                               | The `.csv` or `.xlsx` file.                         |
| `-o`, `--output`       | `reminders.json` beside INPUT | Where to write the JSON. The ledger goes beside it. |
| `--default-list`       | `Reminders`                   | List for rows with a blank `list`.                  |
| `--default-time`       | `08:00`                       | Time for rows with a blank `time`.                  |
| `--all`                |                               | Ignore the ledger and send every active row again.  |
| `--dry-run`            |                               | Print what would be added; write nothing.           |

The exit status is `0` on success and `1` if any row has an error.

A typical setup keeps the spreadsheet and the JSON in iCloud Drive so any Mac in the family can run the Shortcut:

```bash
python3 reminders_prep.py ~/Library/Mobile\ Documents/com~apple~CloudDocs/Reminders/reminders.xlsx
```

## How syncing works

`reminders_prep.py` writes two files next to each other:

- **`reminders.json`** holds the reminders waiting to be imported. The Shortcut adds them, then deletes the file.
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

### One-time setup

1. In Reminders on your Mac, create a list (for example "Sam") and share it with the Apple Account of the person it's
   for (right-click the list → **Share List**). Accept the invitation on their device.
2. Add one test reminder with a time and check that the alert arrives on their iPad, iPhone or Watch.
3. Put the spreadsheet somewhere every Mac that will run the Shortcut can see, such as iCloud Drive → `Reminders/`.

### Building "Add Reminders from JSON"

1. **Get File**: `iCloud Drive/Reminders/reminders.json`. Turn off "Error if not found" if you like.
2. **Get Dictionary from Input**, with the file as input.
3. **Repeat with Each** item in the result:
   1. **Get Dictionary Value** for `title`, `due`, `notes`, `priority`, `flagged`, `url` and `list`, naming each result.
   2. **Get Date from Input** on `due`.
   3. **Find Reminder Lists** where Name is the `list` value.
   4. **Add New Reminder** with the title, the found list, the date as Due Date and Alert, and the notes, priority,
      flag and URL. Use **Show More** to reveal Alert, Priority and Flagged.
4. **Delete Files**: the `reminders.json` from step 1. Turn off "Confirm Before Deleting".
   **Don't skip this step.** The tool treats an existing `reminders.json` as "not imported yet", so without it every
   run of the Shortcut adds everything again.
5. Optional: **Show Notification** "Added N reminders".

To use it from another Mac, share the Shortcut with an iCloud link.

> [!NOTE]
> This recipe hasn't been checked against every macOS release, and the Shortcuts UI moves between versions. Two
> things to confirm on your first run: whether **Add New Reminder** accepts the list from **Find Reminder Lists** (if
> not, make one Shortcut per list and pick the list in the action), and whether time alerts fire on the other person's
> devices for a shared list.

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
reminders_prep.py         the tool: read, validate, expand repeats, write JSON and ledger
sample.csv                example spreadsheet
tests/                    pytest suite
pyproject.toml, uv.lock   project metadata and pinned dev dependencies
```

## Roadmap

- [ ] Confirm the Shortcut recipe on current macOS, including alerts on shared lists
- [ ] Watch mode or a launchd job that re-runs when the spreadsheet changes
- [ ] Skip school holidays from a `skip_dates` file when expanding repeats
- [ ] A Swift/EventKit writer that creates reminders directly, without the Shortcut

## Contributing

Issues and pull requests are welcome. Please work on a branch, add or update tests for any behavior change, and make
sure `uv run pytest` passes. Keep the JSON format stable, since existing Shortcuts depend on it.

## License

[MIT](LICENSE) © 2026 Nick Hart
