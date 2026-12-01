# Section: textures

Status: Deferred.

- Java capabilities exist: `texture.atlas.create`, `texture.upload`, `texture.destroy`, and `animate.start`/`animate.stop`.
- Needed: a typed `Texture` handle (upload from bytes or a file, destroy), and an `Animation` handle (start, stop).
- Blocked on: confirming argument and result schemas in the Java source.

Until then, use `session.call` with the capability names.
