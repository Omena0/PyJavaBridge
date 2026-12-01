# Section: audio

Status: Done, without a stream handle object.

- `session.audio.play_file(path, *, stream_id, sample_rate, channels, chunk_size, stop_when_done)`: decodes with ffmpeg; raises `CapabilityError` with `NO_FFMPEG` or `FFMPEG_START_FAILED`.
- `session.audio.play_generator(source, ...)`: accepts an async or sync iterable of bytes, or a callable returning one. Sync sources run on a worker thread.
- `pause`, `resume`, `set_volume`, `stop` take the stream id.

Next: an `AudioStream` handle so callers do not pass stream ids around.

Files: `audio.py`.
