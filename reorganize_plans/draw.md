# Section: draw

Status: Deferred.

- Java capabilities exist: `draw.2d.rect`, `draw.2d.circle`, `draw.2d.line`, `draw.2d.text`, `draw.2d.image.*`, `draw.2d.update`, `draw.2d.remove`, `draw.3d.*`.
- Needed: a typed handle per drawn object (`Rect`, `Text`, `Image`) with update/remove, and typed arguments for colours and positions.
- Blocked on: confirming each capability's argument and result schema in the Java source (`client_mod/src/main/java/capabilities/`).

Until then, use `session.call("draw.2d.rect", {...})`.
