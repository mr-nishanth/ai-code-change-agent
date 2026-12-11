"""Credential file loading and resolution: every refusal is a fixed code, no value ever escapes."""

import json
import os
import stat
from pathlib import Path
from typing import Any

import pytest

from ai_code_change_agent.application.browser.credentials import (
    MAX_FILE_BYTES,
    Credential,
    CredentialError,
    CredentialStore,
    load_credentials,
)

USER = "alice-unique-7"
PASSWORD = "s3cr3t-pw-Z9"
REPO = Path(__file__).resolve().parents[3]


def entry(**over: Any) -> dict[str, Any]:
    """A valid entry; a key set to None in `over` is removed."""
    base: dict[str, Any] = {"username": USER, "password": PASSWORD, "hosts": ["app.corp"]}
    base.update(over)
    return {k: v for k, v in base.items() if v is not None}


def doc(**entries: dict[str, Any]) -> dict[str, Any]:
    return {"credentials": entries or {"main": entry()}}


def write_creds(
    tmp_path: Path,
    content: object,
    *,
    mode: int = 0o600,
    dir_mode: int = 0o700,
    name: str = "creds.json",
) -> Path:
    directory = tmp_path / "cfg"
    directory.mkdir(exist_ok=True)
    os.chmod(directory, dir_mode)
    data = content if isinstance(content, bytes) else json.dumps(content).encode()
    path = directory / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    os.chmod(path, mode)
    return path


def code_of(path: Path) -> str:
    with pytest.raises(CredentialError) as info:
        load_credentials(path)
    exc = info.value
    assert str(exc) == exc.code  # a fixed code and nothing else
    assert exc.args == (exc.code,)
    for leak in (str(path), path.name, path.parent.name, USER, PASSWORD):
        assert leak not in str(exc) and leak not in repr(exc)
    return exc.code


def load_doc(tmp_path: Path, content: object) -> str:
    return code_of(write_creds(tmp_path, content))


# ---- a valid file --------------------------------------------------------------------------


def test_a_valid_file_loads(tmp_path: Path) -> None:
    store = load_credentials(write_creds(tmp_path, doc(main=entry(allow_http=True))))
    assert len(store) == 1
    credential = store.resolve("main", "app.corp")
    assert (credential.username, credential.password) == (USER, PASSWORD)
    assert credential.allow_http is True and credential.hosts == frozenset({"app.corp"})


def test_allow_http_defaults_to_false(tmp_path: Path) -> None:
    store = load_credentials(write_creds(tmp_path, doc()))
    assert store.resolve("main", "app.corp").allow_http is False


def test_hosts_are_canonicalised_when_loaded(tmp_path: Path) -> None:
    hosts = ["App.Corp.", "[::1]", "10.0.0.5", "xn--bcher-kva.example", "Under_Score.corp"]
    store = load_credentials(write_creds(tmp_path, doc(main=entry(hosts=hosts))))
    assert store.resolve("main", "app.corp").hosts == frozenset(
        {"app.corp", "::1", "10.0.0.5", "xn--bcher-kva.example", "under_score.corp"}
    )


def test_a_file_of_exactly_the_size_limit_is_accepted(tmp_path: Path) -> None:
    body = json.dumps(doc()).encode()
    padded = body + b" " * (MAX_FILE_BYTES - len(body))
    assert len(padded) == MAX_FILE_BYTES
    assert len(load_credentials(write_creds(tmp_path, padded))) == 1


def test_fifty_credentials_are_accepted(tmp_path: Path) -> None:
    entries = {f"ref{i}": entry(hosts=[f"h{i}.corp"]) for i in range(50)}
    assert len(load_credentials(write_creds(tmp_path, doc(**entries)))) == 50


def test_twenty_hosts_in_one_entry_are_accepted(tmp_path: Path) -> None:
    hosts = [f"h{i}.corp" for i in range(20)]
    store = load_credentials(write_creds(tmp_path, doc(main=entry(hosts=hosts))))
    assert len(store.resolve("main", "h19.corp").hosts) == 20


# ---- refs_for_hosts and resolve ------------------------------------------------------------


