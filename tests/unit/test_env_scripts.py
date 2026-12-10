"""scripts/check_env_keys.py and scripts/sync_env_comments.py on synthetic dotenv files.

Both scripts read key names only: no value of the target file may ever reach stdout or stderr, and
sync_env_comments.py must copy every kept value byte for byte.
"""

import subprocess
import sys
from pathlib import Path

import pytest
from dotenv import dotenv_values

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

# ---- AWS ----
# The local Floci endpoint.
# Read by: all | Default: (none) | Secret: no | Required: yes (development/test; must be unset in staging/production)
APP_AWS_ENDPOINT_URL=http://127.0.0.1:4566
"""

# Values a careless implementation would print or mangle: quotes, spaces, '#' and '=' inside.
TOKEN_LINE = "JIRA_API_TOKEN='SENTINEL-tok # not a comment = still the value'\n"
LOG_LINE = 'LOG_LEVEL="SENTINEL-log  two  spaces"   # trailing comment kept\n'
ENV_LINE = "export APP_ENV=SENTINEL-env=a=b\n"
UNKNOWN_LINE = "GITHUB_API_BASE_URL=SENTINEL-unknown\n"
MULTILINE = 'JIRA_BASE_URL="SENTINEL-first\nSENTINEL-second # inside"\n'
TARGET = "# my own note SENTINEL-comment\n" + TOKEN_LINE + "\n" + UNKNOWN_LINE + LOG_LINE + ENV_LINE


ENDPOINT_LINE = "APP_AWS_ENDPOINT_URL=http://127.0.0.1:4566\n"


def run(script: Path | str, *args: str) -> subprocess.CompletedProcess[str]:
    command = ["-m", script] if isinstance(script, str) else [str(script)]
    return subprocess.run(  # noqa: S603 - fixed interpreter and script paths
        [sys.executable, *command, *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )


def files(tmp_path: Path, target: str | bytes = TARGET) -> tuple[Path, Path]:
    example = tmp_path / "example.env"
    example.write_text(EXAMPLE)
    env = tmp_path / "local.env"
    env.write_bytes(target if isinstance(target, bytes) else target.encode())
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
    example, env = files(tmp_path, TOKEN_LINE + MULTILINE + ENDPOINT_LINE)
    result = run(CHECK, str(env), "--example", str(example))
    assert result.returncode == 0, result.stdout
    assert_no_values(result)


def test_check_labels_the_local_worker_requirements(tmp_path: Path) -> None:
    example, env = files(tmp_path, TOKEN_LINE + MULTILINE)
    result = run(CHECK, str(env), "--example", str(example))
    assert result.returncode == 1
    assert "missing keys the local development worker requires:" in result.stdout
    deployed = run(CHECK, str(env), "--example", str(example), "--deployed")
    assert "missing keys a deployed worker requires:" not in deployed.stdout  # endpoint skipped
    assert "APP_AWS_ENDPOINT_URL" in result.stdout
    assert_no_values(result)


def test_check_deployed_skips_conditionally_required_keys(tmp_path: Path) -> None:
    example, env = files(tmp_path, TOKEN_LINE + MULTILINE)
    result = run(CHECK, str(env), "--example", str(example), "--deployed")
    assert result.returncode == 0, result.stdout
    assert "APP_AWS_ENDPOINT_URL" not in result.stdout
    example, env = files(tmp_path, TOKEN_LINE)
    missing = run(CHECK, str(env), "--example", str(example), "--deployed")
    assert missing.returncode == 1
    assert "missing keys a deployed worker requires:" in missing.stdout
    assert "JIRA_BASE_URL" in missing.stdout  # unconditionally required, still reported
    assert "APP_AWS_ENDPOINT_URL" not in missing.stdout
    assert_no_values(missing)


def test_whitespace_before_a_quote_follows_python_dotenv(tmp_path: Path) -> None:
    # a form feed before the opening quote is whitespace to python-dotenv: one quoted value
    raw = b'JIRA_API_TOKEN=\x0c"SECRETA\nSECRETPART=\n"\n'
    example, env = files(tmp_path, raw)
    assert set(dotenv_values(env)) == {"JIRA_API_TOKEN"}
    checked = run(CHECK, str(env), "--example", str(example))
    assert "SECRET" not in checked.stdout + checked.stderr
    assert "line " not in checked.stdout  # nothing unreadable: the value spans lines 1-3
    synced = run(SYNC, str(env), "--example", str(example), "--apply")
    assert synced.returncode == 0, synced.stdout + synced.stderr
    assert "SECRET" not in synced.stdout + synced.stderr
    assert raw in env.read_bytes()
    assert set(dotenv_values(env)) == {"JIRA_API_TOKEN"}


def test_a_file_that_is_not_utf8_is_reported_by_path_only(tmp_path: Path) -> None:
    example, env = files(tmp_path, b"JIRA_API_TOKEN=SENTINEL-\xff\xfe-bytes\n")
    for script in (CHECK, SYNC):
        result = run(script, str(env), "--example", str(example))
        assert result.returncode == 2
        assert result.stderr.strip() == f"{env}: not valid UTF-8"
        assert "SENTINEL" not in result.stdout + result.stderr
        assert "0xff" not in result.stdout + result.stderr
        assert "position" not in result.stdout + result.stderr


def test_deployed_reports_keys_that_must_be_unset(tmp_path: Path) -> None:
    example, env = files(tmp_path, TOKEN_LINE + MULTILINE + ENDPOINT_LINE)
    checked = run(CHECK, str(env), "--example", str(example), "--deployed")
    assert checked.returncode == 1
    assert "keys that must not be set in a deployed environment:" in checked.stdout
    assert "APP_AWS_ENDPOINT_URL" in checked.stdout
    assert_no_values(checked)
    local = run(CHECK, str(env), "--example", str(example))
    assert local.returncode == 0, local.stdout  # fine for the local worker
    synced = run(SYNC, str(env), "--example", str(example), "--deployed")
    assert "APP_AWS_ENDPOINT_URL: must not be set in a deployed environment" in synced.stdout
    assert "missing (required)" not in synced.stdout
    assert_no_values(synced)
    synced_local = run(SYNC, str(env), "--example", str(example))
    assert "must not be set" not in synced_local.stdout


@pytest.mark.parametrize(
    "line",
    [
        "APP_AWS_ENDPOINT_URL=\n",
        "APP_AWS_ENDPOINT_URL=   \n",
        "APP_AWS_ENDPOINT_URL=\x0c\t\n",
        'APP_AWS_ENDPOINT_URL=""\n',
        "APP_AWS_ENDPOINT_URL=''  # none\n",
        'export APP_AWS_ENDPOINT_URL = ""#none\n',
        "APP_AWS_ENDPOINT_URL=",
        "APP_AWS_ENDPOINT_URL=#SENTINEL-not-a-comment\n",
        'APP_AWS_ENDPOINT_URL=" "\n',
        'APP_AWS_ENDPOINT_URL="\\t\\n"  # escapes\n',
        "APP_AWS_ENDPOINT_URL=' \t'\n",
        'APP_AWS_ENDPOINT_URL=" SENTINEL "\n',
        "APP_AWS_ENDPOINT_URL=SENTINEL-set\n",
    ],
)
def test_deployed_treats_an_empty_forbidden_key_as_unset_like_settings(
    tmp_path: Path, line: str
) -> None:
    example, env = files(tmp_path, TOKEN_LINE + MULTILINE + line)
    # Settings strips the value and treats an empty result as unset (_EMPTY_IS_UNSET)
    unset = not (dotenv_values(env)["APP_AWS_ENDPOINT_URL"] or "").strip()
    checked = run(CHECK, str(env), "--example", str(example), "--deployed")
    assert checked.returncode == (0 if unset else 1), checked.stdout
    synced = run(SYNC, str(env), "--example", str(example), "--deployed")
    assert ("must not be set" in synced.stdout) is not unset
    assert_no_values(checked)
    assert_no_values(synced)


def test_an_empty_required_key_counts_as_missing(tmp_path: Path) -> None:
    lines = (
        'JIRA_API_TOKEN=""  # SENTINEL-comment\n'
        "JIRA_BASE_URL=SENTINEL-earlier\n"
        "JIRA_BASE_URL=   \n" + ENDPOINT_LINE  # the last assignment wins, and it is empty
    )
    example, env = files(tmp_path, lines)
    checked = run(CHECK, str(env), "--example", str(example))
    assert checked.returncode == 1
    assert "JIRA_API_TOKEN" in checked.stdout and "JIRA_BASE_URL" in checked.stdout
    assert_no_values(checked)
    synced = run(SYNC, str(env), "--example", str(example))
    assert "JIRA_API_TOKEN: missing (required)" in synced.stdout
    assert "JIRA_BASE_URL: missing (required)" in synced.stdout
    assert_no_values(synced)


def test_sync_deployed_skips_development_only_requirements(tmp_path: Path) -> None:
    example, env = files(tmp_path, TOKEN_LINE)
    deployed = run(SYNC, str(env), "--example", str(example), "--deployed")
    assert "JIRA_BASE_URL: missing (required)" in deployed.stdout
    assert "APP_AWS_ENDPOINT_URL" not in deployed.stdout
    local = run(SYNC, str(env), "--example", str(example))
    assert "APP_AWS_ENDPOINT_URL: missing (required)" in local.stdout


def test_an_unclosed_quote_never_turns_value_lines_into_key_names(tmp_path: Path) -> None:
    broken = 'JIRA_API_TOKEN="SENTINEL-open\nabcDEF0123=\nSENTINEL-more\nLOG_LEVEL=INFO\n'
    example, env = files(tmp_path, broken)
    checked = run(CHECK, str(env), "--example", str(example))
    assert checked.returncode == 2
    assert "abcDEF0123" not in checked.stdout + checked.stderr
    assert "line 2" in checked.stdout and "line 3" in checked.stdout
    assert "line 4" not in checked.stdout  # LOG_LEVEL is a contract key: reading resumes
    assert_no_values(checked)
    synced = run(SYNC, str(env), "--example", str(example), "--apply")
    assert synced.returncode == 2
    assert "abcDEF0123" not in synced.stdout + synced.stderr
    assert env.read_bytes() == broken.encode()
    assert_no_values(synced)


def test_the_scripts_also_run_as_modules_and_under_oo(tmp_path: Path) -> None:
    example, env = files(tmp_path, TOKEN_LINE + MULTILINE + ENDPOINT_LINE)
    as_module = run("scripts.check_env_keys", str(env), "--example", str(example))
    assert as_module.returncode == 0, as_module.stdout + as_module.stderr
    dry = run("scripts.sync_env_comments", str(env), "--example", str(example))
    assert dry.returncode == 0, dry.stderr
    for script in (CHECK, SYNC):
        helped = subprocess.run(  # noqa: S603 - fixed interpreter and script paths
            [sys.executable, "-OO", str(script), "--help"],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
        )
        assert helped.returncode == 0, helped.stderr
        assert "never prints a value" in " ".join(helped.stdout.split())


def test_check_knows_every_settings_key_of_the_real_example(tmp_path: Path) -> None:
    env = tmp_path / "copy.env"
    env.write_text((ROOT / ".env.example").read_text())
    result = run(CHECK, str(env))
    # every key is known; only the placeholders left empty are reported (empty counts as unset)
    assert result.returncode in (0, 1), result.stdout
    assert "unknown" not in result.stdout


def test_an_advanced_setting_is_known_and_survives_a_sync(tmp_path: Path) -> None:
    """.env.example lists only the usual keys; any other setting a person added is not called
    unknown and is never dropped."""
    env = tmp_path / "local.env"
    env.write_text("DEEP_AGENT_MAX_MODEL_CALLS=40\nBROWSER_ENABLED=false\nAPP_ENV=development\n")
    checked = run(CHECK, str(env))
    assert "unknown" not in checked.stdout
    synced = run(SYNC, str(env), "--apply")
    assert synced.returncode == 0, synced.stdout + synced.stderr
    values = dotenv_values(env)
    assert values["DEEP_AGENT_MAX_MODEL_CALLS"] == "40" and values["BROWSER_ENABLED"] == "false"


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
    # every kept value copied byte for byte, the unknown key and the own comment dropped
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


def test_apply_splits_lines_on_newline_only(tmp_path: Path) -> None:
    # python-dotenv keeps form feeds and Unicode line separators inside a value
    odd = "LOG_LEVEL=SENTINEL-a\x0cb\u2028c\x85d\n"
    example, env = files(tmp_path, TOKEN_LINE + odd)
    result = run(SYNC, str(env), "--example", str(example), "--apply")
    assert result.returncode == 0, result.stdout + result.stderr
    assert_no_values(result)
    assert odd.encode() in env.read_bytes()


def test_apply_keeps_crlf_and_a_lone_cr_byte_for_byte(tmp_path: Path) -> None:
    token = b'JIRA_API_TOKEN="SENTINEL-x\ry"\r\n'
    level = b"LOG_LEVEL=SENTINEL-level\r\n"
    original = b"# own note\r\n" + level + token
    example, env = files(tmp_path, original)
    result = run(SYNC, str(env), "--example", str(example), "--apply")
    assert result.returncode == 0, result.stdout + result.stderr
    assert_no_values(result)
    written = env.read_bytes()
    assert token in written and level in written
    assert written.count(b"\n") == written.count(b"\r\n")  # inserted lines use CRLF too
    assert (tmp_path / "local.env.bak").read_bytes() == original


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
