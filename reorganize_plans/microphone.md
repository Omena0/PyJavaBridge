# Section: microphone

Status: Done.

- Java: `capabilities/microphone.java` delegates to `runtime/MicManager` (exposed as `ClientRuntime.mic()`): start/stop capture, mute, state, level subscriptions, VAD configuration.
- Python: `session.microphone` with `start`, `stop`, `set_mute`, `state` (`MicrophoneState`), `subscribe_levels`, `unsubscribe_levels`, `configure_vad`.
- Outbound: audio on `microphone`, control on `microphone_control`, levels on `microphone.level`, VAD on `microphone_vad`.
- Tests: `MicManagerConfigTest` (Java), `MicrophoneTest` (Python).
