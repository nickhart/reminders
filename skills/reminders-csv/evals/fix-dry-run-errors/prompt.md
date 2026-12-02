---
tags: [skill-creator]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I ran reminders_prep.py from https://github.com/nickhart/reminders on my sheet with --dry-run and got this. Can you fix the CSV for me?

ERROR row 3: can't read date '31/01/2027' (use YYYY-MM-DD)
ERROR row 4: unknown repeat value 'Mon-Fri-Sat': can't read range 'mon-fri-sat' (use e.g. mon-fri)
ERROR row 5: repeating rows need an `until` date
ERROR row 6: can't read time '7.30am' (use 07:30 or 7:30 AM)
ERROR row 7: unknown priority 'urgent'
5 row(s) had errors; nothing written. Fix the sheet and re-run.

The tool's copy is at /Users/nickhart/Developer/reminders/reminders_prep.py. The term ends 2027-03-26. Save the fixed file as reminders.csv.

Input files: reminders.csv
