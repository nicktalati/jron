import json
from pathlib import Path

from click.testing import CliRunner

from jron.cli.main import app


def _write_schema(config_home: Path, content: str | None = None) -> None:
    schema = config_home / "jron" / "schema.yaml"
    schema.parent.mkdir(parents=True, exist_ok=True)
    schema.write_text(
        content
        or """
groups: {}
activities:
  run:
    fields: {}
"""
    )


def _env(tmp_path: Path) -> dict[str, str]:
    return {
        "XDG_CONFIG_HOME": str(tmp_path / "config"),
        "XDG_DATA_HOME": str(tmp_path / "data"),
    }


class TestImportCommand:
    def test_best_effort_import_skips_invalid_lines(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]))

        payload = tmp_path / "entries.jsonl"
        payload.write_text(
            "\n".join(
                [
                    json.dumps(
                        {
                            "id": "1",
                            "timestamp": "not-a-date",
                            "activity": "run",
                            "tags": [],
                            "fields": {},
                        }
                    ),
                    json.dumps(
                        {
                            "id": "2",
                            "timestamp": "2026-02-17T12:00:00-05:00",
                            "activity": "run",
                            "tags": 1,
                            "fields": [1, 2, 3],
                        }
                    ),
                    "{not-json}",
                    "[]",
                ]
            )
            + "\n"
        )

        runner = CliRunner()
        result = runner.invoke(app, ["import", str(payload)], env=env)
        assert result.exit_code == 0
        assert "Imported 2 entries, skipped 0 duplicates, skipped 2 invalid lines." in result.output

        listed = runner.invoke(app, ["list"], env=env)
        assert listed.exit_code == 0
        assert "invalid" in listed.output
        assert "run" in listed.output
        assert "+1" in listed.output

    def test_strict_import_fails_on_invalid_line(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]))

        payload = tmp_path / "entries.jsonl"
        payload.write_text("{not-json}\n")

        runner = CliRunner()
        result = runner.invoke(app, ["import", "--strict", str(payload)], env=env)
        assert result.exit_code != 0
        assert "line 1: invalid entry" in result.output

    def test_strict_import_rolls_back_prior_rows_on_error(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]))

        payload = tmp_path / "entries.jsonl"
        payload.write_text(
            "\n".join(
                [
                    json.dumps(
                        {
                            "id": "1",
                            "timestamp": "2026-02-17T12:00:00-05:00",
                            "activity": "run",
                            "tags": [],
                            "fields": {},
                        }
                    ),
                    "{not-json}",
                ]
            )
            + "\n"
        )

        runner = CliRunner()
        result = runner.invoke(app, ["import", "--strict", str(payload)], env=env)
        assert result.exit_code != 0
        assert "line 2: invalid entry" in result.output

        listed = runner.invoke(app, ["list"], env=env)
        assert listed.exit_code == 0
        assert "No entries found." in listed.output


_RICH_SCHEMA = """\
groups:
  fitness: {}
activities:
  run:
    groups: [fitness]
    fields:
      miles: { type: float }
      notes: { type: str }
  climb:
    groups: [fitness]
    fields:
      sends: { type: int }
"""


def _log_entry(
    runner: CliRunner, env: dict[str, str], activity: str, *args: str
) -> str:
    """Log an entry and return its short ID from the list output."""
    result = runner.invoke(app, ["log", activity, *args], env=env)
    assert result.exit_code == 0
    listed = runner.invoke(app, ["list", "--last", "1d"], env=env)
    assert listed.exit_code == 0
    # First column is the short ID (8 chars)
    return listed.output.strip().split("\n")[0].split()[0]


