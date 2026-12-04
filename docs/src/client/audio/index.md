---
title: Audio & Microphone
subtitle: Sounds, PCM streams, microphone capture, and voice chat
---

# Audio & Microphone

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

| Field | Type | Default | Meaning |
|---|---|---|---|
| `sound` | string | required | Sound event identifier |
| `volume` | number | 1.0 | Clamped to at least 0 |
| `pitch` | number | 1.0 | Clamped to at least 0.01 |
| `x`, `y`, `z` | number | player position | Optional positional playback |
| `max_distance` | number | 16 | Distance attenuation range when positional |

`pjb.audio.stop(id)` stops sound playback. Requires `audio.stop`.

---

## PCM Streams

Start a stream, then send `audio_stream_chunk` custom data from the server:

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

Defaults: 48,000 Hz, 2 channels, volume 1.0. Missing `stream_id` on start creates a handle. Server-sent chunks are limited to 1,000,000 bytes each.

---

## Microphone

Start microphone capture on the player's client:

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

Defaults: sample rate 16,000 Hz, 1 channel, chunk size 4096.

---

## Voice

A player hears another player's microphone with `pjb.voice.subscribe`:

```js
const handler = frame => { /* PCM audio data */ };
pjb.voice.subscribe(handler, { source_player: "Alice" });
pjb.voice.unsubscribe(handler, { source_player: "Alice" });
```

| Method | Capability | Arguments |
|---|---|---|
| `subscribe` | `voice.subscribe` | `{ source_player, stream_id?, sample_rate?, channels? }` |
| `unsubscribe` | `voice.unsubscribe` | `{ source_player, stream_id? }` |

The sample rate and channel count must match the speaker's `microphone.start`.
