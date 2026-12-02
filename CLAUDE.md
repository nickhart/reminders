# Project: spreadsheet → Apple Reminders pipeline

Goal: keep a spreadsheet as the source of truth for a child's reminders. A CLI converts it to JSON; an Apple Shortcut on a Mac imports the JSON into a shared Reminders list that syncs to his iPad and Apple Watch.

The GitHub repo (nickhart/reminders) is public: keep family details out of README, sample data and commit messages.

## Layout
- `reminders_prep.py`: Python 3, stdlib only (openpyxl optional for .xlsx). Reads CSV/XLSX, validates, expands recurrences, writes `reminders.json` plus a `.ledger.json`.
- `tests/test_reminders_prep.py`: pytest suite (unit tests for parsing/repeats, end-to-end runs of `main()` in a temp dir).
- `sample.csv`: example input and column reference.
- `README.md`: user-facing docs: columns, CLI, sync behavior, the Shortcut recipe, development.
- `pyproject.toml` + `uv.lock`: project metadata and pinned dev dependencies (`dev` group: pytest, openpyxl).
- `.github/workflows/ci.yml`: runs pytest on Python 3.9 and 3.14.

## Commands
- `uv sync`: create/update `.venv` from the lockfile.
- `uv run pytest`: run the tests.
- `uv run python reminders_prep.py sample.csv --dry-run`: try the tool.

## Workflow
- Never commit to `main` (it has branch protection). Work on a branch, push it, and open a PR.
- Add or update tests with every behavior change; `uv run pytest` must pass.

## Rules
- A bad row must stop the run and write nothing (row-numbered errors).
- Never overwrite pending `reminders.json` with an empty result.
- An existing `reminders.json` is pending (the Shortcut deletes it after import): merge new items into it, never replace it, since its rows are already in the ledger.
- Keep the JSON schema stable: `list, title, due (ISO 8601), notes, priority (None/Low/Medium/High), flagged (bool), url`. The Shortcut depends on it.
- Recurrences are expanded in the tool, not left to the Shortcut.
- The script must run on Python 3.9 (macOS's `/usr/bin/python3`) and stay stdlib only apart from optional openpyxl.

## Open items
1. Verify the Shortcut on a real Mac (list lookup, alerts on the iPad/Watch).
2. Optional: a `--watch` mode or launchd job that re-runs the prep when the spreadsheet changes.
3. Optional: skip school holidays (a `skip_dates` file) when expanding weekday repeats.
4. Optional: Swift/EventKit writer to create reminders directly and skip the Shortcut.
