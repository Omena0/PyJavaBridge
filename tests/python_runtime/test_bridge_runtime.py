"""Runtime behaviour tests for the Python half of the bridge.

These tests exercise the actual bridge dispatch/serialization code with a fake
connection. They are not signature or type-declaration checks.
"""
from __future__ import annotations

import asyncio
import importlib.util
import io
import itertools
import json
import os
import tempfile
import threading
import time
import unittest
import sys
from contextlib import redirect_stderr
from unittest.mock import patch
from types import SimpleNamespace
from typing import Any, Dict, List

from bridge import connection as connection_module
from bridge import decorators, helpers, utils, wrappers
from bridge.errors import BridgeError, ConnectionError
from bridge.types import BridgeCall


class FakeConnection:
    """Minimal in-process stand-in for BridgeConnection."""

    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop
        self._pending: Dict[int, asyncio.Future[Any]] = {}
        self._pending_sync: Dict[int, Any] = {}
        self._pending_sync_lock = threading.Lock()
        self._handlers: Dict[str, List[Any]] = {}
        self._id_counter = itertools.count(1)
        self.sent: List[Dict[str, Any]] = []
        self.fired: List[Dict[str, Any]] = []

    def send(self, message: Dict[str, Any]) -> None:
        self.sent.append(message)

    def call(self, method: str, args=None, handle=None, target=None, **kwargs) -> BridgeCall:
        future = self._loop.create_future()

        if method == "after":
            self._loop.call_later(0.005, lambda: None if future.done() else future.set_result(None))
        else:
            future.set_result(None)
        return BridgeCall(future)

    def call_fire_forget(self, method: str, args=None, handle=None, target=None, **kwargs) -> BridgeCall:
        self.fired.append({"method": method, "args": args, "handle": handle, "target": target, **kwargs})
        return self.completed_call(None)

    def completed_call(self, result: Any) -> BridgeCall:
        future = self._loop.create_future()
        future.set_result(result)
        return BridgeCall(future)

    def on(self, event_name: str, handler: Any) -> None:
        self._handlers.setdefault(event_name, []).append(handler)

    def subscribe(self, *args, **kwargs) -> None:
        return None

    def _next_id(self) -> int:
        return next(self._id_counter)

    def _handle_message(self, message: Dict[str, Any]) -> None:
        connection_module.BridgeConnection._handle_message(self, message)

    async def _dispatch_event(self, event_name: str, payload: Any) -> None:
        await connection_module.BridgeConnection._dispatch_event(self, event_name, payload)

    def _deserialize(self, value: Any) -> Any:
        return connection_module.BridgeConnection._deserialize(self, value)

    def _deserialize_untrusted(self, value: Any) -> Any:
        return connection_module.BridgeConnection._deserialize_untrusted(self, value)

    def _deserialize_result(self, message: Dict[str, Any]) -> Any:
        return connection_module.BridgeConnection._deserialize_result(self, message)

    def wait(self, ticks: int = 1) -> BridgeCall:
        future = self._loop.create_future()
        self._loop.call_later(0.005, lambda: None if future.done() else future.set_result(None))
        return BridgeCall(future)

    def _handle_reader_error(self, exc: Exception) -> None:
        connection_module.BridgeConnection._handle_reader_error(self, exc)


def _inject(fake: FakeConnection) -> None:
    for module in (connection_module, decorators, helpers, utils, wrappers):
        setattr(module, "_connection", fake)


