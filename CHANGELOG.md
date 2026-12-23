# Changelog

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
