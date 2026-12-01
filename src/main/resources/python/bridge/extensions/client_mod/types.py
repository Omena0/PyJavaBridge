"""Shared value types for the client-mod API.

Public names here are re-exported from :mod:`bridge.extensions.client_mod`.
"""
from __future__ import annotations

import functools
from collections.abc import Callable, Coroutine, Generator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Generic, ParamSpec, TypeAlias, TypeVar, Union, cast

from bridge.types import BridgeCall

from .errors import ClientModError

__all__ = [
    "Err",
    "JsonObject",
    "JsonValue",
    "Ok",
    "Result",
    "ClientTask",
    "as_mapping",
    "as_sequence",
]

T = TypeVar("T")
P = ParamSpec("P")

JsonScalar: TypeAlias = Union[str, int, float, bool, None]
JsonValue: TypeAlias = Union[JsonScalar, Sequence["JsonValue"], Mapping[str, "JsonValue"]]
"""Any value that can be sent to or received from the client as JSON."""

JsonObject: TypeAlias = Mapping[str, JsonValue]
"""A JSON object: string keys mapped to :data:`JsonValue`."""


@dataclass(frozen=True, slots=True)
class Ok(Generic[T]):
    """A successful :class:`Result`.

    Attributes:
        value: The successful value.
    """

    value: T

    @property
    def is_ok(self) -> bool:
        """Always ``True`` for :class:`Ok`."""
        return True


@dataclass(frozen=True, slots=True)
class Err:
    """A failed :class:`Result`.

    Attributes:
        error: The error that occurred.
    """

    error: ClientModError

    @property
    def is_ok(self) -> bool:
        """Always ``False`` for :class:`Err`."""
        return False


Result: TypeAlias = Union[Ok[T], Err]
"""Either a successful :class:`Ok` value or an :class:`Err` with the failure."""


class ClientTask(Generic[T]):
    """Awaitable handle for a client-mod request.

    The request is scheduled as soon as the method is called, so it runs even if the
    caller never awaits it. Awaiting the task returns the typed result.
    """

    __slots__ = ("_call",)

    def __init__(self, call: BridgeCall) -> None:
        """Wrap a scheduled bridge call."""
        self._call = call

    def __await__(self) -> Generator[Any, None, T]:
        """Wait for the request and return its typed result."""
        return cast("Generator[Any, None, T]", self._call.__await__())

    def __repr__(self) -> str:
        """Show the scheduled call."""
        return f"ClientTask({self._call!r})"


def as_mapping(value: object) -> Mapping[str, object] | None:
    """View a value received from the bridge as a string-keyed mapping, or ``None``."""
    if isinstance(value, Mapping):
        return cast("Mapping[str, object]", value)
    return None


def as_sequence(value: object) -> Sequence[object] | None:
    """View a value received from the bridge as a list or tuple, or ``None``."""
    if isinstance(value, (list, tuple)):
        return cast("Sequence[object]", value)
    return None


def task(func: Callable[P, Coroutine[Any, Any, T]]) -> Callable[P, ClientTask[T]]:
    """Turn an ``async def`` method into one that schedules itself and returns a :class:`ClientTask`.

    Args:
        func: The coroutine function to wrap.

    Returns:
        A callable with the same signature that returns a :class:`ClientTask`.
    """

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> ClientTask[T]:
        return ClientTask(BridgeCall(func(*args, **kwargs)))

    return wrapper
