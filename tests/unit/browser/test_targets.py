"""Dynamic Story URL extraction: targets, references, ambiguity and structural validation."""

import pytest

from ai_code_change_agent.domain.browser.targets import (
    MAX_TARGETS,
    Outcome,
    Rejection,
    UrlRole,
    UrlSource,
    extract_targets,
    normalize_url,
)


def urls(result) -> list[str]:  # type: ignore[no-untyped-def]
    return [t.url.url for t in result.targets]


def test_a_story_without_a_url_selects_nothing() -> None:
    r = extract_targets(description="The button is broken.", acceptance_criteria=["It works"])
    assert r.outcome is Outcome.NONE and not r.targets and not r.rejected
    assert extract_targets(description=None).outcome is Outcome.NONE


def test_one_labelled_url_is_the_target_and_keeps_its_source() -> None:
    r = extract_targets(
        description="Website: https://internal-dashboard.example.com\nProblem: menu does not open"
    )
    assert r.outcome is Outcome.SELECTED
    assert urls(r) == ["https://internal-dashboard.example.com/"]
    assert r.targets[0].sources == (UrlSource.DESCRIPTION,)
    assert r.targets[0].role is UrlRole.TARGET


def test_a_lone_unlabelled_url_is_the_target() -> None:
    r = extract_targets(description="Checkout is broken on https://shop.corp.example/cart today.")
    assert r.outcome is Outcome.SELECTED and urls(r) == ["https://shop.corp.example/cart"]
    assert r.targets[0].role is UrlRole.CANDIDATE


def test_label_on_the_previous_line_counts() -> None:
    r = extract_targets(description="Staging site:\nhttps://qa.example.com/app")
    assert r.targets[0].role is UrlRole.TARGET


@pytest.mark.parametrize(
    "text",
    [
        "See the docs: https://docs.example.com/guide",
        "Design (figma): https://www.figma.com/file/abc",
        "Related ticket https://team.atlassian.net/browse/KAN-1",
        "Spec https://wiki.example.com/spec",
        "PR: https://github.com/org/repo/pull/3",
    ],
)
def test_documentation_links_are_references_and_never_browsed(text: str) -> None:
    r = extract_targets(description=text)
    assert r.outcome is Outcome.NONE and not r.targets and len(r.references) == 1


def test_the_label_nearest_the_url_decides() -> None:
    assert extract_targets(description="See staging site: https://s.example.com").targets
    assert not extract_targets(description="Staging docs: https://s.example.com").targets


def test_ignored_hosts_are_references_even_when_labelled() -> None:
    r = extract_targets(
        description="URL: https://acme.atlassian.net/browse/KAN-2",
        ignore_hosts=["acme.atlassian.net"],
    )
    assert r.outcome is Outcome.NONE and len(r.references) == 1


def test_several_unlabelled_urls_are_ambiguous_and_nothing_is_selected() -> None:
    r = extract_targets(description="Compare https://a.example.com and https://b.example.com")
    assert r.outcome is Outcome.AMBIGUOUS and not r.targets and len(r.ambiguous) == 2


def test_a_labelled_target_wins_over_unlabelled_urls() -> None:
    r = extract_targets(
        description="Website: https://app.example.com\nAlso mentioned https://other.example.com"
    )
    assert urls(r) == ["https://app.example.com/"] and r.outcome is Outcome.SELECTED


def test_multiple_labelled_targets_are_all_kept_in_order_and_capped() -> None:
    r = extract_targets(description="Staging: https://a.example.com\nQA: https://b.example.com")
    assert urls(r) == ["https://a.example.com/", "https://b.example.com/"]
    many = "\n".join(f"Site: https://h{i}.example.com" for i in range(MAX_TARGETS + 2))
    capped = extract_targets(description=many)
    assert len(capped.targets) == MAX_TARGETS
    assert [x.reason for x in capped.rejected] == [Rejection.TOO_MANY] * 2


def test_duplicates_collapse_and_merge_sources() -> None:
    r = extract_targets(
        description="Website: https://App.Example.com:443/#top",
        acceptance_criteria=["Open https://app.example.com/ and click Menu"],
        field_values=["https://app.example.com"],
    )
    assert urls(r) == ["https://app.example.com/"]
    assert set(r.targets[0].sources) == {
        UrlSource.DESCRIPTION,
        UrlSource.ACCEPTANCE_CRITERIA,
        UrlSource.FIELD,
    }


