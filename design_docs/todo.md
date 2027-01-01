# PyJavaBridge Implementation Roadmap

This file turns [MISSING_API.txt](MISSING_API.txt) into an ordered implementation plan. The missing-API inventory describes what is absent; this roadmap describes what to build first, the dependencies between features, and how to verify completion.

Priorities are dependency/importance tiers, not release dates. A feature is complete only when its public Python API, Java implementation, typing, documentation, and behavioral tests agree. Reflection is an escape hatch, not a substitute for a typed API.

## Working rules

- Keep the normal Python surface ergonomic: properties, typed wrappers, decorators, and from bridge import * for common APIs.
- Keep Bukkit/Paper types and reflection details behind the Java implementation.
- Build shared primitives once (keys, typed values, components, handles, lifecycle ownership) instead of duplicating them in each feature.
- Prefer small, composable APIs over one large wrapper that exposes every backend method.
- Add behavior tests through the public Python API. Method existence or a successful generic bridge response is not functional coverage.
- Update MISSING_API.txt when scope changes, and update this roadmap when an item is implemented or reprioritized.

## P0 — Foundations and core developer workflows

These unblock multiple API groups and should be implemented before broad surface-area expansion.

### 1. Public API structure and typing

- [x] Audit bridge exports and define a curated root __all__ for from bridge import *.
- [x] Standardize specialist imports and the `bridge.extensions` namespace; use relative imports for internal cross-extension dependencies and keep exports/stubs synchronized.
- [x] Expose no-argument persistent-data getters as Python properties while retaining compatibility methods; keep the stub and docs synchronized.
- [x] Add optional `EventFields` and `CommandFields` TypedDicts, a structural `CommandContext` protocol, and parameter-preserving command decorator typing.
- [x] Expose the command handler's dynamic `.tab_complete` decorator in the type stub while preserving command argument signatures, and type `@preserve` as a generic value factory.
- [x] Add structured TypedDicts for world-border settings, block snapshots, batch-spawn inputs, block ray-trace results, merchant recipes, and firework effect data; specialize related wrapper and stub annotations.
- [x] Add generic `Event[Payload]` typing and specific payload maps for player movement/interactions, entity damage/targeting, and inventory clicks.
- [x] Make known optional event attributes return `None` when absent from the payload; align direct event attribute annotations and add regression coverage.
- [ ] Complete public annotations and __init__.pyi stubs, including event-specific payloads, remaining callbacks, and remaining generic containers.
- [x] Define `NamespacedKey` as an immutable, validated Python value type with bridge serialization and typed Player/Block PDC inputs.
- [x] Add generic `PDCType[T]` descriptors and typed scalar get/set/has methods for Player and Block PDCs (`BYTE`, `SHORT`, `INTEGER`, `LONG`, `FLOAT`, `DOUBLE`, `STRING`).
- [x] Add primitive `BYTE_ARRAY`, `INTEGER_ARRAY`, and `LONG_ARRAY` PDC types with Python `list[int]` conversion.
- [ ] Add custom PDC types; define Adventure components and profiles as shared first-class types.
- [x] Add nested-container and container-array PDC types with typed Python values.
- [ ] Keep reflection-only functionality out of the supported API until a stable PJB abstraction exists.

**Acceptance:** common scripts need few imports; editor completion and strict type checking describe the actual runtime API; no public wrapper requires callers to know Bukkit class names.

### 2. Plugin lifecycle, services, and plugin messaging

- [x] Add typed plugin lookup/listing and plugin metadata (name, version, description, data folder, enabled state).
- [x] Add controlled plugin enable/disable operations with clear failure reporting.
- [ ] Add ServicesManager registration, lookup, priority, and unregister APIs.
- [ ] Add incoming/outgoing plugin channel registration and listener callbacks.
- [ ] Add player/world plugin-message sending.
- [ ] Add plugin-owned resource/configuration helpers, including bundled resources and YAML configuration.

**Dependencies:** public key/type primitives and script-owned registration cleanup.

**Acceptance:** registration is owned by the registering script/plugin; unload removes PJB-managed listeners, channels, and services; tests cover duplicate registration, missing providers, and cleanup.

### 3. Events and commands

#### Events

- [x] Generate the CLI event catalogue from concrete Bukkit/Paper Event classes with a static HandlerList; cover the supported Paper API packages and test catalogue completeness.
- [x] Add subscription by explicit event type name, in addition to function-name discovery.
- [x] Support third-party plugin events and custom event classes through explicit fully qualified event type names.
- [x] Add `ignore_cancelled` subscription behavior (defaults to receiving cancelled events).
- [ ] Replace catch-all payloads with event-specific Python classes and precise annotations.
- [ ] Expand event-specific enums, mutation methods, and supported return-value overrides.
- [ ] Add a generalized, typed event mutation model where multiple events share the same operation.

