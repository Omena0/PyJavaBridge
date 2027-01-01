# Functional test inventory

This file records observable behaviors, not an API-to-test percentage. A listed behavior is verified only when the named test has an independent assertion. The Paper/Mineflayer tier executes Python fixtures through the actual plugin runtime. State mutations are observed independently through Mineflayer, actual chat received by players, or persisted files.

## Paper + Mineflayer functional scenarios

The Node suite was run locally against Paper 1.21.11 with Mineflayer: **103 tests passed** in approximately 80 seconds, with one Paper server and no Fabric client. This verifies only the scenarios below.

- `functional_world.test.mjs`: `world.set_block`, `Block.set_type`, `world.fill`, `world.replace`, mapped `world.batch_spawn` entity specs, build heights and sea level, generated-chunk lookup, biome lookup/modification, chunk force-loading, inhabited-time updates, chunk entity lookup, and WorldBorder inside/outside containment after setting and restoring border settings; verifies world state via Mineflayer and wrapper readbacks.
- `functional_player.test.mjs`: real inventory insertion, client-side drop/readback, targeted inventory reset, player messaging, teleport coordinates, health/food updates, per-player time/weather overrides, health scaling, view/simulation distance controls, walk/fly speed readback, gliding/swimming state, client preferences (server listings, chat colors, text filtering, chat visibility, main hand, particles, skin parts), resource-pack state and lifecycle controls, cookie storage, live movement-input flags, spectator targeting, player-list order, custom chat completion set/add/remove, and idle-duration reset/readback; independently checks Mineflayer inventory, received chat, completion packets, position, and base health while the Paper wrapper verifies the added state readbacks.
- `functional_server.test.mjs`: server version, MOTD, max player count, online player names, loaded world names, `create_world` settings mapping with an existing world, OfflinePlayer UUID/name lookup, account state, operator and whitelist updates, whitelist membership/list/enforcement controls, profile and IP bans including expiry, entry lookup, listing, and pardon, profile creation/identity/property management, profile identity and texture mutation, typed PDC reads, statistic mutations, typed plugin listing/lookup/metadata, safe enable of the already-enabled bridge plugin, missing-plugin disable rejection, and broadcast to two real players; compares metadata to server.properties and player/message state to Mineflayer.
- `reload_regression.test.mjs`: commands, chat listeners, and `@on_tick` handlers keep working after per-script reload; commands and listeners after reload-all; `ScheduledTask` cancel and restart observed through live tick counts.
- `functional_scoreboard.test.mjs`: sidebar objective title, exact score packets and updates, team membership/prefix, and objective/team cleanup; checks Mineflayer's received scoreboard and team packets.
- `functional_raycast.test.mjs`: exact ray hit block/coordinates/distance and no-hit `None`; verifies target block independently through Mineflayer and ensures the ray operation leaves world state unchanged.
- `functional_containers.test.mjs`: chest inventory insert, Mineflayer withdrawal, Python inventory readback, and API clear; verifies the resulting container window and item counts.
- `functional_signs.test.mjs`: front/back sign lines including Unicode; verifies Mineflayer's actual block-entity NBT.
- `functional_furnaces.test.mjs`: writes ore/fuel slots and burn/cook timers through the public Python API; verifies inventory plus replicated timer properties through Mineflayer's furnace window. It does not claim to test Paper's smelting recipes.
- `functional_items_inventory.test.mjs`: verifies 70 items split into 64+6 stacks, full storage returns a 1-item overflow without mutation, `ItemBuilder` name/lore/enchantment/unbreakable metadata through Mineflayer components, and a negative slot rejection with runtime recovery.
- `functional_persistence.test.mjs`: `Config` nested values/defaults/deletion, `State` save/reload, cooldown allow/deny/expiry/reset, typed Player/Block PDC scalar and primitive-array round-trips, nested Player PDC container/array round-trips, World PDC round-trip/removal, wrong-type reads, invalid-value rejection, NamespacedKey namespaces, and string-only convenience access.
- `functional_commands.test.mjs`: registered commands with typed/default arguments, command-alias dispatch, invalid numeric input, user `print()` isolation from bridge IPC, callback exception recovery, and permission denial/allowance with a real block side effect.
- `functional_events.test.mjs`: real join/chat/block-break triggers, cancelled-event filtering versus default delivery, explicit event type registration, two independent scripts, exception isolation, unregister/re-register behavior; checks chat and server world state.
- `functional_entities_effects.test.mjs`: entity spawn/teleport/removal, on-ground, fall-distance, invulnerability, glowing, and silent state, custom name and visibility, stale-handle rejection after removal, and potion effect apply/list/remove; checks Mineflayer entity/effect metadata and runtime recovery.
- `functional_extensions_state.test.mjs`: placeholder resolution/removal; scheduler timing/cancellation; state-machine transitions/callback order; bank and level persistence; player data; party and guild operations with two real players, received broadcasts, and saved files.
- `functional_extensions_world.test.mjs`: custom item give, NPC spawn/removal, region enter/exit using real movement, quest lifecycle/callback, and loot insertion; checks real entities, inventory, chat, exact lifecycle values, and files where applicable.
- `functional_extensions_gameplay.test.mjs`: mana and ability limits/cooldown, combat tracking from a real attack and expiry, tab-list changes on the client, shop purchase through a real GUI with actual bank debit/item delivery, two-player trade offers/cancel/dual-confirm settlement, and ordered visual-effect callbacks.
- `functional_extensions_display.test.mjs`: image/mesh display entities and cleanup, leaderboard lifecycle, schematic paste/restore with block-state checks, and branching dialog driven by player chat.
- `functional_extensions_dungeon.test.mjs`: `.droom` load, generated room paste, completion after clear, and independently checked world blocks.
- `lifecycle_regression.test.mjs`: deleting a live script removes its command/listener/permission side effects.
- `security_regression.test.mjs`: test-only command gating, stale permission request rejection, and path traversal rejection.

