---
title: Player
subtitle: Player API — extends Entity
---

# Player

`Player` extends `Entity` with player-specific functionality: health, hunger, experience, permissions, inventory, tab list, game mode, and more.

---

## Constructor

```python
Player(uuid: str | None = None, name: str | None = None)
```

Resolve a player by UUID or name. At least one must be provided. The player must be online.

- **Parameters:**
  - `uuid` (`str | None`) — The player's UUID.
  - `name` (`str | None`) — The player's name (case-insensitive lookup).

```python
p = Player(name="Steve")
p = Player(uuid="550e8400-e29b-41d4-a716-446655440000")
```

---

## Attributes

### name

- **Type:** `str`

The player's display name.

### uuid

- **Type:** `str`

The player's UUID.

### location

- **Type:** `Location`

Current player location.

### world

- **Type:** `World`

The world the player is in.

### health

- **Type:** `float`

Current health (0–20 by default, 0 = dead).

### food_level

- **Type:** `int`

Hunger level (0–20, 20 = full).

### game_mode

- **Type:** `GameMode`

Current game mode (e.g. `GameMode.SURVIVAL`, `GameMode.CREATIVE`).

### inventory

- **Type:** `Inventory`

The player's inventory (36 slots + armor + offhand).

### held_item

- **Type:** `Item`

The item currently in the player's main hand. Returns an `Item` proxy (may be air if the hand is empty).

### selected_slot

- **Type:** `int`

The player's currently selected hotbar slot (0–8).

```python
@event
async def player_item_held(e):
    slot = e.player.selected_slot
    e.player.send_message(f"Switched to slot {slot}")
```

### level

- **Type:** `int`
- **Settable:** `player.level = 5`

Player experience level (the green number).

### exp

- **Type:** `float`
- **Settable:** `player.exp = 0.5`

Experience progress within the current level (0.0 to 1.0).

### is_op

- **Type:** `bool`

Whether the player is a server operator.

### is_flying

- **Type:** `bool`
- **Settable:** `player.is_flying = True`

Whether the player is currently flying.

### is_gliding

- **Type:** `bool`

Whether the player is currently gliding with an elytra.

### is_swimming

- **Type:** `bool`

Whether the player is currently swimming.

### walk_speed

- **Type:** `float`

Current walking speed multiplier. Update it with `await player.set_walk_speed(speed)`.

### fly_speed

- **Type:** `float`

Current flying speed multiplier. Update it with `await player.set_fly_speed(speed)`.

### is_sneaking

- **Type:** `bool`
- **Settable:** `player.is_sneaking = True`

Whether the player is sneaking (shift held).

### is_sprinting

- **Type:** `bool`
- **Settable:** `player.is_sprinting = True`

Whether the player is sprinting.

### is_hand_raised

- **Type:** `bool`

Whether the player is currently using an item (holding right-click).

### hand_raised

- **Type:** `EquipmentSlot` `| None`

Which hand is currently being used (`EquipmentSlot.HAND` or `EquipmentSlot.OFF_HAND`). `None` if the player is not using an item.

### is_blocking

- **Type:** `bool`

Whether the player is actively blocking (for example with a shield).

### item_in_use

- **Type:** `Item` `| None`

The item currently being used by the player.

### item_in_use_ticks

- **Type:** `int`

How many ticks the current `item_in_use` has been used.

### is_sleeping

- **Type:** `bool`

Whether the player is currently sleeping in a bed.

### sleep_ticks

- **Type:** `int`

How long the player has been sleeping, in ticks.

### scoreboard

- **Type:** `Scoreboard`

The player's current scoreboard.

### permission_groups

- **Type:** `list[str]`

The player's permission groups. LuckPerms-aware — returns LuckPerms groups if available, otherwise falls back to the basic permission system.

### primary_group

- **Type:** `str | None`

The player's primary permission group (LuckPerms). `None` if LuckPerms is not installed.

### tab_list_header

- **Type:** `str`
- **Settable:** `player.tab_list_header = "§6My Server"`