#### Commands

- [x] Add command aliases through `@command(aliases=[...])`.
- [x] Extend the command decorator with docstring/explicit descriptions, usage, permission, aliases, and tab-completion metadata.
- [x] Infer command names, argument types, and defaults from function signatures and annotations.
- [ ] Infer command return behavior from annotations.
- [ ] Expose rich typed command argument objects.
- [x] Coerce annotated primitive, optional/union, and enum arguments; report invalid and duplicate arguments clearly.
- [ ] Add a native Paper Commands / BasicCommand integration.
- [ ] Design a separate ergonomic Brigadier API: literal/argument nodes, nested trees, requirements, suggestions, redirects, forks, and execution context. Keep the simple @command API as the common path.

**Acceptance:** tests exercise registration, dispatch, cancellation, argument parsing, aliases, permissions, errors, and unregister through real Paper events/commands.

### 4. Script-owned lifecycle and task management

- [ ] Track every PJB-managed event handler, command, subscription, service, channel, and scheduled callback by owning script.
- [ ] Remove owned registrations on unload and on failed load, without undoing unrelated external side effects.
- [ ] Make reload an unload followed by fresh execution; a failed reload remains unloaded.
- [x] Add explicit handles and cancellation for scheduled tasks (`ScheduledTask` from `@task` and `@on_tick`).
- [x] Keep server_boot tied to server startup, not individual script reloads.
- [ ] Add lifecycle regression tests for load, failure, unload, reload, and repeated registration.

**Acceptance:** no PJB-owned callback remains active after its owner unloads; external changes made by user code are not silently rolled back.

### 5. Correct state, events, and bridge execution semantics

- [ ] Inventory public state properties and document their source, mutation paths, and freshness requirements.
- [ ] Implement a coherent Python-side state mirror with authoritative update/invalidation.
- [ ] Apply state updates before dispatching the event that describes the change.
- [ ] Ensure getters synchronously resolve absent/dirty values; nested properties and collection members cannot silently expose stale data.
- [ ] Define immutable snapshots versus live PJB proxy objects.
- [ ] Add per-handler prefetch defaults, extension/removal APIs, and per-handler access statistics.
- [ ] Research access-count lifetime/decay and fetch-cost estimates; implement a budgeted prefetch planner.
- [ ] Preserve correct on-demand reads when a value was not prefetched.
- [ ] Add prefetch hit/miss/cost diagnostics.
- [x] Implement the global synchronous-event wait limit and per-handler override, including None to disable the timeout.
- [x] Ensure timeout stops server-thread waiting but does not cancel the Python handler; test late completion and late bridge operations.
- [x] Research event-burst and mixed sync/async dispatch behavior without silently dropping non-rate-limited events.

**Acceptance:** property reads are valid at access time; event handlers see the state described by their event; timeouts never imply Python cancellation; delivery is lossless unless a handler explicitly opts into rate limiting.

### 6. Tick lifecycle

- [ ] Research actual vanilla server-wide and per-dimension tick phases for supported versions using lifecycle code and profiler boundaries.
- [ ] Preserve server-wide versus nested per-dimension phase hierarchy.
- [ ] Define public PJB enum values with one-to-one coverage of real phases.
- [ ] Implement phase-aware scheduling without exposing Bukkit/Paper classes.
- [ ] Document and test phase ordering, repeat behavior, and version-specific changes.

**Acceptance:** every supported vanilla phase can be addressed without collapsing distinct phases into synthetic milestones.

## P1 — Complete the core Bukkit/Paper API

Implement these API groups on top of the shared types, lifecycle ownership, event model, and state semantics above. Within each group, start with common read/write operations and expand to specialized behavior.

### 7. Player identity and player management

- [x] Add OfflinePlayer lookup, online/played-time data, operator, whitelist, and ban state.
- [x] Add per-account operator state updates.
- [x] Add OfflinePlayer statistics.
- [x] Add OfflinePlayer read-only PDC access.
- [x] Add OfflinePlayer profile identity and completeness lookup.
- [x] Add PlayerProfile creation and identity/completeness lookup.
- [x] Add ProfileProperty values and PlayerProfile property management.
- [x] Add PlayerProfile identity modification.
- [x] Add PlayerProfile texture read/write APIs.
- [x] Add per-account whitelist state updates.
- [x] Add profile/IP ban lists, ban entries, temporary bans, expiry, lookup, and removal.
- [x] Add whitelist management.
- [x] Add per-player time and weather controls.
- [x] Add player health scaling controls.
- [x] Add per-player view and simulation distance controls.
- [x] Add spectator target control.
- [x] Add player-list ordering controls.
- [x] Add Paper Player cookie store/retrieve controls.
- [x] Add Paper Player resource-pack status and multiple-pack controls.
- [x] Add Paper Player client display settings and skin parts.
- [x] Add Paper Player current-input snapshot.
- [x] Add synchronous Player walk/fly speed readback properties.
- [x] Add synchronous Player gliding and swimming state properties.
- [x] Add Paper Player chat-color and text-filtering preferences.
- [x] Add Paper Player server-listing preference.
- [x] Add Paper Player idle-duration read/reset.
- [x] Add Paper custom chat completion controls.

