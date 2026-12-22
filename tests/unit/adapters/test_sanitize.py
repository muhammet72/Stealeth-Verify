"""Unit tests for ``stealth_verify.adapters.seleniumbase._sanitize``."""

from __future__ import annotations

import pytest

from stealth_verify.adapters.seleniumbase._sanitize import (
    hostname_of,
    parse_html_snapshot,
    sanitize_text,
)


def test_sanitize_text_strips_cc_and_cf_and_truncates() -> None:
    raw = "Hel\x00lo\u200b \x1fWo\ufeffrld\n123"
    assert sanitize_text(raw, 50) == "Hello World123"
    assert sanitize_text(raw, 5) == "Hello"
    assert sanitize_text(raw, 0) == ""

    with pytest.raises(ValueError, match="non-negative"):
        sanitize_text("abc", -1)


def test_hostname_of_extracts_lowercased_host_only() -> None:
    assert hostname_of("https://user:pass@Sub.Example.COM:8443/a?b=1#c") == (
        "sub.example.com"
    )
    assert hostname_of("http://[::1]:8080/test") == "::1"
    assert hostname_of("about:blank") == ""
    assert hostname_of("") == ""
    assert hostname_of("http://[invalid-ipv6") == ""


def test_parse_html_snapshot_collects_inputs_labels_iframes_and_drops_values() -> None:
    html = """
    <html>
      <head>
        <title>Ignore Head</title>
        <style>.hidden { display: none; }</style>
        <script>const secret = "do-not-keep";</script>
      </head>
      <body>
        <h1>Verify\u200b Humanity</h1>
        <label for="code-box">Enter Code</label>
        <input
          id="code-box"
          name="code"
          value="SUPER_SECRET_VALUE"
          placeholder="1234"
          aria-label="Verification code"
          maxlength="6"
          pattern="[0-9]{6}"
        />
        <input
          name="backup"
          value="ANOTHER_SECRET"
          placeholder="backup"
          maxlength="bad"
        />
        <input value="ANON_SECRET" />
        <label for="late-id">Late Label</label>
        <input id="late-id" maxlength="-2" />
        <iframe
          name="challenge-frame"
          title="Widget"
          src="https://user:pw@Challenges.Example.Test:9443/frame?token=xyz#frag"
        ></iframe>
        <iframe id="second-frame" src="/relative/path"></iframe>
        <iframe src="https://anon.example.test/path?q=1"></iframe>
      </body>
    </html>
    """
    parsed = parse_html_snapshot(html, dom_max_len=120)

    assert "do-not-keep" not in parsed.dom_summary
    assert "display: none" not in parsed.dom_summary
    assert "SUPER_SECRET_VALUE" not in parsed.dom_summary
    assert "\u200b" not in parsed.dom_summary
    assert "Verify Humanity" in parsed.dom_summary
    assert len(parsed.dom_summary) <= 120

    assert len(parsed.inputs) == 4
    first, second, third, fourth = parsed.inputs
    assert first.field_id == "code-box"
    assert first.selector == "#code-box"
    assert first.placeholder == "1234"
    assert first.aria_label == "Verification code"
    assert first.label_text == "Enter Code"
    assert first.max_length == 6
    assert first.pattern == "[0-9]{6}"

    assert second.field_id == "backup"
    assert second.selector == 'input[name="backup"]'
    assert second.max_length is None

    assert third.field_id == "input-3"
    assert third.selector == "input:nth-of-type(3)"

    assert fourth.field_id == "late-id"
    assert fourth.label_text == "Late Label"
    assert fourth.max_length is None

    # Ensure no value attribute leaked anywhere on any parsed model.
    for inp in parsed.inputs:
        dumped = inp.model_dump_json()
        assert "SUPER_SECRET_VALUE" not in dumped
        assert "ANOTHER_SECRET" not in dumped
        assert "ANON_SECRET" not in dumped

    assert len(parsed.iframes) == 3
    f1, f2, f3 = parsed.iframes
    assert f1.selector == 'iframe[name="challenge-frame"]'
    assert f1.name == "challenge-frame"
    assert f1.title == "Widget"
    assert f1.src_domain == "challenges.example.test"

    assert f2.selector == 'iframe[id="second-frame"]'
    assert f2.src_domain is None

    assert f3.selector == "iframe:nth-of-type(3)"
    assert f3.src_domain == "anon.example.test"


def test_parse_html_snapshot_truncates_dom_summary() -> None:
    html = f"<body><p>{'x' * 500}</p></body>"
    parsed = parse_html_snapshot(html, dom_max_len=25)
    assert parsed.dom_summary == "x" * 25