The player's tab list header text.

### tab_list_footer

- **Type:** `str`
- **Settable:** `player.tab_list_footer = "§7play.example.com"`

The player's tab list footer text.

### tab_list_name

- **Type:** `str`
- **Settable:** `player.tab_list_name = "§c[Admin]§r Steve"`

The player's display name in the tab list.

### absorption

- **Type:** `float`
- **Settable:** `player.absorption = 4.0`

Absorption hearts amount (golden hearts).

### saturation

- **Type:** `float`
- **Settable:** `player.saturation = 5.0`

Food saturation level. Higher saturation prevents hunger drain.

### exhaustion

- **Type:** `float`
- **Settable:** `player.exhaustion = 0.0`

Food exhaustion level. When exhaustion exceeds 4.0, saturation decreases.

### attack_cooldown

- **Type:** `float`

Attack cooldown progress (0.0 to 1.0). Read-only.

### allow_flight

- **Type:** `bool`
- **Settable:** `player.allow_flight = True`

Whether the player is allowed to fly.

### locale

- **Type:** `str`

The player's client locale string (e.g. `"en_US"`).

### ping

- **Type:** `int`

The player's ping in milliseconds.

### client_brand

- **Type:** `str`

The player's client brand (e.g. `"vanilla"`, `"fabric"`).

### max_health

- **Type:** `float`
- **Settable:** `player.max_health = 40.0`

The player's maximum health. Default is 20.0 (10 hearts).

### bed_spawn_location

- **Type:** `Location` `| None`
- **Settable:** `player.bed_spawn_location = location`
- **Deletable:** `del player.bed_spawn_location`

The player's bed/respawn location. `None` if not set.

### compass_target

- **Type:** `Location`
- **Settable:** `player.compass_target = location`

The location the player's compass points to.

---

## Methods

### send_message

```python
player.send_message(message)
```

Send a chat message to the player.

- **Parameters:**
  - `message` (`str`) — The message. Supports `§` color codes.
- **Returns:** `Awaitable[None]`

```python
player.send_message("§aYou found a secret!")
```

### chat

```python
player.chat(message)
```

Make the player send a chat message (as if they typed it).

- **Parameters:**
  - `message` (`str`) — The message to send.
- **Returns:** `Awaitable[None]`

### kick

```python
player.kick(reason="")
```

Kick the player from the server.

- **Parameters:**
  - `reason` (`str`) — Kick reason shown to the player. Default empty.
- **Returns:** `Awaitable[None]`

```python
player.kick("§cYou have been banned!")
```

### teleport

```python
player.teleport(location)
```

Teleport the player. Inherited from `Entity`.

- **Parameters:**
  - `location` (`Location`) — Destination.
- **Returns:** `Awaitable[None]`

### give_exp

```python
player.give_exp(amount)
```

Give raw experience points to the player.

- **Parameters:**
  - `amount` (`int`) — XP points to add.
- **Returns:** `Awaitable[None]`

### set_exp

```python
player.exp = exp
```

Set the experience progress bar within the current level.

- **Parameters:**
  - `exp` (`float`) — Progress from 0.0 to 1.0.
- **Returns:** `Awaitable[None]`

### set_level

```python
player.level = level
```

Set the player's experience level.

- **Parameters:**
  - `level` (`int`) — The level number.
- **Returns:** `Awaitable[None]`

### health (setter)

```python
player.health = health
```

Set the player's health.

- **Parameters:**
  - `health` (`float`) — Health from 0.0 to 20.0 (default max).
- **Returns:** `Awaitable[None]`

### food_level (setter)

```python
player.food_level = level
```

Set the player's hunger level.

- **Parameters:**
  - `level` (`int`) — Food level from 0 to 20.
- **Returns:** `Awaitable[None]`

### game_mode (setter)

```python
player.game_mode = mode
```

Set the player's game mode.

- **Parameters:**
  - `mode` (`GameMode`) — The game mode.
