"""Tests for event decorator options forwarded to the Java subscription."""
from __future__ import annotations

import asyncio
import threading
import unittest
from typing import Any

from bridge import Material, decorators
from bridge.connection import BridgeConnection
from bridge.types import BridgeCall


class RecordingConnection:
    def __init__(self) -> None:
        self.handlers: list[tuple[str, Any]] = []
        self.subscriptions: list[tuple[Any, ...]] = []
        self.commands: list[dict[str, Any]] = []

    def on(self, event_name: str, handler: Any) -> None:
        self.handlers.append((event_name, handler))

    def subscribe(self, *args: Any) -> None:
        self.subscriptions.append(args)

    def register_command(self, name: str, **kwargs: Any) -> None:
        self.commands.append({"name": name, **kwargs})

    def register_tab_complete(self, name: str, handler: Any) -> None:
        return None


class EventDecoratorOptionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.previous_connection = decorators._connection
        self.connection = RecordingConnection()
        decorators._connection = self.connection  # type: ignore[assignment]

    def tearDown(self) -> None:
        decorators._connection = self.previous_connection

    def test_ignore_cancelled_is_forwarded(self) -> None:
        @decorators.event(ignore_cancelled=True)
        async def player_interact(event: object) -> None:
            return None

        self.assertEqual(len(self.connection.subscriptions), 1)
        self.assertEqual(
            self.connection.subscriptions[0],
            ("player_interact", False, "NORMAL", 0, False, True, None),
        )

    def test_handler_timeout_override_distinguishes_global_default_from_none(self) -> None:
        @decorators.event
        async def player_join(event: object) -> None:
            return None

        @decorators.event(timeout_ms=None)
        async def player_quit(event: object) -> None:
            return None

        @decorators.event(timeout_ms=0)
        async def player_kick(event: object) -> None:
            return None

        self.assertEqual(len(self.connection.subscriptions[0]), 7)
        self.assertEqual(self.connection.subscriptions[1][-1], None)
        self.assertEqual(self.connection.subscriptions[2][-1], 0)

    def test_invalid_handler_timeout_is_rejected(self) -> None:
        for value in (-1, True, "10"):
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    decorators.event(timeout_ms=value)

    def test_connection_serializes_event_subscription_options(self) -> None:
        connection = object.__new__(BridgeConnection)
        sent: list[dict[str, Any]] = []
        connection.send = sent.append  # type: ignore[method-assign]

        connection.subscribe(
            "custom_event", False, "HIGH", 5, True, True, "example.plugin.CustomEvent"
        )

        self.assertEqual(sent, [{
            "type": "subscribe",
            "event": "custom_event",
            "once_per_tick": False,
            "priority": "HIGH",
            "throttle_ms": 5,
            "non_blocking": True,
            "ignore_cancelled": True,
            "event_type": "example.plugin.CustomEvent",
        }])

    def test_connection_preserves_timeout_override_tri_state(self) -> None:
        connection = object.__new__(BridgeConnection)
        sent: list[dict[str, Any]] = []
        connection.send = sent.append  # type: ignore[method-assign]

        connection.subscribe("player_join", False, sync_timeout_ms=None)
        connection.subscribe("player_quit", False, sync_timeout_ms=0)
        connection.subscribe("player_kick", False)

        self.assertIsNone(sent[0]["sync_timeout_ms"])
        self.assertEqual(sent[1]["sync_timeout_ms"], 0)
        self.assertNotIn("sync_timeout_ms", sent[2])

    def test_command_aliases_are_normalized_and_deduplicated(self) -> None:
        @decorators.command(aliases=["Market", " bazaar ", "market"])
        async def shop(event: object) -> None:
            return None

        self.assertEqual(self.connection.commands[0]["aliases"], ["market", "bazaar"])

    def test_command_supports_bare_decorator_syntax(self) -> None:
        @decorators.command
        async def bare_command(event: object, amount: int) -> None:
            return None

        self.assertEqual(self.connection.commands[0]["name"], "bare_command")
        self.assertEqual(self.connection.handlers[0][0], "command_bare_command")

    def test_connection_serializes_command_metadata(self) -> None:
        connection = object.__new__(BridgeConnection)
        sent: list[dict[str, Any]] = []
        connection.send = sent.append  # type: ignore[method-assign]

        connection.register_command(
            "shop", permission="market.use", description="Browse the market.",
            aliases=["market"], usage="/shop [item]",
        )

        self.assertEqual(sent, [{
            "type": "register_command",
            "name": "shop",
            "permission": "market.use",
            "description": "Browse the market.",
            "aliases": ["market"],
            "usage": "/shop [item]",
        }])

    def test_command_docstring_and_usage_are_registered(self) -> None:
        @decorators.command(usage="/shop [item]")
        async def shop(event: object) -> None:
            """Browse the market."""
            return None

        self.assertEqual(self.connection.commands[0]["description"], "Browse the market.")
        self.assertEqual(self.connection.commands[0]["usage"], "/shop [item]")

    def test_explicit_usage_is_used_for_invalid_arguments(self) -> None:
        messages: list[str] = []

        class Player:
            def send_message(self, message: str) -> None:
                messages.append(message)

        @decorators.command(name="shop", usage="/shop <item> [amount]")
        async def shop(event: object, item: str, amount: int = 1) -> None:
            return None

        asyncio.run(shop({"player": Player(), "args": []}))
        self.assertEqual(messages, ["/shop <item> [amount]"])

    def test_command_coerces_optional_and_enum_annotations_and_typed_keywords(self) -> None:
        received: list[tuple[Any, ...]] = []

        @decorators.command(name="typed")
        async def typed(
            event: object,
            count: int | None,
            material: Material,
            *,
            enabled: bool = True,
            **options: int,
        ) -> None:
            received.append((count, material, enabled, options))

        asyncio.run(typed({
            "args": ["none", "minecraft:diamond", "enabled:false", "limit:8"],
        }))

        self.assertEqual(received, [(None, Material.DIAMOND, False, {"limit": 8})])

    def test_invalid_and_duplicate_command_arguments_get_specific_feedback(self) -> None:
        messages: list[str] = []

        class Player:
            def send_message(self, message: str) -> None:
                messages.append(message)

        @decorators.command(name="typed")
        async def typed(event: object, count: int) -> None:
            return None

        asyncio.run(typed({"player": Player(), "args": ["not-a-number"]}))
        asyncio.run(typed({"player": Player(), "args": ["3", "count:4"]}))
        asyncio.run(typed({"player": Player(), "args": ["count:3", "count:4"]}))

        self.assertEqual(messages[0], "Invalid argument: expected an integer, got 'not-a-number'")
        self.assertEqual(messages[1], "Invalid argument: argument 'count' was provided both positionally and by name")
        self.assertEqual(messages[2], "Invalid argument: argument 'count' was provided more than once")

    def test_explicit_event_type_is_forwarded(self) -> None:
        @decorators.event(event_type="example.plugin.CustomEvent")
        async def custom_event(event: object) -> None:
            return None

        self.assertEqual(self.connection.subscriptions[0][-1], "example.plugin.CustomEvent")

    def test_cancelled_events_are_received_by_default(self) -> None:
        @decorators.event
        async def player_join(event: object) -> None:
            return None

        self.assertEqual(self.connection.subscriptions[0][-2:], (False, None))

    def test_bridge_call_accepts_custom_awaitables(self) -> None:
        class CustomAwaitable:
            def __await__(self):
                async def value() -> int:
                    return 42
                return value().__await__()

        async def run() -> int:
            return await BridgeCall(CustomAwaitable())

        self.assertEqual(asyncio.run(run()), 42)

    def test_fire_and_forget_calls_return_awaitables(self) -> None:
        connection = object.__new__(BridgeConnection)
        connection._loop = asyncio.new_event_loop()
        connection._batch_lock = threading.Lock()
        connection._batch_stack = []
        connection._batch_messages = []
        connection._maybe_flush_releases = lambda: None  # type: ignore[method-assign]
        connection._next_id = lambda: 7  # type: ignore[method-assign]
        connection._build_call_message = lambda *args: {"id": args[0]}  # type: ignore[method-assign]
        sent: list[dict[str, Any]] = []
        connection.send = sent.append  # type: ignore[method-assign]

        try:
            call = connection.call_fire_forget("teleport")
            self.assertIsNone(connection._loop.run_until_complete(call))
            self.assertEqual(sent, [{"id": 7, "no_response": True}])

            connection._batch_stack.append("frame")
            batched = connection.call_fire_forget("sendMessage")
            self.assertIsNone(connection._loop.run_until_complete(batched))
            self.assertEqual(len(connection._batch_messages), 1)
            self.assertEqual(len(sent), 1)
        finally:
            connection._loop.close()


if __name__ == "__main__":
    unittest.main()
