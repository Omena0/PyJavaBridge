# Section: voice

Status: Done.

- Transport: the speaker's client sends mic chunks on `microphone_chunk` (base64). The server's `VoiceRelay` (in `voice.py`) forwards each chunk to every listener as `audio_stream_chunk` on stream `voice:<speaker>`.
- Listener: `session.voice.listen(speaker)` starts a local audio stream via the Java `voice.subscribe` capability and registers the server route. `stop_listening` reverses both.
- Java: `voice.java` opens/closes the local stream. `network.java` now accepts `audio_stream_*` channels without a custom_recv subscription. Script dispatch stays gated.
- Not verified: real microphone capture and playback (no input device in the test environment).