- **Returns:** `Awaitable[None]`

```python
player.game_mode = GameMode.CREATIVE
```

### set_op

```python
player.set_op(value)
```

Set operator status.

- **Parameters:**
  - `value` (`bool`) — `True` for op, `False` to deop.
- **Returns:** `Awaitable[None]`

### set_flying

```python
player.is_flying = value
```

Set flying state. The player must be allowed to fly (creative mode or flight allowed).

- **Parameters:**
  - `value` (`bool`)
- **Returns:** `Awaitable[None]`

### set_sneaking

```python
player.is_sneaking = value
```

Force the sneaking state.

- **Parameters:**
  - `value` (`bool`)
- **Returns:** `Awaitable[None]`

### set_sprinting

```python
player.is_sprinting = value
```

Force the sprinting state.

- **Parameters:**
  - `value` (`bool`)
- **Returns:** `Awaitable[None]`

### set_walk_speed

```python
player.set_walk_speed(speed)
```

Set walking speed.

- **Parameters:**
  - `speed` (`float`) — Speed multiplier. Default is 0.2. Range: -1.0 to 1.0.
- **Returns:** `Awaitable[None]`

### set_fly_speed

```python
player.set_fly_speed(speed)
```

Set flying speed.

- **Parameters:**
  - `speed` (`float`) — Speed multiplier. Default is 0.1. Range: -1.0 to 1.0.
- **Returns:** `Awaitable[None]`

### Per-player time

`player.player_time` is the displayed time, `player.player_time_offset` is the
offset from the world time, and `player.is_player_time_relative` indicates
whether that offset is relative.

```python
await player.set_player_time(6000, relative=False)
await player.reset_player_time()
```

`set_player_time(time, relative=True)` controls only this player's time view;
resetting it follows the world time again.

### Per-player weather

`player.player_weather` is the player's weather override, or `None` when the
player follows world weather. Use `WeatherType.CLEAR` or
`WeatherType.DOWNFALL` (strings are also accepted):

```python
await player.set_player_weather(WeatherType.DOWNFALL)
await player.reset_player_weather()
```

### Health scaling

`player.health_scale` is the maximum health displayed to the player, and
`player.is_health_scaled` reports whether custom scaling is enabled.

```python
await player.set_health_scaled(True)
await player.set_health_scale(40.0)
await player.set_health_scaled(False)
```

Changing the display scale does not change the player's actual health.

### View and simulation distance

`player.client_view_distance` reports the distance requested by the client.
`player.view_distance` and `player.simulation_distance` report the current
server-side distances for this player. The server-side values can be changed
without changing the client-requested value:

```python
await player.set_view_distance(3)
await player.set_simulation_distance(2)
```

The server may cap these values according to its configured distances.

`player.is_allowing_server_listings` reports whether the client permits this
player to appear in server listings.
`player.is_chat_colors_enabled` and `player.is_text_filtering_enabled` report
the corresponding client preferences.
`player.chat_visibility`, `player.main_hand`, and
`player.particle_visibility` expose the client's display settings as
`ChatVisibility`, `MainHand`, and `ParticleVisibility` enum values.
`player.skin_parts` returns a snapshot with boolean `cape`, `jacket`,
`left_sleeve`, `right_sleeve`, `left_pants`, `right_pants`, and `hat` fields.

`player.current_input` is a synchronous snapshot of the client's movement
controls. It provides boolean `forward`, `backward`, `left`, `right`, `jump`,
`sneak`, and `sprint` fields:

```python
if player.current_input["jump"]:
    player.send_message("You are jumping")
```

### Spectator target

`player.spectator_target` is the entity currently followed by a spectator, or
`None`. Set or clear it while the player is in spectator mode:

```python
await player.set_spectator_target(target_entity)
await player.set_spectator_target(None)
```

### Player-list ordering

Read or set the player's ordering value in the server player list:

```python
order = player.player_list_order
await player.set_player_list_order(order + 1)
```

### Idle duration

