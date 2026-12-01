import unittest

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


if __name__ == "__main__":
    unittest.main()
