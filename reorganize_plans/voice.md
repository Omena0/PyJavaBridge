# Section: voice

Status: Excluded from the public API.

- Microphone capture, level reporting, VAD, and voice subscriptions are stubbed in the Java client (`MISSING_CLIENTMOD.txt`).
- The Python API does not expose them until the Java side implements them. The capability names remain valid for `session.call`.
