"""Decorator-based registration: @event, @task, @command, @preserve."""
from __future__ import annotations

import asyncio
import inspect
import json
import os
import re
import sys
from functools import wraps
from types import UnionType
from typing import Annotated, Any, Awaitable, Callable, Dict, List, Literal, Optional, ParamSpec, Protocol, TypeVar, Union, cast, get_args, get_origin, get_type_hints

__all__ = ["event", "task", "on_tick", "TickEvent", "command", "preserve"]

from bridge.utils import _command_signature_params, _parse_command_tokens
from bridge.connection import BridgeConnection, _DEFAULT_SYNC_TIMEOUT
from bridge.types import EnumValue, EventPriority


class _Sendable(Protocol):
    def send_message(self, message: object) -> Awaitable[object] | object: ...


# Injected by bridge.__init__ during _bootstrap()
_connection: BridgeConnection | None = None

import builtins
_print: Callable[..., None] = builtins.print


def print(*args: object) -> None:
    """Redirect print to stderr so stdout stays reserved for IPC."""
    _print(*args, file=sys.stderr)

P = ParamSpec("P")
R = TypeVar("R")

_TYPE_MAP = {"int": int, "float": float, "bool": bool, "str": str, "integer": int, "number": float}


def _require_connection() -> BridgeConnection:
    """Return the injected connection, asserting it has been bootstrapped."""
    assert _connection is not None, "Bridge not bootstrapped"
    return _connection


def event(
    func: Callable[[object], R] | None = None,
    *,
    once_per_tick: bool = False,
    priority: str | EventPriority = "NORMAL",
    throttle_ms: int = 0,
    non_blocking: bool = False,
    ignore_cancelled: bool = False,
    event_type: str | None = None,
    timeout_ms: int | None | object = _DEFAULT_SYNC_TIMEOUT,
) -> Callable[[Callable[[object], R]], Callable[[object], R]] | Callable[[object], R]:
    """
    :decorator: event()

    Register an async event handler.

    The handler name is mapped to a Bukkit/Paper event class using snake_case
    (e.g., player_join -> PlayerJoinEvent). Events are registered on demand.

    :param bool once_per_tick: If True, the handler is only run once per tick
    :param priority: Event priority.
    :type priority: EventPriority or string
    :param int throttle_ms: Throttle to only run every n milliseconds.
    :param bool non_blocking: Ignore the return value of the event. Server will not wait for event completion.
    :param bool ignore_cancelled: Skip this handler when the Bukkit event is already cancelled.
    :param str event_type: Fully qualified Java event class name. Overrides name-based discovery.
    :param int | None timeout_ms: Override the synchronous event wait timeout; None waits without a deadline.
    """
    if timeout_ms is not _DEFAULT_SYNC_TIMEOUT and timeout_ms is not None:
        if isinstance(timeout_ms, bool) or not isinstance(timeout_ms, int):
            raise TypeError("timeout_ms must be a non-negative integer or None")
        if timeout_ms < 0:
            raise ValueError("timeout_ms must be non-negative or None")

    def decorator(handler: Callable[[object], R]) -> Callable[[object], R]:
        """Register *handler* for the event derived from its name."""
        conn = _require_connection()
        event_name = handler.__name__
        conn.on(event_name, cast(Callable[[object], Awaitable[None]], handler))
        # Preserve backwards-compatible subscribe signature while forwarding
        # the optional `non_blocking` flag which some scripts may declare.
        subscribe_args = (
            event_name,
            once_per_tick,
            priority,
            throttle_ms,
            non_blocking,
            ignore_cancelled,
            event_type,
        )
        if timeout_ms is _DEFAULT_SYNC_TIMEOUT:
            conn.subscribe(*subscribe_args)
        else:
            conn.subscribe(*subscribe_args, timeout_ms)

        def _unregister() -> None:
            """Remove this handler from the event bus."""
            conn.off(event_name, cast(Callable[[object], Awaitable[None]], handler))

        setattr(handler, "unregister", _unregister)
        return handler

    if func is None:
        return decorator

    return decorator(func)


