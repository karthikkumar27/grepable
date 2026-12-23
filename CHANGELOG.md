# Changelog

## 0.3.1

- Never save an unconfirmed rule as Confirmed when the rule status column is named `Status` instead of
  `Rule status`. Only `Confirmed` and `Approved` in that column count as Confirmed. Any other value, such as
  `Observed`, `Draft` or a blank, counts as `Question` in `index.json`, `ID-MAP.md` and the totals, with a warning.
  **Re-sharding can change such rules from Confirmed to Question.**

## 0.3.0

- **Rule status.** A rules table can have `Rule status` and `Code` columns. Statuses are `Observed`, `Confirmed`,
  `Question` and `Rejected`, and only Confirmed rules count as requirements. Specs without the column are read
  as before. A blank or unknown status counts as `Question`, with a warning.
- `ID-MAP.md` shows each rule's status, and `INDEX.md` and the script output show the totals.
- Write `index.json`: the same index for programs, with a `format_version`.
- `tdd` writes requirement tests only for Confirmed rules. `code-review` reports a MISMATCH only against
  Confirmed rules, and reports code that still does something Rejected as a defect.

## 0.2.2

**Re-sharding can add IDs to an existing index**, because longer IDs are now recognised by default.

- Recognise long and multi-part IDs (`REQ-FUNC-001`, `FUNDING-01`, `REQ-00012`) and their acceptance
  criteria (`AC-REQ-FUNC-001-1`).
- Expand shorthand with the whole prefix: `REQ-FUNC-001 / 002` gives `REQ-FUNC-002`, not `FUNC-002`.
- Warn about headings and table cells that look like an ID but match no pattern.
- `--force` deletes only generated files. If the folder holds any other `.md` file, it stops and lists it.
- Keep a section whole when a code block is nested inside another, and warn when a code block is never closed.
- Index very large specs faster (24,000 IDs: about 20 seconds before, about 2 seconds now).
- Add automated tests, run on every push.
