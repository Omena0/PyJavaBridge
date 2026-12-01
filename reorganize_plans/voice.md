# Section: voice

Status: Excluded from the Python API. Java returns `NOT_IMPLEMENTED`.

- Microphone capture is done (see `microphone.md`).
- Voice playback from other players needs a server-side relay: the server must receive `microphone` audio from a speaker and forward it to subscribers. That relay does not exist on the Paper side.
- `voice.subscribe` / `voice.unsubscribe` in Java fail with `NOT_IMPLEMENTED` instead of pretending success.
- Next: design the relay (per-player routing, subscriber list, back-pressure), then expose `session.voice`.
