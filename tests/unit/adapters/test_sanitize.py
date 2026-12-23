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


def test_selector_priority_parent_group_form_id_and_per_parent_nth_of_type() -> None:
    html = """
    <body>
      <div id="group-a">
        <form id="login-form">
          <img id="plain_id-1" width="120" height="40px" data-index="3" />
          <img id="123:weird" width="bad" height="60" data-tile="7" />
          <img data-testid="cap-img" data-idx="9" />
          <img name="hero-img" data-index="-1" />
          <img />
        </form>
      </div>
      <div data-testid="group-b">
        <form name="named-form">
          <picture id="pic">
            <source srcset="https://x.test/a.webp?t=1" />
            <img />
          </picture>
          <svg role="img" width="24" height="24"><title>Cap</title></svg>
          <svg><rect /></svg>
          <canvas id="cnv" width="200" height="80"></canvas>
        </form>
      </div>
    </body>
    """
    parsed = parse_html_snapshot(html, dom_max_len=500)

    assert len(parsed.images) == 8
    sels = [el.selector for el in parsed.images]
    assert sels == [
        "#plain_id-1",
        '[id="123:weird"]',
        '[data-testid="cap-img"]',
        'img[name="hero-img"]',
        "img:nth-of-type(5)",
        "img:nth-of-type(1)",
        "svg:nth-of-type(1)",
        "#cnv",
    ]
    assert parsed.images[0].parent_group == "#login-form"
    assert parsed.images[0].form_id == "login-form"
    assert parsed.images[0].width == 120
    assert parsed.images[0].height is None
    assert parsed.images[0].data_index == 3

    assert parsed.images[1].width is None
    assert parsed.images[1].height == 60
    assert parsed.images[1].data_index == 7

    assert parsed.images[2].data_index == 9
    assert parsed.images[3].data_index is None

    # picture>img uses enclosing picture stable selector and per-parent index 1.
    pic_img = parsed.images[5]
    assert pic_img.parent_group == "#pic"
    assert pic_img.form_id == "named-form"

    # svg[role=img] captured; plain svg ignored.
    assert parsed.images[6].tag == "svg"
    assert parsed.images[6].role == "img"
    assert parsed.images[6].parent_group == 'form[name="named-form"]'

    assert parsed.images[7].tag == "canvas"
    assert parsed.images[7].width == 200
    assert parsed.images[7].height == 80


def test_collects_buttons_audios_controls_and_caps_at_64() -> None:
    many_imgs = "".join(f'<img data-index="{i}" />' for i in range(70))
    html = f"""
    <body>
      <form id="f">
        <button id="go"><span>Verify</span> Now</button>
        <input type="submit" id="sub" />
        <input type="button" id="b2" />
        <input type="image" id="b3" />
        <a role="button" href="https://x.test/go?tok=1">Continue</a>
        <div role="button" id="div-btn">Tap</div>
        <audio id="aud1"><source src="https://x.test/a.wav?t=1" /></audio>
        <audio><source src="https://x.test/b.mp3?t=2" /></audio>
        <select name="choice"><option>OptSecret</option></select>
        <div role="slider" aria-valuenow="50" id="sld"></div>
        <div draggable="true" data-tile="2" id="drg"></div>
        <div class="g-recaptcha" data-sitekey="SITEKEY"></div>
        <div class="h-captcha"></div>
        <div class="frc-captcha"></div>
        {many_imgs}
      </form>
    </body>
    """
    parsed = parse_html_snapshot(html, dom_max_len=500)

    assert len(parsed.images) == 64
    assert [b.selector for b in parsed.buttons] == [
        "#go",
        "#sub",
        "#b2",
        "#b3",
        "a:nth-of-type(1)",
        "#div-btn",
    ]
    assert parsed.buttons[0].text == "Verify Now"
    assert parsed.buttons[4].text == "Continue"
    assert parsed.buttons[5].text == "Tap"

    assert [a.selector for a in parsed.audios] == ["#aud1", "audio:nth-of-type(2)"]

    control_selectors = [c.selector for c in parsed.controls]
    assert "#sub" in control_selectors
    assert 'select[name="choice"]' in control_selectors
    assert "#sld" in control_selectors
    assert "#drg" in control_selectors
    assert "div:nth-of-type(4)" in control_selectors  # g-recaptcha
    assert "div:nth-of-type(5)" in control_selectors  # h-captcha
    assert "div:nth-of-type(6)" in control_selectors  # frc-captcha
    select_idx = control_selectors.index('select[name="choice"]')
    assert "OptSecret" not in parsed.controls[select_idx].text


