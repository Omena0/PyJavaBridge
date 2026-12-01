"""Behaviour tests for the typed client-mod API, using a fake bridge connection."""
from __future__ import annotations

import asyncio
import unittest
from collections.abc import Callable
from typing import Any

from bridge.extensions.client_mod import (
    CapabilityError,
    Err,
    InvalidArgumentError,
    Ok,
    PermissionDeniedError,
    RichLine,
    client,
)
from bridge.extensions.client_mod import _runtime
from bridge.extensions.client_mod.events import status_request_event


class _FakeConnection:
    """Records requests and answers them from a scripted handler."""

    def __init__(self, respond: Callable[[str, list[Any]], Any]) -> None:
        self.respond = respond
        self.calls: list[tuple[str, list[Any]]] = []
        self.subscriptions: list[str] = []
        self.handlers: dict[str, Callable[[Any], Any]] = {}

    async def call(self, method: str, args: list[Any] | None = None, target: str | None = None, **_: Any) -> Any:
        self.calls.append((method, list(args or [])))
        return self.respond(method, list(args or []))

    def call_sync(self, method: str, args: list[Any] | None = None, target: str | None = None, **_: Any) -> Any:
        self.calls.append((method, list(args or [])))
        return self.respond(method, list(args or []))

    def subscribe(self, event_name: str, once_per_tick: bool, **_: Any) -> None:
        self.subscriptions.append(event_name)

    def on(self, event_name: str, handler: Callable[[Any], Any]) -> None:
        self.handlers[event_name] = handler


def _ok(result: Any) -> dict[str, Any]:
    return {"status": "ok", "result": result}


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        self._saved = _runtime._connection
        self.fake: _FakeConnection | None = None
        self.player: Any = object()

    def tearDown(self) -> None:
        _runtime._connection = self._saved

    def install(self, respond: Callable[[str, list[Any]], Any]) -> _FakeConnection:
        fake = _FakeConnection(respond)
        _runtime._connection = fake  # type: ignore[assignment]
        self.fake = fake
        return fake

    def run_async(self, coro: Any) -> Any:
        return asyncio.run(coro)


class CommandResultTest(_Base):
    def test_ok_envelope_is_unwrapped_to_its_result(self) -> None:
        self.install(lambda method, args: _ok({"hit": True, "distance": 3.5}))

        async def main() -> dict[str, object]:
            return dict(await client.session(self.player).world.raycast())

        self.assertEqual({"hit": True, "distance": 3.5}, self.run_async(main()))

    def test_permission_denied_envelope_raises_typed_error(self) -> None:
        self.install(lambda method, args: {"status": "fail", "code": "PERMISSION_DENIED", "message": "nope"})

        async def main() -> None:
            await client.session(self.player).call("raycast.cast")

        with self.assertRaises(PermissionDeniedError) as caught:
            self.run_async(main())
        self.assertEqual("raycast.cast", caught.exception.capability)
        self.assertEqual("PERMISSION_DENIED", caught.exception.code)

    def test_other_failures_raise_capability_error(self) -> None:
        self.install(lambda method, args: {"status": "fail", "code": "NO_FFMPEG", "message": "missing"})

        async def main() -> None:
            await client.session(self.player).audio.play_file("track.mp3")

        with self.assertRaises(CapabilityError) as caught:
            self.run_async(main())
        self.assertEqual("NO_FFMPEG", caught.exception.code)

    def test_try_call_returns_err_instead_of_raising(self) -> None:
        self.install(lambda method, args: {"status": "fail", "code": "PERMISSION_DENIED", "message": "nope"})

        async def main() -> object:
            return await client.session(self.player).try_call("raycast.cast")

        outcome = self.run_async(main())
        self.assertIsInstance(outcome, Err)
        self.assertIsInstance(outcome.error, PermissionDeniedError)  # type: ignore[attr-defined]

    def test_try_call_returns_ok_on_success(self) -> None:
        self.install(lambda method, args: _ok({"value": 7}))

        async def main() -> object:
            return await client.session(self.player).try_call("client.pref.get", {"key": "k"})

        outcome = self.run_async(main())
        self.assertIsInstance(outcome, Ok)
        self.assertEqual({"value": 7}, outcome.value)  # type: ignore[attr-defined]


