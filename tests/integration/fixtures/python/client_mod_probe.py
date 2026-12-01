"""Client Mod integration probe cases.

These cases run inside the Paper server's Python interpreter and use
``client.session(player)`` to interact with a connected Fabric client running the
PJBClient mod.

Each case is registered with :func:`probe` and can be triggered via
``/pjbtest <caseName> <requestId>`` from an in-game player.

The harness connects a Fabric client with PJBClient, then runs each probe case
against that client. Results are written as JSON for the harness to assert. Typed
client-mod errors are captured into ``{"status": "fail", "code": ...}`` envelopes so
the harness can assert on failures without the probe itself raising.
"""

from __future__ import annotations

import json
import os
import traceback
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Dict

from bridge import *  # noqa: F401,F403
from bridge import _connection
from bridge.extensions.client_mod import ClientModError, client

DATA_DIR = os.environ.get("PJB_DATA_DIR", os.path.join(os.getcwd(), "plugins", "PyJavaBridge"))
RESULT_DIR = os.path.join(DATA_DIR, "test-results")

CASES: Dict[str, Callable[[Any, Dict[str, Any]], Awaitable[Any]]] = {}


def probe(name: str) -> Callable[[Callable[..., Awaitable[Any]]], Callable[..., Awaitable[Any]]]:
    """Register a probe case under ``name``."""

    def decorator(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        CASES[name] = func
        return func

    return decorator


def _session(player: Any) -> Any:
    """Get a client-mod handle for a player."""
    return client.session(player)


async def _envelope(awaitable: Awaitable[Any]) -> Dict[str, Any]:
    """Await a client-mod call and return ``{"status": "ok", "result": ...}`` or a failure envelope."""
    try:
        value = await awaitable
    except ClientModError as exc:
        code = getattr(exc, "code", type(exc).__name__)
        return {"status": "fail", "code": code, "message": str(exc)}
    if isinstance(value, Mapping):
        value = dict(value)
    return {"status": "ok", "result": value}


def _ms(milliseconds: int) -> float:
    """Convert a probe timeout in milliseconds to the seconds the API expects."""
    return milliseconds / 1000.0


# ---------------------------------------------------------------------------
# Connection / lifecycle
# ---------------------------------------------------------------------------

@probe("client_mod_available")
async def client_mod_available(event: Any, data: Dict[str, Any]) -> Any:
    """Verify the client_mod channel is available for the player."""
    available = await _session(event.player).is_available()
    return {"available": bool(available)}


@probe("client_mod_capabilities")
async def client_mod_capabilities(event: Any, data: Dict[str, Any]) -> Any:
    """Query client capabilities via the metrics capability."""
    metrics = await _envelope(_session(event.player).world.metrics())
    return {"metrics": metrics}


@probe("client_mod_handshake")
async def client_mod_handshake(event: Any, data: Dict[str, Any]) -> Any:
    """Full handshake verification: available + permissions + metrics."""
    session = _session(event.player)
    available = await session.is_available()
    perms = await session.permissions.current()
    metrics = await _envelope(session.world.metrics())
    return {"available": bool(available), "permissions": perms, "metrics": metrics}


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

@probe("client_mod_command_raycast")
async def client_mod_command_raycast(event: Any, data: Dict[str, Any]) -> Any:
    """Test the raycast capability."""
    result = await _envelope(_session(event.player).world.raycast(max_distance=10.0, timeout=_ms(5000)))
    return {"raycast": result}


@probe("client_mod_command_entities_list")
async def client_mod_command_entities_list(event: Any, data: Dict[str, Any]) -> Any:
    """Test the entities.list capability."""
    result = await _envelope(_session(event.player).world.entities(timeout=_ms(5000)))
    return {"entities_list": result}


@probe("client_mod_command_entities_query")
async def client_mod_command_entities_query(event: Any, data: Dict[str, Any]) -> Any:
    """Test the entities.query capability."""
    result = await _envelope(_session(event.player).world.query_entities({"type": "player"}, timeout=_ms(5000)))
    return {"entities_query": result}


@probe("client_mod_command_particles")
async def client_mod_command_particles(event: Any, data: Dict[str, Any]) -> Any:
    """Test the particles.spawn capability."""
    result = await _envelope(
        _session(event.player).world.particles("minecraft:smoke", count=1, timeout=_ms(5000))
    )
    return {"particles": result}


@probe("client_mod_command_metrics")
async def client_mod_command_metrics(event: Any, data: Dict[str, Any]) -> Any:
    """Test the metrics.get capability."""
    result = await _envelope(_session(event.player).world.metrics(timeout=_ms(5000)))
    return {"metrics": result}


@probe("client_mod_command_unknown_capability")
async def client_mod_command_unknown_capability(event: Any, data: Dict[str, Any]) -> Any:
    """Calling an unknown capability returns an error envelope."""
    result = await _envelope(_session(event.player).call("nonexistent.capability", {}, timeout=_ms(3000)))
    return {"unknown_capability": result}


# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------

@probe("client_mod_permissions_get")
async def client_mod_permissions_get(event: Any, data: Dict[str, Any]) -> Any:
    """Get the current permissions for the player."""
    perms = await _session(event.player).permissions.current()
    return {"permissions": perms}


@probe("client_mod_permissions_set")
async def client_mod_permissions_set(event: Any, data: Dict[str, Any]) -> Any:
    """Grant a test capability and verify it is reported as granted."""
    session = _session(event.player)
    before = await session.permissions.current()
    result = await _envelope(session.permissions.request(
        ["client_mod.test_capability"],
        reason="integration test",
        remember=False,
        timeout=10.0,
    ))
    after = await session.permissions.current()
    return {
        "before": before,
        "grant_result": result,
        "after": after,
        "granted": "client_mod.test_capability" in after,
    }


@probe("client_mod_permissions_revoke")
async def client_mod_permissions_revoke(event: Any, data: Dict[str, Any]) -> Any:
    """Revoke all capabilities by requesting an empty set."""
    session = _session(event.player)
    await _envelope(session.permissions.request([], reason="revoke test", remember=False, timeout=10.0))
    after = await session.permissions.current()
    return {"after": after, "empty": len(after) == 0}


# ---------------------------------------------------------------------------
# Script registration
# ---------------------------------------------------------------------------

async def _register_and_sync(event: Any, name: str, source: str, **options: Any) -> Dict[str, Any]:
    """Register a global client script, then push the manifest to the player."""
    try:
        registered = client.scripts.register(name, source, **options)
    except ClientModError as exc:
        return {"status": "fail", "code": type(exc).__name__, "message": str(exc)}
    await _envelope(_session(event.player).sync_scripts())
    return {"status": "ok", "result": registered}


@probe("client_mod_script_register_js")
async def client_mod_script_register_js(event: Any, data: Dict[str, Any]) -> Any:
    """Register and auto-start a JavaScript test script."""
    js_source = """
(function() {
    'use strict';
    pjb.log('JS test script running');
    return {
        status: 'ok',
        result: 42,
        message: 'Hello from JS sandbox'
    };
})();
"""
    result = await _register_and_sync(
        event, "integration_test_js", js_source, auto_start=True, metadata={"test": True, "language": "js"},
    )
    return {"register_js": result}


@probe("client_mod_script_register_js_manual")
async def client_mod_script_register_js_manual(event: Any, data: Dict[str, Any]) -> Any:
    """Register a JS script without auto-start, then start it manually."""
    js_source = """
(function() {
    'use strict';
    pjb.log('Manual JS start');
    return { status: 'ok', manual: true };
})();
"""
    result = await _register_and_sync(
        event, "integration_test_js_manual", js_source, auto_start=False, metadata={"test": True},
    )
    start_result = await _envelope(
        _session(event.player).call("script.control.start", {"name": "integration_test_js_manual"}, timeout=_ms(5000))
    )
    return {"register_js": result, "start_manual": start_result}


@probe("client_mod_script_register_js_invalid")
async def client_mod_script_register_js_invalid(event: Any, data: Dict[str, Any]) -> Any:
    """Register a JavaScript script with invalid source; the client rejects it."""
    result = await _register_and_sync(
        event,
        "integration_test_js_invalid",
        "this is not valid javascript {{{",
        auto_start=True,
        metadata={"test": True},
    )
    return {"invalid_js": result}


@probe("client_mod_script_register_wasm")
async def client_mod_script_register_wasm(event: Any, data: Dict[str, Any]) -> Any:
    """Register and run a WASM test module."""
    # Minimal WASM module that exports a function returning 42.
    wasm_b64 = "AGFzbQEAAAABBwFgAmYC"
    result = await _register_and_sync(
        event, "integration_test_wasm", wasm_b64, auto_start=True, metadata={"type": "wasm", "test": True},
    )
    return {"register_wasm": result}


@probe("client_mod_script_register_wasm_invalid")
async def client_mod_script_register_wasm_invalid(event: Any, data: Dict[str, Any]) -> Any:
    """Register an invalid WASM module; the client rejects it."""
    result = await _register_and_sync(
        event,
        "integration_test_wasm_invalid",
        "not valid base64 wasm!!!",
        auto_start=True,
        metadata={"type": "wasm", "test": True},
    )
    return {"invalid_wasm": result}


# ---------------------------------------------------------------------------
# Custom data
# ---------------------------------------------------------------------------

@probe("client_mod_custom_data_send")
async def client_mod_custom_data_send(event: Any, data: Dict[str, Any]) -> Any:
    """Send custom data over the client-mod channel."""
    payload = {
        "test_id": "integration_custom_data",
        "value": "hello",
        "number": 123,
        "nested": {"key": "value"},
        "array": [1, 2, 3],
    }
    result = await _envelope(_session(event.player).send_data("test_channel", payload, timeout=_ms(5000)))
    return {"custom_data": result}


@probe("client_mod_custom_data_request_key")
async def client_mod_custom_data_request_key(event: Any, data: Dict[str, Any]) -> Any:
    """Look up a request-data key registered on the server."""
    session = _session(event.player)
    registered = await _connection.call(
        target="client_mod",
        method="registerRequestData",
        args=[event.player, "test_request_key", {"server_value": "from_registry"}],
    )
    data_result = await _envelope(session.send_data(
        "request_key", {"request_key": "test_request_key"}, timeout=_ms(5000),
    ))
    await _connection.call(
        target="client_mod",
        method="unregisterRequestData",
        args=[event.player, "test_request_key"],
    )
    return {"register": registered, "request_key_data": data_result}


# ---------------------------------------------------------------------------
# Client preferences
# ---------------------------------------------------------------------------

@probe("client_mod_client_pref_set_get")
async def client_mod_client_pref_set_get(event: Any, data: Dict[str, Any]) -> Any:
    """Set and get a client preference."""
    prefs = _session(event.player).prefs
    set_result = await _envelope(prefs.set("test_key", "test_value", timeout=_ms(5000)))
    value = await _envelope(prefs.get("test_key", timeout=_ms(5000)))
    if value["status"] == "ok":
        value = {"status": "ok", "result": {"value": value["result"]}}
    return {"set": set_result, "get": value}


# ---------------------------------------------------------------------------
# UI prompt
# ---------------------------------------------------------------------------

@probe("client_mod_ui_prompt_confirm")
async def client_mod_ui_prompt_confirm(event: Any, data: Dict[str, Any]) -> Any:
    """Show a confirmation prompt and report the answer."""
    try:
        answer = await _session(event.player).ui.confirm(
            "Test Prompt", "Do you accept?", remember_option=False, timeout=_ms(5000),
        )
        result: Any = {
            "status": "ok",
            "result": {"accepted": answer.accepted, "remember": answer.remember, "timed_out": answer.timed_out},
        }
    except ClientModError as exc:
        result = {"status": "fail", "code": type(exc).__name__, "message": str(exc)}
    return {"prompt": result}


# ---------------------------------------------------------------------------
# Script control
# ---------------------------------------------------------------------------

@probe("client_mod_script_control")
async def client_mod_script_control(event: Any, data: Dict[str, Any]) -> Any:
    """Register, start, and stop a script."""
    js_source = """
(function() {
    'use strict';
    pjb.log('Lifecycle test script');
    return { status: 'ok', lifecycle: true };
})();
"""
    session = _session(event.player)
    reg = await _register_and_sync(event, "integration_test_lifecycle", js_source, auto_start=False, metadata={"test": True})
    start = await _envelope(session.call("script.control.start", {"name": "integration_test_lifecycle"}, timeout=_ms(5000)))
    stop = await _envelope(session.call("script.control.stop", {"name": "integration_test_lifecycle"}, timeout=_ms(5000)))
    return {"register": reg, "start": start, "stop": stop}


# ---------------------------------------------------------------------------
# Audio stream
# ---------------------------------------------------------------------------

@probe("client_mod_audio_stream")
async def client_mod_audio_stream(event: Any, data: Dict[str, Any]) -> Any:
    """Start an audio stream on the client."""
    result = await _envelope(_session(event.player).call("audio.stream.start", {
        "sample_rate": 48000,
        "channels": 2,
    }, timeout=_ms(5000)))
    return {"audio_stream": result}


# ---------------------------------------------------------------------------
# Voice
# ---------------------------------------------------------------------------

@probe("client_mod_voice_subscribe")
async def client_mod_voice_subscribe(event: Any, data: Dict[str, Any]) -> Any:
    """Subscribe to a voice stream."""
    result = await _envelope(_session(event.player).call("voice.subscribe", {
        "stream_id": "test_voice_stream",
        "mix": False,
    }, timeout=_ms(5000)))
    return {"voice": result}


# ---------------------------------------------------------------------------
# Protocol robustness
# ---------------------------------------------------------------------------

@probe("client_mod_protocol_invalid_packet")
async def client_mod_protocol_invalid_packet(event: Any, data: Dict[str, Any]) -> Any:
    """An empty capability name is rejected without crashing the server."""
    result = await _envelope(_session(event.player).call("", {}, timeout=_ms(1000)))
    return {"empty_capability": result}


@probe("client_mod_timeout")
async def client_mod_timeout(event: Any, data: Dict[str, Any]) -> Any:
    """A request with a 1 ms timeout reports a timeout."""
    result = await _envelope(_session(event.player).world.metrics(timeout=_ms(1)))
    return {"timeout_result": result}


# ---------------------------------------------------------------------------
# Server boot event - register case list
# ---------------------------------------------------------------------------

@event(non_blocking=True)
async def server_boot(event: Any) -> None:
    """Record probe case availability on server boot."""
    names = sorted(CASES)
    print(f"[client_mod_probe] {len(names)} cases registered: {','.join(names)}")
    _connection.on("pjbtest_case", pjbtest_case_handler)


async def execute_case(name: str, data: Dict[str, Any], event: Any) -> Any:
    """Run one probe case and return its serialized result."""
    case = CASES.get(name)
    if case is None:
        raise KeyError(f"Unknown probe case: {name}")
    return await case(event, data)


# ---------------------------------------------------------------------------
# /pjbtest handler - triggered by /pjbtest <caseName> <requestId>
# ---------------------------------------------------------------------------

async def pjbtest_case_handler(event: Any) -> None:
    """Handle /pjbtest: run a probe case and write its result to JSON."""
    fields = event.fields if hasattr(event, "fields") else {}
    case_name = fields.get("case")
    request_id = fields.get("requestId")
    player_name = fields.get("player")

    if not case_name or not request_id or not player_name:
        print("[client_mod_probe] Invalid pjbtest_case event: missing fields")
        return

    from bridge import server as _server

    player = _server.get_player(player_name) if hasattr(_server, "get_player") else None
    if player is None:
        print(f"[client_mod_probe] Player not found: {player_name}")
        return

    class _FakeEvent:
        def __init__(self, p: Any) -> None:
            self.player = p
            self.fields = {"player": p}

    fake_event = _FakeEvent(player)
    result_file = os.path.join(RESULT_DIR, f"{case_name}-{request_id}.json")
    os.makedirs(RESULT_DIR, exist_ok=True)
    try:
        result = await execute_case(case_name, {}, fake_event)
        with open(result_file, "w", encoding="utf-8") as handle:
            json.dump(result, handle, default=str)
        print(f"[client_mod_probe] Test case '{case_name}' completed: {result_file}")
    except Exception as exc:
        print(f"[client_mod_probe] Test case '{case_name}' failed: {exc}")
        traceback.print_exc()
        with open(result_file, "w", encoding="utf-8") as handle:
            json.dump({"status": "error", "error": str(exc)}, handle, default=str)