### 8. Entity hierarchy and behavior

- [x] Expose synchronous base Entity on-ground state.
- [x] Expose synchronous Entity fall-distance reads with an async update operation.
- [x] Add Entity invulnerability read and async update operations.
- [x] Add Entity glowing-state read and async update operations.
- [x] Add Entity sound-suppression read and async update operations.
- [ ] Build typed wrappers for the Bukkit entity hierarchy (living entities, mobs, animals, ageable/tameable, damageable, projectiles, vehicles, hanging entities, explosives, and relevant subtypes).
- [ ] Complete LivingEntity: health/absorption, damage sources, potion effects, equipment/armor, invulnerability, no-damage ticks, leashes, and breeding.
- [ ] Complete Mob: AI/target controls, goals/behaviors, memory, and mob-specific settings.
- [ ] Expand projectile and vehicle APIs.
- [ ] Add complete entity attributes and modifier management.

**Acceptance:** subtype-specific methods are available only on appropriate typed wrappers; stale/removed handles fail predictably.

### 9. World, chunk, biome, and block APIs

- [x] Add Chunk persistent-data access and force-loaded state control.
- [x] Add synchronous Chunk inhabited-time reads and async updates.
- [x] Add synchronous Chunk entity listing.
- [x] Add synchronous World query for generated chunk state.
- [ ] Complete Chunk snapshots, plugin tickets, block entities, and remaining chunk state.
- [x] Add World biome lookup and modification by block coordinates.
- [x] Add synchronous WorldBorder containment query.
- [x] Add synchronous WorldInfo build-height and sea-level properties.
- [ ] Add biome-specific data.
- [ ] Add complete WorldBorder, WorldInfo, and world configuration wrappers.
- [ ] Expand structures and structure templates.
- [ ] Complete world/block ray-tracing options and advanced entity targeting/nearby queries.
- [ ] Add world-level plugin messaging.
- [ ] Add generic BlockState and TileState wrappers.
- [ ] Complete BlockData and typed block-data subtypes.
- [ ] Add specialized block states (containers, furnaces, brewing stands, dispensers, spawners, signs, banners, lecterns, beehives, command/structure blocks, and others).
- [ ] Complete container/inventory state manipulation, block PDC, metadata, and block interaction/state operations.

### 10. Items, inventories, and menus

- [ ] Complete the ItemMeta hierarchy (skulls, books, potions, banners, fireworks, maps, leather armor, compasses, bundles, crossbows, and other specialized metadata).
- [ ] Add modern Paper DataComponent types, typed get/set/remove/default operations, and item-specific component values.
- [ ] Complete item customization, attribute modifiers, enchantments, flags, item model, tooltip, consumable, and equippable components.
- [ ] Improve ItemStack serialization/deserialization.
- [ ] Add InventoryView and complete HumanEntity inventory APIs.
- [ ] Complete inventory types and custom InventoryHolder support.
- [ ] Add native Paper menu types and specialized anvil, smithing, merchant, and other views.
- [ ] Expand inventory click/context data and transaction handling.
- [ ] Add native Paper Dialog support.

### 11. Recipes and loot

- [ ] Add blasting, smoking, campfire, stonecutting, smithing, and trimming recipes.
- [ ] Add custom recipe choices/ingredients, discovery, lookup, iteration, and management.
- [ ] Wrap native Bukkit/Paper LootTable and LootContext.
- [ ] Add native loot generation and loot-table registration/modification.

### 12. Persistence and metadata

- [x] Add typed scalar and primitive-array PDC value access for BYTE, SHORT, INTEGER, LONG, FLOAT, DOUBLE, STRING, BYTE_ARRAY, INTEGER_ARRAY, and LONG_ARRAY.
- [ ] Add custom PDC types and PDC support for block states and offline players.
- [x] Add PDC support for entities, items, chunks, and worlds alongside players and blocks.
- [ ] Add Bukkit Metadatable, MetadataValue, and plugin-owned metadata.
- [x] Make NamespacedKey a first-class Python type.

### 13. Text, chat, and client-facing UI

