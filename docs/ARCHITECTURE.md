# Architecture

## Overview

jron is a simple terminal-first activity logger written in Python. It stores
structured entries in a local SQLite database, with activity-specific fields
defined in an editable YAML config. It is designed for people who want to track
heterogeneous activities in a single tool and analyze the data
programmatically. It is XDG compliant. (yay!)

## Activities and Entries

An activity is a type defined in the schema, e.g. `run`, `climb`, `tactics`. An entry is an instance of an activity -- each entry includes an
`activity` field in the database. Users log entries.

Grouping is an activity-level concept, not an entry-level concept. Activities
declare which groups they belong to (e.g. `run` belongs to `[fitness]`,
`tactics` belongs to `[chess, learning]`). Groups are defined in the YAML
schema and validated on load. They enable aggregation in summaries and
(eventually) goal evaluation, but they are not stored in the database. An
activity can belong to multiple groups.

Tags are freeform, per-entry metadata (e.g. `+outdoor`, `+social`). They
capture context about a specific entry, not an activity. A `jron tags`
command lists all tags with usage counts for discoverability.

## SQLite with a JSON fields column

The `entries` table has five real columns:

```sql
create table entries (
    id text primary key, -- uuid 
    timestamp text not null, -- iso 8601 w/ offset (default now at app layer)
    activity  text not null,
    tags text not null default '[]',
    fields text not null default '{}' -- json
); 
```

User-entered fields are validated against the YAML schema on the `log` path.
Import uses a dedicated entry codec boundary that supports both strict mode and
best-effort normalization. This keeps the database schema stable while ensuring
read paths stay resilient to malformed historical rows.

## Schema governs validation on writes; reads use it for display

The YAML schema defines what fields are valid when creating a new entry. Read
commands also load the schema for group resolution (`--group` filters) and
field-type-aware formatting (e.g. displaying durations as `1h30m` instead of
raw seconds). Once an entry is stored, it is a historical fact regardless of
future schema changes.

- **Activity deleted:** Old entries remain.
- **Field added:** Old entries don't have it. Analysis shows `NaN` / reports
  show "(N entries)" counts.
- **Field removed:** Old entries retain the data. New entries can't include it.
- **Field renamed:** Treated as a remove + add. Update the database manually at
  your peril :)
- **Field type changed:** Old entries retain old type, new ones get new type.
  Consider renaming instead to keep analysis clean.

## Typed field system

Every field in the schema declares a type. Supported types:

- `str`: arbitrary string
- `int`: integer
- `float`: floating point
- `bool`: true/false
- `enum`: one of a defined set of values
- `duration`: parsed from human input (e.g. `32m`, `1h15m`), stored as integer
  seconds

Planned but deferred: Nested/compound types.

## ISO 8601 timestamps with UTC offset

Every entry stores its timestamp as a full ISO 8601 string with UTC offset:
`2026-02-17T23:30:00-05:00`.

## CLI input parsing: key:value, +tags, @date

Entry input uses a Taskwarrior-inspired syntax:

```sh
jron log run miles:4.2 pace:7m35s +outdoor @yesterday notes:"felt great"
```

- `key:value`: field assignment, split on first colon
- `+tag`: freeform tag
- `@date`: override timestamp (supports `@yesterday`, `@2026-02-15`, etc.)
- Quoted values for strings with spaces: `notes:"long note here"`

All fields are optional. If a field is not provided, it is simply absent from
the stored entry.

## CLI commands

- `jron log <activity> [fields] [+tags] [@date]`: create an entry.
- `jron list [--last Nd]`: display entries, most recent first.
- `jron tags`: list all tags with usage counts.
- `jron export [--activity name] [--last Nd]`: dump entries as JSONL to
  stdout.
- `jron import <file>`: load entries from JSONL. Idempotent via UUID, with
  `--strict` for fail-fast validation and default best-effort normalization.

The `--last` flag accepts a duration like `2d`, `12h`, `30m`, `7d`.

## Exports/Imports

`jron export` produces JSONL. `jron import` consumes the same format. Every
entry has a UUID; import is idempotent. Import defaults to best-effort mode:
malformed lines are skipped, and surviving objects are normalized through the
entry codec. `--strict` fails on the first invalid line.

## Code

`core/` is a pure Python library with no CLI dependencies:

- `entry.py`: `Entry` dataclass and serialization helpers.
- `types.py`: shared core type aliases (e.g. `FieldValue`).
- `time.py`: timestamp resolution, duration parsing/formatting.
- `parse.py`: CLI input tokenizing, field type coercion.
- `db.py`: SQLite connection and query operations.
- `paths.py`: XDG-aware path resolution for config and data files.
- `schema.py`: pydantic models for the YAML schema, loading and validation.
- `presentation.py`: field/date formatting helpers used by the CLI.

`cli/` is a thin layer that uses click for command routing:

- `main.py`: app group + command registration only.
- `commands/`: one module per command area (`log`, `list`, `tags`, transfer).
- `context.py`: shared schema-loading helper for click context.

## Stack Choices

- **Python**: I know python :)
- **click**: CLI framework. Frankly, just something I've wanted to try.
- **pydantic v2**: schema model validation and YAML config parsing.
- **rich**: pretty terminal formatting (planned).
- **SQLite**: storage. Single-file, zero-config.
- **YAML**: schema format. More human-readable than JSON.

## File Layout

```
~/.config/jron/schema.yaml     # activity definitions, groups, field types
~/.local/share/jron/jron.db  # SQLite database
```

Uses XDG_CONFIG_HOME and XDG_DATA_HOME if configured.