def two_ref_store() -> CredentialStore:
    return CredentialStore(
        [
            Credential("b-ref", frozenset({"b.corp", "::1"}), False, "ub", "pb"),
            Credential("a-ref", frozenset({"a.corp", "10.0.0.5"}), True, USER, PASSWORD),
        ]
    )


def test_refs_for_hosts_returns_sorted_names_for_matching_hosts_only() -> None:
    store = two_ref_store()
    assert store.refs_for_hosts(["a.corp"]) == ("a-ref",)
    assert store.refs_for_hosts(["B.CORP.", "a.corp"]) == ("a-ref", "b-ref")
    assert store.refs_for_hosts(["[::1]", "10.0.0.5"]) == ("a-ref", "b-ref")
    assert store.refs_for_hosts(["other.corp"]) == ()
    assert store.refs_for_hosts([]) == ()


def test_no_value_appears_in_any_repr_or_listing(
    capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("DEBUG")
    store = two_ref_store()
    credential = store.resolve("a-ref", "a.corp")
    shown = " ".join(
        [
            repr(credential),
            str(credential),
            repr(store),
            str(store),
            repr(store.refs_for_hosts(["a.corp", "b.corp"])),
            repr(CredentialError("credential_unavailable")),
        ]
    )
    assert "a-ref" in repr(credential)
    for secret in (USER, PASSWORD, "ub", "pb"):
        assert secret not in shown
    assert repr(store) == "CredentialStore(2 references)"
    out = capsys.readouterr()
    assert USER not in out.out + out.err + caplog.text and PASSWORD not in caplog.text


@pytest.mark.parametrize(
    ("ref", "host"),
    [
        ("missing", "a.corp"),  # unknown reference
        ("a-ref", "b.corp"),  # reference bound to another host
        ("a-ref", ""),
        ("a-ref", "a.corp.evil"),
        ("a-ref", "sub.a.corp"),
        ("a-ref", "ba.corp"),
        ("A-REF", "a.corp"),  # reference names are case-sensitive
        ("", "a.corp"),
        ("a-ref", "10.0.0.6"),
        ("a-ref", "xn--bcher-kva.example"),
    ],
)
def test_resolution_failures_are_one_indistinguishable_answer(ref: str, host: str) -> None:
    with pytest.raises(CredentialError) as info:
        two_ref_store().resolve(ref, host)
    assert info.value.code == "credential_unavailable" and str(info.value) == info.value.code


@pytest.mark.parametrize("host", ["A.CORP", "a.corp.", "A.Corp.", " a.corp "])
def test_host_case_and_trailing_dot_do_not_change_the_answer(host: str) -> None:
    assert two_ref_store().resolve("a-ref", host).username == USER


def test_ip_literals_and_ipv6_resolve_in_every_spelling() -> None:
    store = two_ref_store()
    assert store.resolve("b-ref", "[::1]").username == "ub"
    assert store.resolve("b-ref", "::1").username == "ub"
    assert store.resolve("b-ref", "0:0:0:0:0:0:0:1").username == "ub"
    assert store.resolve("a-ref", "10.0.0.5").password == PASSWORD


def test_a_unicode_host_does_not_match_its_punycode_binding(tmp_path: Path) -> None:
    store = load_credentials(
        write_creds(tmp_path, doc(main=entry(hosts=["xn--bcher-kva.example"])))
    )
    assert store.resolve("main", "xn--bcher-kva.example").username == USER
    with pytest.raises(CredentialError):  # the page host is always the ASCII (punycode) form
        store.resolve("main", "b\u00fccher.example")


def test_a_reference_bound_to_two_hosts_resolves_on_each_and_on_no_third(tmp_path: Path) -> None:
    store = load_credentials(write_creds(tmp_path, doc(main=entry(hosts=["a.corp", "b.corp"]))))
    assert store.resolve("main", "a.corp") is store.resolve("main", "b.corp")
    with pytest.raises(CredentialError):
        store.resolve("main", "c.corp")


def test_an_empty_store_resolves_nothing() -> None:
    assert len(CredentialStore()) == 0 and CredentialStore().refs_for_hosts(["a.corp"]) == ()
    with pytest.raises(CredentialError):
        CredentialStore().resolve("main", "a.corp")


def test_a_loaded_store_does_not_depend_on_the_file_afterwards(tmp_path: Path) -> None:
    """The file is opened once and every check runs on that descriptor, so swapping the path
    between the checks and the read cannot matter; afterwards the store lives in memory."""
    path = write_creds(tmp_path, doc())
    store = load_credentials(path)
    path.unlink()
    path.symlink_to(tmp_path)  # replaced by a link to a directory
    assert store.resolve("main", "app.corp").password == PASSWORD


# ---- malformed documents -------------------------------------------------------------------


def test_invalid_json_is_refused_without_a_line_or_value(tmp_path: Path) -> None:
    raw = (
        '{"credentials": {"main": {"username": "' + USER + '", "password": "' + PASSWORD
    ).encode()
    path = write_creds(tmp_path, raw)
    assert code_of(path) == "credentials_invalid_json"
    with pytest.raises(CredentialError) as info:
        load_credentials(path)
    assert info.value.__cause__ is None and info.value.__suppress_context__


@pytest.mark.parametrize("raw", [b"", b"\xff\xfe\x00", b"null", b"{", b"{'a': 1}", b"NaN{"])
def test_garbage_is_invalid_json_or_schema(tmp_path: Path, raw: bytes) -> None:
    assert code_of(write_creds(tmp_path, raw)) in {
        "credentials_invalid_json",
        "credentials_invalid_schema",
    }


def test_a_nesting_depth_bomb_is_a_fixed_code_not_a_crash(tmp_path: Path) -> None:
    bomb = b"[" * 30_000 + b"]" * 30_000
    assert len(bomb) < MAX_FILE_BYTES
    assert code_of(write_creds(tmp_path, bomb)) == "credentials_invalid_json"
    deep = b'{"credentials": ' + b"[" * 15_000 + b"]" * 15_000 + b"}"
    assert code_of(write_creds(tmp_path, deep)) == "credentials_invalid_json"


@pytest.mark.parametrize(
    "content",
    [
        [],
        [doc()],
        "credentials",
        7,
        {},
        {"credentials": {}},
        {"credentials": []},
        {"credentials": "x"},
        {"credentials": None},
        {"credentials": {"main": entry()}, "extra": 1},
        {"creds": {"main": entry()}},
    ],
)
def test_the_top_level_shape_is_exact(tmp_path: Path, content: object) -> None:
    assert load_doc(tmp_path, content) == "credentials_invalid_schema"


@pytest.mark.parametrize(
    "bad",
    [
        entry(extra="x"),
        entry(Username="x"),
        entry(username=None),
        entry(password=None),
        entry(hosts=None),
        entry(username=5),
        entry(password=["x"]),
        entry(username=True),
        entry(hosts="app.corp"),
        entry(hosts={"app.corp": 1}),
        entry(hosts=[]),
        entry(hosts=[f"h{i}.corp" for i in range(21)]),
        entry(allow_http="true"),
        entry(allow_http=1),
        {**entry(), "allow_http": None},
        entry(username=""),
        entry(password=""),
        entry(username="a\nb"),
        entry(password="a\rb"),
        entry(password="tab\there"),
        entry(username="nul\x00byte"),
        entry(password="del\x7fchar"),
        entry(username="x" * 257),
        entry(password="x" * 257),
        "not an object",
        None,
        [entry()],
    ],
)
def test_a_malformed_entry_is_a_schema_error(tmp_path: Path, bad: Any) -> None:
    assert load_doc(tmp_path, {"credentials": {"main": bad}}) == "credentials_invalid_schema"


def test_values_of_exactly_256_characters_are_fine(tmp_path: Path) -> None:
    store = load_credentials(
        write_creds(tmp_path, doc(main=entry(username="u" * 256, password="p" * 256)))
    )
    assert len(store.resolve("main", "app.corp").password) == 256


@pytest.mark.parametrize(
    "value", ["PLACEHOLDER", "placeholder", "changeme", "ChangeMe", " CHANGEME ", "todo", "xxx"]
)
@pytest.mark.parametrize("field", ["username", "password"])
def test_placeholder_values_are_refused(tmp_path: Path, field: str, value: str) -> None:
    assert load_doc(tmp_path, doc(main=entry(**{field: value}))) == "credentials_placeholder"


def test_the_shipped_example_file_is_refused_as_a_placeholder(tmp_path: Path) -> None:
    shipped = (REPO / "config" / "browser-credentials.example.json").read_bytes()
    assert code_of(write_creds(tmp_path, shipped)) == "credentials_placeholder"


@pytest.mark.parametrize(
    "ref",
    ["Main", "UPPER", "has space", "a..b/c", "..", "../x", "a/b", "-start", ".start", "_x", "",
     "x" * 65, "ünï", "a\nb", "a:b"],
)  # fmt: skip
def test_bad_reference_names_are_refused(tmp_path: Path, ref: str) -> None:
    assert load_doc(tmp_path, {"credentials": {ref: entry()}}) == "credentials_invalid_reference"


@pytest.mark.parametrize("ref", ["a", "0", "main", "a.b_c-d", "x" * 64])
def test_good_reference_names_are_accepted(tmp_path: Path, ref: str) -> None:
    assert len(load_credentials(write_creds(tmp_path, {"credentials": {ref: entry()}}))) == 1


@pytest.mark.parametrize(
    "host",
    ["*.corp", "*", "https://a.corp", "a.corp/path", "a.corp:8080", "user@a.corp", "a.corp?x=1",
     "a.corp#f", "a corp", "a.corp\\x", "", " ", "-bad.corp", "bad-.corp", "a..corp", ".corp",
     "b\u00fccher.example", 5, None, ["a.corp"], "x" * 64 + ".corp" ],
)  # fmt: skip
def test_invalid_host_entries_are_refused(tmp_path: Path, host: Any) -> None:
    assert load_doc(tmp_path, doc(main=entry(hosts=[host]))) == "credentials_invalid_host"


@pytest.mark.parametrize(("raw", "canonical"), [("a.corp\n", "a.corp"), ("[::1", "::1")])
def test_surrounding_whitespace_and_stray_brackets_are_normalised_not_kept(
    tmp_path: Path, raw: str, canonical: str
) -> None:
    store = load_credentials(write_creds(tmp_path, doc(main=entry(hosts=[raw]))))
    assert store.resolve("main", canonical).hosts == frozenset({canonical})


def test_one_bad_host_among_good_ones_refuses_the_file(tmp_path: Path) -> None:
    hosts = ["a.corp", "*.corp"]
    assert load_doc(tmp_path, doc(main=entry(hosts=hosts))) == "credentials_invalid_host"


@pytest.mark.parametrize("hosts", [["a.corp", "A.CORP"], ["a.corp", "a.corp."], ["::1", "[::1]"]])
def test_a_duplicate_host_inside_one_entry_is_refused(tmp_path: Path, hosts: list[str]) -> None:
    assert load_doc(tmp_path, doc(main=entry(hosts=hosts))) == "credentials_duplicate_host"


def test_the_same_host_under_two_references_is_refused(tmp_path: Path) -> None:
    two = doc(one=entry(hosts=["a.corp", "x.corp"]), two=entry(hosts=["Y.corp", "A.Corp."]))
    assert load_doc(tmp_path, two) == "credentials_duplicate_host"


def test_more_than_fifty_credentials_are_refused(tmp_path: Path) -> None:
    entries = {f"ref{i}": entry(hosts=[f"h{i}.corp"]) for i in range(51)}
    assert load_doc(tmp_path, doc(**entries)) == "credentials_invalid_schema"


def test_errors_never_carry_values_even_when_the_secret_is_in_the_failing_entry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("DEBUG")
    bad = doc(main=entry(hosts=["*.corp"]), other=entry(username=USER + "2", password=PASSWORD))
    assert load_doc(tmp_path, bad) == "credentials_invalid_host"
    out = capsys.readouterr()
    assert PASSWORD not in out.out + out.err + caplog.text and USER not in caplog.text


# ---- file system checks --------------------------------------------------------------------


@pytest.mark.parametrize("mode", [0o644, 0o640, 0o660, 0o400, 0o700, 0o666, 0o604, 0o602])
def test_only_exactly_0600_is_accepted(tmp_path: Path, mode: int) -> None:
    path = write_creds(tmp_path, doc(), mode=mode)
    assert code_of(path) == "credentials_file_permissions"


def test_mode_0600_is_accepted(tmp_path: Path) -> None:
    path = write_creds(tmp_path, doc(), mode=0o600)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert len(load_credentials(path)) == 1


@pytest.mark.parametrize("dir_mode", [0o755, 0o750, 0o770, 0o701, 0o707, 0o711])
def test_a_group_or_world_accessible_directory_is_refused(tmp_path: Path, dir_mode: int) -> None:
    assert code_of(write_creds(tmp_path, doc(), dir_mode=dir_mode)) == "credentials_dir_permissions"
    os.chmod(tmp_path / "cfg", 0o700)  # so pytest can clean up


def test_a_private_directory_is_accepted(tmp_path: Path) -> None:
    assert len(load_credentials(write_creds(tmp_path, doc(), dir_mode=0o700))) == 1


def test_the_file_mode_is_checked_before_the_directory(tmp_path: Path) -> None:
    path = write_creds(tmp_path, doc(), mode=0o644, dir_mode=0o755)
    assert code_of(path) == "credentials_file_permissions"
    os.chmod(path.parent, 0o700)


def test_a_symlink_to_a_valid_file_is_refused(tmp_path: Path) -> None:
    real = write_creds(tmp_path, doc())
    link = real.parent / "link.json"
    link.symlink_to(real)
    assert code_of(link) == "credentials_file_unreadable"
    assert len(load_credentials(real)) == 1  # the target itself is fine


def test_a_symlinked_directory_component_does_not_hide_a_bad_target(tmp_path: Path) -> None:
    real = write_creds(tmp_path, doc(), mode=0o644)
    link_dir = tmp_path / "linkdir"
    link_dir.symlink_to(real.parent)
    assert code_of(link_dir / real.name) == "credentials_file_permissions"


def test_a_directory_instead_of_a_file_is_refused(tmp_path: Path) -> None:
    directory = tmp_path / "cfg"
    directory.mkdir()
    os.chmod(directory, 0o700)
    assert code_of(directory) == "credentials_file_unreadable"


def test_a_missing_file_is_refused(tmp_path: Path) -> None:
    assert code_of(tmp_path / "nowhere" / "creds.json") == "credentials_file_unreadable"


@pytest.mark.skipif(os.getuid() == 0, reason="root can read any file")
def test_an_unreadable_file_is_refused(tmp_path: Path) -> None:
    path = write_creds(tmp_path, doc(), mode=0o000)
    assert code_of(path) == "credentials_file_unreadable"
    os.chmod(path, 0o600)


def test_a_file_over_64_kib_is_refused(tmp_path: Path) -> None:
    body = json.dumps(doc()).encode()
    big = body + b" " * (MAX_FILE_BYTES + 1 - len(body))
    assert code_of(write_creds(tmp_path, big)) == "credentials_file_too_large"


def test_a_file_owned_by_someone_else_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = write_creds(tmp_path, doc())
    owner = path.stat().st_uid
    monkeypatch.setattr(os, "getuid", lambda: owner + 1)
    assert code_of(path) == "credentials_file_unreadable"
    monkeypatch.setattr(os, "getuid", lambda: owner)
    assert len(load_credentials(path)) == 1


def test_a_fifo_is_not_a_regular_file(tmp_path: Path) -> None:
    fifo = tmp_path / "pipe"
    os.mkfifo(fifo, 0o600)
    # O_RDONLY on a FIFO with no writer would block: open it non-blocking is not what the loader
    # does, so a writer is started to let the open return and the regular-file check refuse it.
    writer = os.open(fifo, os.O_RDWR)
    try:
        assert code_of(fifo) == "credentials_file_unreadable"
    finally:
        os.close(writer)