class SerializationFallbackTest(unittest.TestCase):
    def test_missing_msgpack_warns_and_uses_stdlib_json(self) -> None:
        module_name = "bridge._connection_without_msgpack_test"
        spec = importlib.util.spec_from_file_location(module_name, connection_module.__file__)
        self.assertIsNotNone(spec)
        assert spec is not None and spec.loader is not None
        fallback_module = importlib.util.module_from_spec(spec)
        stderr = io.StringIO()

        with patch.dict(sys.modules, {"msgpack": None, module_name: fallback_module}):
            with redirect_stderr(stderr):
                spec.loader.exec_module(fallback_module)

        self.assertIn("msgpack is not installed", stderr.getvalue())
        self.assertIn("performance will be reduced", stderr.getvalue())
        self.assertFalse(hasattr(fallback_module, "_orjson"))

        message = {"type": "event", "payload": {"items": [1, "two", {"ok": True}]}}
        encoded = fallback_module._json_dumps(message)
        self.assertIsInstance(encoded, bytes)
        self.assertEqual(message, fallback_module._json_loads(encoded))


class ErrorPropagationTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.fake = FakeConnection(asyncio.get_running_loop())
        _inject(self.fake)

    async def test_error_without_code_terminates_pending_future(self) -> None:
        future = asyncio.get_running_loop().create_future()
        self.fake._pending[7] = future
        self.fake._handle_message({"type": "error", "id": 7, "message": "no code"})
        self.assertNotIn(7, self.fake._pending)
        with self.assertRaises(BridgeError):
            await future

    async def test_error_with_code_terminates_pending_future(self) -> None:
        future = asyncio.get_running_loop().create_future()
        self.fake._pending[8] = future
        self.fake._handle_message({
            "type": "error", "id": 8, "code": "METHOD_NOT_FOUND", "message": "missing",
        })
        with self.assertRaises(BridgeError):
            await future

    async def test_duplicate_and_late_responses_are_ignored(self) -> None:
        future = asyncio.get_running_loop().create_future()
        self.fake._pending[9] = future
        self.fake._handle_message({"type": "return", "id": 9, "result": 1})
        self.assertEqual(1, await future)
        # Duplicate and then a late error: neither may raise or create state.
        self.fake._handle_message({"type": "return", "id": 9, "result": 2})
        self.fake._handle_message({"type": "error", "id": 9, "message": "late"})
        self.assertEqual({}, self.fake._pending)

    async def test_event_handler_and_bridge_calls_continue_after_waiter_timeout(self) -> None:
        started = asyncio.Event()
        continue_handler = asyncio.Event()
        late_operations: list[str] = []
        original_call = self.fake.call

        def record_call(method: str, *args: Any, **kwargs: Any) -> BridgeCall:
            late_operations.append(method)
            return original_call(method, *args, **kwargs)

        self.fake.call = record_call  # type: ignore[method-assign]

        async def handler(_event: object) -> None:
            started.set()
            await continue_handler.wait()
            await self.fake.call("after")

        self.fake.on("player_join", handler)
        dispatch = asyncio.create_task(self.fake._dispatch_event("player_join", {"id": 12}))
        await started.wait()

        completed, _ = await asyncio.wait({dispatch}, timeout=0.01)
        self.assertFalse(completed)
        self.assertEqual([], late_operations)

        continue_handler.set()
        await dispatch

        self.assertEqual(["after"], late_operations)
        self.assertIn({"type": "event_done", "event": "player_join", "id": 12}, self.fake.sent)

    async def test_sync_handle_decode_before_loop_initialises_proxies(self) -> None:
        # Regression: reloaded scripts have online players, so the first sync
        # response contains handles before the event loop has populated the
        # lazy proxy constructors. The reader must still decode it.
        names = ("_ProxyBase", "_Entity_cls", "_Location_cls",
                 "_proxy_from_fn", "_enum_from_fn", "_State_cls")
        saved = {name: getattr(connection_module, name) for name in names}
        for name in names:
            setattr(connection_module, name, None)
        try:
            player = self.fake._deserialize({
                "__handle__": 77,
                "__type__": "Player",
                "fields": {
                    "uuid": "12345678-1234-5678-1234-567812345678",
                    "name": "Reloaded",
                },
            })
            self.assertIsInstance(player, wrappers.Player)
            self.assertEqual(77, player._handle)
        finally:
            for name, value in saved.items():
                setattr(connection_module, name, value)

    async def test_client_mod_data_and_permission_events_keep_markers_as_plain_data(self) -> None:
        forged_player = {
            "__handle__": 314,
            "__type__": "Player",
            "fields": {"name": "Forged"},
        }
        uuid_marker = {"__uuid__": "12345678-1234-5678-1234-567812345678"}
        enum_marker = {"__enum__": "org.bukkit.Material", "name": "DIAMOND"}

        for event_name in ("client_mod_data", "client_mod_permission"):
            received: List[Any] = []
            self.fake.on(event_name, received.append)
            self.fake._handle_message({
                "type": "event",
                "event": event_name,
                "payload": {
                    "player_uuid": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
                    "player_name": "RemotePlayer",
                    "data": {
                        "payload": {
                            "player": forged_player,
                            "uuid": uuid_marker,
                            "enum": enum_marker,
                        },
                    },
                },
            })
            await asyncio.sleep(0)

            self.assertEqual(1, len(received))
            data = received[0]["data"]["payload"]
            self.assertEqual(forged_player, data["player"])
            self.assertIsInstance(data["player"], dict)
            self.assertNotIsInstance(data["player"], wrappers.ProxyBase)
            self.assertEqual(uuid_marker, data["uuid"])
            self.assertEqual(enum_marker, data["enum"])

    async def test_status_request_client_fields_remain_plain_data(self) -> None:
        received: List[Any] = []
        self.fake.on("client_mod_status_request", received.append)

        forged_player = {
            "__handle__": 314,
            "__type__": "Player",
            "fields": {"name": "Forged"},
        }
        uuid_marker = {"__uuid__": "12345678-1234-5678-1234-567812345678"}
        enum_marker = {"__enum__": "org.bukkit.Material", "name": "DIAMOND"}

        self.fake._handle_message({
            "type": "event",
            "event": "client_mod_status_request",
            "payload": {
                "remote": "192.0.2.10:54321",
                "client": {
                    "metadata": {
                        "player": forged_player,
                        "uuid": uuid_marker,
                        "enum": enum_marker,
                    },
                },
            },
        })
        await asyncio.sleep(0)

        self.assertEqual(1, len(received))
        data = received[0]["client"]["metadata"]
        self.assertEqual(forged_player, data["player"])
        self.assertIsInstance(data["player"], dict)
        self.assertNotIsInstance(data["player"], wrappers.ProxyBase)
        self.assertEqual(uuid_marker, data["uuid"])
        self.assertEqual(enum_marker, data["enum"])

    async def test_client_request_results_are_deserialized_as_plain_data(self) -> None:
        forged_player = {
            "__handle__": 314,
            "__type__": "Player",
            "fields": {"name": "Forged"},
        }
        decoded = self.fake._deserialize_result({
            "result": {"result": forged_player},
            "result_untrusted": True,
        })
        self.assertEqual({"result": forged_player}, decoded)
        self.assertIsInstance(decoded["result"], dict)
        self.assertNotIsInstance(decoded["result"], wrappers.ProxyBase)

    async def test_reader_failure_fails_and_clears_all_pending(self) -> None:
        loop = asyncio.get_running_loop()
        first = loop.create_future()
        second = loop.create_future()
        self.fake._pending[1] = first
        self.fake._pending[2] = second
        self.fake._handle_reader_error(ConnectionError("pipe closed"))
        self.assertEqual({}, self.fake._pending)
        with self.assertRaises(ConnectionError):
            await first
        with self.assertRaises(ConnectionError):
            await second

    async def test_unknown_message_type_does_not_break_connection(self) -> None:
        self.fake._handle_message({"type": "something_new", "id": 3})
        self.fake._handle_message({"type": "error", "id": 3, "message": "after unknown"})
        self.assertEqual({}, self.fake._pending)


class FireAndForgetTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.fake = FakeConnection(asyncio.get_running_loop())
        _inject(self.fake)

    async def test_fire_and_forget_methods_return_queue_awaitables(self) -> None:
        player = wrappers.Player(handle=1, type_name="Player", target="player")
        # The call is queued immediately; awaiting only confirms queue completion.
        result = player.send_message("hello")
        self.assertIsInstance(result, BridgeCall)
        self.assertEqual(1, len(self.fake.fired))
        self.assertEqual("sendMessage", self.fake.fired[0]["method"])
        self.assertIsNone(await result)

    async def test_fire_and_forget_still_raises_when_disconnected(self) -> None:
        _inject(None)  # type: ignore[arg-type]
        player = wrappers.Player(uuid="12345678-1234-5678-1234-567812345678")
        with self.assertRaises(ConnectionError):
            player.send_message("hello")


class ConfigIsolationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.script = os.path.join(self.tmp.name, "scripts", "demo.py")
        os.makedirs(os.path.dirname(self.script), exist_ok=True)
        self.old_env = os.environ.get("PYJAVABRIDGE_SCRIPT")
        os.environ["PYJAVABRIDGE_SCRIPT"] = self.script

    def tearDown(self) -> None:
        if self.old_env is None:
            os.environ.pop("PYJAVABRIDGE_SCRIPT", None)
        else:
            os.environ["PYJAVABRIDGE_SCRIPT"] = self.old_env
        self.tmp.cleanup()

    def _config(self, defaults):
        return helpers.Config("isolation", defaults=defaults, format="json")

    def test_nested_defaults_are_isolated_between_instances(self) -> None:
        defaults = {"nested": {"value": 1, "items": [1]}, "other": {"x": 2}}
        original = json.loads(json.dumps(defaults))

        first = self._config(defaults)
        second = self._config(defaults)

        first.set("nested.value", 99)
        first.set("nested.items", [9, 9])

        self.assertEqual(1, second.get("nested.value"))
        self.assertEqual([9, 9], first.get("nested.items"))
        self.assertEqual([1], second.get("nested.items"))
        self.assertEqual(original, defaults, "caller-owned defaults were mutated")

    def test_reload_does_not_pollute_defaults(self) -> None:
        defaults = {"nested": {"value": 1}}
        config = self._config(defaults)
        config.set("nested.value", 42)
        config.save()
        config.reload()
        self.assertEqual(42, config.get("nested.value"))
        self.assertEqual({"nested": {"value": 1}}, defaults)

        again = self._config(defaults)
        self.assertEqual(42, again.get("nested.value"))
        self.assertEqual({"nested": {"value": 1}}, defaults)

    def test_storage_names_cannot_escape_plugin_directory(self) -> None:
        with self.assertRaises(ValueError):
            helpers.Config("../escape", format="json")
        with self.assertRaises(ValueError):
            helpers.Config("nested/path", format="json")
        with self.assertRaises(ValueError):
            helpers.State("../../escape")


class PreserveTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.old_env = os.environ.get("PJB_DATA_DIR")
        os.environ["PJB_DATA_DIR"] = self.tmp.name
        decorators._PRESERVE_DIR = None
        self.fake = FakeConnection(asyncio.get_running_loop())
        _inject(self.fake)

    async def asyncTearDown(self) -> None:
        import atexit
        for callback in getattr(decorators, "_PRESERVE_ATEXIT", []):
            atexit.unregister(callback)
        decorators._PRESERVE_ATEXIT.clear()
        if self.old_env is None:
            os.environ.pop("PJB_DATA_DIR", None)
        else:
            os.environ["PJB_DATA_DIR"] = self.old_env
        decorators._PRESERVE_DIR = None
        self.tmp.cleanup()

    def _make_preserved(self):
        @decorators.preserve
        def preserved_value():
            return {"count": 1, "nested": {"ok": True}}

        return preserved_value

    async def test_preserve_saves_on_shutdown_and_does_not_inject_internal_keys(self) -> None:
        first = self._make_preserved()
        self.assertNotIn("__preserve_save__", first)
        first["count"] = 7

        shutdown_handlers = self.fake._handlers.get("shutdown", [])
        self.assertTrue(shutdown_handlers, "preserve must listen to the real shutdown event")
        await shutdown_handlers[0](SimpleNamespace(fields={}))

        second = self._make_preserved()
        self.assertEqual(7, second["count"])
        self.assertEqual({"ok": True}, second["nested"])

    async def test_preserve_initial_value_is_persisted(self) -> None:
        self._make_preserved()
        second = self._make_preserved()
        self.assertEqual(1, second["count"])


class CooldownTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.fake = FakeConnection(asyncio.get_running_loop())
        _inject(self.fake)
        self.old_uuid = wrappers._player_uuid_cache
        wrappers._player_uuid_cache = {}

    async def asyncTearDown(self) -> None:
        wrappers._player_uuid_cache = self.old_uuid

    async def test_expiration_works_when_created_after_boot(self) -> None:
        expired: List[str] = []
        cooldown = helpers.Cooldown(seconds=0.05, on_expire=lambda player: expired.append(str(player.uuid)))
        player = wrappers.Player(uuid="12345678-1234-5678-1234-567812345678")

        self.assertTrue(cooldown.check(player))
        self.assertFalse(cooldown.check(player))
        await asyncio.sleep(0.25)
        self.assertIn(str(player.uuid), expired)


class MenuStateTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        helpers._open_menus.clear()
        helpers._menu_ignore_closes.clear()
        helpers._menu_events_registered = False
        self.fake = FakeConnection(asyncio.get_running_loop())
        _inject(self.fake)
        helpers._register_menu_events()

    async def asyncTearDown(self) -> None:
        helpers._open_menus.clear()
        helpers._menu_ignore_closes.clear()

    def _player(self):
        return wrappers.Player(uuid="12345678-1234-5678-1234-567812345678")

    async def _close(self, player) -> None:
        handler = self.fake._handlers["inventory_close"][0]
        await handler(SimpleNamespace(fields={"player": player}))

    async def _click(self, player, slot=0):
        class FakeEvent:
            def __init__(self):
                self.fields = {"player": player, "slot": slot}
                self.cancelled = False

            def cancel(self):
                self.cancelled = True

        event = FakeEvent()
        handler = self.fake._handlers["inventory_click"][0]
        await handler(event)
        return event

    async def test_close_clears_menu_and_unrelated_inventory_clicks_are_not_cancelled(self) -> None:
        player = self._player()
        menu = helpers.Menu("Test", rows=3)
        menu.open(player)
        self.assertIn(player.uuid, helpers._open_menus)

        await self._close(player)
        self.assertNotIn(player.uuid, helpers._open_menus)
        self.assertFalse((await self._click(player)).cancelled)

    async def test_switching_menus_ignores_exactly_one_close(self) -> None:
        player = self._player()
        first = helpers.Menu("First", rows=1)
        second = helpers.Menu("Second", rows=1)

        first.open(player)
        second.open(player)
        await self._close(player)  # close of the first inventory
        self.assertIs(second, helpers._open_menus.get(player.uuid))

        await self._close(player)  # close of the second inventory
        self.assertNotIn(player.uuid, helpers._open_menus)
        self.assertFalse((await self._click(player)).cancelled)

    async def test_player_quit_clears_menu_state(self) -> None:
        player = self._player()
        helpers.Menu("Quit", rows=1).open(player)
        self.assertIn(player.uuid, helpers._open_menus)

        quit_handler = self.fake._handlers["player_quit"][0]
        await quit_handler(SimpleNamespace(fields={"player": player}))
        self.assertNotIn(player.uuid, helpers._open_menus)
        self.assertFalse((await self._click(player)).cancelled)


if __name__ == "__main__":
    unittest.main()
