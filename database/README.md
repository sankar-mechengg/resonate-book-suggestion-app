# Database

Resonate uses one SQLite file.

| Where | Path |
|---|---|
| Local | `data/resonate.db` (ignored by Git) |
| Railway | `<volume mount path>/resonate.db`, normally `/data/resonate.db` |

The backend applies every file in `migrations/` once, in name order, when it starts.
Applied files are recorded in the `schema_migrations` table.

## Changing the schema

Add a new numbered file, for example `002_add_reader_notes.sql`. Never edit a
migration that has already been deployed: it will not run again.

## Scaling note

SQLite on a volume supports one running backend instance. Railway does not allow
replicas on a service with a volume, so this is enforced for you.