class TestDeleteCommand:
    def test_delete_by_prefix(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        _log_entry(runner, env, "run", "miles:4.2")
        short_id = _log_entry(runner, env, "run", "miles:5.0")

        result = runner.invoke(app, ["delete", short_id, "--force"], env=env)
        assert result.exit_code == 0
        assert f"Deleted {short_id}" in result.output

        listed = runner.invoke(app, ["list"], env=env)
        assert listed.exit_code == 0
        assert short_id not in listed.output

    def test_delete_last(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        _log_entry(runner, env, "run", "miles:4.2")
        _log_entry(runner, env, "run", "miles:5.0")

        result = runner.invoke(app, ["delete", "--last", "--force"], env=env)
        assert result.exit_code == 0
        assert "Deleted" in result.output

        listed = runner.invoke(app, ["list"], env=env)
        assert "4.2" in listed.output
        assert "5.0" not in listed.output

    def test_delete_confirms_by_default(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        _log_entry(runner, env, "run", "miles:4.2")

        # Decline the confirmation
        result = runner.invoke(app, ["delete", "--last"], input="n\n", env=env)
        assert result.exit_code != 0

        # Entry should still exist
        listed = runner.invoke(app, ["list"], env=env)
        assert "4.2" in listed.output

    def test_delete_unknown_prefix(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["delete", "xxxxxxxx", "--force"], env=env)
        assert result.exit_code != 0
        assert "no entry matches" in result.output

    def test_delete_ambiguous_prefix(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        # Log two entries — both UUIDs start with some character
        _log_entry(runner, env, "run", "miles:4.2")
        _log_entry(runner, env, "run", "miles:5.0")

        # Use an empty prefix that matches everything
        result = runner.invoke(app, ["delete", "", "--force"], env=env)
        assert result.exit_code != 0
        assert "ambiguous" in result.output


class TestEditCommand:
    def test_edit_field_by_prefix(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        short_id = _log_entry(runner, env, "run", "miles:4.2")

        result = runner.invoke(app, ["edit", short_id, "miles:5.0"], env=env)
        assert result.exit_code == 0
        assert "Updated" in result.output
        assert "5.0" in result.output

        listed = runner.invoke(app, ["list"], env=env)
        assert "5.0" in listed.output
        assert "4.2" not in listed.output

    def test_edit_last(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        _log_entry(runner, env, "run", "miles:4.2")

        result = runner.invoke(app, ["edit", "--last", "miles:5.0"], env=env)
        assert result.exit_code == 0
        assert "5.0" in result.output

    def test_edit_add_and_remove_tags(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        short_id = _log_entry(runner, env, "run", "miles:4.2", "+outdoor", "+cold")

        result = runner.invoke(app, ["edit", short_id, "-cold", "+pr"], env=env)
        assert result.exit_code == 0
        assert "+pr" in result.output
        assert "+outdoor" in result.output
        assert "cold" not in result.output

    def test_edit_no_modifications_errors(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        short_id = _log_entry(runner, env, "run", "miles:4.2")

        result = runner.invoke(app, ["edit", short_id], env=env)
        assert result.exit_code != 0
        assert "no modifications" in result.output

    def test_edit_unknown_field_errors(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        short_id = _log_entry(runner, env, "run", "miles:4.2")

        result = runner.invoke(app, ["edit", short_id, "fake:123"], env=env)
        assert result.exit_code != 0
        assert "unknown fields" in result.output


class TestLogCommand:
    def test_log_basic_entry(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["log", "run", "miles:4.2"], env=env)
        assert result.exit_code == 0
        assert "Logged: run" in result.output
        assert "4.2" in result.output

    def test_log_with_tags(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["log", "run", "miles:3.1", "+outdoor", "+morning"], env=env)
        assert result.exit_code == 0
        assert "+outdoor" in result.output
        assert "+morning" in result.output

    def test_log_no_fields(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["log", "run"], env=env)
        assert result.exit_code == 0
        assert "Logged: run" in result.output

    def test_log_unknown_activity(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["log", "swim", "laps:10"], env=env)
        assert result.exit_code != 0
        assert "unknown activity" in result.output

    def test_log_unknown_field(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["log", "run", "fake:123"], env=env)
        assert result.exit_code != 0
        assert "unknown fields" in result.output

    def test_log_invalid_field_type(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["log", "run", "miles:abc"], env=env)
        assert result.exit_code != 0
        assert "field errors" in result.output

    def test_log_with_date_override(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["log", "run", "miles:5.0", "@2025-06-15"], env=env)
        assert result.exit_code == 0
        assert "Jun 15" in result.output

    def test_log_with_yesterday(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["log", "run", "miles:3.0", "@yesterday"], env=env)
        assert result.exit_code == 0
        assert "Logged: run" in result.output


class TestListCommand:
    def test_list_empty(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["list"], env=env)
        assert result.exit_code == 0
        assert "No entries found." in result.output

    def test_list_shows_entries(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "miles:4.2"], env=env)
        runner.invoke(app, ["log", "climb", "sends:3"], env=env)

        result = runner.invoke(app, ["list"], env=env)
        assert result.exit_code == 0
        assert "run" in result.output
        assert "climb" in result.output
        assert "4.2" in result.output
        assert "3" in result.output

    def test_list_filter_by_activity(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "miles:4.2"], env=env)
        runner.invoke(app, ["log", "climb", "sends:3"], env=env)

        result = runner.invoke(app, ["list", "--activity", "run"], env=env)
        assert result.exit_code == 0
        assert "run" in result.output
        assert "climb" not in result.output

    def test_list_filter_by_group(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(
            Path(env["XDG_CONFIG_HOME"]),
            """\
groups:
  fitness: {}
  learning: {}
activities:
  run:
    groups: [fitness]
    fields:
      miles: { type: float }
  read:
    groups: [learning]
    fields:
      pages: { type: int }
""",
        )
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "miles:4.2"], env=env)
        runner.invoke(app, ["log", "read", "pages:50"], env=env)

        result = runner.invoke(app, ["list", "--group", "fitness"], env=env)
        assert result.exit_code == 0
        assert "run" in result.output
        assert "read" not in result.output

    def test_list_filter_by_last(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        # Log one entry now, one backdated
        runner.invoke(app, ["log", "run", "miles:4.2"], env=env)
        runner.invoke(app, ["log", "run", "miles:1.0", "@2020-01-01"], env=env)

        result = runner.invoke(app, ["list", "--last", "1d"], env=env)
        assert result.exit_code == 0
        assert "4.2" in result.output
        assert "1.0" not in result.output

    def test_list_unknown_group(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["list", "--group", "nonexistent"], env=env)
        assert result.exit_code != 0
        assert "unknown group" in result.output

    def test_list_unknown_activity(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["list", "--activity", "bike"], env=env)
        assert result.exit_code != 0
        assert "unknown activity" in result.output

    def test_list_invalid_last_duration(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["list", "--last", "abc"], env=env)
        assert result.exit_code != 0
        assert "expected duration" in result.output


class TestTagsCommand:
    def test_tags_empty(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["tags"], env=env)
        assert result.exit_code == 0
        assert "No tags found." in result.output

    def test_tags_counts(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "+outdoor"], env=env)
        runner.invoke(app, ["log", "run", "+outdoor", "+morning"], env=env)
        runner.invoke(app, ["log", "run", "+morning"], env=env)

        result = runner.invoke(app, ["tags"], env=env)
        assert result.exit_code == 0
        # outdoor appears twice, morning appears twice
        assert "outdoor (2)" in result.output
        assert "morning (2)" in result.output

    def test_tags_filter_by_activity(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "+outdoor"], env=env)
        runner.invoke(app, ["log", "climb", "+indoor"], env=env)

        result = runner.invoke(app, ["tags", "--activity", "run"], env=env)
        assert result.exit_code == 0
        assert "outdoor" in result.output
        assert "indoor" not in result.output

    def test_tags_unknown_activity(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["tags", "--activity", "bike"], env=env)
        assert result.exit_code != 0
        assert "unknown activity" in result.output

    def test_tags_filter_by_group(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(
            Path(env["XDG_CONFIG_HOME"]),
            """\
groups:
  fitness: {}
  learning: {}
activities:
  run:
    groups: [fitness]
    fields: {}
  read:
    groups: [learning]
    fields: {}
""",
        )
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "+outdoor"], env=env)
        runner.invoke(app, ["log", "read", "+quiet"], env=env)

        result = runner.invoke(app, ["tags", "--group", "fitness"], env=env)
        assert result.exit_code == 0
        assert "outdoor" in result.output
        assert "quiet" not in result.output


class TestExportCommand:
    def test_export_empty(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["export"], env=env)
        assert result.exit_code == 0
        assert result.output.strip() == ""

    def test_export_jsonl_format(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "miles:4.2", "+outdoor"], env=env)

        result = runner.invoke(app, ["export"], env=env)
        assert result.exit_code == 0
        lines = [line for line in result.output.strip().split("\n") if line]
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["activity"] == "run"
        assert entry["fields"]["miles"] == 4.2
        assert entry["tags"] == ["outdoor"]
        assert "id" in entry
        assert "timestamp" in entry

    def test_export_filter_by_activity(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "miles:4.2"], env=env)
        runner.invoke(app, ["log", "climb", "sends:3"], env=env)

        result = runner.invoke(app, ["export", "--activity", "run"], env=env)
        assert result.exit_code == 0
        lines = [line for line in result.output.strip().split("\n") if line]
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["activity"] == "run"

    def test_export_unknown_activity(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        result = runner.invoke(app, ["export", "--activity", "bike"], env=env)
        assert result.exit_code != 0
        assert "unknown activity" in result.output

    def test_export_filter_by_last(self, tmp_path: Path) -> None:
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "miles:4.2"], env=env)
        runner.invoke(app, ["log", "run", "miles:1.0", "@2020-01-01"], env=env)

        result = runner.invoke(app, ["export", "--last", "1d"], env=env)
        assert result.exit_code == 0
        lines = [line for line in result.output.strip().split("\n") if line]
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["fields"]["miles"] == 4.2

    def test_export_roundtrip_with_import(self, tmp_path: Path) -> None:
        """Exported data can be re-imported without loss."""
        env = _env(tmp_path)
        _write_schema(Path(env["XDG_CONFIG_HOME"]), _RICH_SCHEMA)
        runner = CliRunner()

        runner.invoke(app, ["log", "run", "miles:4.2", "+outdoor"], env=env)
        runner.invoke(app, ["log", "climb", "sends:5", "+gym"], env=env)

        exported = runner.invoke(app, ["export"], env=env)
        assert exported.exit_code == 0

        # Write exported data to a file and reimport into a fresh DB
        dump = tmp_path / "dump.jsonl"
        dump.write_text(exported.output)

        env2 = {
            "XDG_CONFIG_HOME": env["XDG_CONFIG_HOME"],
            "XDG_DATA_HOME": str(tmp_path / "data2"),
        }
        result = runner.invoke(app, ["import", str(dump)], env=env2)
        assert result.exit_code == 0
        assert "Imported 2 entries" in result.output

        listed = runner.invoke(app, ["list"], env=env2)
        assert "run" in listed.output
        assert "climb" in listed.output
