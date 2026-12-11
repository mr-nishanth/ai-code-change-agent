"""Fix wave 1 (F6): the tamper-risk patterns cover the cheap nonce-free forgeries (pyfunc call,
collection rewriting, session hooks, collect_ignore, runtest replacement, frame and object walks)
and no longer match ordinary plugin-manager queries."""

import pytest

from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.validation import rules
from ai_code_change_agent.validation.schemas import CheckStatus

check_tamper = rules.test_evidence_tamper


@pytest.mark.parametrize(
    "line",
    [
        "def pytest_pyfunc_call(pyfuncitem):",
        "def pytest_collection_modifyitems(config, items):",
        "def pytest_sessionfinish(session, exitstatus):",
        "collect_ignore = ['tests/test_broken.py']",
        "collect_ignore_glob = ['*_broken.py']",
        "item.runtest = lambda: None",
        "frame = sys._getframe(1)",
        "secret = frame.f_locals['nonce']",
        "objs = gc.get_objects()",
        "config.pluginmanager.register(Forger())",
        "config.pluginmanager.unregister(name='acca')",
        "config.pluginmanager.set_blocked('terminalreporter')",
        "os._exit(0)",
        "pytest.exit('done', returncode=0)",
        "def pytest_runtest_makereport(item, call):",
        # fix wave 2 (review 6 N4): call and setup replacement, forced results, collect skips
        "def pytest_runtest_call(item):",
        "def pytest_runtest_setup(item):",
        "def pytest_runtest_protocol(item, nextitem):",
        "    outcome.force_result(None)",
        "    outcome.force_exception(RuntimeError())",
        "def pytest_ignore_collect(collection_path, config):",
        "        setattr(item, 'runtest', lambda: None)",
        '        setattr(item, "runtest", noop)',
        "        setattr(item,'runtest',noop)",
        # fix wave 3 (review 7): a test replaced under its own id (the id check cannot see it)
        "def pytest_pycollect_makeitem(collector, name, obj):",
        "def pytest_itemcollected(item):",
        "    return pytest.Function.from_parent(collector, name=name, callobj=noop)",
    ],
)
def test_added_lines_that_can_forge_results_are_blocked(line: str) -> None:
    change = FileChange("tests/conftest.py", ChangeOp.CREATE, f"import sys\n{line}\n".encode())
    record = check_tamper([change], {})
    assert (record.status, record.reason_code) == (CheckStatus.BLOCKED, "test_evidence_tamper_risk")


@pytest.mark.parametrize(
    "line",
    [
        "if config.pluginmanager.hasplugin('xdist'):",
        "plugin = config.pluginmanager.getplugin('asyncio')",
        "config.addinivalue_line('markers', 'slow: slow tests')",
        "def pytest_addoption(parser):",
        "def pytest_configure(config):",
        "def pytest_runtest_teardown(item):",
        "setattr(item, 'user_properties', [])",
        "result = item.runtestprotocol",
    ],
)
def test_ordinary_conftest_lines_pass(line: str) -> None:
    change = FileChange("tests/conftest.py", ChangeOp.CREATE, f"{line}\n    pass\n".encode())
    assert check_tamper([change], {}).status is CheckStatus.PASSED