def test_a_configured_field_is_always_a_target() -> None:
    r = extract_targets(
        description="docs https://docs.example.com", field_values=["http://10.0.0.25:8080/home"]
    )
    assert urls(r) == ["http://10.0.0.25:8080/home"]
    assert r.targets[0].sources == (UrlSource.FIELD,)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://staging.example.com", "https://staging.example.com/"),
        ("http://company-internal-service.local", "http://company-internal-service.local/"),
        ("http://intranet", "http://intranet/"),
        ("http://192.168.1.50:3000", "http://192.168.1.50:3000/"),
        ("http://10.0.0.25:8080/a?b=1#frag", "http://10.0.0.25:8080/a?b=1"),
        ("http://[fd00::25]:8080/x", "http://[fd00::25]:8080/x"),
        ("https://[FD00:0:0:0:0:0:0:1]/", "https://[fd00::1]/"),
        ("HTTPS://Example.COM.:8443/Path", "https://example.com:8443/Path"),
        ("http://example.com:80/", "http://example.com/"),
        ("https://bücher.example/", "https://xn--bcher-kva.example/"),
        ("http://qa_1.corp/", "http://qa_1.corp/"),
        ("http://2130706433/", "http://127.0.0.1/"),
        ("http://0x7f.1/", "http://127.0.0.1/"),
    ],
)
def test_normalisation(raw: str, expected: str) -> None:
    got = normalize_url(raw)
    assert not isinstance(got, Rejection) and got.url == expected


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("ftp://example.com/x", Rejection.UNSUPPORTED_SCHEME),
        ("file:///etc/passwd", Rejection.UNSUPPORTED_SCHEME),
        ("javascript:alert(1)", Rejection.UNSUPPORTED_SCHEME),
        ("data:text/html,x", Rejection.UNSUPPORTED_SCHEME),
        ("gopher://example.com/", Rejection.UNSUPPORTED_SCHEME),
        ("https://user:pw@example.com/", Rejection.EMBEDDED_CREDENTIALS),
        ("https://user@example.com/", Rejection.EMBEDDED_CREDENTIALS),
        ("https://example.com@evil.example/", Rejection.EMBEDDED_CREDENTIALS),
        ("https://exa mple.com/", Rejection.MALFORMED),
        ("https://example.com\\@evil.example/", Rejection.MALFORMED),
        ("https://example.com/\x00", Rejection.MALFORMED),
        ("", Rejection.MALFORMED),
        ("https://", Rejection.INVALID_HOST),
        ("https://-bad.example/", Rejection.INVALID_HOST),
        ("https://a..b/", Rejection.INVALID_HOST),
        ("https://exa%6dple.com/", Rejection.INVALID_HOST),
        ("https://" + "a" * 64 + ".example/", Rejection.INVALID_HOST),
        ("https://[::1/", Rejection.MALFORMED),
        ("https://[zz::1]/", Rejection.MALFORMED),
        ("https://example.com:0/", Rejection.INVALID_PORT),
        ("https://example.com:99999/", Rejection.INVALID_PORT),
        ("https://example.com:abc/", Rejection.INVALID_PORT),
        ("https://example.com/" + "a" * 2100, Rejection.TOO_LONG),
    ],
)
def test_rejections(raw: str, reason: Rejection) -> None:
    assert normalize_url(raw) is reason


def test_text_scan_rejects_dangerous_schemes_and_never_echoes_credentials() -> None:
    r = extract_targets(
        description="Site: https://admin:s3cretpass@app.example.com/x\nrun javascript:alert(1)\nfile:///etc/passwd"
    )
    reasons = {x.reason for x in r.rejected}
    assert r.outcome is Outcome.REJECTED_ONLY and not r.targets
    assert reasons == {Rejection.EMBEDDED_CREDENTIALS, Rejection.UNSUPPORTED_SCHEME}
    assert all("s3cretpass" not in x.text for x in r.rejected)


def test_infrastructure_destinations_are_rejected_at_extraction() -> None:
    r = extract_targets(
        description=(
            "Website: http://169.254.169.254/latest/meta-data\n"
            "Staging: http://localhost:3000\n"
            "QA: http://acca-box:4566/health\n"
            "Site: http://metadata.google.internal/"
        )
    )
    assert r.outcome is Outcome.REJECTED_ONLY and not r.targets
    assert {x.reason for x in r.rejected} == {Rejection.DESTINATION_DENIED}
    assert {x.detail for x in r.rejected} == {"metadata_address", "denied_host_name", "denied_port"}


def test_private_and_internal_targets_are_accepted() -> None:
    r = extract_targets(
        description="Staging: http://10.0.0.25:8080\nQA: http://[fd00::25]/\nDev: http://intranet.corp:3000/x"
    )
    assert urls(r) == [
        "http://10.0.0.25:8080/",
        "http://[fd00::25]/",
        "http://intranet.corp:3000/x",
    ]


def test_trailing_punctuation_and_markdown_links_are_not_part_of_the_url() -> None:
    assert urls(extract_targets(description="Website: https://a.example.com/x.")) == [
        "https://a.example.com/x"
    ]
    assert urls(extract_targets(description="Site: (https://a.example.com/x)")) == [
        "https://a.example.com/x"
    ]
    assert urls(extract_targets(description="Site: [app](https://a.example.com/p_(1))")) == [
        "https://a.example.com/p_(1)"
    ]


def test_jira_wiki_links_stop_at_the_pipe_and_rejections_never_echo_tokens() -> None:
    r = extract_targets(description="Website: [app|https://a.example.com/x|smart-link]")
    assert urls(r) == ["https://a.example.com/x"]
    bad = extract_targets(
        description="Site: http://user:pa/ss@10.0.0.5/x?token=abc\nQA: http://169.254.169.254/?token=zzz"
    )
    shown = " ".join(x.text for x in bad.rejected)
    assert bad.rejected and "pa/ss" not in shown and "token" not in shown and "zzz" not in shown
