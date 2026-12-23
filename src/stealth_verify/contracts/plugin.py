"""Plugin contract: Detection, SolveContext, and BasePlugin ABC."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field

from stealth_verify.contracts.adapter import BrowserAdapter, Capability
from stealth_verify.contracts.models import (
    ChallengeHint,
    ChallengeType,
    InputField,
    PageSnapshot,
)
from stealth_verify.contracts.providers import AudioProvider, VisionProvider

__all__ = ["BasePlugin", "Detection", "SolveContext"]


class Detection(BaseModel):
    """Structured result emitted when a plugin detects a challenge."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    plugin: str = Field(description="Name of the plugin that produced this detection.")
    challenge_type: ChallengeType = Field(
        description="Detected verification challenge type."
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Detection confidence score in the range [0.0, 1.0].",
    )
    image_selector: str | None = Field(
        default=None,
        description="CSS selector for the detected challenge image or canvas.",
    )
    iframe_selector: str | None = Field(
        default=None,
        description="CSS selector for the detected challenge iframe.",
    )
    inputs: tuple[InputField, ...] = Field(
        default=(),
        description="Input fields associated with the detected challenge.",
    )
    submit_selector: str | None = Field(
        default=None,
        description=(
            "CSS selector for the submit control associated with the challenge."
        ),
    )
    tile_selectors: tuple[str, ...] = Field(
        default=(),
        description=(
            "Ordered CSS selectors for clickable grid challenge tiles "
            "(1-based index order)."
        ),
    )
    slider_selector: str | None = Field(
        default=None,
        description="CSS selector for the detected slider handle element.",
    )
    track_selector: str | None = Field(
        default=None,
        description="CSS selector for the detected slider track or piece element.",
    )
    audio_selector: str | None = Field(
        default=None,
        description="CSS selector for the detected challenge audio element.",
    )


@dataclass(frozen=True)
class SolveContext:
    """Per-attempt execution context passed to plugin solve() and verify().

    Implemented as a frozen dataclass rather than a Pydantic model because it
    carries runtime protocol objects (adapter, vision, and audio providers).
    """

    adapter: BrowserAdapter
    snapshot: PageSnapshot
    attempt: int
    hint: ChallengeHint | None = None
    vision: VisionProvider | None = None
    audio: AudioProvider | None = None
    answer_format: str | None = None
    allow_mode_switch: bool = False


class BasePlugin(ABC):
    """Abstract base class implemented by all challenge verification plugins."""

    name: ClassVar[str]
    challenge_type: ClassVar[ChallengeType]
    priority: ClassVar[int]
    requires: ClassVar[frozenset[Capability]]
    sends_to_external_ai: ClassVar[bool] = False

    @abstractmethod
    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        """Inspect ``snap`` (and optional ``hint``) and return a Detection or None."""

    @abstractmethod
    def solve(self, ctx: SolveContext, det: Detection) -> None:
        """Attempt to solve the challenge described by ``det``."""

    @abstractmethod
    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        """Return True if the challenge described by ``det`` is cleared."""
