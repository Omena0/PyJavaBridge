import types
import unittest

import bridge.decorators as decorators


class _FakeConnection:
    _thread = types.SimpleNamespace(is_alive=lambda: True)

    def __init__(self):
        self.handlers = {}

    def on(self, name, handler):
        self.handlers[name] = handler

    def off(self, name, handler):
        pass

    def subscribe(self, *args, **kwargs):
        pass


class OnTickTest(unittest.TestCase):
    def setUp(self):
        self._saved = decorators._connection
        self.fake = _FakeConnection()
        decorators._connection = self.fake

    def tearDown(self):
        decorators._connection = self._saved

    def test_on_tick_registers_a_boot_handler(self):
        @decorators.on_tick
        def t(event):
            return None

        self.assertIn("_on_server_boot_bridge", self.fake.handlers)
        self.assertTrue(callable(t.start))

    def test_tick_event_reports_counter(self):
        event = decorators.TickEvent(7)
        self.assertEqual(7, event.tick)
        self.assertIn("tick=7", repr(event))


if __name__ == "__main__":
    unittest.main()
