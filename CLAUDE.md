# Project: spreadsheet → Apple Reminders pipeline

Goal: keep a spreadsheet as the source of truth for a child's reminders. A CLI converts it to JSON; an Apple Shortcut on a Mac imports the JSON into a shared Reminders list that syncs to his iPad and Apple Watch.

The GitHub repo (nickhart/reminders) is public: keep family details out of README, sample data and commit messages.

## Layout
- `reminders_prep.py`: Python 3, stdlib only (openpyxl optional for .xlsx). Reads CSV/XLSX, validates, expands recurrences, writes `reminders.json` plus a `.ledger.json`.
- `shortcut/build_shortcut.py`: generates the "Add Reminders from JSON" Shortcut. Writes the readable `.plist` (source of truth for review) and the signed `.shortcut` (via `shortcuts sign --mode anyone`, needs iCloud). Never hand-edit the `.plist` or `.shortcut`; change the generator and rebuild.
- `skills/reminders-csv/SKILL.md`: shareable Claude skill that plans a schedule and writes the CSV. Tests check its example CSV passes the real validator and its error table quotes real messages, so update it when the format, repeat values or error messages change. Never put real family data in it.
- `tests/test_reminders_prep.py`: pytest suite (unit tests for parsing/repeats, end-to-end runs of `main()` in a temp dir).
- `sample.csv`: example input and column reference.
- `README.md`: user-facing docs: columns, CLI, sync behavior, the Shortcut recipe, development.
- `pyproject.toml` + `uv.lock`: project metadata and pinned dev dependencies (`dev` group: pytest, openpyxl).
- `.github/workflows/ci.yml`: runs pytest on Python 3.9 and 3.14.

## Commands
- `uv sync`: create/update `.venv` from the lockfile.
- `uv run pytest`: run the tests.
- `uv run python reminders_prep.py sample.csv --dry-run`: try the tool.
- `python3 shortcut/build_shortcut.py`: rebuild and re-sign the Shortcut.

## Workflow
- Never commit to `main` (it has branch protection). Work on a branch, push it, and open a PR.
- Add or update tests with every behavior change; `uv run pytest` must pass.

## Rules
- A bad row must stop the run and write nothing (row-numbered errors).
- Never overwrite pending `reminders.json` with an empty result.
- An existing `reminders.json` is pending (the Shortcut deletes it after import): merge new items into it, never replace it, since its reminders are already in the ledger.
- Each run adds only reminders due in a window (`--days`, default 7; `--from` moves the start). The ledger (`reminders.ledger.json`, format `{"version": 3, "sent": {key: due}}`) records each reminder sent, keyed by list + title + due (`reminder_key`), so nothing is ever added twice. Notes/priority/flag/url are not part of the key on purpose. The tool never edits or removes reminders; the user does that by hand.
- Tests must not depend on today's date: the `run` fixture adds `--days all` unless a test pins `--from`.
- Keep the JSON schema stable: `list, title, due (ISO 8601), notes, priority (None/Low/Medium/High), flagged (bool), url`. The Shortcut depends on it.
- Recurrences are expanded in the tool, not left to the Shortcut.
- Shortcut gotchas found the hard way on macOS 26 (keep them in mind before changing the Shortcut):
  - `shortcuts run X --input-path file.json` hands the Shortcut parsed data, not a file, and it crashes. `--run-shortcut` passes a `.txt` copy.
  - A top-level JSON list read with Get Dictionary from Input becomes ONE item; Get Dictionary Value on it crashes (`NSArray objectForKey:`). The Shortcut wraps the text as `{"items": ...}` first.
  - Shortcut Input can't go straight into a Text action; read it with Get Text from Input first.
  - The Add New Reminder alert time (`WFAlertCustomTime`) must be a text token, not a bare variable.
  - A folder for Get File only works if Shortcuts creates the link itself (e.g. an import question); hand-written ones fail with "file doesn't exist".
  - Importing a new version with "Replace" adds a numbered copy; delete the old Shortcut first.
  - Crashes show only as "There was a problem running the shortcut"; the real error is in `/usr/bin/log show --predicate 'process == "BackgroundShortcutRunner"'` (`log` alone is a zsh builtin).
- The script must run on Python 3.9 (macOS's `/usr/bin/python3`) and stay stdlib only apart from optional openpyxl.

## Open items
1. Verify alerts reach another person's devices through a shared list (own-account flow verified on macOS 26).
2. End users: support drag-and-drop (Dock / Finder Quick Action) or a default file location instead of the file picker.
3. Optional: a launchd job that runs the prep (with `--run-shortcut`) daily or weekly.
4. Optional: a duplicate check inside the Shortcut (Find Reminders by title + due) so two Macs with separate ledgers can't double-add.
5. Optional: skip school holidays (a `skip_dates` file) when expanding weekday repeats.
6. Optional: Swift/EventKit writer to create reminders directly and skip the Shortcut.
