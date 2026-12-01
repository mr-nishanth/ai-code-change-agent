"""scripts/check_env_keys.py and scripts/sync_env_comments.py on synthetic dotenv files.

Both scripts read key names only: no value of the target file may ever reach stdout or stderr, and
sync_env_comments.py must copy every kept value byte for byte.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "scripts" / "check_env_keys.py"
SYNC = ROOT / "scripts" / "sync_env_comments.py"

EXAMPLE = """\
# Example header (not copied).

# ---- Common ----
# Deployment environment.
# Read by: all | Default: development | Secret: no | Required: no
APP_ENV=development

# Log level.
# Read by: all | Default: INFO | Secret: no | Required: no
LOG_LEVEL=INFO

# ---- Jira REST ----
# Atlassian API token.
# Read by: worker | Default: (none) | Secret: yes | Required: yes
JIRA_API_TOKEN=
# Jira site.
# Read by: worker | Default: (none) | Secret: no | Required: yes
JIRA_BASE_URL=https://your-site.atlassian.net
"""

# Values a careless implementation would print or mangle: quotes, spaces, '#' and '=' inside.
TOKEN_LINE = "JIRA_API_TOKEN='SENTINEL-tok # not a comment = still the value'\n"
LOG_LINE = 'LOG_LEVEL="SENTINEL-log  two  spaces"   # trailing comment kept\n'
ENV_LINE = "export APP_ENV=SENTINEL-env=a=b\n"
OBSOLETE_LINE = "GITHUB_API_BASE_URL=SENTINEL-obsolete\n"
MULTILINE = 'JIRA_BASE_URL="SENTINEL-first\nSENTINEL-second # inside"\n'
TARGET = (
    "# my own note SENTINEL-comment\n" + TOKEN_LINE + "\n" + OBSOLETE_LINE + LOG_LINE + ENV_LINE
)


def run(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed interpreter and script paths
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )


def files(tmp_path: Path, target: str = TARGET) -> tuple[Path, Path]:
    example = tmp_path / "example.env"
    example.write_text(EXAMPLE)
    env = tmp_path / "local.env"
    env.write_bytes(target.encode())
    return example, env


def assert_no_values(result: subprocess.CompletedProcess[str]) -> None:
    assert "SENTINEL" not in result.stdout
    assert "SENTINEL" not in result.stderr


def test_check_reports_unknown_and_missing_required_keys_by_name(tmp_path: Path) -> None:
    example, env = files(tmp_path)
    result = run(CHECK, str(env), "--example", str(example))
    assert result.returncode == 1
    assert "GITHUB_API_BASE_URL" in result.stdout
    assert "JIRA_BASE_URL" in result.stdout  # required, missing
    assert "JIRA_API_TOKEN" not in result.stdout  # required, present
    assert_no_values(result)


def test_check_passes_a_complete_file(tmp_path: Path) -> None:
    example, env = files(tmp_path, TOKEN_LINE + MULTILINE)
    result = run(CHECK, str(env), "--example", str(example))
    assert result.returncode == 0, result.stdout
    assert_no_values(result)


def test_check_knows_every_settings_key_of_the_real_example(tmp_path: Path) -> None:
    env = tmp_path / "copy.env"
    env.write_text((ROOT / ".env.example").read_text())
    result = run(CHECK, str(env))
    assert result.returncode == 0, result.stdout


def test_dry_run_prints_key_names_and_actions_only_and_changes_nothing(tmp_path: Path) -> None:
    example, env = files(tmp_path)
    result = run(SYNC, str(env), "--example", str(example))
    assert result.returncode == 0, result.stderr
    assert env.read_bytes() == TARGET.encode()
    assert not (tmp_path / "local.env.bak").exists()
    assert "GITHUB_API_BASE_URL" in result.stdout
    assert "JIRA_BASE_URL" in result.stdout
    assert "dry run" in result.stdout
    assert_no_values(result)


def test_apply_backs_up_and_rewrites_with_the_example_comments(tmp_path: Path) -> None:
    example, env = files(tmp_path)
    result = run(SYNC, str(env), "--example", str(example), "--apply")
    assert result.returncode == 0, result.stderr
    assert_no_values(result)
    assert (tmp_path / "local.env.bak").read_bytes() == TARGET.encode()
    text = env.read_text()
    # every kept value copied byte for byte, the obsolete key and the own comment dropped
    assert TOKEN_LINE in text and LOG_LINE in text and ENV_LINE in text
    assert "GITHUB_API_BASE_URL" not in text
    assert "SENTINEL-comment" not in text
    # the example's comment block directly above each key, in the example's order
    assert (
        "# Atlassian API token.\n# Read by: worker | Default: (none) | Secret: yes | Required: yes\n"
        + TOKEN_LINE
    ) in text
    assert text.index("APP_ENV") < text.index("LOG_LEVEL") < text.index("JIRA_API_TOKEN")
    assert "# ---- Jira REST ----" in text
    assert "Example header" not in text
    assert "GITHUB_API_BASE_URL" in result.stdout
    assert "JIRA_BASE_URL" in result.stdout  # missing required, by name


def test_apply_keeps_a_multi_line_quoted_value_intact(tmp_path: Path) -> None:
    example, env = files(tmp_path, TOKEN_LINE + MULTILINE)
    result = run(SYNC, str(env), "--example", str(example), "--apply")
    assert result.returncode == 0, result.stderr
    assert_no_values(result)
    assert MULTILINE in env.read_text()


def test_apply_is_idempotent(tmp_path: Path) -> None:
    example, env = files(tmp_path)
    run(SYNC, str(env), "--example", str(example), "--apply")
    first = env.read_bytes()
    again = run(SYNC, str(env), "--example", str(example), "--apply", "--overwrite-backup")
    assert again.returncode == 0, again.stderr
    assert env.read_bytes() == first


def test_apply_refuses_to_overwrite_an_existing_backup(tmp_path: Path) -> None:
    example, env = files(tmp_path)
    backup = tmp_path / "local.env.bak"
    backup.write_text("older backup\n")
    refused = run(SYNC, str(env), "--example", str(example), "--apply")
    assert refused.returncode != 0
    assert backup.read_text() == "older backup\n"
    assert env.read_bytes() == TARGET.encode()
    assert_no_values(refused)
    allowed = run(SYNC, str(env), "--example", str(example), "--apply", "--overwrite-backup")
    assert allowed.returncode == 0, allowed.stderr
    assert backup.read_bytes() == TARGET.encode()


def test_apply_refuses_a_line_it_cannot_read(tmp_path: Path) -> None:
    example, env = files(tmp_path, TOKEN_LINE + "not an assignment SENTINEL-bad\n")
    result = run(SYNC, str(env), "--example", str(example), "--apply")
    assert result.returncode != 0
    assert "line 2" in result.stdout + result.stderr
    assert env.read_bytes() == (TOKEN_LINE + "not an assignment SENTINEL-bad\n").encode()
    assert not (tmp_path / "local.env.bak").exists()
    assert_no_values(result)
