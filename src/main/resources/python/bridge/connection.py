"""BridgeConnection — stdin/stdout IPC with the Java plugin."""
from __future__ import annotations

import asyncio
import inspect
import itertools
import json
import os
import struct
import threading
import sys
from types import SimpleNamespace
from typing import Any, Awaitable, Callable, Dict, List, Optional, cast
from bridge.types import async_task

from bridge.errors import (
    AtomicAbortError, ConnectionError, _make_bridge_error,
)
from bridge.types import BridgeCall, EnumValue, NamespacedKey, ProfileProperty, _SyncWait

# MessagePack is optional; the standard-library JSON codec is the only fallback.
try:
    import msgpack as _msgpack  # type: ignore[import-not-found]
except ImportError:
    _msgpack = None
    _use_msgpack = False
    sys.stderr.write(
        "[PyJavaBridge] WARNING: msgpack is not installed; using the standard-library "
        "JSON codec. Bridge performance will be reduced. Install it with: "
        "python -m pip install msgpack\n"
    )
else:
    _use_msgpack = True


if _msgpack is not None:
    def _json_dumps(obj: Any) -> bytes:
        """Serialize *obj* to compact MessagePack bytes."""
        packed = _msgpack.packb(obj, use_bin_type=True)
        if packed is None:
            return b""
        return cast(bytes, packed)

    def _json_loads(data: Any) -> Any:
        """Deserialize MessagePack bytes."""
        return _msgpack.unpackb(data, raw=False)

else:
    def _json_dumps(obj: Any) -> bytes:
        """Serialize *obj* to compact JSON bytes via stdlib json."""
        return json.dumps(obj, separators=_JSON_SEPARATORS, ensure_ascii=False).encode("utf-8")

    def _json_loads(data: Any) -> Any:
        """Deserialize JSON bytes/str via stdlib json."""
        return json.loads(data)

# Reused constant to avoid recreating the tuple on every call
_JSON_SEPARATORS = (",", ":")
_DEFAULT_SYNC_TIMEOUT = object()

# Frozenset for O(1) membership checks in _build_call_message
_RESERVED_KWARGS = frozenset(("field", "value"))

import builtins as _builtins
_print: Callable[..., None] = _builtins.print

# Pre-allocated frozenset for the common {x,y,z} location/vector check in deserialization
_XYZ_KEYS = frozenset(("x", "y", "z"))
_SYNC_CALL_TIMEOUT_SECONDS = 3.0

# Late-bound imports — avoids circular import overhead on every call.
# Populated once on first use via _ensure_lazy_imports().
import uuid as _uuid_mod
_ProxyBase: type | None = None
_Entity_cls: type | None = None
_Location_cls: type | None = None
_proxy_from_fn: Optional[Callable[..., Any]] = None
_enum_from_fn: Optional[Callable[..., Any]] = None
_State_cls: type | None = None

def _ensure_lazy_imports() -> None:
    """Populate late-bound imports on first use to break circular dependencies."""
    global _ProxyBase, _Entity_cls, _Location_cls, _proxy_from_fn, _enum_from_fn, _State_cls
    if _ProxyBase is not None:
        return

    from bridge.wrappers import ProxyBase, Entity, Location
    from bridge.utils import _proxy_from, _enum_from
    from bridge.helpers import State
    _ProxyBase = ProxyBase
    _Entity_cls = Entity
    _Location_cls = Location
    _proxy_from_fn = _proxy_from
    _enum_from_fn = _enum_from
    _State_cls = State

def print(*args: Any) -> None:
    """Redirect print to stderr so stdout stays reserved for IPC."""
    _print(*args, file=sys.stderr)

class _BatchContext:
    """Context manager for batched bridge calls (frame or atomic mode)."""

    def __init__(self, connection: "BridgeConnection", mode: str) -> None:
        """Store the connection and batch mode."""
        self._connection = connection
        self._mode = mode
        self._aborted = AtomicAbortCount() if mode == "atomic" else None

    def __enter__(self) -> Any:
        """Begin a synchronous batch."""
        self._connection._begin_batch(self._mode)
        return self._aborted if self._aborted is not None else self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> Any:
        """End the synchronous batch."""
        self._connection._end_batch()
        if exc_type is None and self._aborted is not None:
            self._connection._flush_atomic_sync(self._aborted)

        return False

    async def __aenter__(self) -> Any:
        """Begin an async batch."""
        self._connection._begin_batch(self._mode)
        return self._aborted if self._aborted is not None else self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> Any:
        """End the async batch, flushing on success."""
        self._connection._end_batch()
        if exc_type is None:
            if self._aborted is None:
                await self._connection.flush()
            else:
                try:
                    aborted = await self._connection.flush()
                    self._aborted._set(int(aborted))
                except Exception:
                    self._aborted._set(self._connection._last_batch_aborted_calls)
                    raise

        return False