def test_textarea_recorded_as_input_field_and_iframe_data_attrs_bounded() -> None:
    many_data_attrs = " ".join(f'data-a{i:02d}="val{i}"' for i in range(20))
    html = f"""
    <body>
      <label for="g-recaptcha-response">Token</label>
      <textarea id="g-recaptcha-response"
        name="g-recaptcha-response">TOKEN_SECRET</textarea>
      <textarea name="h-captcha-response">HC_SECRET</textarea>
      <textarea>ANON_TA_SECRET</textarea>
      <iframe
        id="rc-frame"
        data-z="zval"
        data-a="aval"
        data-z="dup"
        {many_data_attrs}
        src="https://iframe.example.test/api?k=secret"
      ></iframe>
    </body>
    """
    parsed = parse_html_snapshot(html, dom_max_len=500)

    assert "TOKEN_SECRET" not in parsed.dom_summary
    assert "HC_SECRET" not in parsed.dom_summary
    assert "ANON_TA_SECRET" not in parsed.dom_summary

    assert [(i.field_id, i.selector) for i in parsed.inputs] == [
        ("g-recaptcha-response", "#g-recaptcha-response"),
        ("h-captcha-response", 'textarea[name="h-captcha-response"]'),
        ("textarea-3", "textarea:nth-of-type(3)"),
    ]
    assert parsed.inputs[0].label_text == "Token"

    assert len(parsed.iframes) == 1
    data_attrs = parsed.iframes[0].data_attrs
    assert len(data_attrs) == 16
    assert list(data_attrs) == sorted(set(data_attrs))
    assert all(name.startswith("data-") for name in data_attrs)
    dumped_iframe = parsed.iframes[0].model_dump_json()
    assert "val0" not in dumped_iframe
    assert "aval" not in dumped_iframe
    assert "zval" not in dumped_iframe
    assert "k=secret" not in dumped_iframe


def test_privacy_no_values_urls_query_strings_or_sitekeys_leak() -> None:
    html = """
    <html>
      <head>
        <script>document.cookie = "session=secret";</script>
      </head>
      <body>
        <input id="pw" value="secret" />
        <textarea id="resp" name="g-recaptcha-response">secret</textarea>
        <img
          id="cap"
          src="https://x.test/a.png?token=abc"
          srcset="https://x.test/b.png?token=abc 2x"
          poster="https://x.test/p.png?token=abc"
        />
        <audio id="aud" src="https://x.test/a.wav?token=abc"></audio>
        <a role="button" href="https://x.test/click?token=abc">Next</a>
        <div
          class="g-recaptcha"
          data-sitekey="KEY"
          data-callback="cb"
        ></div>
        <iframe
          id="f1"
          src="https://x.test/frame?token=abc"
          data-sitekey="KEY"
        ></iframe>
      </body>
    </html>
    """
    parsed = parse_html_snapshot(html, dom_max_len=500)

    serialized_items = (
        [i.model_dump_json() for i in parsed.inputs]
        + [f.model_dump_json() for f in parsed.iframes]
        + [e.model_dump_json() for e in parsed.images]
        + [e.model_dump_json() for e in parsed.buttons]
        + [e.model_dump_json() for e in parsed.audios]
        + [e.model_dump_json() for e in parsed.controls]
    )
    joined = "\n".join(serialized_items)
    for forbidden in ("secret", "token=abc", "https://x.test", "KEY"):
        assert forbidden not in joined
        assert forbidden not in parsed.dom_summary