- [ ] Add Adventure Component and serializer wrappers, including MiniMessage parsing.
- [ ] Add the complete Audience interface and rich component message sending.
- [ ] Add component-based titles, action bars, tab-list messages, and boss-bar viewer management.
- [ ] Add MapView, MapRenderer, MapCanvas, cursor, and decoration APIs.
- [ ] Complete player-list entry management.
- [ ] Keep existing TextComponent convenience helpers as wrappers over the native component model, not as its replacement.

### 14. Registries and data-driven content

- [ ] Add typed Paper Registry lookup and registry keys.
- [ ] Integrate Paper RegistryEvent, bootstrap/lifecycle registration, COMMANDS, TAGS, and DATAPACK_DISCOVERY.
- [ ] Add tag access and registry-backed values.
- [ ] Complete advancement and predicate management.
- [x] Implement the missing Java paths for register_worldgen() and register_tag(); ensure apply_all() applies them.
- [ ] Define runtime data-driven content registration and validation.

**Dependency:** Paper lifecycle/registry callbacks use a separate API from Bukkit Event/HandlerList subscriptions. Do not try to add them to the ordinary event catalogue.

### 15. Server administration and utilities

- [ ] Add permission definitions, attachments, defaults, recalculation, and effective-permission inspection.
- [ ] Add HelpMap/help topics and Conversation APIs.
- [ ] Complete Bukkit configuration APIs.
- [ ] Add native structure APIs and remaining server settings/management.
- [ ] Complete plugin-owned metadata and resource management not covered by the lifecycle work above.

## P2 — Specialized platform integration and measured performance work

### 16. Performance and bulk data

- [ ] Benchmark high-frequency property reads, event bursts, dependent request/response sequences, and representative payload sizes.
- [ ] Instrument Python execution, serialization, IPC, queue wait, server-thread dispatch, and Minecraft operation time separately.
- [ ] Record queue depth, handler latency, sync wait duration, timeout count, and events processed per tick.
- [ ] Reduce dispatch overhead without default rate limiting or event loss.
- [ ] Evaluate transport message grouping while still invoking every handler individually.
- [ ] Research whether current main-thread queue spinning improves chained calls; distinguish it from actual batching.
- [ ] Research bulk block/chunk data APIs (including palette-based representations) for workloads dominated by repeated property access.
- [ ] Evaluate which client features are better served by direct Python wrappers versus client-script workflows.
- [ ] Provide examples for custom server/client messages with developer-defined payload formats.

### 17. Advanced Minecraft integration

- [ ] Research generic inbound/outbound packet interception, packet modification/cancellation, packet injection, and per-player packet listeners.
- [ ] Evaluate Netty pipeline hooks and a ProtocolLib-like API.
- [ ] Research managed NMS instrumentation/hooks and native custom entity registration.
- [ ] Evaluate custom vanilla behavior hooks and virtual per-player world/entity state beyond current packet-based conveniences.

These features require dedicated Java-side integration, Netty hooks, ProtocolLib-like infrastructure, or server modifications. Keep them separate from the ordinary Bukkit/Paper wrapper work.

### 18. World generation and packaging

- [ ] Evaluate world-generation APIs using vanilla lifecycle constraints; prefer declarative or Java-side stages over Python callbacks in per-block/per-column hot paths.
- [ ] Decide whether .pjb bundles are useful; if so, specify their manifest and metadata.
- [ ] Consider semi-persistent client script data separately from registered scripts and cached resources; define update/unregister invalidation first.

Python callbacks for ChunkGenerator, BiomeProvider, BlockPopulator, and other extremely high-frequency generation hooks are not a target unless a benchmark demonstrates a viable execution model.

## Completion and verification checklist

For each feature group:

- [ ] Public Python wrapper and type stub are implemented.
- [ ] Java backend validates arguments and reports useful errors.
- [ ] Registration, ownership, cleanup, and failure behavior are defined.
- [ ] Documentation describes observable behavior and includes working examples.
- [ ] Unit tests cover conversion, validation, and edge cases.
- [ ] Paper integration tests verify real server state and side effects.
- [ ] The relevant entry in MISSING_API.txt is updated.

Global acceptance:

- [ ] Common APIs require minimal imports and no Bukkit/Paper knowledge.
- [ ] Public properties return valid current state synchronously.
- [ ] Event delivery is lossless unless a handler explicitly configures a rate limit.
- [ ] Synchronous-event timeout does not imply Python handler cancellation.
- [ ] Script unload removes PJB-managed work owned by that script.
- [ ] Every supported vanilla tick phase is represented in the PJB API.
- [ ] Optimizations preserve correctness, ordering, and lifecycle guarantees.
