# Section: world

Status: Done.

- `session.world.raycast(*, max_distance, include_fluids, timeout)`: result has `hit` (bool) and the hit details the client reports.
- `session.world.entities(query)` (`entities.list`) and `query_entities(query)` (`entities.query`).
- `session.world.particles(particle, *, at, velocity, count, spread, timeout)`.
- `session.world.metrics(*, timeout)`.

Results are `JsonObject` because the Java response schema is not typed on the Python side yet.

Files: `world.py`.
