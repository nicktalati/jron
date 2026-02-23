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
