# jron

A simple terminal-first activity logger written in Python.

See [ARCHITECTURE.md](docs/ARCHITECTURE.md) for design notes and terminology.

## What is it?

jron is a CLI tool for logging activities -- workouts, study sessions, side
projects -- and reviewing your stats and progress over time.

Activities and their fields are defined in a YAML schema that you control. The
tool validates input, stores everything in a local SQLite database, and exports
JSONL for analysis with whatever tool you prefer.

## Examples

```sh
$ jron log run miles:4.2 pace:7m35s +outdoor notes:"was cold but felt good"
Logged: run -- 4.2 miles, 7m35s pace, "was cold but felt good" notes, +outdoor (Feb 17)

$ jron log climb style:bouldering sends:8 max_grade:6
Logged: climb -- bouldering style, 8 sends, 6 max_grade (Feb 17)

$ jron log tactics duration:30m rating:3090 @yesterday
Logged: tactics -- 30m duration, 3090 rating (Feb 16)

$ jron log bed
Logged: bed -- (Feb 17)

$ jron list --last 2d
Feb 17  bed
Feb 17  climb     bouldering style, 8 sends, 6 max_grade
Feb 17  run       4.2 miles, 7m35s pace, "was cold but felt good" notes, +outdoor
Feb 16  tactics   30m duration, 3090 rating

$ jron tags
outdoor (5)
tired (2)
pr (1)
race (2)

$ jron export > backup.jsonl
$ jron export --activity run --last 30d > runs.jsonl
$ jron import backup.jsonl
$ jron import --strict backup.jsonl
```

`jron import` defaults to best-effort mode (skip malformed lines, keep going).
Use `--strict` to fail on the first invalid line.

## Design

- **Minimal**: The whole thing is basically a table with five columns. The
  schema governs writes, old data is never invalidated by schema changes.
- **Schema-driven**: Activities and fields are defined in YAML -- edit a config
  file to add or modify an activity.
- **Local**: Everything lives in an SQLite database on your machine.
- **Analysis-ready**: Easy export to JSONL for whatever tool you like.

## Schema Example

By default it's located at `~/.config/jron/schema.yaml`, unless you've set
XDG_CONFIG_HOME differently. (yay!)

```yaml
groups:
  fitness:
    description: Physical training
  chess:
    description: Chess improvement
  learning: {}
  habits: {}

activities:
  run:
    groups: [fitness]
    fields:
      miles: { type: float }
      pace: { type: duration }
      duration: { type: duration }
      notes: { type: str }
  climb:
    groups: [fitness]
    fields:
      style: { type: enum, values: [bouldering, top_rope, lead] }
      max_grade: { type: int }
      sends: { type: int }
      duration: { type: duration }
      notes: { type: str }
  tactics:
    groups: [chess, learning]
    fields:
      rating: { type: int }
      duration: { type: duration }
      puzzles_completed: { type: int }
  bed:
    groups: [habits]
    fields: {}
```

## Installation (not yet, wip)

```sh
# uv
uv tool install jron
# or PyPI
pipx install jron
```

## Notes

Claude wrote much of the code in this project. Architectural decisions and
design direction are mine. I'm a software engineer and reviewed everything
here, but I won't pretend I wrote it all by hand.

## License

MIT
