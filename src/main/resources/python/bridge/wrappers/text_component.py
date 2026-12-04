from __future__ import annotations

from typing import Any, Dict, List, Optional

from bridge.wrappers._core import *
class TextComponent:
    """Builder for rich text (MiniMessage format).

    Example::
        msg = (TextComponent("Hello ")
               .bold("world")
               .text("! ")
               .color("#ff0000", "Click here")
               .click_url("https://example.com")
               .hover("Tooltip text"))

        player.send_message(str(msg))
    """

    def __init__(self, text: str = "") -> None:
        """Initialise a new TextComponent."""
        self._parts: list[str] = []
        if text:
            self._parts.append(text)

    def text(self, content: str) -> TextComponent:
        """Set the text content."""
        self._parts.append(content)
        return self

    def bold(self, content: str) -> TextComponent:
        """Set the bold style."""
        self._parts.append(f"<bold>{content}</bold>")
        return self

    def italic(self, content: str) -> TextComponent:
        """Set the italic style."""
        self._parts.append(f"<italic>{content}</italic>")
        return self

    def underlined(self, content: str) -> TextComponent:
        """Set the underlined style."""
        self._parts.append(f"<underlined>{content}</underlined>")
        return self

    def strikethrough(self, content: str) -> TextComponent:
        """Set the strikethrough style."""
        self._parts.append(f"<strikethrough>{content}</strikethrough>")
        return self

    def obfuscated(self, content: str) -> TextComponent:
        """Set the obfuscated style."""
        self._parts.append(f"<obfuscated>{content}</obfuscated>")
        return self

    def color(self, color: str, content: str) -> TextComponent:
        """Set the text colour."""
        self._parts.append(f"<color:{color}>{content}</color>")
        return self

    def gradient(self, colors: list[str], content: str) -> TextComponent:
        """Apply a gradient between two colours."""
        cols = ":".join(colors)
        self._parts.append(f"<gradient:{cols}>{content}</gradient>")
        return self

    def click_url(self, url: str, content: str = "") -> TextComponent:
        """Add a click-to-open-URL action."""
        if content:
            self._parts.append(f"<click:open_url:'{url}'>{content}</click>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<click:open_url:'{url}'>{last}</click>")

        return self

    def click_command(self, command: str, content: str = "") -> TextComponent:
        """Add a click-to-run-command action."""
        if content:
            self._parts.append(f"<click:run_command:'{command}'>{content}</click>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<click:run_command:'{command}'>{last}</click>")

        return self

    def click_suggest(self, command: str, content: str = "") -> TextComponent:
        """Add a click-to-suggest-command action."""
        if content:
            self._parts.append(f"<click:suggest_command:'{command}'>{content}</click>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<click:suggest_command:'{command}'>{last}</click>")

        return self

    def click_copy(self, text: str, content: str = "") -> TextComponent:
        """Add a click-to-copy-text action."""
        if content:
            self._parts.append(f"<click:copy_to_clipboard:'{text}'>{content}</click>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<click:copy_to_clipboard:'{text}'>{last}</click>")

        return self

    def hover(self, hover_text: str, content: str = "") -> TextComponent:
        """Add hover text."""
        if content:
            self._parts.append(f"<hover:show_text:'{hover_text}'>{content}</hover>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<hover:show_text:'{hover_text}'>{last}</hover>")

        return self

    def newline(self) -> TextComponent:
        """Return the newline."""
        self._parts.append("<newline>")
        return self

    def __str__(self) -> str:
        """Return a string representation."""
        return "".join(self._parts)

    def __repr__(self) -> str:
        """Return a string representation."""
        return f"TextComponent({str(self)!r})"

    def __add__(self, other: Any) -> TextComponent:
        """Add two values."""
        result = TextComponent()
        result._parts = self._parts.copy()
        if isinstance(other, TextComponent):
            result._parts.extend(other._parts)
        else:
            result._parts.append(str(other))

        return result