class AtomicAbortCount:
    """Mutable int-like holder for atomic abort totals."""

    __slots__ = ("value",)

    def __init__(self) -> None:
        """Initialize with zero aborted calls."""
        self.value = 0

    def _set(self, value: int) -> None:
        """Update the aborted-call count internally."""
        self.value = max(0, int(value))

    def __int__(self) -> int:
        """Return the numeric value."""
        return self.value

    def __index__(self) -> int:
        """Support integer index coercion."""
        return self.value

    def __bool__(self) -> bool:
        """Return True when any calls were aborted."""
        return self.value != 0

    def __eq__(self, other: Any) -> bool:
        """Compare against ints and int-like values."""
        try:
            return self.value == int(other)
        except Exception:
            return False

    def __repr__(self) -> str:
        """Display as a plain integer for readability."""
        return str(self.value)

    __str__ = __repr__



# How long scripts may spend on shutdown handlers once the server is gone.
_DISCONNECT_GRACE_SECONDS = 5.0

class BridgeConnection:
    """Stdin/stdout bridge connection and dispatcher."""

    def __init__(self) -> None:
        """Set up the event loop, IPC channels, and start the reader thread."""
        try:
            self._loop = asyncio.get_event_loop()
        except RuntimeError:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)

        self._pending: Dict[int, "asyncio.Future[Any]"] = {}
        self._pending_sync: Dict[int, _SyncWait] = {}
        self._pending_sync_lock = threading.Lock()
        self._handlers: Dict[str, List[Callable[..., object]]] = {}
        self._tab_complete_handlers: Dict[str, Callable[..., Any]] = {}

        self._id_counter = itertools.count(1)
        self._stdin = sys.stdin.buffer
        self._stdout = sys.stdout.buffer
        self._lock = threading.Lock()

        self._batch_stack: List[str] = []
        self._batch_messages: List[Dict[str, Any]] = []
        self._batch_futures: List["asyncio.Future[Any]"] = []
        self._batch_lock = threading.Lock()
        self._last_batch_aborted_calls = 0

        self._release_queue: set[int] = set()
        self._release_lock = threading.Lock()

        self._shutting_down = False
        self._shutdown_task: Optional["asyncio.Task[None]"] = None

        self._stdin_fd = sys.stdin.fileno()
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()
        fmt = "msgpack" if _use_msgpack else "json"
        print(f"[PyJavaBridge] Connected via stdin/stdout ({fmt})")
        # Handshake MUST be sent as JSON since Java hasn't switched format yet
        handshake = json.dumps({"type": "handshake", "format": fmt}).encode("utf-8")
        header = struct.pack("!I", len(handshake))
        with self._lock:
            self._stdout.write(header + handshake)
            self._stdout.flush()

    def subscribe(self, event_name: str, once_per_tick: bool, priority: str | EnumValue = "NORMAL", throttle_ms: int = 0, non_blocking: bool = False, ignore_cancelled: bool = False, event_type: str | None = None, sync_timeout_ms: int | None | object = _DEFAULT_SYNC_TIMEOUT) -> None:
        """Subscribe to a Bukkit event on the Java side.

        Adds support for an optional `non_blocking` flag that scripts may
        pass (legacy compatibility). When provided the flag will be sent
        to the Java plugin to influence dispatch behaviour.
        """
        priority_name = priority.name if isinstance(priority, EnumValue) else str(priority)
        if os.environ.get("PJB_DEBUG"):
            print(f"[PyJavaBridge] Subscribing to {event_name} once_per_tick={once_per_tick} priority={priority_name} throttle_ms={throttle_ms} non_blocking={non_blocking}")
        message = {
            "type": "subscribe",
            "event": event_name,
            "once_per_tick": once_per_tick,
            "priority": priority_name,
            "throttle_ms": throttle_ms,
            "non_blocking": non_blocking,
            "ignore_cancelled": ignore_cancelled,
            "event_type": event_type,
        }
        if sync_timeout_ms is not _DEFAULT_SYNC_TIMEOUT:
            message["sync_timeout_ms"] = sync_timeout_ms
        self.send(message)

    def register_command(self, name: str, permission: Optional[str] = None, completions: Optional[dict] = None, has_tab_complete: bool = False, description: Optional[str] = None, aliases: Optional[List[str]] = None, usage: Optional[str] = None) -> None:
        """Register a command name with the server."""
        msg: Dict[str, Any] = {"type": "register_command", "name": name}
        if permission is not None:
            msg["permission"] = permission

        if completions is not None:
            msg["completions"] = {str(k): v for k, v in completions.items()}

        if has_tab_complete:
            msg["has_tab_complete"] = True

        if description is not None:
            msg["description"] = description

        if aliases:
            msg["aliases"] = list(aliases)

        if usage is not None:
            msg["usage"] = usage

        self.send(msg)

    def on(self, event_name: str, handler: Callable[..., object]) -> None:
        """Register a handler for the given event name."""
        self._handlers.setdefault(event_name, []).append(handler)

    def off(self, event_name: str, handler: Callable[..., object]) -> None:
        """Remove a previously registered event handler."""
        handlers = self._handlers.get(event_name)
        if handlers:
            try:
                handlers.remove(handler)
            except ValueError:
                pass

    def _build_call_message(self, request_id: int, method: str, args: Optional[List[Any]], handle: Optional[int], target: Optional[str], kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """Construct the JSON message dict for a bridge call."""
        message: Dict[str, Any] = {
            "type": "call",
            "id": request_id,
            "method": method,
            "args_list": [self._serialize(arg) for arg in args] if args else [],
        }
        if handle is not None:
            message["handle"] = handle

        if target is not None:
            message["target"] = target

        if kwargs:
            extra_args = {k: self._serialize(v) for k, v in kwargs.items() if k not in _RESERVED_KWARGS}
            if extra_args:
                message["args"] = extra_args

            if "field" in kwargs:
                message["field"] = kwargs["field"]

            if "value" in kwargs:
                message["value"] = self._serialize(kwargs["value"])

        return message

    def call(self, method: str, args: Optional[List[Any]] = None, handle: Optional[int] = None, target: Optional[str] = None, **kwargs: Any) -> BridgeCall:
        """Send an async call to the Java plugin and return a BridgeCall."""
        self._maybe_flush_releases()
        request_id = self._next_id()
        future = self._loop.create_future()
        self._pending[request_id] = future
        future.add_done_callback(
            lambda done, rid=request_id: self._pending.pop(rid, None) if done.cancelled() else None
        )
        message = self._build_call_message(request_id, method, args, handle, target, kwargs)
        with self._batch_lock:
            in_batch = bool(self._batch_stack)
            if in_batch:
                self._batch_messages.append(message)
                self._batch_futures.append(future)

        if in_batch:
            return BridgeCall(future)

        self.send(message)
        return BridgeCall(future)

    def call_fire_forget(self, method: str, args: Optional[List[Any]] = None, handle: Optional[int] = None, target: Optional[str] = None, **kwargs: Any) -> BridgeCall:
        """Queue a fire-and-forget call and return an awaitable for queue completion.

        The awaitable resolves once the message has been written to the bridge
        transport (or added to the active batch). It does not wait for the
        server-side operation to finish.
        """
        self._maybe_flush_releases()
        request_id = self._next_id()
        message = self._build_call_message(request_id, method, args, handle, target, kwargs)
        message["no_response"] = True
        with self._batch_lock:
            in_batch = bool(self._batch_stack)
            if in_batch:
                self._batch_messages.append(message)

        if not in_batch:
            self.send(message)

        return self.completed_call(None)

    def call_sync(self, method: str, args: Optional[List[Any]] = None, handle: Optional[int] = None, target: Optional[str] = None, **kwargs: Any) -> Any:
        """Send a synchronous call that blocks the current thread until a response."""
        request_id = self._next_id()
        wait = _SyncWait()
        with self._pending_sync_lock:
            self._pending_sync[request_id] = wait

        message = self._build_call_message(request_id, method, args, handle, target, kwargs)
        self.send(message)
        # Never block forever on sync calls; connection loss/reload can otherwise hang shutdown.
        signaled = wait.event.wait(timeout=_SYNC_CALL_TIMEOUT_SECONDS)
        if not signaled:
            with self._pending_sync_lock:
                self._pending_sync.pop(request_id, None)

            raise ConnectionError(
                f"Synchronous bridge call timed out after {_SYNC_CALL_TIMEOUT_SECONDS:.1f}s: {method}"
            )
        if wait.error is not None:
            raise wait.error

        return wait.result

    def call_sync_raw(self, msg_type: str, **fields: Any) -> Any:
        """Send a raw typed message and wait synchronously for response."""
        request_id = self._next_id()
        wait = _SyncWait()
        with self._pending_sync_lock:
            self._pending_sync[request_id] = wait

        msg: Dict[str, Any] = {"type": msg_type, "id": request_id}
        msg.update(fields)
        self.send(msg)
        signaled = wait.event.wait(timeout=_SYNC_CALL_TIMEOUT_SECONDS)
        if not signaled:
            with self._pending_sync_lock:
                self._pending_sync.pop(request_id, None)

            raise ConnectionError(
                f"Synchronous bridge message timed out after {_SYNC_CALL_TIMEOUT_SECONDS:.1f}s: {msg_type}"
            )
        if wait.error is not None:
            raise wait.error

        return wait.result

    def send_fire_forget(self, msg_type: str, **fields: Any) -> None:
        """Send a message without waiting for a response (fire-and-forget)."""
        msg: Dict[str, Any] = {"type": msg_type}
        msg.update(fields)
        self.send(msg)

    def fire_event(self, event_name: str, data: Dict[str, Any] | None = None) -> None:
        """Fire a custom event that all scripts (including this one) can listen to."""
        self.send_fire_forget("fire_event", event=event_name, data=data or {})

    def wait(self, ticks: int = 1) -> BridgeCall:
        """Wait for the given number of server ticks."""
        request_id = self._next_id()
        future = self._loop.create_future()
        self._pending[request_id] = future
        future.add_done_callback(
            lambda done, rid=request_id: self._pending.pop(rid, None) if done.cancelled() else None
        )
        self.send({"type": "wait", "id": request_id, "ticks": int(ticks)})
        return BridgeCall(future)

    def _begin_batch(self, mode: str) -> None:
        """Push a batch mode onto the stack."""
        with self._batch_lock:
            self._batch_stack.append(mode)

    def _end_batch(self) -> None:
        """Pop the current batch mode from the stack."""
        with self._batch_lock:
            if self._batch_stack:
                self._batch_stack.pop()

    def _current_batch_mode(self) -> Optional[str]:
        """Return 'atomic' or 'frame' depending on the active batch stack."""
        with self._batch_lock:
            if not self._batch_stack:
                return None

            return "atomic" if "atomic" in self._batch_stack else "frame"

    @async_task
    async def flush(self) -> Any:
        """Flush all queued batch messages to the bridge."""
        with self._batch_lock:
            if not self._batch_messages:
                self._last_batch_aborted_calls = 0
                return 0

            mode = "atomic" if "atomic" in self._batch_stack else "frame"
            messages = self._batch_messages
            futures = self._batch_futures
            self._batch_messages = []
            self._batch_futures = []

        self.send({"type": "call_batch", "atomic": mode == "atomic", "messages": messages})

        results = await asyncio.gather(*futures, return_exceptions=True)
        aborted_calls = 0
        first_error: Optional[Exception] = None

        for result in results:
            if isinstance(result, AtomicAbortError):
                aborted_calls += 1
                continue

            if isinstance(result, Exception) and first_error is None:
                first_error = result

        self._last_batch_aborted_calls = aborted_calls
        if first_error is not None:
            raise first_error

        return aborted_calls

    def _flush_atomic_sync(self, counter: AtomicAbortCount) -> None:
        """Flush an atomic batch from sync context and populate *counter*."""
        if self._loop.is_running():
            flush_call = self.flush()
            flush_future = getattr(flush_call, "_future", None)
            if flush_future is None:
                flush_future = asyncio.ensure_future(flush_call)

            def _done(done_task: "asyncio.Future[Any]") -> None:
                """Capture async flush completion and update the counter."""
                try:
                    counter._set(int(done_task.result()))
                except Exception as exc:
                    counter._set(self._last_batch_aborted_calls)
                    print(f"[PyJavaBridge] atomic() flush failed: {exc}")

            flush_future.add_done_callback(_done)
            return

        try:
            counter._set(int(self._loop.run_until_complete(self.flush())))
        except Exception:
            counter._set(self._last_batch_aborted_calls)
            raise

    def frame(self) -> Any:
        """Return a context manager for a frame-batched call sequence."""
        return _BatchContext(self, "frame")

    def atomic(self) -> Any:
        """Return a context manager for an atomic-batched call sequence."""
        return _BatchContext(self, "atomic")

    def send(self, message: Dict[str, Any]) -> None:
        """Write a length-prefixed JSON message to stdout."""
        data = _json_dumps(message)
        header = struct.pack("!I", len(data))
        with self._lock:
            self._stdout.write(header + data)
            self._stdout.flush()

    def _cancel_release(self, handle: int) -> None:
        """Remove a handle from the pending release queue (re-acquired before flush)."""
        with self._release_lock:
            self._release_queue.discard(handle)

    def _queue_release(self, handle: int) -> None:
        """Enqueue a handle for deferred release, flushing when the queue is full."""
        with self._release_lock:
            self._release_queue.add(handle)
            if len(self._release_queue) >= 64:
                self._flush_releases_locked()

    def _flush_releases_locked(self) -> None:
        """Flush queued handle releases. Must be called with _release_lock held."""
        if not self._release_queue:
            return

        handles = list(self._release_queue)

        self._release_queue.clear()
        try:
            self.send({"type": "release", "handles": handles})
        except Exception:
            pass

    def _flush_releases(self) -> None:
        """Flush queued handle releases with lock."""
        with self._release_lock:
            self._flush_releases_locked()

    def _maybe_flush_releases(self) -> None:
        """Flush releases only if the queue is worth flushing."""
        if len(self._release_queue) >= 16:
            self._flush_releases()

    def completed_call(self, result: Any) -> Any:
        """Return a BridgeCall that is already resolved with *result*."""
        future = self._loop.create_future()
        future.set_result(result)
        return BridgeCall(future)

    def _stop_reader(self) -> None:
        """Interrupt the reader thread and wait for it to exit."""
        try:
            os.close(self._stdin_fd)
        except OSError:
            pass

        self._thread.join(timeout=2)

    def _read_exact(self, size: int) -> Optional[bytes]:
        """Read exactly *size* bytes from stdin, returning None on EOF."""
        try:
            data = os.read(self._stdin_fd, size)
            if not data:
                return None

            if len(data) == size:
                return data

            # Partial read — accumulate remaining
            buf = bytearray(data)

            while len(buf) < size:
                chunk = os.read(self._stdin_fd, size - len(buf))
                if not chunk:
                    return None

                buf.extend(chunk)

            return bytes(buf)
        except OSError:
            return None

    def _reader(self) -> None:
        """Background thread: read framed messages from stdin and dispatch them."""
        # The reader may complete synchronous calls before the event loop runs,
        # so proxy/deserialization imports must be available here.
        try:
            _ensure_lazy_imports()
        except Exception:
            pass
        try:
            while True:
                header = self._read_exact(4)

                if not header:
                    break

                try:
                    length = struct.unpack("!I", header)[0]
                    payload = self._read_exact(length)
                    if payload is None:

                        break

                    message = _json_loads(payload)
                    msg_type = message.get("type")

                    if msg_type in ("return", "error"):
                        msg_id = message.get("id")

                        if msg_id is not None:
                            with self._pending_sync_lock:
                                wait = self._pending_sync.pop(msg_id, None)

                            if wait is not None:
                                if msg_type == "return":
                                    # The reader thread can complete synchronous calls
                                    # before the event loop has ever run. Ensure lazy
                                    # imports exist before decoding handle/proxy data.
                                    _ensure_lazy_imports()
                                    try:
                                        wait.result = self._deserialize_result(message)
                                    except Exception as decode_error:
                                        # A bad sync result fails that call only; it must
                                        # not kill the reader and every later event.
                                        wait.error = decode_error
                                else:
                                    wait.error = _make_bridge_error(message)

                                wait.event.set()
                                continue

                    self._loop.call_soon_threadsafe(self._handle_message, message)

                except Exception as exc:
                    self._loop.call_soon_threadsafe(self._handle_reader_error, exc)
                    break

        finally:
            disconnect_error = ConnectionError("Connection lost")

            with self._pending_sync_lock:
                pending_waits = list(self._pending_sync.values())
                self._pending_sync.clear()

            for wait in pending_waits:
                wait.error = disconnect_error
                wait.event.set()

            # Without the server this process has no purpose, and nothing else
            # will stop it if the server was killed. Arm the hard deadline first:
            # blocking script code may keep the event loop from ever running.
            watchdog = threading.Timer(_DISCONNECT_GRACE_SECONDS, os._exit, args=(1,))
            watchdog.daemon = True
            watchdog.start()
            try:
                self._loop.call_soon_threadsafe(self._handle_disconnect, disconnect_error)
            except RuntimeError:
                pass  # The loop is already closed; the process is exiting.

    def _handle_message(self, message: dict[str, object]) -> None:
        """Dispatch a decoded message to the appropriate handler on the event loop."""
        _ensure_lazy_imports()
        msg_type = message.get("type")

        if msg_type == "return":
            raw_id = message.get("id")
            if not isinstance(raw_id, int):
                return
            msg_id = raw_id
            future = self._pending.pop(msg_id, None)

            if future is not None and not future.done():
                try:
                    result = self._deserialize_result(message)
                except Exception as exc:
                    future.set_exception(exc)
                else:
                    future.set_result(result)

        elif msg_type == "error":
            raw_id2 = message.get("id")
            if not isinstance(raw_id2, int):
                return
            msg_id2 = raw_id2
            future = self._pending.pop(msg_id2, None)

            if future is not None and not future.done():
                # Every error terminates the pending request, even when Java
                # omitted a protocol error code.
                future.set_exception(_make_bridge_error(message))

        elif msg_type == "event":
            raw_event_name = message.get("event")
            if not isinstance(raw_event_name, str):
                raw_event_name = ""
            event_name = raw_event_name

            print(f"[PyJavaBridge] Event received: {event_name}")
            try:
                raw_payload = message.get("payload")
                untrusted_field = {
                    "client_mod_data": "data",
                    "client_mod_permission": "data",
                    "client_mod_status_request": "client",
                }.get(event_name)
                if untrusted_field is not None and isinstance(raw_payload, dict):
                    # Client-originated subtrees are plain application data, not
                    # bridge metadata. Never interpret reserved marker keys here.
                    payload = {
                        key: self._deserialize_untrusted(value) if key == untrusted_field
                        else self._deserialize(value)
                        for key, value in raw_payload.items()
                    }
                else:
                    payload = self._deserialize(raw_payload)
            except Exception as exc:
                print(f"[PyJavaBridge] Failed to decode event payload for {event_name}: {exc}")
                raw_payload = message.get("payload")
                if isinstance(raw_payload, dict) and isinstance(raw_payload.get("id"), int):
                    self.send({"type": "event_done", "event": event_name, "id": raw_payload.get("id")})
                return

            if isinstance(payload, dict) and "event" in payload:
                p = payload
                event_obj = p.get("event")

                if event_obj and _ProxyBase is not None and isinstance(event_obj, _ProxyBase):
                    if "id" in p:
                        event_obj.fields["__event_id__"] = p.get("id")

                    for key, value in p.items():
                        if key != "event":
                            event_obj.fields[key] = value

                    payload = event_obj

            if event_name:
                asyncio.create_task(self._dispatch_event(event_name, payload))

        elif msg_type == "event_batch":
            raw_event_name = message.get("event")
            if not isinstance(raw_event_name, str):
                raw_event_name = ""
            event_name = raw_event_name
            raw_payloads = message.get("payloads", [])
            if not isinstance(raw_payloads, list):
                raw_payloads = []
            for raw_payload in raw_payloads:
                payload = self._deserialize(raw_payload)

                if isinstance(payload, dict) and "event" in payload:
                    p = cast(Dict[str, Any], payload)
                    event_obj = p.get("event")

                    if event_obj and _ProxyBase is not None and isinstance(event_obj, _ProxyBase):
                        if "id" in p:
                            event_obj.fields["__event_id__"] = p.get("id")

                        for key, value in p.items():
                            if key != "event":
                                event_obj.fields[key] = value

                        payload = event_obj

                if event_name is not None:
                    asyncio.create_task(self._dispatch_event(event_name, payload))

        elif msg_type == "tab_complete":
            asyncio.create_task(self._handle_tab_complete(message))

        elif msg_type == "shutdown":
            asyncio.create_task(self._handle_shutdown())

    async def _handle_tab_complete(self, message: Dict[str, Any]) -> None:
        """Handle a tab-completion request from the Java side."""
        request_id = message.get("id")
        command_name = message.get("command", "")
        args = message.get("args", [])
        handler = self._tab_complete_handlers.get(command_name)
        results: List[str] = []
        if handler is not None:
            try:
                sender_data = self._deserialize(message.get("sender"))
                player_data = self._deserialize(message.get("player")) if "player" in message else None
                event_obj = sender_data
                if player_data is not None:
                    event_obj = player_data

                result = handler(event_obj, args)
                if inspect.isawaitable(result):
                    result = await result

                if isinstance(result, (list, tuple)):
                    results = [str(x) for x in result]
            except Exception as exc:
                print(f"[PyJavaBridge] Tab complete handler error: {exc}")

        self.send({"type": "tab_complete_response", "id": request_id, "results": results})

    def register_tab_complete(self, command_name: str, handler: Callable[..., Any]) -> None:
        """Register a dynamic tab completion handler for a command."""
        self._tab_complete_handlers[command_name] = handler

    async def _dispatch_event(self, event_name: str, payload: Any) -> None:
        """Run all handlers for *event_name* and send back event results."""
        handlers = list(self._handlers.get(event_name, []))
        event_id = None
        if _ProxyBase is not None and isinstance(payload, _ProxyBase):
            event_id = payload.fields.get("__event_id__")
        if event_id is None and isinstance(payload, dict):
            event_id = payload.get("id")

        # Fast path: no handlers — immediately ack the event so Java doesn't block
        if not handlers:
            if event_id is not None:
                self.send({"type": "event_done", "id": event_id})

            return

        # Command events originate from Bukkit command handling and can deadlock
        # if handlers synchronously call back into Java before event_done is sent.
        if event_name.startswith("command_"):
            async def _run_detached(handler: Callable[[Any], Any]) -> None:
                """Run detached."""
                try:
                    result = handler(payload)
                    if inspect.isawaitable(result):
                        await result
                except Exception as exc:
                    print(f"[PyJavaBridge] Handler error: {exc}")

            for handler in handlers:
                asyncio.create_task(_run_detached(handler))

            if event_id is not None:
                self.send({"type": "event_done", "event": event_name, "id": event_id})
            return

        results: List[Any] = []
        try:
            if len(handlers) == 1:
                # Fast path: single handler — skip list/gather overhead
                try:
                    result = handlers[0](payload)
                    if inspect.isawaitable(result):
                        result = await result

                    results.append(result)
                except Exception as exc:
                    results.append(exc)
            else:
                awaitables: List[Awaitable[Any]] = []
                for handler in handlers:
                    try:
                        result = handler(payload)
                    except Exception as exc:
                        results.append(exc)
                        continue

                    if inspect.isawaitable(result):
                        awaitables.append(result)
                    else:
                        results.append(result)

                if awaitables:
                    gathered = await asyncio.gather(*awaitables, return_exceptions=True)
                    results.extend(gathered)

            for result in results:
                if isinstance(result, Exception):
                    print(f"[PyJavaBridge] Handler error: {result}")

        finally:
            if event_id is not None:
                if handlers:
                    override_text = None
                    override_damage = None
                    override_respawn = None
                    override_target = None
                    override_status = None

                    is_damage_event = _ProxyBase is not None and isinstance(payload, _ProxyBase) and "damage" in payload.fields
                    is_respawn_event = event_name in ("player_respawn",)
                    is_target_event = event_name in ("entity_target", "entity_target_living_entity")

                    for result in results:
                        if _Entity_cls is not None and isinstance(result, _Entity_cls):
                            if is_target_event:
                                override_target = result

                        elif _Location_cls is not None and isinstance(result, _Location_cls):
                            if is_respawn_event:
                                override_respawn = result

                        elif isinstance(result, str):
                            override_text = result

                        elif is_damage_event and isinstance(result, (int, float)) and not isinstance(result, bool):
                            override_damage = float(result)

                        elif event_name == "client_mod_status_request":
                            to_dict = getattr(result, "to_dict", None)
                            if callable(to_dict):
                                override_status = to_dict()
                            elif isinstance(result, dict):
                                override_status = result

                    if override_text is not None:
                        self.send({"type": "event_result", "id": event_id, "result": override_text, "result_type": "chat"})

                    if override_damage is not None:
                        self.send({"type": "event_result", "id": event_id, "result": override_damage, "result_type": "damage"})

                    if override_respawn is not None:
                        self.send({"type": "event_result", "id": event_id, "result": self._serialize(override_respawn), "result_type": "respawn"})

                    if override_target is not None:
                        self.send({"type": "event_result", "id": event_id, "result": self._serialize(override_target), "result_type": "target"})

                    if override_status is not None:
                        self.send({"type": "event_result", "id": event_id, "result": self._serialize(override_status), "result_type": "status"})

                self.send({"type": "event_done", "event": event_name, "id": event_id})

    async def _handle_shutdown(self) -> None:
        """Run shutdown handlers once, then stop the event loop."""
        if self._shutting_down:
            return
        self._shutting_down = True
        _ensure_lazy_imports()
        try:
            # Prevent proxy __del__ methods from issuing bridge calls while tearing down.
            import bridge.wrappers as _wrappers
            mark = getattr(_wrappers, "_mark_shutting_down", None)
            if callable(mark):
                mark()
        except Exception:
            pass

        try:
            state_instances = _State_cls._instances if _State_cls is not None else []
            for ref in state_instances:
                try:
                    state = ref()
                    if state is not None:
                        state.save()
                except Exception:
                    pass

            await self._dispatch_event("shutdown", SimpleNamespace(fields={}))
        except Exception as e:
            print(f"[PyJavaBridge] Shutdown handler error: {e}")

        finally:
            try:
                self.send({"type": "shutdown_ack"})
            except Exception:
                pass

            self._stop_reader()
            if self._loop.is_running():
                self._loop.call_soon(self._loop.stop)

    def _handle_disconnect(self, exc: Exception) -> None:
        """Fail pending work and shut down after the server side goes away."""
        self._handle_reader_error(exc)
        self._shutdown_task = self._loop.create_task(self._handle_shutdown())

    def _handle_reader_error(self, exc: Exception) -> None:
        """Fail every pending future and clear all pending state."""
        pending = list(self._pending.values())
        self._pending.clear()
        for future in pending:
            if not future.done():
                future.set_exception(exc)
        with self._pending_sync_lock:
            pending_waits = list(self._pending_sync.values())
            self._pending_sync.clear()
        for wait in pending_waits:
            if not wait.event.is_set():
                wait.error = exc
                wait.event.set()

    def _next_id(self) -> int:
        """Return the next unique message ID."""
        return next(self._id_counter)

    def _serialize(self, value: Any) -> Any:
        """Convert a Python value into its JSON-serializable bridge representation."""
        if _ProxyBase is not None and isinstance(value, _ProxyBase):
            if value._handle is not None:
                return {"__handle__": value._handle}

            if value._target == "ref" and value._ref_type and value._ref_id:
                return {"__ref__": {"type": value._ref_type, "id": value._ref_id}}

            return {"__value__": value.__class__.__name__, "fields": {k: self._serialize(v) for k, v in value.fields.items()}}

        if isinstance(value, EnumValue):
            return {"__enum__": value.type, "name": value.name}

        if isinstance(value, NamespacedKey):
            return {
                "__value__": "NamespacedKey",
                "fields": {"namespace": value.namespace, "key": value.key},
            }

        if isinstance(value, ProfileProperty):
            fields = {"name": value.name, "value": value.value}
            if value.signature is not None:
                fields["signature"] = value.signature
            return {"__value__": "ProfileProperty", "fields": fields}

        if isinstance(value, _uuid_mod.UUID):
            return {"__uuid__": str(value)}

        if isinstance(value, list):
            items = cast(List[Any], value)
            return [self._serialize(v) for v in items]

        if isinstance(value, dict):
            d = cast(Dict[str, Any], value)
            return {k: self._serialize(v) for k, v in d.items()}

        return value

    def _deserialize_untrusted(self, value: Any) -> Any:
        """Copy client-controlled data without interpreting bridge marker keys.

        Client payloads are ordinary application data. Keys such as __handle__,
        __uuid__ and __enum__ must not manufacture trusted bridge proxies or
        values when they arrive from a client.
        """
        if isinstance(value, dict):
            return {key: self._deserialize_untrusted(item) for key, item in value.items()}

        if isinstance(value, list):
            return [self._deserialize_untrusted(item) for item in value]

        return value

    def _deserialize_result(self, message: Dict[str, Any]) -> Any:
        """Decode a return value, preserving client-originated values as plain data."""
        value = message.get("result")
        if message.get("result_untrusted") is True:
            return self._deserialize_untrusted(value)
        return self._deserialize(value)

    def _deserialize(self, value: Any) -> Any:
        """Reconstruct Python objects from their bridge JSON representation."""
        # The reader thread can complete synchronous calls before the loop runs;
        # proxy/enum constructors are populated lazily.
        if _proxy_from_fn is None or _enum_from_fn is None:
            _ensure_lazy_imports()
        if isinstance(value, dict):
            d = cast(Dict[str, Any], value)
            if "__handle__" in d:
                assert _proxy_from_fn is not None
                return _proxy_from_fn(d)

            if "__uuid__" in d:
                return _uuid_mod.UUID(d["__uuid__"])

            if d.get("__value__") == "NamespacedKey":
                fields = d.get("fields") or {}
                return NamespacedKey(fields["namespace"], fields["key"])

            if d.get("__value__") == "ProfileProperty":
                fields = d.get("fields") or {}
                return ProfileProperty(fields["name"], fields["value"], fields.get("signature"))

            if "__enum__" in d:
                assert _enum_from_fn is not None
                return _enum_from_fn(d["__enum__"], d["name"])

            # Faster than _XYZ_KEYS.issubset(d.keys()) — avoids view creation
            if "x" in d and "y" in d and "z" in d:
                return SimpleNamespace(**{k: self._deserialize(v) for k, v in d.items()})

            return {k: self._deserialize(v) for k, v in d.items()}

        if isinstance(value, list):
            items = cast(List[Any], value)
            return [self._deserialize(v) for v in items]

        return value
