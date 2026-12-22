"""BrowserAdapter protocol, Capability enum, and SessionMode re-export."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from stealth_verify.contracts._compat import StrEnum
from stealth_verify.contracts.models import PageSnapshot, SessionMode

__all__ = ["BrowserAdapter", "Capability", "SessionMode"]


class Capability(StrEnum):
    """Runtime browser capabilities exposed by a BrowserAdapter."""

    CAPTCHA_AUTO = "captcha.auto"
    CAPTCHA_GUI_CLICK = "captcha.gui_click"
    CAPTCHA_GUI_KEYBOARD = "captcha.gui_keyboard"
    TYPE_HUMAN = "type.human"
    CLICK_PHYSICAL = "click.physical"
    CLICK_PLAIN = "click.plain"
    SCREENSHOT_ELEMENT = "screenshot.element"
    DOM_READ = "dom.read"
    DRAG_OFFSET = "drag.offset"
    MEDIA_READ = "media.read"


@runtime_checkable
class BrowserAdapter(Protocol):
    """Abstract interface over a browser automation session.

    Marked ``@runtime_checkable`` so ``verify()`` can raise ``TypeError`` when
    a caller passes an object that does not implement the adapter protocol.
    """

    @property
    def mode(self) -> SessionMode:
        """Current session mode of the underlying browser session."""
        ...

    @property
    def sb_version(self) -> str:
        """Installed version string of the underlying browser framework."""
        ...

    def capabilities(self) -> frozenset[Capability]:
        """Return the set of capabilities available on this session."""
        ...

    def snapshot(self) -> PageSnapshot:
        """Capture a sanitized single-pass snapshot of the current page."""
        ...

    def crop(self, selector: str) -> bytes:
        """Capture PNG bytes cropped to the element matching ``selector``."""
        ...

    def type_text(self, selector: str, text: str) -> None:
        """Type ``text`` into the element matching ``selector``."""
        ...

    def click(self, selector: str) -> None:
        """Click the element matching ``selector``."""
        ...

    def drag_by_offset(self, selector: str, dx: int, dy: int = 0) -> None:
        """Drag the element matching ``selector`` by ``(dx, dy)`` pixels."""
        ...

    def read_media(self, selector: str) -> tuple[bytes, str]:
        """Read same-origin media bytes and MIME type for ``selector``."""
        ...

    def run(self, cap: Capability) -> None:
        """Execute a zero-argument capability strategy such as ``captcha.auto``."""
        ...