`player.idle_duration_seconds` synchronously reports how many seconds have
passed since the player's last activity. Reset the measurement when needed:

```python
await player.reset_idle_duration()
idle_for = player.idle_duration_seconds
```

### Custom chat completions

Set, add, or remove custom suggestions shown to this player while typing chat.
Each suggestion is a string:

```python
await player.set_custom_chat_completions(["spawn", "home"])
await player.add_custom_chat_completions(["warp"])
await player.remove_custom_chat_completions(["home"])
```

Set an empty list to clear the custom suggestions:

```python
await player.set_custom_chat_completions([])
```

### scoreboard (setter)

```python
player.scoreboard = scoreboard
```

Set the player's active scoreboard.

- **Parameters:**
  - `scoreboard` (`Scoreboard`) — The scoreboard to display.
- **Returns:** `Awaitable[None]`

### hide_player

```python
player.hide_player(other)
```

Hide another player from this player.

- **Parameters:**
  - `other` (`Player`) — The player to hide.
- **Returns:** `Awaitable[None]`

### show_player

```python
player.show_player(other)
```

Show a previously hidden player to this player.

- **Parameters:**
  - `other` (`Player`) — The player to show.
- **Returns:** `Awaitable[None]`

### can_see

```python
visible = await player.can_see(other)
```

Check if this player can see another player.

- **Parameters:**
  - `other` (`Player`) — The player to check.
- **Returns:** `bool`

### open_book

```python
player.open_book(item)
```

Open a written book for the player.

- **Parameters:**
  - `item` (`Item`) — A written book item.
- **Returns:** `Awaitable[None]`

### send_block_change

```python
player.send_block_change(location, material)
```

Send a fake block change to the player (client-side only).

- **Parameters:**
  - `location` (`Location`) — The block location.
  - `material` (`str`) — The material to display.
- **Returns:** `Awaitable[None]`

### send_particle

```python
player.send_particle(particle, location, count=1, offset_x=0, offset_y=0, offset_z=0, extra=0)
```

Send a particle effect to the player.

- **Parameters:**
  - `particle` (`Particle` `| str`) — The particle type.
  - `location` (`Location`) — Where to spawn the particle.
  - `count` (`int`) — Number of particles. Default `1`.
  - `offset_x` (`float`) — Random offset on X axis.
  - `offset_y` (`float`) — Random offset on Y axis.
  - `offset_z` (`float`) — Random offset on Z axis.
  - `extra` (`float`) — Extra data (usually speed). Default `0`.
- **Returns:** `Awaitable[None]`

---

## Cooldowns

### get_cooldown

```python
ticks = await player.get_cooldown(material)
```

Get the remaining cooldown on a material (item type).

- **Parameters:**
  - `material` (`str`) — The material name.
- **Returns:** `Awaitable[int]` — Remaining ticks.

### set_cooldown

```python
player.set_cooldown(material, ticks)
```

Set a cooldown on a material.

- **Parameters:**
  - `material` (`str`) — The material name.
  - `ticks` (`int`) — Cooldown duration in ticks.
- **Returns:** `Awaitable[None]`

### has_cooldown

```python
result = await player.has_cooldown(material)
```

Check if a material has an active cooldown.

- **Parameters:**
  - `material` (`str`) — The material name.
- **Returns:** `Awaitable[bool]`

---

## Statistics

### get_statistic

```python
value = await player.get_statistic(stat, material_or_entity=None)
```

Get a player statistic value.

- **Parameters:**
  - `stat` (`str`) — The statistic name (e.g. `"PLAY_ONE_MINUTE"`, `"MINE_BLOCK"`).
  - `material_or_entity` (`str | None`) — Sub-type for material/entity statistics.
- **Returns:** `Awaitable[int]`

```python
playtime = await player.get_statistic("PLAY_ONE_MINUTE")
blocks_mined = await player.get_statistic("MINE_BLOCK", "DIAMOND_ORE")
```

### set_statistic

```python
player.set_statistic(stat, value, material_or_entity=None)
```

