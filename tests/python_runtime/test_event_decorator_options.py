"""Tests for event decorator options forwarded to the Java subscription."""
from __future__ import annotations

import unittest
from typing import Any

from bridge import decorators
from bridge.connection import BridgeConnection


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

    def test_command_aliases_are_normalized_and_deduplicated(self) -> None:
        @decorators.command(aliases=["Market", " bazaar ", "market"])
        async def shop(event: object) -> None:
            return None

        self.assertEqual(self.connection.commands[0]["aliases"], ["market", "bazaar"])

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


if __name__ == "__main__":
    unittest.main()