class ArgumentTest(_Base):
    def test_timeout_seconds_are_sent_as_milliseconds(self) -> None:
        fake = self.install(lambda method, args: _ok({}))

        async def main() -> None:
            await client.session(self.player).call("raycast.cast", timeout=2.5)

        self.run_async(main())
        send = [args for method, args in fake.calls if method == "sendCommand"][0]
        self.assertEqual(2500, send[4])

    def test_non_positive_timeout_is_rejected_with_invalid_argument(self) -> None:
        self.install(lambda method, args: _ok({}))

        async def main() -> None:
            await client.session(self.player).call("raycast.cast", timeout=0)

        with self.assertRaises(InvalidArgumentError):
            self.run_async(main())

    def test_unknown_capability_is_rejected_before_sending(self) -> None:
        fake = self.install(lambda method, args: _ok({}))

        async def main() -> None:
            await client.session(self.player).call("draw.2d.txt")

        with self.assertRaises(InvalidArgumentError):
            self.run_async(main())
        self.assertEqual([], [method for method, _ in fake.calls])

    def test_script_control_asks_for_consent_before_running(self) -> None:
        def respond(method: str, args: list[Any]) -> Any:
            if method == "getPermissions":
                return []
            return _ok({"accepted": True})

        fake = self.install(respond)

        async def main() -> None:
            await client.session(self.player).call("script.control.start")

        self.run_async(main())
        methods = [method for method, _ in fake.calls]
        self.assertLess(methods.index("setPermissions"), methods.index("sendCommand"))


class ScriptRegistrationTest(_Base):
    def test_unsupported_script_format_is_rejected(self) -> None:
        self.install(lambda method, args: True)
        with self.assertRaises(InvalidArgumentError):
            client.scripts.register("hud", "x", metadata={"format": "python"})

    def test_capabilities_are_sent_with_the_script(self) -> None:
        fake = self.install(lambda method, args: _ok(True))
        client.scripts.register("hud", "x", capabilities=["logger.info"])
        method, args = fake.calls[0]
        self.assertEqual("registerGlobalScript", method)
        self.assertEqual(["logger.info"], args[4])


class ConfirmTest(_Base):
    def test_confirm_decodes_the_answer(self) -> None:
        self.install(lambda method, args: _ok({"accepted": True, "remember": False, "timed_out": False}))

        async def main() -> object:
            return await client.session(self.player).ui.confirm("Title", "Body")

        answer = self.run_async(main())
        self.assertTrue(answer.accepted)  # type: ignore[attr-defined]
        self.assertFalse(answer.timed_out)  # type: ignore[attr-defined]


class EventTest(_Base):
    def test_status_request_event_carries_remote_and_client(self) -> None:
        event = status_request_event({"remote": "10.0.0.2", "client": "1A"})
        self.assertEqual("status", event.channel)
        self.assertEqual({"remote": "10.0.0.2", "client": "1A"}, event.data)

    def test_data_handler_receives_channel_and_payload(self) -> None:
        fake = self.install(lambda method, args: _ok({}))
        received: list[object] = []
        client.events.on_data(lambda event: received.append(event))
        self.assertIn("client_mod_data", fake.subscriptions)
        fake.handlers["client_mod_data"]({"data": {"channel": "ping", "payload": {"n": 1}}})
        event = received[0]
        self.assertEqual("ping", event.channel)  # type: ignore[attr-defined]
        self.assertEqual({"n": 1}, event.data)  # type: ignore[attr-defined]


class ValueTest(unittest.TestCase):
    def test_rich_line_needs_exactly_one_content_field(self) -> None:
        with self.assertRaises(ValueError):
            RichLine()
        with self.assertRaises(ValueError):
            RichLine(text="a", spans=[])

    def test_describe_reports_defaults(self) -> None:
        info = client.describe()
        self.assertEqual(1.0, info.timeout)
        self.assertEqual(60.0, info.prompt_timeout)