def on_tick(
    func: Callable[[object], R] | None = None, *, interval: int = 1, delay: int = 0
) -> Callable[[Callable[[object], R]], Callable[[object], R]] | Callable[[object], R]:
    """Register a handler called on every server tick (or every ``interval`` ticks).

    The handler receives a :class:`TickEvent` with the tick counter. It may be sync or
    async. One error in a handler does not stop the tick loop.

    Args:
        interval: Ticks between calls. ``1`` is every tick.
        delay: Ticks to wait before the first call.

    Example::

        @on_tick
        def tick(event: TickEvent) -> None:
            if event.tick % 20 == 0:
                server.broadcast(f"tick {event.tick}")
    """

    def decorator(handler: Callable[[object], R]) -> Callable[[object], R]:
        """Register *handler* as a tick callback."""
        from bridge import server

        counter = {"value": 0}
        started = False

        async def _loop() -> None:
            try:
                if delay > 0:
                    await server.after(delay)
                conn = _require_connection()
                while conn is not None and getattr(conn, "_thread").is_alive():
                    counter["value"] += 1
                    try:
                        result = handler(TickEvent(counter["value"]))
                        if inspect.isawaitable(result):
                            await result
                    except Exception as e:
                        print(f"[PyJavaBridge] on_tick {handler.__name__} error: {e}")
                    await server.after(max(1, interval))
            except Exception:
                pass

        def _start_loop(_: object = None) -> None:
            """Start the tick loop once."""
            nonlocal started
            if started:
                return
            started = True
            asyncio.ensure_future(_loop())

        conn = _require_connection()
        async def _on_server_boot(_: object) -> None:
            """Start the tick loop when the server boots."""
            _start_loop()

        conn.on("server_boot", cast(Callable[[object], Awaitable[None]], _on_server_boot))

        # Auto-start when the connection is already up (script reload), and
        # fall back to a delayed start if the boot event was missed.
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            if _connection is not None:
                _start_loop()
            else:
                async def _start_fallback_once() -> None:
                    await asyncio.sleep(0.25)
                    _start_loop()

                asyncio.ensure_future(_start_fallback_once())

        setattr(handler, "start", _start_loop)
        return handler

    if func is None:
        return decorator
    return decorator(func)


class TickEvent:
    """The value passed to :func:`on_tick` handlers.

    Attributes:
        tick: Number of ticks since the handler started.
    """

    __slots__ = ("tick",)

    def __init__(self, tick: int) -> None:
        """Create the tick event for tick number ``tick``."""
        self.tick = tick

    def __repr__(self) -> str:
        """Show the tick counter."""
        return f"TickEvent(tick={self.tick})"


def task(
    func: Callable[[], R] | None = None, *, interval: int = 20, delay: int = 0
) -> Callable[[Callable[[], R]], Callable[[], R]] | Callable[[], R]:
    """
    Register a repeating async task.

    Args:
        interval: Ticks between each call (default 20 = 1 second).
        delay: Ticks to wait before the first call (default 0).
    """

    def decorator(handler: Callable[[], R]) -> Callable[[], R]:
        """Register *handler* as a repeating async task."""
        from bridge import server

        started = False

        async def _loop() -> None:
            """Run the task repeatedly at the configured interval."""
            try:
                if delay > 0:
                    try:
                        await server.after(delay)
                    except Exception:
                        # Fallback to local sleep if bridge wait is briefly unavailable.
                        await asyncio.sleep(max(delay / 20.0, 0.05))

                conn = _require_connection()
                while conn is not None and getattr(conn, "_thread").is_alive():
                    try:
                        result = handler()
                        if inspect.isawaitable(result):
                            await result
                    except Exception as e:
                        print(f"[PyJavaBridge] Task {handler.__name__} error: {e}")

                    try:
                        await server.after(interval)
                    except Exception as e:
                        # Do not terminate the task loop on transient bridge/scheduler issues.
                        print(f"[PyJavaBridge] Task {handler.__name__} wait error: {e}")
                        await asyncio.sleep(max(interval / 20.0, 0.05))
            except Exception:
                pass

        def _start_loop(_: object = None) -> None:
            """Start the task loop once."""
            nonlocal started
            if started:
                return

            started = True
            asyncio.ensure_future(_loop())

        async def _on_server_boot(_: object) -> None:
            """Async wrapper for server_boot registration type expectations."""
            _start_loop()

        conn = _require_connection()
        conn.on("server_boot", cast(Callable[[object], Awaitable[None]], _on_server_boot))

        async def _start_fallback_once() -> None:
            """Fallback starter if server_boot is missed during a reload race."""
            await asyncio.sleep(0.25)
            _start_loop()

        asyncio.ensure_future(_start_fallback_once())
        return handler

    if func is None:
        return decorator

    return decorator(func)