## Client-side permission checks

The independent Fabric suite's capability matrix checks that every registered client capability is denied without permission and accepted when granted; revocation checks grant → invoke → revoke → denied. These are real permission-boundary tests, not proof that each capability's behavior is correct. Client-side functional behavior, including framebuffer pixel/color verification, is not yet established by this inventory.

## Java and Python runtime tests

- `./gradlew test`: Java frame/protocol behavior, bounded writer/backpressure, probe path safety, and client rate limiting.
- `PYTHONPATH=src/main/resources/python python3 -m unittest discover -s tests/python_runtime`: runtime protocol errors/cleanup, fire-and-forget awaitability, config isolation, `@preserve`, cooldown expiry, menu lifecycle, exact public `Location`/`Vector` arithmetic, enum-name normalization/comparison, public root/extension export parity, TypedDict and generic event payloads, `NamespacedKey` validation/serialization, scalar and array `PDCType` descriptors, and Player/Block typed-PDC wrapper routing.

These deterministic tests exercise implementation behavior but do not replace Paper state assertions. The current Paper integration suite also exercises typed PDC serialization, validation, namespace handling, and cleanup.

## Important unverified areas

Most public server APIs are not yet covered: broader block data/snapshots/chunks, container-full/stacking boundaries, entity subtypes/properties beyond custom names/stale handles, offline-player semantics, server permissions/game modes/effects beyond the tested calls, entity/fluid raycasts, boss bars/action bars, books/advancements/recipes/fireworks/reflection/datapacks, and many error/cleanup boundaries.

The extension inventory also remains incomplete: trade insufficient-funds/refund paths are not behavior-tested, and only a subset of each tested extension is exercised. The remaining client extension has no Paper-side functional coverage. Client-side framebuffer pixel/color verification is also unimplemented.

### Manual hardware checks (not automated)

Run these on a real Fabric client with the relevant capability granted and a real output/input device selected. Do not count these procedures as passing until an operator records the observed result.

1. **Audio output:** play a known short, valid audio source using the documented `audio.play` payload at volume 1; confirm the expected sound is audible, stop the same playback id, and confirm playback ends. Repeat with an invalid id/source and verify the client remains usable.
2. **Microphone:** start capture, speak a short phrase while observing microphone-level/VAD events in the subscribed client script, mute and confirm level/VAD activity stops, unmute, stop capture, and verify the input device is released. Repeat with no input device and record the expected error surfaced by the API.
3. **Voice:** connect two real clients, subscribe the listener, transmit a short phrase from the speaker, confirm it is audible at the listener, unsubscribe, and confirm a second phrase is not delivered. Repeat after reconnect to verify subscriptions do not leak across sessions.

The rejected Python `api_selftest.py` signature/invocation coverage system is removed. No coverage percentage is generated or claimed.