Set a player statistic value.

- **Parameters:**
  - `stat` (`str`) — The statistic name.
  - `value` (`int`) — The value to set.
  - `material_or_entity` (`str | None`) — Sub-type for material/entity statistics.
- **Returns:** `Awaitable[None]`

---

## Persistent Data Container (PDC)

Store custom data on the player that persists across server restarts.

### persistent_data

```python
data = player.persistent_data
```

Read all persistent data through this synchronous property.

- **Returns:** `dict`

The legacy `get_persistent_data()` method remains available; prefer `player.persistent_data`. The returned mapping uses canonical `namespace:key` strings as keys and string values.

### set_persistent_data

```python
player.set_persistent_data(key, value)
```

Set a persistent data key.

- **Parameters:**
  - `key` (`NamespacedKey | str`) — The data key. A plain string uses this plugin's namespace.
  - `value` (`str`) — The data value.
- **Returns:** `Awaitable[None]`

### remove_persistent_data

```python
await player.remove_persistent_data(key)
```

Remove a persistent data key.

- **Parameters:**
  - `key` (`NamespacedKey | str`) — The key to remove. A plain string uses this plugin's namespace.
- **Returns:** `Awaitable[None]`

### Typed persistent values

Use `PDCType` to choose an explicit Bukkit primitive storage type. `get_persistent_data_value()` and `has_persistent_data_value()` are synchronous; `set_persistent_data_value()` returns an awaitable:

```python
from bridge import NamespacedKey, PDCType

score_key = NamespacedKey("my_plugin", "score")
await player.set_persistent_data_value(score_key, PDCType.INTEGER, 42)
score = player.get_persistent_data_value(score_key, PDCType.INTEGER)
if player.has_persistent_data_value(score_key, PDCType.INTEGER):
    print(score)
```

Nested containers and container arrays are also supported. Container values
are maps whose keys are namespaced-key strings. Scalar values use inferred
primitive types; use `{"type": ..., "value": ...}` when a specific primitive
type is required.

```python
profile_key = NamespacedKey("my_plugin", "profile")

await player.set_persistent_data_value(profile_key, PDCType.TAG_CONTAINER, {
    "my_plugin:name": "Alex",
    "my_plugin:level": 12,
})

profile = player.get_persistent_data_value(profile_key, PDCType.TAG_CONTAINER)

await player.set_persistent_data_value(
    NamespacedKey("my_plugin", "profiles"),
    PDCType.TAG_CONTAINER_ARRAY,
    [{"my_plugin:name": "Alex"}, {"my_plugin:name": "Sam"}],
)
```

Supported types are `BYTE`, `SHORT`, `INTEGER`, `LONG`, `FLOAT`, `DOUBLE`, `STRING`, `BYTE_ARRAY`, `INTEGER_ARRAY`, `LONG_ARRAY`, `TAG_CONTAINER`, and `TAG_CONTAINER_ARRAY`. Primitive-array values use `list[int]`; integer entries are range-checked before writing. The `persistent_data` convenience mapping continues to expose string values only.

### has_persistent_data

```python
result = player.has_persistent_data(key)
```

Check if a persistent data key exists.

- **Parameters:**
  - `key` (`NamespacedKey | str`) — The key to check. A plain string uses this plugin's namespace.
- **Returns:** `Awaitable[bool]`

```python
from bridge import NamespacedKey

quest_stage = NamespacedKey("my_plugin", "quest_stage")
player.set_persistent_data(quest_stage, "3")
if player.has_persistent_data(quest_stage):
    stage = player.persistent_data[str(quest_stage)]
```

---

## Effects

### effects

```python
effects = player.effects
```

Get a list of the player's active potion effects.

- **Type:** `list[Effect]`

```python
for effect in player.effects:
    print(f"{effect.type}: amplifier {effect.amplifier}, {effect.duration} ticks left")
```

### add_effect

```python
player.add_effect(effect)
```

Apply a potion effect to the player.

