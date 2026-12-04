---
title: Client Audio & Voice
subtitle: Sounds, streams, microphone, and voice reference
---

# Client Audio & Voice

Client audio capabilities are permission-checked. Sound playback, PCM audio streaming, microphone capture, and voice transport are all implemented on the client side.

---

## Sounds

Play a registered Minecraft sound event:

```js
pjb.audio.play({
  sound: "minecraft:block.note_block.pling",
  volume: 1.0,
  pitch: 1.0
});
```

Positional playback (attenuated by distance from the player):

```js
pjb.audio.play({
  sound: "minecraft:entity.player.levelup",
  x: 100, y: 64, z: 200,
  volume: 1.0,
  pitch: 1.0,
  max_distance: 16
});
```

| Field | Type | Default | Meaning |
|---|---|---|---|
| `sound` | string | required | Sound event identifier |
| `volume` | number | 1.0 | Clamped to at least 0 |
| `pitch` | number | 1.0 | Clamped to at least 0.01 |
| `x`, `y`, `z` | number | player position | Optional positional playback |
| `max_distance` | number | 16 | Distance attenuation range when positional |

The result includes the resolved `sound`, effective `volume`, `pitch`, and positional `distance`. Invalid/unknown identifiers return `INVALID_SOUND` or `SOUND_NOT_FOUND`.

`pjb.audio.stop(id)` stops sound playback. It requires `audio.stop`.

---

## PCM audio streams

Streams accept 16-bit PCM data supplied by the server. Start a stream, then send `audio_stream_chunk` custom data from the server or use the Python `session.audio.play_file` / `session.audio.play_generator` helpers.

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
|---|---|---|
| `start` | `audio.stream.start` | `{ stream_id?, sample_rate?, channels? }` |
| `stop` | `audio.stream.stop` | `{ stream_id }` |
| `setVolume` | `audio.stream.set_volume` | `{ stream_id, volume }` |
| `pause` | `audio.stream.pause` | `{ stream_id }` |
| `resume` | `audio.stream.resume` | `{ stream_id }` |

Defaults are 48,000 Hz, 2 channels, volume 1.0. Missing `stream_id` on start creates a handle. Server-sent chunks are limited to 1,000,000 bytes each; larger chunks are dropped with a warning. The client handles `audio_stream_control` and `audio_stream_chunk` internally, so they are not delivered as ordinary custom events.

---

## Microphone capture

Start microphone capture on the player's client. Captured audio is sent to the server on the `microphone_control` and `microphone` channels.

```js
const mic = pjb.microphone.start({ stream_id: "mic1" });
pjb.microphone.setMute(true);
const state = pjb.microphone.getState();
// { running: true, muted: true, stream_id: "mic1", sample_rate: 16000, channels: 1 }
pjb.microphone.vad.set({ enabled: true, threshold: 0.02, min_speech_ms: 200 });
pjb.microphone.level.subscribe(level => { pjb.log(`level=${level}`); });
pjb.microphone.level.unsubscribe(levelHandler);
pjb.microphone.stop("mic1");
```

| Method | Capability | Arguments |
|---|---|---|
| `start` | `microphone.start` | `{ stream_id?, sample_rate?, channels?, chunk_size? }` |
| `stop` | `microphone.stop` | `{ stream_id }` |
| `setMute` | `microphone.set_mute` | `{ muted }` |
| `getState` | `microphone.get_state` | `{}` |
| `level.subscribe` | `microphone.level.subscribe` | `{ stream_id, interval_ms }` |
| `level.unsubscribe` | `microphone.level.unsubscribe` | `{ stream_id }` |
| `vad.set` | `microphone.vad.set` | `{ enabled, threshold, min_speech_ms }` |

Defaults: sample rate 16,000 Hz, 1 channel, chunk size 4096. `threshold` is an RMS level in `[0, 1]`; `min_speech_ms` is how long the level must stay above threshold before audio is sent.

Level reports and voice-activity events arrive as data messages on the `microphone.level` and `microphone_vad` channels; register a handler with `client.events.on_data` (server-side) or listen locally.

---

## Voice

A player hears another player's microphone with `pjb.voice.subscribe`. The speaker's client sends mic chunks to the server, which relays them to listeners. Each listener's client plays them on the stream `voice:<speaker>`.

```js
const handler = frame => { /* frame is PCM audio data */ };
pjb.voice.subscribe(handler, { source_player: "Alice" });
pjb.voice.unsubscribe(handler, { source_player: "Alice" });
```

| Method | Capability | Arguments |
|---|---|---|
| `subscribe` | `voice.subscribe` | `{ source_player, stream_id?, sample_rate?, channels? }` |
| `unsubscribe` | `voice.unsubscribe` | `{ source_player, stream_id? }` |

The sample rate and channel count must match the speaker's `microphone.start`.

---

## Verification status

| Behavior | Status |
|---|---|
| Named/positional sound playback | Implemented |
| Stop all sounds | Implemented |
| PCM stream start/stop/volume/pause/resume | Implemented |
| Microphone capture, mute, levels, VAD | Implemented |
| Voice transmit/receive/mix | Implemented |

A meaningful manual check uses a real client and audio devices and records observable output; a `status: ok` response alone is not sufficient evidence.

### Manual checks

1. **Sound:** play a known valid sound at volume 1, confirm it is audible, then call stop and confirm all client sound stops.
2. **Stream:** start a short PCM stream from a known WAV, confirm audio is audible, pause/resume/change volume, stop, and confirm the stream ends without leaving the client stuck.
3. **Microphone/voice:** confirm capture starts, levels are emitted, VAD filters non-speech, and voice frames are relayed between clients.
