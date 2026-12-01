## Current test inventory

**Paper + Mineflayer: 71/71 passed** in about 75 seconds, using one Paper server and real Python fixtures through PyJavaBridge. Assertions use Mineflayer state/packets, received chat, server config files, or persisted data.

| Test file | Behaviors asserted |
|---|---|
| `functional_commands.test.mjs` (5) | Typed/default command arguments; invalid numeric argument rejected without running the body; user `print()` doesn’t corrupt IPC; handler exception recovery; non-op permission denial has no world side effect, while an op’s command changes the block. |
| `functional_containers.test.mjs` (2) | Python inserts emeralds into a real chest; Mineflayer withdraws some; Python reads the remaining amount; Python clear leaves the real chest empty. |
| `functional_entities_effects.test.mjs` (5) | Entity spawn, teleport, removal; removed handle raises `EntityGoneException`; runtime still works afterward; custom name/visibility appear in Mineflayer metadata; potion effect apply/list/remove is visible to the client. |
| `functional_events.test.mjs` (5) | Real join, chat, and block-break events; handlers in separate scripts; a throwing handler doesn’t stop another; unregister stops firing and re-register restores it. |
| `functional_extensions_display.test.mjs` (5) | Image/mesh display entities spawn and clean up; leaderboard lifecycle; schematic paste/restore matches exact block state; dialog branches based on real chat input. |
| `functional_extensions_dungeon.test.mjs` (1) | Loads a `.droom`, pastes a room, verifies its actual blocks, and confirms completion after clearing. |
| `functional_extensions_gameplay.test.mjs` (9) | Mana limits; ability cooldown/cost; combat expiry after a real attack; tab-list updates; synthetic menu contents; GUI shop purchase/debit/item delivery; trade offer updates and cancel; dual-confirm trade settlement and persisted balance transfer; ordered visual-effect callbacks. |
| `functional_extensions_state.test.mjs` (8) | Placeholder resolve/remove; scheduler timing/cancel; state-machine transitions/callback order; bank, levels, and player-data persistence; party/guild membership and broadcasts to two players. |
| `functional_extensions_world.test.mjs` (5) | Custom item registration/give; NPC spawn/remove; region enter/exit from movement; quest lifecycle/callback; loot bounds and insertion into storage, not armor slots. |
| `functional_furnaces.test.mjs` (1) | Python writes furnace inventory plus burn/cook timers; Mineflayer verifies the contents and replicated timer property packets. It **does not claim to test Paper’s smelting recipes**. |
| `functional_items_inventory.test.mjs` (4) | 70 items split into 64+6 stacks; full 36-slot storage returns overflow without mutation; name/lore/enchantment/unbreakable metadata; negative slot rejection and runtime recovery. |
| `functional_persistence.test.mjs` (4) | Config nested values/defaults/deletion and saved JSON; State save/reload; cooldown allow/deny/expiry/reset. |
| `functional_player.test.mjs` (5) | Inventory insertion and client-side drop/readback; actual received message; teleport coordinates; health/food state. |
| `functional_raycast.test.mjs` (1) | Exact ray hit block/coordinates/distance and `None` on a clear miss; Mineflayer independently verifies the target block and unchanged world. |
| `functional_scoreboard.test.mjs` (1) | Sidebar title, raw score/update packets, team membership/prefix, and objective/team cleanup. |
| `functional_server.test.mjs` (1) | Version/MOTD/max players/worlds/online players against real server config and connected bots; broadcast received by both real players. |
| `functional_signs.test.mjs` (1) | Front/back sign text including Unicode, verified in Mineflayer’s block-entity NBT. |
| `functional_world.test.mjs` (4) | `set_block`, `Block.set_type`, `fill`, and `replace`; exact blocks, untouched nonmatches, corners/interior via Mineflayer. |
| `lifecycle_regression.test.mjs` (1) | Deleting a script removes its commands, listeners, and permission attachments. |
| `security_regression.test.mjs` (3) | Test-only command gating, stale permission request rejection, and probe path traversal rejection. |

**Python runtime: 28/28 passed.** Tests cover protocol errors/cleanup, fire-and-forget calls, config isolation, `@preserve`, cooldown/menu lifecycle, exact public `Location`/`Vector` arithmetic, and enum normalization/comparison.

**Java tests passed earlier:** frame/protocol, bounded writer/backpressure, probe-path safety, client rate limiting, and client draw-handler state. The draw tests assert stored geometry/update/removal and permission denial through the production registry, but they do **not** verify framebuffer pixels.

## Coverage gaps and qualifications

- This is a useful functional baseline, not complete API coverage. Many block states/snapshots/chunks, offline-player behavior, entity subtypes/attributes, books/advancements/recipes/fireworks, boss bars/action bars, and error/cleanup boundaries remain untested. The full 27-extension inventory is not covered yet; trade insufficient-funds/refund paths remain untested.
- Scoreboard tests verify packets and team membership, not visual sidebar rendering. Client rendering still lacks framebuffer position/dimension/color assertions. The 63-capability Fabric matrix is permission denial/grant coverage, not functional coverage of all capabilities.
- Hardware audio/microphone/voice procedures are documented but not validated.
- The latest 71-test run passed. The latest changes to the trade/furnace tests and inventory report are **currently uncommitted and unpushed**; those are the files I’m working on now. No JDK was downloaded after your instruction.