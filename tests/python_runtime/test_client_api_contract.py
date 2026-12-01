import asyncio
import unittest

import importlib
client_mod_module = importlib.import_module("bridge.extensions.client_mod")
from bridge.extensions.client_mod import (
    CapabilityError,
    ClientEvent,
    ClientMod,
    ClientModSession,
    _failure,
    _require_ok,
    _validate_text,
    _validate_timeout,
)


class ClientApiContractTest(unittest.TestCase):
    def test_failed_results_raise_typed_capability_error(self):
        result = {"status": "fail", "code": "PERMISSION_DENIED", "message": "player._rw.pos"}
        failure = _failure(result)
        self.assertEqual(("PERMISSION_DENIED", "player._rw.pos"), failure[:2])
        with self.assertRaises(CapabilityError) as caught:
            _require_ok(result, "player.set")
        self.assertEqual("player.set", caught.exception.capability)
        self.assertEqual("PERMISSION_DENIED", caught.exception.code)
        self.assertEqual(result, caught.exception.detail)

    def test_success_payload_unwraps_result_but_missing_status_is_compatible(self):
        self.assertEqual({"handle": "h1"}, _require_ok({"status": "ok", "result": {"handle": "h1"}}, "draw.2d.text"))
        self.assertEqual({"handle": "h2"}, _require_ok({"handle": "h2"}, "draw.2d.text"))
        self.assertEqual("ok", _require_ok("ok", "custom"))

    def test_public_argument_validators_are_strict(self):
        self.assertEqual("draw.2d.text", _validate_text("capability", "  draw.2d.text "))
        with self.assertRaises(ValueError):
            _validate_text("capability", "   ")
        with self.assertRaises(TypeError):
            _validate_text("capability", 5)
        self.assertEqual(1000, _validate_timeout(1000))
        for bad in (0, -1, True, "1000", 1.5):
            with self.assertRaises(ValueError):
                _validate_timeout(bad)

    def test_public_entrypoints_and_event_shape(self):
        self.assertIsInstance(ClientMod().session(object()), ClientModSession)
        event = ClientEvent("chat", {"x": 1}, {"raw": True})
        self.assertEqual("chat", event.channel)
        self.assertEqual({"x": 1}, event.data)


class _FakeConnection:
    def __init__(self):
        self.calls = []

    async def call(self, **kwargs):
        self.calls.append(kwargs)
        return {"status": "ok", "result": True}

    def call_sync(self, **kwargs):
        self.calls.append(kwargs)
        return {"status": "ok", "result": True}


class ClientGlobalApiTest(unittest.TestCase):
    def test_global_script_registration_sends_validated_capabilities(self):
        fake = _FakeConnection()
        old = client_mod_module._connection
        client_mod_module._connection = fake
        try:
            result = client_mod_module.ClientMod().register_script(
                "hud", "pjb.log('x')", True, {"capabilities": ["logger.info"]})
            self.assertEqual("ok", result["status"])
            self.assertEqual("registerGlobalScript", fake.calls[0]["method"])
            self.assertEqual(["logger.info"], fake.calls[0]["args"][3]["capabilities"])
        finally:
            client_mod_module._connection = old


if __name__ == "__main__":
    unittest.main()
