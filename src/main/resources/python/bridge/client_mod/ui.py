"""Confirmation prompts shown on a player's client."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from . import transport
from .config import DEFAULTS
from .transport import seconds_to_ms
from .types import JsonObject, task

if TYPE_CHECKING:
    from .session import ClientSession

__all__ = ["Ui", "ConfirmResult"]


@dataclass(frozen=True, slots=True)
class ConfirmResult:
    """The player's answer to a confirmation prompt.

    Attributes:
        accepted: The player confirmed.
        remember: The player asked not to be prompted again.
        timed_out: The prompt expired before the player answered. ``accepted`` is ``False`` then.
    """

    accepted: bool
    remember: bool
    timed_out: bool


class Ui:
    """Player-facing UI helpers. Access it as ``session.ui``."""

    __slots__ = ("_session",)

    def __init__(self, session: ClientSession) -> None:
        """Bind to ``session``. Constructed by :class:`ClientSession`."""
        self._session = session

    @task
    async def confirm(
        self,
        title: str | None = None,
        message: str | None = None,
        *,
        remember_option: bool = False,
        timeout: float | None = None,
    ) -> ConfirmResult:
        """Show a yes/no prompt and wait for the answer.

        Args:
            title: Prompt title.
            message: Prompt body.
            remember_option: Show a "don't ask again" checkbox.
            timeout: Seconds to wait. Defaults to ``client.defaults.prompt_timeout``.
        """
        prompt_timeout = seconds_to_ms(timeout, DEFAULTS.prompt_timeout, "timeout")
        result: JsonObject = await transport.command(
            self._session.player,
            "ui.prompt.confirm",
            {
                "title": title or "",
                "message": message or "",
                "remember_option": remember_option,
                "timeout_ms": prompt_timeout,
            },
            timeout=prompt_timeout / 1000.0,
        )
        return ConfirmResult(
            accepted=result.get("accepted") is True,
            remember=result.get("remember") is True,
            timed_out=result.get("timed_out") is True,
        )