- **Parameters:**
  - `effect` (`Effect`) — The effect to apply.
- **Returns:** `Awaitable[None]`

```python
player.add_effect(Effect(EffectType.SPEED, duration=200, amplifier=1))
```

### remove_effect

```python
player.remove_effect(effect_type)
```

Remove an active potion effect.

- **Parameters:**
  - `effect_type` (`EffectType`) — The effect type to remove.
- **Returns:** `Awaitable[None]`

---

## Sounds & UI

### play_sound

```python
player.play_sound(sound, volume=1.0, pitch=1.0)
```

Play a sound to the player at their location.

- **Parameters:**
  - `sound` (`Sound`) — The sound to play.
  - `volume` (`float`) — Volume. Default 1.0.
  - `pitch` (`float`) — Pitch. Default 1.0.
- **Returns:** `Awaitable[None]`

```python
player.play_sound(Sound.ENTITY_EXPERIENCE_ORB_PICKUP)
player.play_sound('block_note_block_bass', volume=0.5, pitch=2.0)
```

### set_resource_pack

```python
player.set_resource_pack(url, hash="", prompt=None, required=False)
```

Send a resource pack to the player.

- **Parameters:**
  - `url` (`str`) — URL of the resource pack.
  - `hash` (`str`) — SHA-1 hash of the pack as a hex string (optional but recommended).
  - `prompt` (`str | None`) — Custom prompt message shown to the player.
  - `required` (`bool`) — Whether the pack is required to stay on the server (default `False`).
- **Returns:** `Awaitable[None]`

```python
player.set_resource_pack(
    "https://example.com/pack.zip",
    hash="a1b2c3d4e5f60123456789abcdef0123456789ab",
    prompt="Download our custom textures!",
    required=True
)
```

`resource_pack_status` and `has_resource_pack` report the latest status and
pack state exposed by Paper. The status is a
`ResourcePackStatus` value or `None` before the client reports one.

Use a stable UUID to manage multiple packs. `add_resource_pack` requires a
40-character SHA-1 hex digest; `remove_resource_pack` removes one
identified pack, and `remove_resource_packs` removes all packs:

```python
pack_id = "66ae4e5e-c45b-4c79-8b78-65e6a10d2fd0"
await player.add_resource_pack(pack_id, "https://example.com/second.zip")
await player.remove_resource_pack(pack_id)
await player.remove_resource_packs()
```

### Player cookies

Use namespaced keys and bytes to store or retrieve client cookies. Retrieval is
asynchronous and returns `None` when the client has no value for that key.
It completes only after the client responds, so clients without cookie-request
support may leave the returned awaitable pending.

```python
key = NamespacedKey("my_plugin", "session")
await player.store_cookie(key, b"\x01\x02\xff")
cookie = await player.retrieve_cookie(key)
```

### send_action_bar

```python
player.send_action_bar(message)
```

Display a message in the action bar (above the hotbar).

- **Parameters:**
  - `message` (`str`) — The message. Supports `§` color codes.
- **Returns:** `Awaitable[None]`

### close_inventory

```python
await player.close_inventory()
```

Close the player's currently open inventory or GUI.

- **Returns:** `Awaitable[None]`

```python
await player.close_inventory()
```

### send_title

```python
player.send_title(title, subtitle="", fade_in=10, stay=70, fade_out=20)
```

Display a title and subtitle on the player's screen.

- **Parameters:**
  - `title` (`str`) — The main title text.
  - `subtitle` (`str`) — Subtitle text below the title.
  - `fade_in` (`int`) — Fade-in time in ticks. Default 10 (0.5s).
  - `stay` (`int`) — Display time in ticks. Default 70 (3.5s).
  - `fade_out` (`int`) — Fade-out time in ticks. Default 20 (1s).
- **Returns:** `Awaitable[None]`

```python
player.send_title("§6Victory!", "§eYou won the game", fade_in=5, stay=40, fade_out=10)
```

---

## Tab List

### set_tab_list_header

```python
player.tab_list_header = header
```

