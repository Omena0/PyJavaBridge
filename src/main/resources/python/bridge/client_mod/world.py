"""World queries and effects as seen by a player's client."""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .types import JsonObject, JsonValue, task
from . import transport

if TYPE_CHECKING:
    from .session import ClientSession

__all__ = ["World"]


class World:
    """Client-side world queries and particle effects. Access it as ``session.world``."""

    __slots__ = ("_session",)

    def __init__(self, session: ClientSession) -> None:
        """Bind to ``session``. Constructed by :class:`ClientSession`."""
        self._session = session

    @task
    async def raycast(
        self,
        *,
        max_distance: float = 64.0,
        include_fluids: bool = False,
        timeout: float | None = None,
    ) -> JsonObject:
        """Cast a ray from the player's eyes on their client.

        Returns:
            The hit description. ``hit`` is ``False`` when nothing was hit; hit results carry
            the position and block/entity details the client reports.
        """
        return await transport.command(
            self._session.player,
            "raycast.cast",
            {"max_distance": max_distance, "include_fluids": include_fluids},
            timeout=timeout,
        )

    @task
    async def entities(self, query: Mapping[str, JsonValue] | None = None, *, timeout: float | None = None) -> JsonObject:
        """List client-side entities matching ``query``."""
        return await transport.command(self._session.player, "entities.list", query or {}, timeout=timeout)

    @task
    async def query_entities(self, query: Mapping[str, JsonValue] | None = None, *, timeout: float | None = None) -> JsonObject:
        """Query client-side entities with a richer filter than :meth:`entities`."""
        return await transport.command(self._session.player, "entities.query", query or {}, timeout=timeout)

    @task
    async def particles(
        self,
        particle: str = "minecraft:smoke",
        *,
        at: tuple[float, float, float] | None = None,
        velocity: tuple[float, float, float] = (0.0, 0.0, 0.0),
        count: int = 1,
        spread: float = 0.0,
        timeout: float | None = None,
    ) -> JsonObject:
        """Spawn particles on the player's client.

        Args:
            particle: Particle id such as ``"minecraft:flame"``.
            at: World position. ``None`` spawns at the player's position.
            velocity: Initial velocity ``(x, y, z)``.
            count: Number of particles.
            spread: Random spread around ``at``.
            timeout: Seconds to wait for the client.
        """
        args: dict[str, JsonValue] = {
            "particle": particle,
            "vx": velocity[0],
            "vy": velocity[1],
            "vz": velocity[2],
            "count": count,
            "spread": spread,
        }
        if at is not None:
            args["x"], args["y"], args["z"] = float(at[0]), float(at[1]), float(at[2])
        return await transport.command(self._session.player, "particles.spawn", args, timeout=timeout)

    @task
    async def metrics(self, *, timeout: float | None = None) -> JsonObject:
        """Client performance metrics such as frame time and memory use."""
        return await transport.command(self._session.player, "metrics.get", {}, timeout=timeout)