def command(
    description: str | Callable[[object], object] | None = None,
    *,
    name: str | None = None,
    permission: str | None = None,
    tab_complete: dict | None = None,
    aliases: list[str] | tuple[str, ...] | None = None,
    usage: str | None = None,
) -> Callable[[Callable[[object], object]], Callable[[object], object]] | Callable[[object], object]:
    """
    Register a command handler.

    The handler name is registered as a server command unless a custom
    command name is provided via name=.

    Example::

        @command("Greet a player")
        async def greet(event, name: str):
            event.player.send_message(f"Hello, {name}!")
    """

    direct_handler = description if callable(description) else None
    description_text = description if isinstance(description, str) else None

    def decorator(handler: Callable[[object], object]) -> Callable[[object], object]:
        """Register *handler* as a slash command."""
        from bridge.wrappers import ProxyBase, Player
        from bridge.helpers import ConsolePlayer

        sig = inspect.signature(handler)
        positional_params, keyword_only_names, has_varargs, has_varkw = _command_signature_params(sig)
        try:
            resolved_hints = get_type_hints(handler, include_extras=True)
        except (NameError, TypeError):
            resolved_hints = {}

        vararg_parameter = next(
            (param for param in sig.parameters.values() if param.kind is inspect.Parameter.VAR_POSITIONAL),
            None,
        )
        varkw_parameter = next(
            (param for param in sig.parameters.values() if param.kind is inspect.Parameter.VAR_KEYWORD),
            None,
        )

        def _resolved_annotation(parameter: inspect.Parameter) -> object:
            annotation = resolved_hints.get(parameter.name, parameter.annotation)
            if isinstance(annotation, str):
                return _TYPE_MAP.get(annotation, handler.__globals__.get(annotation, annotation))
            return annotation

        def _coerce_named_argument(
            key: str,
            value: object,
            parameters_by_name: dict[str, inspect.Parameter],
        ) -> object:
            parameter = parameters_by_name.get(key, varkw_parameter)
            if parameter is None:
                return value
            return _coerce_token(value, _resolved_annotation(parameter))

        def _format_type(annotation: object) -> str:
            """Return a human-readable type name from a parameter annotation."""
            if annotation is inspect.Parameter.empty:
                return "str"

            if get_origin(annotation) in (Union, UnionType):
                return " | ".join(_format_type(option) for option in get_args(annotation))

            if isinstance(annotation, str):
                return annotation

            if get_origin(annotation) is Annotated:
                return _format_type(get_args(annotation)[0])

            n = getattr(annotation, "__name__", None)
            if n:
                return n

            text = str(annotation)
            if text.startswith("typing."):
                return text[7:]  # len("typing.") == 7

            return text

        def _coerce_token(value: object, annotation: object) -> object:
            """Convert a raw command token to the annotated Python type."""
            target = _TYPE_MAP.get(annotation, handler.__globals__.get(annotation, annotation)) if isinstance(annotation, str) else annotation
            origin = get_origin(target)
            if origin is Annotated:
                return _coerce_token(value, get_args(target)[0])
            if origin is Literal:
                choices = get_args(target)
                for choice in choices:
                    try:
                        converted = _coerce_token(value, type(choice))
                    except (TypeError, ValueError):
                        continue
                    if converted == choice:
                        return converted
                expected = ", ".join(repr(choice) for choice in choices)
                raise ValueError(f"expected one of {expected}, got {value!r}")
            if origin in (Union, UnionType):
                choices = get_args(target)
                text = str(value).strip()
                if type(None) in choices and text.lower() in ("none", "null"):
                    return None
                for choice in choices:
                    if choice is type(None):
                        continue
                    try:
                        return _coerce_token(value, choice)
                    except (TypeError, ValueError):
                        continue
                expected = " or ".join(_format_type(choice) for choice in choices if choice is not type(None))
                raise ValueError(f"expected {expected}, got {value!r}")

            if target is None or target is inspect.Parameter.empty:
                return value
            if target is bool:
                if isinstance(value, bool):
                    return value
                text = str(value).strip().lower()
                if text in ("1", "true", "yes", "on"):
                    return True
                if text in ("0", "false", "no", "off"):
                    return False
                raise ValueError(f"expected true/false, yes/no, on/off, or 1/0; got {value!r}")
            if target is int:
                try:
                    return int(str(value))
                except ValueError:
                    raise ValueError(f"expected an integer, got {value!r}") from None
            if target is float:
                try:
                    return float(str(value))
                except ValueError:
                    raise ValueError(f"expected a number, got {value!r}") from None
            if target is str:
                return str(value)
            if isinstance(target, type) and issubclass(target, EnumValue):
                return target.from_name(str(value))
            return value

        def _usage_text(cmd_name: str) -> str:
            """Return explicit usage metadata or build it from the signature."""
            if usage is not None and usage.strip():
                return usage

            parts: list[str] = []
            for param in positional_params:
                type_name = _format_type(param.annotation)
                token = f"<{param.name}: {type_name}>"
                if param.default is not inspect.Parameter.empty:
                    token = f"[{token}]"

                parts.append(token)

            if has_varargs:
                parts.append("[<args...>]")

            if has_varkw:
                parts.append("[<key:value...>]")

            args_text = " ".join(parts)
            return f"Usage: /{cmd_name}" + (f" {args_text}" if args_text else "")

        func_name = handler.__name__
        func_name = func_name.removeprefix("cmd_")

        command_name = (name or func_name).lower()
        command_description = description_text or inspect.getdoc(handler)

        @wraps(handler)
        async def wrapper(event_obj: object) -> object:
            """Parse raw args and dispatch to the decorated command handler."""
            raw_args: list[str] = []
            if isinstance(event_obj, ProxyBase):
                player = event_obj.fields.get("player")
                sender_obj = event_obj.fields.get("sender")
                if player is None and sender_obj is not None and not isinstance(sender_obj, Player):
                    event_obj.fields["player"] = ConsolePlayer(sender_obj)

                raw_args = list(event_obj.fields.get("args", []) or [])
            elif isinstance(event_obj, dict):
                evt = cast(Dict[str, object], event_obj)
                player_d: object = evt.get("player")
                sender_d: object = evt.get("sender")
                if player_d is None and sender_d is not None and not isinstance(sender_d, Player):
                    evt["player"] = ConsolePlayer(sender_d)

                raw_args = list(cast(list[str], evt.get("args", []) or []))

            try:
                pos_args, var_args, kwargs, positional_tokens, allowed_kw_names = _parse_command_tokens(
                    raw_args,
                    positional_params,
                    keyword_only_names,
                    has_varargs,
                    has_varkw,
                )
                used_names = {p.name for p in positional_params[: len(pos_args)]}
                duplicate_names = used_names.intersection(kwargs)
                if duplicate_names:
                    duplicate = sorted(duplicate_names)[0]
                    raise ValueError(f"argument {duplicate!r} was provided both positionally and by name")
            except ValueError as exc:
                target: _Sendable | None = None
                if isinstance(event_obj, ProxyBase):
                    target = cast(_Sendable | None, event_obj.fields.get("player") or event_obj.fields.get("sender"))
                elif isinstance(event_obj, dict):
                    evt_parse = cast(Dict[str, object], event_obj)
                    target = cast(_Sendable | None, evt_parse.get("player") or evt_parse.get("sender"))
                if target is not None:
                    result = target.send_message(f"Invalid argument: {exc}")
                    if inspect.isawaitable(result):
                        await result
                return None

            if not has_varkw:
                kwargs = {k: v for k, v in kwargs.items() if k in allowed_kw_names}

            kwargs = {k: v for k, v in kwargs.items() if k not in used_names}

            try:
                pos_args = [
                    _coerce_token(value, _resolved_annotation(positional_params[i]))
                    for i, value in enumerate(pos_args)
                ]
                by_name = {p.name: p for p in positional_params}
                by_name.update({name: sig.parameters[name] for name in keyword_only_names})
                kwargs = {
                    key: _coerce_named_argument(key, value, by_name)
                    for key, value in kwargs.items()
                }
                if vararg_parameter is not None:
                    var_args = [
                        _coerce_token(value, _resolved_annotation(vararg_parameter))
                        for value in var_args
                    ]
            except (TypeError, ValueError) as exc:
                target = None
                if isinstance(event_obj, ProxyBase):
                    target = cast(_Sendable | None, event_obj.fields.get("player") or event_obj.fields.get("sender"))
                elif isinstance(event_obj, dict):
                    evt4 = cast(Dict[str, object], event_obj)
                    target = cast(_Sendable | None, evt4.get("player") or evt4.get("sender"))
                if target is not None:
                    result = target.send_message(f"Invalid argument: {exc}")
                    if inspect.isawaitable(result):
                        await result
                return None

            if positional_tokens and not positional_params and not has_varargs:
                target: _Sendable | None = None
                if isinstance(event_obj, ProxyBase):
                    target = cast(_Sendable | None, event_obj.fields.get("player") or event_obj.fields.get("sender"))
                elif isinstance(event_obj, dict):
                    evt2 = cast(Dict[str, object], event_obj)
                    target = cast(_Sendable | None, evt2.get("player") or evt2.get("sender"))

                usage = _usage_text(command_name)
                if target is not None:
                    try:
                        result = target.send_message(usage)
                        if inspect.isawaitable(result):
                            await result
                    except Exception:
                        pass
                else:
                    print(f"[PyJavaBridge] {usage}")

                return None

            try:
                sig.bind(event_obj, *pos_args, *var_args, **kwargs)
            except TypeError:
                target = None
                if isinstance(event_obj, ProxyBase):
                    target = cast(_Sendable | None, event_obj.fields.get("player") or event_obj.fields.get("sender"))
                elif isinstance(event_obj, dict):
                    evt3 = cast(Dict[str, object], event_obj)
                    target = cast(_Sendable | None, evt3.get("player") or evt3.get("sender"))

                usage = _usage_text(command_name)
                if target is not None:
                    try:
                        result = target.send_message(usage)
                        if inspect.isawaitable(result):
                            await result
                    except Exception:
                        pass
                else:
                    print(f"[PyJavaBridge] {usage}")

                return None

            result = handler(event_obj, *pos_args, *var_args, **kwargs)
            if inspect.isawaitable(result):
                return await result

            return result

        conn = _require_connection()
        event_name = f"command_{command_name}"
        conn.on(event_name, cast(Callable[[object], Awaitable[None]], wrapper))
        command_aliases = list(dict.fromkeys(alias.strip().lower() for alias in (aliases or ()) if alias.strip()))
        conn.register_command(command_name, permission=permission, completions=tab_complete, description=command_description, aliases=command_aliases, usage=usage)
        setattr(wrapper, "__command_args__", [p.name for p in positional_params])
        setattr(wrapper, "__command_desc__", command_description)

        def _tab_complete_decorator(tc_handler: Callable[..., object]) -> Callable[..., object]:
            """Register *tc_handler* as the tab-completion provider for this command."""
            conn.register_tab_complete(command_name, tc_handler)
            conn.register_command(command_name, permission=permission, has_tab_complete=True, description=command_description, aliases=command_aliases, usage=usage)
            return tc_handler

        setattr(wrapper, "tab_complete", _tab_complete_decorator)
        return wrapper

    if direct_handler is not None:
        return decorator(direct_handler)
    return decorator


