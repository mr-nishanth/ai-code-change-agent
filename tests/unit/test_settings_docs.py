"""The environment contract: Settings, `.env.example` and `docs/CONFIGURATION.md` agree.

Every Settings field is read from one environment variable (its `validation_alias`, or its name in
upper case). `.env.example` must assign exactly those variables, once each, each under a comment
block that says what it does and a metadata line (who reads it, default, secret, required).
`docs/CONFIGURATION.md` must list exactly the same variables in its settings tables, with the same
secret flag. The removed database settings must not come back.
"""

import re
from pathlib import Path

from pydantic import SecretStr

from ai_code_change_agent.application.costs.pricing import PriceTable
from ai_code_change_agent.core.config import Settings

ROOT = Path(__file__).resolve().parents[2]
ENV_EXAMPLE = (ROOT / ".env.example").read_text()
CONFIGURATION = (ROOT / "docs" / "CONFIGURATION.md").read_text()
SETTINGS_TABLE_HEADER = "| Variable | Default | Secret | Read by | Purpose |"
_ASSIGNMENT = re.compile(r"^([A-Z][A-Z0-9_]*)=", flags=re.MULTILINE)
_META = re.compile(
    r"^# Read by: (?P<read_by>[^|]+?) \| Default: (?P<default>[^|]+?) \| Secret: (?P<secret>yes|no)"
    r"(?: \([^)]*\))? \| Required: (?P<required>.+)$"
)


def env_name(name: str) -> str:
    alias = Settings.model_fields[name].validation_alias
    return alias if isinstance(alias, str) else name.upper()


def setting_names() -> set[str]:
    return {env_name(name) for name in Settings.model_fields}


def secret_names() -> set[str]:
    return {
        env_name(name)
        for name, field in Settings.model_fields.items()
        if field.annotation in (SecretStr, SecretStr | None)
    }


def example_blocks() -> dict[str, list[str]]:
    """Each assigned key of .env.example with the comment lines directly above it."""
    blocks: dict[str, list[str]] = {}
    pending: list[str] = []
    for line in ENV_EXAMPLE.splitlines():
        if line.startswith("#"):
            pending.append(line)
        elif match := _ASSIGNMENT.match(line):
            blocks[match.group(1)] = pending
            pending = []
        else:
            pending = []
    return blocks


def configuration_rows() -> list[list[str]]:
    """The rows of every settings table (header SETTINGS_TABLE_HEADER) of CONFIGURATION.md."""
    rows: list[list[str]] = []
    in_table = False
    for line in CONFIGURATION.splitlines():
        if line == SETTINGS_TABLE_HEADER:
            in_table = True
        elif in_table and line.startswith("|"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if not set(cells[0]) <= {"-"}:
                rows.append(cells)
        else:
            in_table = False
    return rows


def documented_names() -> list[str]:
    return [cells[0].strip("`") for cells in configuration_rows()]


def test_the_contract_is_found() -> None:
    names = setting_names()
    assert {"ACCA_AWS_REGION", "ACCA_AWS_ENDPOINT_URL", "APP_ENV", "JIRA_WEBHOOK_SECRET"} <= names
    assert len(names) == len(Settings.model_fields) >= 90
    assert {"JIRA_API_TOKEN", "JIRA_WEBHOOK_SECRET", "APPROVAL_SIGNING_KEY"} <= secret_names()


def test_env_example_assigns_exactly_the_settings_once_each() -> None:
    assigned = _ASSIGNMENT.findall(ENV_EXAMPLE)
    duplicates = sorted({name for name in assigned if assigned.count(name) > 1})
    assert not duplicates, duplicates
    assert set(assigned) == setting_names(), (
        sorted(set(assigned) - setting_names()),
        sorted(setting_names() - set(assigned)),
    )


def test_every_env_example_key_says_what_it_does_and_who_reads_it() -> None:
    incomplete = []
    for name, block in example_blocks().items():
        purpose = [line for line in block if not line.startswith(("# Read by:", "# ----"))]
        if not purpose or not block or not _META.match(block[-1]):
            incomplete.append(name)
    assert not incomplete, incomplete


def test_env_example_marks_exactly_the_secret_settings_as_secret() -> None:
    marked = set()
    for name, block in example_blocks().items():
        match = _META.match(block[-1]) if block else None
        if match and match.group("secret") == "yes":
            marked.add(name)
    assert marked == secret_names()


def test_the_configuration_doc_lists_exactly_the_settings_once_each() -> None:
    names = documented_names()
    duplicates = sorted({name for name in names if names.count(name) > 1})
    assert not duplicates, duplicates
    assert set(names) == setting_names(), (
        sorted(set(names) - setting_names()),
        sorted(setting_names() - set(names)),
    )


def test_the_configuration_doc_marks_exactly_the_secret_settings_as_secret() -> None:
    marked = {cells[0].strip("`") for cells in configuration_rows() if cells[2] == "**yes**"}
    assert marked == secret_names()


def test_required_markers_agree_between_env_example_and_the_doc() -> None:
    doc_required = {
        cells[0].strip("`")
        for cells in configuration_rows()
        if "**Required" in cells[4] or "**required" in cells[4]
    }
    example_required = set()
    for name, block in example_blocks().items():
        match = _META.match(block[-1]) if block else None
        if match and match.group("required").startswith("yes"):
            example_required.add(name)
    assert example_required, "no required key marked in .env.example"
    assert doc_required == example_required, (doc_required, example_required)


def test_the_price_file_example_in_the_doc_loads_and_replaces_the_built_in_table(
    tmp_path: Path,
) -> None:
    section = CONFIGURATION.split("### Price file (`LLM_PRICING_FILE`)", 1)[1]
    path = tmp_path / "prices.json"
    path.write_text(section.split("```json\n", 1)[1].split("```", 1)[0])
    table = PriceTable.from_file(path)
    assert table.knows("claude-haiku-5-5") and table.knows("us.anthropic.claude-sonnet-5-5-v1:0")
    assert not table.knows("claude-opus-5-5")  # not merged with the built-in table


def test_the_removed_database_settings_stay_removed() -> None:
    for text in (ENV_EXAMPLE, CONFIGURATION):
        for removed in ("DATABASE_URL", "LANGGRAPH_CHECKPOINT_SCHEMA", "alembic", "psycopg"):
            assert removed not in text, removed
