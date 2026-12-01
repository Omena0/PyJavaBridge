"""Error hierarchy for the client-mod API.

Every failure raised by this package derives from :class:`ClientModError`, which
itself derives from :class:`bridge.errors.BridgeError`, so ``except BridgeError``
still catches client-mod failures.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from bridge.errors import BridgeError

if TYPE_CHECKING:
    from .types import JsonValue

__all__ = [
    "ClientModError",
    "SessionUnavailableError",
    "ClientTimeoutError",
    "InvalidArgumentError",
    "CapabilityError",
    "PermissionDeniedError",
]


class ClientModError(BridgeError):
    """Base class for every client-mod failure."""


class SessionUnavailableError(ClientModError):
    """The player has no bound client-mod session."""


class ClientTimeoutError(ClientModError):
    """A client-mod request did not complete within its timeout."""


class InvalidArgumentError(ClientModError, ValueError):
    """An argument does not match the API contract.

    The message names the argument and the expected type or range.
    """


class CapabilityError(ClientModError):
    """A client capability reported a failure.

    Attributes:
        capability: Capability name that failed, for example ``"raycast.cast"``.
        code: Machine-readable failure code, for example ``"NO_FFMPEG"``.
        message: Human-readable failure message from the client.
        detail: The full failure payload as reported by the client.
    """

    capability: str
    code: str
    message: str
    detail: dict[str, JsonValue]

    def __init__(
        self,
        capability: str,
        code: str,
        message: str,
        detail: Mapping[str, JsonValue] | None = None,
    ) -> None:
        """Create the error. Use the message format ``"<capability> failed (<code>): <message>"``."""
        super().__init__(f"{capability} failed ({code}): {message}")
        self.capability = capability
        self.code = code
        self.message = message
        self.detail = dict(detail or {})


class PermissionDeniedError(CapabilityError):
    """The capability was invoked without the player granting its permission."""
