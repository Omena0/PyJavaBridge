"""Rich server-list status: MOTD lines, spans, gradients, and the status response."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .types import JsonObject, JsonValue

__all__ = [
    "MAX_MOTD_LINES",
    "RichGradient",
    "RichSpan",
    "RichLine",
    "RichMotdText",
    "StatusResponse",
]

MAX_MOTD_LINES = 2
"""The server-list entry has room for this many MOTD lines."""


@dataclass(frozen=True, slots=True)
class RichGradient:
    """A horizontal colour gradient across the characters of a line or run.

    Attributes:
        start: Colour at the first character. A ``#rrggbb`` string, a named colour, or an RGB int.
        end: Colour at the last character. Same forms as ``start``.
    """

    start: str | int
    end: str | int

    def to_json(self) -> JsonObject:
        """Encode for the status response."""
        return {"from": self.start, "to": self.end}


@dataclass(frozen=True, slots=True)
class RichSpan:
    """A run of text with its own style.

    Attributes:
        text: The characters in this run.
        color: Text colour. A ``#rrggbb`` string, a named colour, or an RGB int.
        gradient: Gradient across this run. Takes precedence over ``color``.
        bold: Render bold.
        italic: Render italic.
        underlined: Render underlined.
        strikethrough: Render struck through.
        obfuscated: Render obfuscated.
    """

    text: str
    color: str | int | None = None
    gradient: RichGradient | None = None
    bold: bool = False
    italic: bool = False
    underlined: bool = False
    strikethrough: bool = False
    obfuscated: bool = False

    def to_json(self) -> JsonObject:
        """Encode for the status response."""
        out: dict[str, JsonValue] = {"text": self.text}
        if self.color is not None:
            out["color"] = self.color
        if self.gradient is not None:
            out["gradient"] = dict(self.gradient.to_json())
        formats = {
            "bold": self.bold,
            "italic": self.italic,
            "underlined": self.underlined,
            "strikethrough": self.strikethrough,
            "obfuscated": self.obfuscated,
        }
        if any(formats.values()):
            out["format"] = dict(formats)
        return out


@dataclass(frozen=True, slots=True)
class RichLine:
    """One MOTD line, either plain (``text``) or made of styled ``spans``.

    Set exactly one of ``text`` or ``spans``. ``color`` and ``gradient`` apply to the
    whole line when given with ``text``.
    """

    text: str | None = None
    spans: Sequence[RichSpan] | None = None
    color: str | int | None = None
    gradient: RichGradient | None = None

    def __post_init__(self) -> None:
        if (self.text is None) == (self.spans is None):
            raise ValueError("RichLine needs exactly one of text= or spans=")

    def to_json(self) -> JsonObject:
        """Encode for the status response."""
        out: dict[str, JsonValue] = {}
        if self.spans is not None:
            out["runs"] = [span.to_json() for span in self.spans]
        else:
            out["text"] = self.text or ""
        if self.color is not None:
            out["color"] = self.color
        if self.gradient is not None:
            out["gradient"] = dict(self.gradient.to_json())
        return out


@dataclass(frozen=True, slots=True)
class RichMotdText:
    """The server-list MOTD: at most :data:`MAX_MOTD_LINES` lines and an optional banner.

    Attributes:
        lines: The MOTD lines. Strings are plain text lines.
        background: A base64 PNG, at most 2048x512, drawn behind the whole entry.
    """

    lines: Sequence[RichLine | str]
    background: str | None = None

    def __post_init__(self) -> None:
        if len(self.lines) > MAX_MOTD_LINES:
            raise ValueError(f"RichMotdText supports at most {MAX_MOTD_LINES} lines, got {len(self.lines)}")

    def to_json(self) -> JsonObject:
        """Encode for the status response."""
        lines: list[JsonValue] = [
            line.to_json() if isinstance(line, RichLine) else {"text": line} for line in self.lines
        ]
        out: dict[str, JsonValue] = {"lines": lines}
        if self.background is not None:
            out["background"] = self.background
        return out


@dataclass(slots=True)
class StatusResponse:
    """The custom fields returned for a server-list ping.

    Attributes:
        motd: The MOTD. A :class:`RichMotdText`, or a plain string for one line.
        favicon: A base64 PNG, at most 512x512, drawn in the entry icon slot.
        server_name: Name shown in the server list.
        online_players: Player count shown in the server list.
        max_players: Player capacity shown in the server list.
        features: Feature flags advertised to clients.
        extra: Additional keys merged into the response.
    """

    motd: RichMotdText | str | None = None
    favicon: str | None = None
    server_name: str | None = None
    online_players: int | None = None
    max_players: int | None = None
    features: list[str] | None = None
    extra: dict[str, JsonValue] | None = None

    def to_json(self) -> JsonObject:
        """Encode for the status response."""
        motd: JsonValue
        if isinstance(self.motd, RichMotdText):
            motd = dict(self.motd.to_json())
        elif isinstance(self.motd, str):
            motd = {"lines": [{"text": self.motd}]}
        else:
            motd = None
        out: dict[str, JsonValue] = {}
        if motd is not None:
            out["motd"] = motd
        if self.favicon is not None:
            out["favicon"] = self.favicon
        if self.server_name is not None:
            out["server_name"] = self.server_name
        if self.online_players is not None:
            out["online_players"] = self.online_players
        if self.max_players is not None:
            out["max_players"] = self.max_players
        if self.features is not None:
            out["features"] = list(self.features)
        if self.extra:
            out.update(self.extra)
        return out