class DocumentedResultsTest(_Base):
    def test_raycast_result_has_documented_hit_key(self) -> None:
        self.install(lambda method, args: _ok({"hit": False}))

        async def main() -> object:
            return await client.session(self.player).world.raycast(max_distance=8.0)

        self.assertIs(False, self.run_async(main())["hit"])  # type: ignore[index]

    def test_unset_pref_returns_none(self) -> None:
        self.install(lambda method, args: _ok({"value": None}))

        async def main() -> object:
            return await client.session(self.player).prefs.get("missing")

        self.assertIsNone(self.run_async(main()))

    def test_play_file_without_ffmpeg_raises_no_ffmpeg(self) -> None:
        from unittest import mock

        self.install(lambda method, args: _ok({"stream_id": "s1"}))

        async def main() -> None:
            await client.session(self.player).audio.play_file("track.mp3")

        with mock.patch("shutil.which", return_value=None):
            with self.assertRaises(CapabilityError) as caught:
                self.run_async(main())
        self.assertEqual("NO_FFMPEG", caught.exception.code)


class MicrophoneTest(_Base):
    def test_start_returns_the_stream_id(self) -> None:
        fake = self.install(lambda method, args: _ok({"stream_id": "mic-1", "sample_rate": 16000, "channels": 1}))

        async def main() -> object:
            return await client.session(self.player).microphone.start("mic-1", sample_rate=16000)

        self.assertEqual("mic-1", self.run_async(main()))
        send = [args for method, args in fake.calls if method == "sendCommand"][0]
        self.assertEqual("microphone.start", send[1])

    def test_state_decodes_running_capture(self) -> None:
        self.install(lambda method, args: _ok({
            "running": True, "muted": False, "stream_id": "mic-1", "sample_rate": 16000, "channels": 1,
        }))

        async def main() -> object:
            return await client.session(self.player).microphone.state()

        state = self.run_async(main())
        self.assertTrue(state.running)  # type: ignore[attr-defined]
        self.assertEqual(16000, state.sample_rate)  # type: ignore[attr-defined]

    def test_start_failure_raises_mic_start_failed(self) -> None:
        self.install(lambda method, args: {"status": "fail", "code": "MIC_START_FAILED", "message": "no device"})

        async def main() -> None:
            await client.session(self.player).microphone.start()

        with self.assertRaises(CapabilityError) as caught:
            self.run_async(main())
        self.assertEqual("MIC_START_FAILED", caught.exception.code)


class VoiceTest(_Base):
    def setUp(self) -> None:
        super().setUp()
        from bridge.extensions.client_mod import voice as voice_module

        self._voice = voice_module
        voice_module._RELAY._listeners.clear()
        voice_module._RELAY._hooked = False

    def tearDown(self) -> None:
        self._voice._RELAY._listeners.clear()
        self._voice._RELAY._hooked = False
        super().tearDown()

    def test_listen_starts_playback_and_routes_the_speaker(self) -> None:
        fake = self.install(lambda method, args: _ok({"subscribed": True}))

        async def main() -> object:
            return await client.session(self.player).voice.listen("Alice")

        self.assertEqual("voice:Alice", self.run_async(main()))
        send = [args for method, args in fake.calls if method == "sendCommand"][0]
        self.assertEqual("voice.subscribe", send[1])
        self.assertEqual("Alice", send[2]["source_player"])
        self.assertEqual(1, len(self._voice._RELAY.listeners("Alice")))

    def test_speaker_chunks_are_relayed_to_listeners(self) -> None:
        fake = self.install(lambda method, args: _ok({"subscribed": True}))

        async def main() -> None:
            await client.session(self.player).voice.listen("Alice")
            fake.handlers["client_mod_data"]({
                "player_name": "Alice",
                "data": {"channel": "microphone_chunk", "payload": {"data_b64": "AAEC"}},
            })
            await asyncio.sleep(0)

        self.run_async(main())
        relayed = [args for method, args in fake.calls
                   if method == "sendData" and args[1] == "audio_stream_chunk"]
        self.assertEqual(1, len(relayed))
        self.assertEqual({"stream_id": "voice:Alice", "data_b64": "AAEC"}, relayed[0][2])

    def test_stop_listening_removes_the_route(self) -> None:
        self.install(lambda method, args: _ok({"unsubscribed": True}))

        async def main() -> None:
            session = client.session(self.player)
            await session.voice.listen("Alice")
            await session.voice.stop_listening("Alice")

        self.run_async(main())
        self.assertEqual([], self._voice._RELAY.listeners("Alice"))


if __name__ == "__main__":
    unittest.main()
