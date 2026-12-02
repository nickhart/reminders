# Project: spreadsheet → Apple Reminders pipeline

Goal: keep a spreadsheet as the source of truth for a child's reminders. A CLI converts it to JSON; an Apple Shortcut on a Mac imports the JSON into a shared Reminders list that syncs to his iPad and Apple Watch.

## Layout
- `reminders_prep.py`: Python 3, stdlib only (openpyxl optional for .xlsx). Reads CSV/XLSX, validates, expands recurrences, writes `reminders.json` plus a `.ledger.json`.
- `sample.csv`: example input and column reference.
- `README.md`: setup, columns, and the Shortcut recipe.

## Rules
- A bad row must stop the run and write nothing (row-numbered errors).
- Never overwrite pending `reminders.json` with an empty result.
- An existing `reminders.json` is pending (the Shortcut deletes it after import): merge new items into it, never replace it, since its rows are already in the ledger.
- Keep the JSON schema stable: `list, title, due (ISO 8601), notes, priority (None/Low/Medium/High), flagged (bool), url`. The Shortcut depends on it.
- Recurrences are expanded in the tool, not left to the Shortcut.

## Open items
1. Add tests (pytest): date/time parsing, each repeat kind, month-end clamping, ledger behavior, error cases.
2. Verify the Shortcut on a real Mac (list lookup, alerts on the iPad/Watch).
3. Optional: a `--watch` mode or launchd job that re-runs the prep when the spreadsheet changes.
4. Optional: skip school holidays (a `skip_dates` file) when expanding weekday repeats.
5. Optional: Swift/EventKit writer to create reminders directly and skip the Shortcut.
