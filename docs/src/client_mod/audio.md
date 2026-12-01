---
title: Client Audio & Voice
subtitle: Sounds, streams, microphone, and voice status
---

# Client Audio & Voice

Client audio capabilities are permission-checked and early alpha. Sound playback
and PCM audio streaming are implemented; microphone capture and voice transport
are currently API stubs and must not be treated as working until verified on a
real build.

## Sounds

```js
pjb.audio.play({
  sound: "minecraft:block.note_block.pling",
  volume: 1.0,
  pitch: 1.0
});
```

Positional playback:

```js
pjb.audio.play({
  sound: "minecraft:entity.player.levelup",
  x: 100, y: 64, z: 200,
  volume: 1.0,
  pitch: 1.0,
  max_distance: 16
});
```

| Field | Default | Meaning |
| --- | --- | --- |
| `sound` | required | Sound event identifier |
| `volume` | 1.0 | Clamped to at least 0 |
| `pitch` | 1.0 | Clamped to at least 0.01 |
| `x`, `y`, `z` | player position | Optional positional playback |
| `max_distance` | 16 | Distance attenuation range when positional |

The result includes the resolved `sound`, effective `volume`, `pitch`, and
positional `distance`. Invalid/unknown identifiers return `INVALID_SOUND` or
`SOUND_NOT_FOUND`.

`pjb.audio.stop(id)` stops sound playback. In the current client it stops all
client sounds, not only one playback ID; use it sparingly. It requires
`audio.stop`.

## PCM audio streams

Streams accept 16-bit PCM data supplied by the server. Start a stream, then either
send `audio_stream_chunk` custom data from the server or use the Python
`stream_audio_file` helper, which runs `ffmpeg` when the file is not WAV.

```js
const stream = pjb.audioStream.start({
  stream_id: "music",
  sample_rate: 48000,
  channels: 2
});

pjb.audioStream.setVolume("music", 0.5);
pjb.audioStream.pause("music");
pjb.audioStream.resume("music");
pjb.audioStream.stop("music");
```

| Method | Capability | Arguments |
| --- | --- | --- |
| `start` | `audio.stream.start` | `{ stream_id?, sample_rate?, channels? }` |
| `stop` | `audio.stream.stop` | `{ stream_id }` |
| `setVolume` | `audio.stream.set_volume` | `{ stream_id, volume }` |
| `pause` | `audio.stream.pause` | `{ stream_id }` |
| `resume` | `audio.stream.resume` | `{ stream_id }` |

Defaults are 48,000 Hz, 2 channels, volume 1.0. Missing `stream_id` on start
creates a handle. Server-sent chunks are limited to 1,000,000 bytes each; larger
chunks are dropped with a warning. The client handles `audio_stream_control` and
`audio_stream_chunk` internally, so they are not delivered as ordinary custom
events.

## Microphone (stub)

The microphone API currently returns acknowledgement objects and does **not**
capture audio:

```js
const mic = pjb.microphone.start({ stream_id: "mic1" });
pjb.microphone.setMute(true);
const state = pjb.microphone.getState(); // { state: "idle" } currently
pjb.microphone.vad.set({ enabled: true, threshold: 0.02, min_speech_ms: 200 });
pjb.microphone.level.subscribe(level => { /* no levels are emitted yet */ });
pjb.microphone.level.unsubscribe(levelHandler);
pjb.microphone.stop("mic1");
```

| Method | Capability | Current behavior |
| --- | --- | --- |
| `start` | `microphone.start` | Allocates/returns a stream ID |
| `stop` | `microphone.stop` | Returns `{ stopped: true }` |
| `setMute` | `microphone.set_mute` | Echoes the requested mute flag |
| `getState` | `microphone.get_state` | Returns `{ state: "idle" }` |
| `level.subscribe` | `microphone.level.subscribe` | Registers a local handler |
| `level.unsubscribe` | `microphone.level.unsubscribe` | Removes the local handler |
| `vad.set` | `microphone.vad.set` | Echoes the enabled flag |

Do not claim working microphone capture from a successful call. The audit of
`capabilities/microphone.java` shows no device capture or level emission.

## Voice (stub)

```js
const handler = frame => { /* frames are not currently emitted */ };
pjb.voice.subscribe(handler);
pjb.voice.unsubscribe(handler);
```

`voice.subscribe` accepts `stream_id`, `source_player`, and `mix` at the raw
capability level and returns acknowledgement state. `voice.unsubscribe` returns
acknowledgement state. The current client does not transport or play voice audio;
do not treat subscription success as functional voice support.

## Verification status

| Behavior | Status |
| --- | --- |
| Named/positional sound playback | Implemented; verify on real client |
| Stop all sounds | Implemented (global stop) |
| PCM stream start/stop/volume/pause/resume | Implemented; verify with a real stream |
| Microphone capture, mute, levels, VAD | Stub; not functional |
| Voice transmit/receive/mix | Stub; not functional |

There is no automated hardware test. A meaningful manual check must use a real
client and audio devices and record observable output; a `status: ok` response is
not sufficient evidence.

### Manual checks

1. **Sound:** play a known valid sound at volume 1, confirm it is audible, then
   call stop and confirm all client sound stops.
2. **Stream:** start a short PCM stream from a known WAV, confirm audio is
   audible, pause/resume/change volume, stop, and confirm the stream ends without
   leaving the client stuck.
3. **Microphone/voice:** these cannot be marked passing until capture/transport
   exists. Record the current stub behavior if verifying the API surface only.
