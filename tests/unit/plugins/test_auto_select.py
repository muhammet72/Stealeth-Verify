"""Unit tests for the shared zero-hint auto-selector helpers."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from conftest import make_snapshot

from stealth_verify.contracts import IframeInfo, InputField, PageElement, PageSnapshot
from stealth_verify.plugins._auto_select import (
    AUDIO_SCORE_THRESHOLD,
    GRID_SCORE_THRESHOLD,
    GRID_VALID_SIZES,
    IMAGE_SCORE_THRESHOLD,
    INPUT_SCORE_THRESHOLD,
    SLIDER_SCORE_THRESHOLD,
    SUBMIT_SCORE_THRESHOLD,
    find_answer_inputs,
    find_audio,
    find_challenge_image,
    find_grid,
    find_slider,
    find_submit_button,
    has_grid_challenge,
    has_provider_widget,
    has_slider_challenge,
    is_dangerous,
    is_provider_token,
)


def _snap(
    *,
    title: str = "Test Page",
    dom_summary: str = "",
    iframes: tuple[IframeInfo, ...] = (),
    inputs: tuple[InputField, ...] = (),
    images: tuple[PageElement, ...] = (),
    buttons: tuple[PageElement, ...] = (),
    audios: tuple[PageElement, ...] = (),
    controls: tuple[PageElement, ...] = (),
) -> PageSnapshot:
    return PageSnapshot(
        url="https://example.com/challenge",
        domain="example.com",
        title=title,
        mode=make_snapshot().mode,
        dom_summary=dom_summary,
        iframes=iframes,
        inputs=inputs,
        images=images,
        buttons=buttons,
        audios=audios,
        controls=controls,
        captured_at=0.0,
    )


def test_auto_select_imports_only_stdlib_and_contracts() -> None:
    path = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "stealth_verify"
        / "plugins"
        / "_auto_select.py"
    )
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name in {"re"} or alias.name.startswith(
                    "stealth_verify.contracts"
                )
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            assert mod in {"__future__", "re"} or mod.startswith(
                "stealth_verify.contracts"
            )


def test_thresholds_are_positive_constants() -> None:
    assert IMAGE_SCORE_THRESHOLD > 0
    assert INPUT_SCORE_THRESHOLD > 0
    assert SUBMIT_SCORE_THRESHOLD > 0
    assert AUDIO_SCORE_THRESHOLD > 0
    assert GRID_SCORE_THRESHOLD > 0
    assert SLIDER_SCORE_THRESHOLD > 0
    assert GRID_VALID_SIZES == frozenset({4, 6, 9, 12, 16})


@pytest.mark.parametrize(
    "word",
    [
        "logout",
        "log-out",
        "signout",
        "delete",
        "remove",
        "cancel",
        "close",
        "dismiss",
        "logo",
    ],
)
def test_is_dangerous_matches_words_across_element_fields(word: str) -> None:
    by_id = PageElement(selector=f"#{word}-btn", tag="button", element_id=f"{word}-btn")
    by_name = PageElement(selector=f'button[name="{word}"]', tag="button", name=word)
    by_class = PageElement(
        selector="button:nth-of-type(1)", tag="button", classes=(word,)
    )
    by_text = PageElement(
        selector="button:nth-of-type(1)", tag="button", text=f"Click to {word.upper()}"
    )
    by_aria = InputField(field_id="safe", selector="#safe", aria_label=f"Please {word}")

    assert is_dangerous(by_id) is True
    assert is_dangerous(by_name) is True
    assert is_dangerous(by_class) is True
    assert is_dangerous(by_text) is True
    assert is_dangerous(by_aria) is True


def test_is_dangerous_camel_case_and_safe_words() -> None:
    assert (
        is_dangerous(
            PageElement(selector="#logoutBtn", tag="button", element_id="logoutBtn")
        )
        is True
    )
    assert (
        is_dangerous(
            PageElement(selector="#siteLogo", tag="img", element_id="siteLogo")
        )
        is True
    )
    assert (
        is_dangerous(
            PageElement(
                selector="#verify-btn",
                tag="button",
                element_id="verify-btn",
                text="Verify captcha",
            )
        )
        is False
    )
    assert (
        is_dangerous(
            PageElement(
                selector="#catalog-img",
                tag="img",
                element_id="catalog-img",
                text="dialogue enclose",
            )
        )
        is False
    )
    assert (
        is_dangerous(
            PageElement(selector="#safe", tag="button"),
            aria="Close dialog",
        )
        is True
    )


@pytest.mark.parametrize(
    "token",
    [
        "cf-turnstile-response",
        "g-recaptcha-response",
        "h-captcha-response",
        "frc-captcha-solution",
        "fc-token",
        "funcaptcha-token",
        "g-recaptcha-response-100000",
    ],
)
def test_is_provider_token(token: str) -> None:
    assert is_provider_token(InputField(field_id=token, selector=f"#{token}")) is True
    assert (
        is_provider_token(InputField(field_id="other", selector=f'[name="{token}"]'))
        is True
    )


def test_is_provider_token_negative() -> None:
    assert (
        is_provider_token(InputField(field_id="captcha_code", selector="#c")) is False
    )


@pytest.mark.parametrize(
    "snap",
    [
        _snap(
            iframes=(
                IframeInfo(
                    selector="iframe:nth-of-type(1)",
                    src_domain="challenges.cloudflare.com",
                ),
            )
        ),
        _snap(
            iframes=(
                IframeInfo(
                    selector="iframe:nth-of-type(1)",
                    src_domain="newassets.hcaptcha.com",
                ),
            )
        ),
        _snap(
            iframes=(
                IframeInfo(
                    selector="iframe:nth-of-type(1)",
                    src_domain="www.google.com",
                    title="reCAPTCHA",
                ),
            )
        ),
        _snap(
            iframes=(
                IframeInfo(
                    selector="iframe:nth-of-type(1)",
                    src_domain="geo.captcha-delivery.com",
                ),
            )
        ),
        _snap(
            iframes=(
                IframeInfo(
                    selector="iframe:nth-of-type(1)",
                    data_attrs=("data-sitekey",),
                ),
            )
        ),
        _snap(
            inputs=(
                InputField(
                    field_id="g-recaptcha-response",
                    selector="#g-recaptcha-response",
                ),
            )
        ),
        _snap(
            controls=(
                PageElement(
                    selector="div:nth-of-type(1)",
                    tag="div",
                    classes=("g-recaptcha",),
                ),
            )
        ),
        _snap(
            controls=(
                PageElement(
                    selector="div:nth-of-type(1)",
                    tag="div",
                    classes=("h-captcha",),
                ),
            )
        ),
        _snap(
            controls=(
                PageElement(
                    selector="div:nth-of-type(1)",
                    tag="div",
                    classes=("frc-captcha",),
                ),
            )
        ),
    ],
)
def test_has_provider_widget_positive(snap: PageSnapshot) -> None:
    assert has_provider_widget(snap) is True


def test_has_provider_widget_negative_and_stubs() -> None:
    snap = _snap(
        images=(
            PageElement(
                selector="#captcha-img",
                tag="img",
                element_id="captcha-img",
                width=220,
                height=70,
            ),
        ),
        inputs=(InputField(field_id="captcha_code", selector="#captcha_code"),),
        buttons=(
            PageElement(
                selector="#verify",
                tag="button",
                input_type="submit",
                text="Verify",
            ),
        ),
    )
    assert has_provider_widget(snap) is False
    assert has_grid_challenge(snap) is False
    assert has_slider_challenge(snap) is False


def test_find_challenge_image_positive_threshold_and_logo_rejection() -> None:
    logo_img = PageElement(
        selector="#site-logo",
        tag="img",
        element_id="site-logo",
        classes=("logo",),
        width=200,
        height=60,
        form_id="f1",
    )
    tiny_icon = PageElement(
        selector="#captcha-icon",
        tag="img",
        element_id="captcha-icon",
        width=16,
        height=16,
        form_id="f1",
    )
    hero_img = PageElement(
        selector="#hero",
        tag="img",
        element_id="hero",
        width=300,
        height=100,
        form_id="login-form",
    )
    captcha_img = PageElement(
        selector="#captcha-img",
        tag="img",
        element_id="captcha-img",
        width=220,
        height=70,
        form_id="f1",
    )

    assert find_challenge_image(_snap(images=(logo_img,))) is None
    assert find_challenge_image(_snap(images=(tiny_icon,))) is None
    login_snap = _snap(
        images=(logo_img, hero_img),
        inputs=(
            InputField(field_id="username", selector="#username"),
            InputField(field_id="password", selector="#password"),
        ),
        controls=(
            PageElement(
                selector="#username",
                tag="input",
                element_id="username",
                input_type="text",
                form_id="login-form",
            ),
            PageElement(
                selector="#password",
                tag="input",
                element_id="password",
                input_type="password",
                form_id="login-form",
            ),
        ),
    )
    assert find_challenge_image(login_snap) is None

    positive_snap = _snap(images=(logo_img, captcha_img))
    assert find_challenge_image(positive_snap) == captcha_img

    # Generic canvas co-located with keyword input passes threshold.
    canvas = PageElement(
        selector="canvas:nth-of-type(1)",
        tag="canvas",
        width=200,
        height=60,
        form_id="verify-form",
    )
    kw_input = InputField(
        field_id="ans",
        selector="#ans",
        placeholder="Enter security code",
    )
    kw_ctrl = PageElement(
        selector="#ans",
        tag="input",
        element_id="ans",
        input_type="text",
        form_id="verify-form",
    )
    assert (
        find_challenge_image(
            _snap(images=(canvas,), inputs=(kw_input,), controls=(kw_ctrl,))
        )
        == canvas
    )


def test_find_answer_inputs_filters_and_prefers_colocated() -> None:
    anchor = PageElement(
        selector="#captcha-img",
        tag="img",
        element_id="captcha-img",
        form_id="captcha-form",
        parent_group="#challenge-box",
    )
    token_input = InputField(
        field_id="g-recaptcha-response",
        selector="#g-recaptcha-response",
        placeholder="captcha",
    )
    dangerous_input = InputField(
        field_id="delete_code",
        selector="#delete_code",
        placeholder="Enter captcha",
    )
    hidden_input = InputField(
        field_id="captcha_secret",
        selector="#captcha_secret",
    )
    email_input = InputField(
        field_id="email",
        selector="#email",
        placeholder="you@example.com",
    )
    textarea_input = InputField(
        field_id="captcha_notes",
        selector="#captcha_notes",
        placeholder="captcha",
    )
    other_form_input = InputField(
        field_id="other_captcha",
        selector="#other_captcha",
        placeholder="captcha",
    )
    colocated_answer = InputField(
        field_id="ans",
        selector="#ans",
        placeholder="Type letters",
    )

    snap = _snap(
        images=(anchor,),
        inputs=(
            token_input,
            dangerous_input,
            hidden_input,
            email_input,
            textarea_input,
            other_form_input,
            colocated_answer,
        ),
        controls=(
            PageElement(
                selector="#g-recaptcha-response",
                tag="textarea",
                element_id="g-recaptcha-response",
                form_id="captcha-form",
            ),
            PageElement(
                selector="#delete_code",
                tag="input",
                element_id="delete_code",
                input_type="text",
                form_id="captcha-form",
            ),
            PageElement(
                selector="#captcha_secret",
                tag="input",
                element_id="captcha_secret",
                input_type="hidden",
                form_id="captcha-form",
            ),
            PageElement(
                selector="#email",
                tag="input",
                element_id="email",
                input_type="email",
                form_id="captcha-form",
            ),
            PageElement(
                selector="#captcha_notes",
                tag="textarea",
                element_id="captcha_notes",
                form_id="captcha-form",
            ),
            PageElement(
                selector="#other_captcha",
                tag="input",
                element_id="other_captcha",
                input_type="text",
                form_id="other-form",
            ),
            PageElement(
                selector="#ans",
                tag="input",
                element_id="ans",
                input_type="text",
                form_id="captcha-form",
                parent_group="#challenge-box",
            ),
        ),
    )

    assert find_answer_inputs(snap, anchor=anchor) == (colocated_answer,)


def test_find_submit_button_rejects_dangerous_and_login_buttons() -> None:
    anchor = PageElement(
        selector="#captcha-img",
        tag="img",
        element_id="captcha-img",
        form_id="f1",
    )
    dangerous_btns = (
        PageElement(
            selector="#logout",
            tag="button",
            element_id="logout",
            input_type="submit",
            text="Logout",
            form_id="f1",
        ),
        PageElement(
            selector="#delete",
            tag="button",
            element_id="delete",
            input_type="submit",
            text="Delete",
            form_id="f1",
        ),
        PageElement(
            selector="#cancel",
            tag="button",
            element_id="cancel",
            input_type="submit",
            text="Cancel",
            form_id="f1",
        ),
        PageElement(
            selector="#close",
            tag="button",
            element_id="close",
            input_type="submit",
            text="Close",
            form_id="f1",
        ),
        PageElement(
            selector="#dismiss",
            tag="button",
            element_id="dismiss",
            input_type="submit",
            text="Dismiss",
            form_id="f1",
        ),
        PageElement(
            selector="#refresh",
            tag="button",
            element_id="refresh",
            input_type="button",
            text="Refresh captcha",
            form_id="f1",
        ),
        PageElement(
            selector="#login",
            tag="button",
            element_id="login",
            input_type="submit",
            text="Log in",
            form_id="f1",
        ),
    )
    assert find_submit_button(_snap(buttons=dangerous_btns), anchor=anchor) is None

    verify_btn = PageElement(
        selector="#verify",
        tag="button",
        element_id="verify",
        input_type="button",
        text="Verify",
        form_id="f1",
    )
    assert (
        find_submit_button(_snap(buttons=(*dangerous_btns, verify_btn)), anchor=anchor)
        == verify_btn
    )


def test_find_audio_requires_audio_and_answer_input() -> None:
    podcast = PageElement(
        selector="#podcast",
        tag="audio",
        element_id="podcast",
    )
    assert find_audio(_snap(audios=(podcast,))) is None

    captcha_audio = PageElement(
        selector="#captcha-audio",
        tag="audio",
        element_id="captcha-audio",
        form_id="audio-form",
    )
    answer = InputField(
        field_id="audio_answer",
        selector="#audio_answer",
        placeholder="Enter the numbers you hear",
    )
    ctrl = PageElement(
        selector="#audio_answer",
        tag="input",
        element_id="audio_answer",
        input_type="text",
        form_id="audio-form",
    )
    snap = _snap(audios=(captcha_audio,), inputs=(answer,), controls=(ctrl,))
    assert find_audio(snap) == (captcha_audio, (answer,))

    dangerous_audio = PageElement(
        selector="#logo-audio",
        tag="audio",
        element_id="logo-audio",
        form_id="audio-form",
    )
    assert (
        find_audio(_snap(audios=(dangerous_audio,), inputs=(answer,), controls=(ctrl,)))
        is None
    )


def test_pickers_are_deterministic() -> None:
    img = PageElement(
        selector="#captcha-img",
        tag="img",
        element_id="captcha-img",
        width=220,
        height=70,
        form_id="f1",
    )
    audio = PageElement(
        selector="#captcha-audio",
        tag="audio",
        element_id="captcha-audio",
        form_id="f2",
    )
    inp1 = InputField(field_id="code1", selector="#code1", placeholder="Enter captcha")
    inp2 = InputField(field_id="code2", selector="#code2", placeholder="Enter captcha")
    btn = PageElement(
        selector="#verify",
        tag="button",
        element_id="verify",
        input_type="submit",
        text="Verify",
        form_id="f1",
    )
    snap = _snap(images=(img,), audios=(audio,), inputs=(inp1, inp2), buttons=(btn,))

    assert find_challenge_image(snap) == find_challenge_image(snap)
    assert find_answer_inputs(snap, anchor=img) == find_answer_inputs(snap, anchor=img)
    assert find_submit_button(snap, anchor=img, inputs=(inp1,)) == find_submit_button(
        snap, anchor=img, inputs=(inp1,)
    )
    assert find_audio(snap) == find_audio(snap)


@pytest.mark.parametrize("size", [4, 6, 9, 12, 16])
def test_find_grid_accepts_valid_group_sizes(size: int) -> None:
    tiles = tuple(
        PageElement(
            selector=f"#tile-{i}",
            tag="img",
            element_id=f"tile-{i}",
            classes=("tile",),
            parent_group="#grid-box",
            form_id="grid-form",
            width=100,
            height=100,
        )
        for i in range(1, size + 1)
    )
    submit = PageElement(
        selector="#verify-btn",
        tag="button",
        element_id="verify-btn",
        input_type="submit",
        text="Verify",
        form_id="grid-form",
    )
    snap = _snap(images=tiles, buttons=(submit,))
    result = find_grid(snap)
    assert result is not None
    tile_selectors, image_selector, submit_selector = result
    assert tile_selectors == tuple(f"#tile-{i}" for i in range(1, size + 1))
    assert image_selector == "#grid-box"
    assert submit_selector == "#verify-btn"
    assert has_grid_challenge(snap) is True


@pytest.mark.parametrize("size", [5, 7])
def test_find_grid_rejects_invalid_group_sizes(size: int) -> None:
    tiles = tuple(
        PageElement(
            selector=f"#tile-{i}",
            tag="img",
            element_id=f"tile-{i}",
            classes=("tile",),
            parent_group="#grid-box",
            data_index=i - 1,
            width=100,
            height=100,
        )
        for i in range(1, size + 1)
    )
    snap = _snap(images=tiles)
    assert find_grid(snap) is None
    assert has_grid_challenge(snap) is False


def test_find_grid_orders_by_data_index_or_falls_back_to_dom_order() -> None:
    tiles_indexed = (
        PageElement(
            selector="#t-b",
            tag="button",
            element_id="t-b",
            parent_group="#puzzle-grid",
            data_index=2,
        ),
        PageElement(
            selector="#t-d",
            tag="button",
            element_id="t-d",
            parent_group="#puzzle-grid",
            data_index=0,
        ),
        PageElement(
            selector="#t-a",
            tag="button",
            element_id="t-a",
            parent_group="#puzzle-grid",
            data_index=3,
        ),
        PageElement(
            selector="#t-c",
            tag="button",
            element_id="t-c",
            parent_group="#puzzle-grid",
            data_index=1,
        ),
    )
    res_indexed = find_grid(_snap(buttons=tiles_indexed))
    assert res_indexed is not None
    assert res_indexed[0] == ("#t-d", "#t-c", "#t-b", "#t-a")

    tiles_partial = (
        PageElement(
            selector="#t-1",
            tag="button",
            element_id="t-1",
            parent_group="#puzzle-grid",
            data_index=3,
        ),
        PageElement(
            selector="#t-2",
            tag="button",
            element_id="t-2",
            parent_group="#puzzle-grid",
            data_index=None,
        ),
        PageElement(
            selector="#t-3",
            tag="button",
            element_id="t-3",
            parent_group="#puzzle-grid",
            data_index=1,
        ),
        PageElement(
            selector="#t-4",
            tag="button",
            element_id="t-4",
            parent_group="#puzzle-grid",
            data_index=0,
        ),
    )
    res_partial = find_grid(_snap(buttons=tiles_partial))
    assert res_partial is not None
    assert res_partial[0] == ("#t-1", "#t-2", "#t-3", "#t-4")


def test_find_grid_rejects_dangerous_tile_and_nav_menus() -> None:
    dangerous_tiles = (
        PageElement(
            selector="#tile-1",
            tag="img",
            element_id="tile-1",
            parent_group="#grid-box",
        ),
        PageElement(
            selector="#tile-2",
            tag="img",
            element_id="tile-2",
            parent_group="#grid-box",
        ),
        PageElement(
            selector="#tile-3",
            tag="img",
            element_id="tile-3",
            parent_group="#grid-box",
        ),
        PageElement(
            selector="#delete-tile",
            tag="img",
            element_id="delete-tile",
            classes=("delete",),
            parent_group="#grid-box",
        ),
    )
    assert find_grid(_snap(images=dangerous_tiles)) is None

    nav_buttons = tuple(
        PageElement(
            selector=f"#nav-{i}",
            tag="button",
            element_id=f"nav-{i}",
            text=label,
            parent_group="#main-nav",
        )
        for i, label in enumerate(("Home", "Docs", "Pricing", "About"), start=1)
    )
    assert find_grid(_snap(buttons=nav_buttons)) is None

    plain_buttons = tuple(
        PageElement(
            selector=f"#link-{i}",
            tag="button",
            element_id=f"link-{i}",
            text=label,
            parent_group="#links",
        )
        for i, label in enumerate(("Home", "Docs", "Pricing", "About"), start=1)
    )
    assert find_grid(_snap(buttons=plain_buttons)) is None

    tiny_icons = tuple(
        PageElement(
            selector=f"#icon-{i}",
            tag="img",
            element_id=f"icon-{i}",
            parent_group="#icons",
            width=16,
            height=16,
        )
        for i in range(1, 5)
    )
    assert find_grid(_snap(images=tiny_icons)) is None


def test_find_grid_prefers_largest_external_image_and_excludes_plain_verify_btn() -> (
    None
):
    tiles = tuple(
        PageElement(
            selector=f"#tile-{i}",
            tag="img",
            element_id=f"tile-{i}",
            parent_group="#grid-box",
            form_id="grid-form",
            width=80,
            height=80,
        )
        for i in range(1, 10)
    )
    small_img = PageElement(
        selector="#hint-thumb",
        tag="img",
        element_id="hint-thumb",
        form_id="grid-form",
        width=60,
        height=60,
    )
    large_img = PageElement(
        selector="#grid-img",
        tag="img",
        element_id="grid-img",
        form_id="grid-form",
        width=300,
        height=300,
    )
    verify_btn = PageElement(
        selector="#verify",
        tag="button",
        element_id="verify",
        text="Verify",
        parent_group="#grid-box",
        form_id="grid-form",
    )
    res = find_grid(_snap(images=(*tiles, small_img, large_img), buttons=(verify_btn,)))
    assert res == (tuple(f"#tile-{i}" for i in range(1, 10)), "#grid-img", "#verify")


def test_find_slider_scores_controls_and_resolves_track_and_bg() -> None:
    handle = PageElement(
        selector="#slider-handle",
        tag="div",
        element_id="slider-handle",
        role="slider",
        classes=("slider-handle",),
        parent_group="#slider-box",
        form_id="slider-form",
    )
    track = PageElement(
        selector="#slider-track",
        tag="div",
        element_id="slider-track",
        classes=("slider-track",),
        parent_group="#slider-box",
        form_id="slider-form",
    )
    piece = PageElement(
        selector="#slider-piece",
        tag="img",
        element_id="slider-piece",
        classes=("puzzle-piece",),
        parent_group="#slider-box",
        form_id="slider-form",
        width=40,
        height=40,
    )
    bg = PageElement(
        selector="#slider-bg",
        tag="img",
        element_id="slider-bg",
        classes=("slider-bg",),
        parent_group="#slider-box",
        form_id="slider-form",
        width=300,
        height=150,
    )
    snap = _snap(controls=(track, handle), images=(piece, bg))
    assert find_slider(snap) == ("#slider-handle", "#slider-piece", "#slider-bg")
    assert has_slider_challenge(snap) is True

    # Non-form control (aria-valuenow/draggable) with knob token + parent track.
    knob = PageElement(
        selector="#puzzle-knob",
        tag="div",
        element_id="puzzle-knob",
        parent_group="#slider-track-wrap",
    )
    snap_parent_track = _snap(controls=(knob,))
    assert find_slider(snap_parent_track) == (
        "#puzzle-knob",
        "#slider-track-wrap",
        None,
    )

    # Dangerous control, plain range input, and provider widget are rejected.
    assert (
        find_slider(
            _snap(
                controls=(
                    PageElement(
                        selector="#delete-slider",
                        tag="div",
                        element_id="delete-slider",
                        role="slider",
                        classes=("slider-handle",),
                    ),
                    PageElement(
                        selector="#volume",
                        tag="input",
                        element_id="volume",
                        input_type="range",
                    ),
                    PageElement(
                        selector="div:nth-of-type(1)",
                        tag="div",
                        classes=("g-recaptcha",),
                    ),
                )
            )
        )
        is None
    )
    assert has_slider_challenge(_snap(controls=(track,))) is False
