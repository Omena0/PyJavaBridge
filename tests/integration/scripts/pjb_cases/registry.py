"""Registry for server-side functional probe cases.

A case performs a real operation through PyJavaBridge's public Python API and
returns raw observations. It must NOT assert its own results: assertions live in
the Node harness, using an independent oracle (Mineflayer's block/inventory/chat
view, files on disk, or exact expected constants).
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

Case = Callable[[Any, Dict[str, Any]], Awaitable[Any]]

CASES: Dict[str, Case] = {}


def case(name: str) -> Callable[[Case], Case]:
    """Register a functional case under *name*."""

    def decorator(func: Case) -> Case:
        if name in CASES:
            raise RuntimeError(f"duplicate probe case: {name}")
        CASES[name] = func
        return func

    return decorator


def material(value: Any) -> Any:
    """Resolve a material name supplied by the harness through public API."""
    from bridge import Material

    return Material.from_name(str(value).upper())


async def world(data: Dict[str, Any]) -> Any:
    """Resolve the test world name supplied by the harness."""
    from bridge import server

    return await server.world(str(data.get("world", "world")))
