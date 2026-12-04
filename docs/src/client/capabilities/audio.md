---
title: Capabilities — Audio
subtitle: audio.*, microphone.*, voice.*, audio.stream.* reference
---

# Capabilities — Audio

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `audio.play` | `pjb.audio.play(opts)` | Play a registered sound |
| `audio.stop` | `pjb.audio.stop(id)` | Stop client sound playback |
| `audio.stream.start` | `pjb.audioStream.start(opts)` | Start a PCM audio stream |
| `audio.stream.stop` | `pjb.audioStream.stop(id)` | Stop a stream |
| `audio.stream.set_volume` | `pjb.audioStream.setVolume(id, v)` | Change stream volume |
| `audio.stream.pause` | `pjb.audioStream.pause(id)` | Pause a stream |
| `audio.stream.resume` | `pjb.audioStream.resume(id)` | Resume a stream |

```js
pjb.audio.play({
  sound: "minecraft:block.note_block.pling",
  volume: 1.0,
  pitch: 1.0
});
```

Microphone:

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `microphone.start` | `pjb.microphone.start(opts)` | Start microphone capture |
| `microphone.stop` | `pjb.microphone.stop(id)` | Stop capture |
| `microphone.set_mute` | `pjb.microphone.setMute(bool)` | Mute/unmute capture |
| `microphone.get_state` | `pjb.microphone.getState()` | Read capture state |
| `microphone.level.subscribe` | `pjb.microphone.level.subscribe(fn)` | Receive level events |
| `microphone.level.unsubscribe` | `pjb.microphone.level.unsubscribe(fn)` | Stop level events |
| `microphone.vad.set` | `pjb.microphone.vad.set(opts)` | Configure voice activity detection |

Voice:

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `voice.subscribe` | `pjb.voice.subscribe(fn)` | Receive voice frames |
| `voice.unsubscribe` | `pjb.voice.unsubscribe(fn)` | Stop voice frames |

See [Audio & Microphone](audio-microphone/index.md) for payloads and manual verification.
