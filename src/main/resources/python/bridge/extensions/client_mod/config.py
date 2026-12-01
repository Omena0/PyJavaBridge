"""Process-wide defaults for the client-mod API."""
from __future__ import annotations

from dataclasses import dataclass

__all__ = ["Defaults", "DEFAULTS"]


@dataclass
class Defaults:
    """Defaults applied when a call does not pass its own value.

    Attributes:
        timeout: Seconds to wait for a client response before raising
            :class:`~bridge.extensions.client_mod.ClientTimeoutError`.
        prompt_timeout: Seconds to wait for a player to answer a consent or confirm prompt.
        debug: When ``True``, every request and response is logged at DEBUG level on the
            ``bridge.client_mod`` logger with its request id, capability, and latency.
    """

    timeout: float = 1.0
    prompt_timeout: float = 60.0
    debug: bool = False


DEFAULTS = Defaults()