Set the header text shown above the player list in the tab screen.

- **Parameters:**
  - `header` (`str`) — Header text. Supports `§` color codes and `\n` for multiple lines.
- **Returns:** `Awaitable[None]`

### set_tab_list_footer

```python
player.tab_list_footer = footer
```

Set the footer text shown below the player list.

- **Parameters:**
  - `footer` (`str`) — Footer text.
- **Returns:** `Awaitable[None]`

### set_tab_list_header_footer

```python
player.set_tab_list_header_footer(header="", footer="")
```

Set both header and footer in a single call.

- **Parameters:**
  - `header` (`str`) — Header text.
  - `footer` (`str`) — Footer text.
- **Returns:** `Awaitable[None]`

### set_tab_list_name

```python
player.tab_list_name = name
```

Set the player's display name in the tab list.

- **Parameters:**
  - `name` (`str`) — Display name. Supports `§` color codes.
- **Returns:** `Awaitable[None]`

```python
player.tab_list_name = "§c[Admin]§r Steve"
```

---

## Permissions

### has_permission

```python
result = await player.has_permission(permission)
```

Check if the player has a permission node.

- **Parameters:**
  - `permission` (`str`) — The permission node (e.g. `"myplugin.use"`).
- **Returns:** `Awaitable[bool]`

### add_permission

```python
result = await player.add_permission(permission, value=True)
```

Add or set a permission on the player. LuckPerms-aware.

- **Parameters:**
  - `permission` (`str`) — The permission node.
  - `value` (`bool`) — `True` to grant, `False` to negate. Default `True`.
- **Returns:** `Awaitable[bool]`

### remove_permission

```python
result = await player.remove_permission(permission)
```

Remove a permission from the player. LuckPerms-aware.

- **Parameters:**
  - `permission` (`str`) — The permission node to remove.
- **Returns:** `Awaitable[bool]`

### has_group

```python
result = await player.has_group(group)
```

Check if the player belongs to a permission group. **LuckPerms only.**

- **Parameters:**
  - `group` (`str`) — The group name.
- **Returns:** `Awaitable[bool]`

### add_group

```python
result = await player.add_group(group)
```

Add the player to a permission group. **LuckPerms only.**

- **Parameters:**
  - `group` (`str`) — The group name.
- **Returns:** `Awaitable[bool]`

### remove_group

```python
result = await player.remove_group(group)
```

Remove the player from a permission group. **LuckPerms only.**

- **Parameters:**
  - `group` (`str`) — The group name.
- **Returns:** `Awaitable[bool]`

---

## Freeze & Vanish

Utility helpers for freezing and hiding players.

### freeze

```python
player.freeze()
```

Lock the player's position. The player is teleported back to their frozen location every tick until unfrozen. **Synchronous.**

### unfreeze

```python
player.unfreeze()
```

Release the player, allowing movement again. **Synchronous.**

### is_frozen

- **Type:** `bool`

Whether the player is currently frozen.

### vanish

```python
player.vanish()
```

Hide this player from all other players. **Synchronous.**

### unvanish

```python
player.unvanish()
```

Make the player visible again. **Synchronous.**

### is_vanished

- **Type:** `bool`

Whether the player is currently vanished.

---

## Extension Shortcuts

These properties require a default extension instance to be assigned on the `Player` class. They provide convenient syntax for accessing extension data.

### balance / deposit / withdraw

```python
Player._default_bank = my_bank  # Set once at startup

bal = player.balance
player.deposit(100)
player.withdraw(50)
```

Requires `Player._default_bank` to be set to a `Bank` instance.

### mana

```python
Player._default_mana_store = my_mana  # Set once at startup

current = player.mana
player.mana = 50
```

Requires `Player._default_mana_store` to be set to a `ManaStore` instance.

### xp / player_level

```python
Player._default_level_system = my_levels  # Set once at startup

xp = player.xp
lvl = player.player_level
```

Requires `Player._default_level_system` to be set to a `LevelSystem` instance.
