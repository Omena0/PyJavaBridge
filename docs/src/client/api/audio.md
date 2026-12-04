---
title: Client audio and voice
subtitle: Play sound, stream PCM, and capture microphone audio
---

# Client audio and voice

PJB separates one-shot sounds, continuous audio streams, and microphone
capture. Each has its own permission and resource controls.

| Feature | JavaScript wrapper | Typical capability |
| --- | --- | --- |
| One-shot sound | `pjb.audio.play()` / `pjb.audio.stop()` | `audio.play` |
| PCM playback | `pjb.audioStream.start()` and stream controls | `audio.stream.*` |
| Microphone | `pjb.microphone.start()` and `stop()` | `microphone.*` |
| Voice activity | `pjb.microphone.vad.set()` | `microphone.vad.set` |

Microphone capture shows an active state to the player and has an explicit
mute and stop control.

## One-shot audio

Use one-shot playback for a sound that begins and ends independently of a
stream:

~~~javascript
pjb.capabilities(["audio.play"]);

pjb.audio.play({
    sound: "minecraft:ui.button.click",
    volume: 1.0,
    pitch: 1.0
});
~~~

The sound identifier comes from the client's sound registry. Optional
position and maximum-distance arguments can be used for attenuated playback.
A script can't use a raw filesystem path to play arbitrary files from the
player's computer.

The one-shot `audio.stop` operation stops active one-shot sound playback. It
is not a substitute for stopping a PCM stream. Streaming resources have their
own stream IDs and stop method.

## Streaming audio

A stream is a sequence of PCM chunks identified by a stream ID. The stream
format includes sample rate, channel count, sample representation, and byte
order.

The interoperable target format is signed 16-bit little-endian PCM. Both sides
must agree on sample rate and channel count before audio is sent.

~~~javascript
pjb.capabilities([
    "audio.stream.start",
    "audio.stream.stop",
    "audio.stream.set_volume",
    "audio.stream.pause",
    "audio.stream.resume"
]);

const stream = pjb.audioStream.start({
    stream_id: "ambient",
    sample_rate: 48000,
    channels: 2
});

// The stream ID is used by subsequent controls.
pjb.audioStream.setVolume(stream.stream_id, 0.7);
pjb.audioStream.pause(stream.stream_id);
pjb.audioStream.resume(stream.stream_id);
pjb.audioStream.stop(stream.stream_id);
~~~

Do not send unbounded chunks. Stream queues must have bounded memory and a
defined backpressure policy. The API should expose when a stream cannot accept
more data instead of silently consuming unlimited memory.

## Sending audio from Python

The server-side audio helper accepts a file or a source of PCM chunks:

~~~python
session = client.session(player)

stream_id = await session.audio.play_file(
    "sounds/intro.ogg",
    sample_rate=48000,
    channels=2,
)

await session.audio.set_volume(stream_id, 0.6)
~~~

File decoding may use a server-side decoder such as FFmpeg. Decoder failures
must be returned as useful capability errors, and a stream must be stopped
even when decoding or transmission fails.

For generated audio, provide an iterable or asynchronous iterable that yields
PCM chunks. Do not block the Python event loop while a synchronous generator
produces data.

## Microphone capture

Microphone capture originates on the player's device. It is not a server-side
audio input and does not become available merely because a Python script calls
a method.

~~~javascript
pjb.capabilities([
    "microphone.start",
    "microphone.stop",
    "microphone.set_mute",
    "microphone.get_state"
]);

const capture = pjb.microphone.start({
    stream_id: "voice-input",
    sample_rate: 16000,
    channels: 1,
    chunk_size: 4096
});

const state = pjb.microphone.getState();
~~~

The player must explicitly grant microphone access. The client should show
when capture is active and provide a reliable mute and stop action.

Muted capture does not transmit audio data. Muting is different from closing
the input device: the script can preserve the stream configuration while
discarding captured samples.

## Microphone state and levels

A script can read whether a microphone stream is active and whether it is
muted. It can also subscribe to level measurements:

~~~javascript
pjb.capabilities([
    "microphone.get_state",
    "microphone.level.subscribe",
    "microphone.level.unsubscribe"
]);

pjb.microphone.level.subscribe({
    stream_id: capture.stream_id,
    interval_ms: 250
});

pjb.on("microphone.level", event => {
    updateVoiceMeter(event.level);
});
~~~

A level report is a measurement, not a recording. Subscribe only while the UI
needs it, choose a reasonable interval, and unsubscribe during cleanup.

## Voice activity detection

Voice activity detection can suppress silence from an outgoing stream.

~~~javascript
pjb.capabilities(["microphone.vad.set"]);

pjb.microphone.vad.set({
    enabled: true,
    threshold: 0.02,
    min_speech_ms: 200
});
~~~

The threshold and minimum speech duration describe how local input is
classified. They do not guarantee accurate speech recognition, and they
should not be presented as proof that a person spoke.

## Voice relay

A voice feature typically has a speaker and one or more listeners.

~~~python
speaker = client.session(speaker_player)
listener = client.session(listener_player)

await speaker.microphone.start(
    sample_rate=16000,
    channels=1,
)

stream_id = await listener.voice.listen(
    speaker_player.name,
    sample_rate=16000,
    channels=1,
)
~~~

The speaker's client captures audio and sends chunks to the server. The server
applies its own routing policy and relays the chunks only to authorized
listeners. The listener's client plays the stream locally.

The server should not assume that a client-side subscription is sufficient
authorization to hear another player's microphone. Voice routing policy,
speaker consent, listener membership, and moderation controls belong to the
server feature.

## Resource ownership and cleanup

Audio resources belong to the script or session that created them. Stop
streams when a source ends, a listener leaves, a user mutes, or the feature
closes.

Microphone capture stops when the script stops or fails, the client
disconnects, or its permission is revoked. A voice listener must unsubscribe and close its local
playback stream when it no longer has a route to the speaker.

A stream can't continue after the server-side feature removes its
authorization.

## Errors and platform limitations

Audio devices may be unavailable or busy. Sample formats may not be supported
by the current system. Decoders can fail, and network delay can interrupt
delivery.

Keep these conditions distinct from permission denial. Report a stable
error code, clean up partial resources, and let unrelated client features
continue running.

## Privacy and consent

Microphone access is more sensitive than ordinary playback. Explain why the
feature needs it, whether audio is sent to the server, who can receive it, and
how to stop it.

Do not request microphone permission as part of a generic "client features"
bundle. A player should be able to use a HUD or map without granting audio
capture.