# ---------------------------------------------------------------------------
# @preserve — hot-reload state persistence
# ---------------------------------------------------------------------------
_PRESERVE_DIR: str | None = None
_PRESERVE_ATEXIT: list = []
_PRESERVE_FILE_KEY_RE = re.compile(r"[^A-Za-z0-9_.-]+")


def _preserve_dir() -> str:
    """Return (and lazily create) the preserve data directory path."""
    global _PRESERVE_DIR
    if _PRESERVE_DIR is None:
        base = os.environ.get("PJB_DATA_DIR", "plugins/PyJavaBridge")
        _PRESERVE_DIR = os.path.join(base, "preserve")
        os.makedirs(_PRESERVE_DIR, exist_ok=True)

    return _PRESERVE_DIR


def _preserve_file_key(key: str) -> str:
    """Return a filesystem-safe key for preserve storage files."""
    safe = _PRESERVE_FILE_KEY_RE.sub("_", key).strip("._")
    return safe or "preserved_value"


def preserve(func: Callable[[], object]) -> object:
    """Persist a variable across hot reloads.

    Decorate a no-arg factory function.  On first load, the factory runs and
    its return value is cached to disk as JSON.  On subsequent reloads, the
    cached value is returned instead.

    Example::

        @preserve
        def player_scores():
            return {}

        # player_scores is now a dict that survives /pjb reload
    """
    key = func.__qualname__
    path = os.path.join(_preserve_dir(), f"{_preserve_file_key(key)}.json")
    loaded_from_disk = False
    try:
        with open(path, "r", encoding="utf-8") as f:
            value = json.load(f)
        loaded_from_disk = True
    except (FileNotFoundError, json.JSONDecodeError):
        value = func()

    def _save() -> None:
        """Persist the preserved value to disk as JSON."""
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(value, f)
        except (TypeError, ValueError) as e:
            print(f"[PyJavaBridge] preserve value for {key} is not JSON-serializable: {e}")
        except Exception as e:
            print(f"[PyJavaBridge] preserve save error for {key}: {e}")

    if not loaded_from_disk:
        # Persist the initial factory value as well, so the first reload sees it
        # even if the process is terminated without a graceful shutdown event.
        _save()

    if _connection is not None:
        conn = _connection
        async def _on_shutdown(_: object) -> None:
            """Save preserved value on server shutdown."""
            _save()

        async def _on_unload(_: object) -> None:
            """Save preserved value on script unload."""
            _save()

        conn.on("shutdown", cast(Callable[[object], Awaitable[None]], _on_shutdown))
        conn.on("script_unload", cast(Callable[[object], Awaitable[None]], _on_unload))

    try:
        import atexit
        atexit.register(_save)
        _PRESERVE_ATEXIT.append(_save)
    except Exception:
        pass

    return value
