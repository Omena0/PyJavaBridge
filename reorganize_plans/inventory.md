# Public API inventory

Generated from `src/main/resources/python/bridge`. Lists public top-level classes and functions and their public methods. `async` marks coroutine methods. Decisions (keep / rename / remove) are made per section in `reorganize_plans/`.

Totals: 180 classes, 978 methods (56 async), across 51 modules.

## `__init__.py`
- function `print`
- function `fire_event`

## `api.py`
- function `print`
- function `script_send`
- function `on_script_message`
- function `get_scripts`
- function `raycast`

## `client_mod/audio.py`
- class `Audio`: `async play_file`, `async play_generator`, `async stop`, `async pause`, `async resume`, `async set_volume`

## `client_mod/capabilities.py`
- function `validate_capability`
- function `validate_capabilities`

## `client_mod/config.py`
- class `Defaults`: (no public methods)

## `client_mod/errors.py`
- class `ClientModError`: (no public methods)
- class `SessionUnavailableError`: (no public methods)
- class `ClientTimeoutError`: (no public methods)
- class `InvalidArgumentError`: (no public methods)
- class `CapabilityError`: (no public methods)
- class `PermissionDeniedError`: (no public methods)

## `client_mod/events.py`
- class `Event`: (no public methods)
- function `ensure_subscribed`
- function `subscribed_events`
- function `status_request_event`
- class `EventHub`: `on_data`, `on_permission_change`

## `client_mod/manager.py`
- class `ClientInfo`: (no public methods)
- class `ClientMod`: `session`, `describe`

## `client_mod/microphone.py`
- class `MicrophoneState`: (no public methods)
- class `Microphone`: `async start`, `async stop`, `async set_mute`, `async state`, `async subscribe_levels`, `async unsubscribe_levels`, `async configure_vad`

## `client_mod/motd.py`
- class `RichGradient`: `to_json`
- class `RichSpan`: `to_json`
- class `RichLine`: `to_json`
- class `RichMotdText`: `to_json`
- class `StatusResponse`: `to_json`

## `client_mod/permissions.py`
- class `Permissions`: `async request`, `async current`, `async is_granted`

## `client_mod/prefs.py`
- class `Prefs`: `async get`, `async set`

## `client_mod/registry.py`
- class `StatusRegistry`: `register_script`, `unregister_script`, `register_permissions`, `unregister_permissions`, `on_request`
- class `ScriptRegistry`: `register`
- class `ResourceRegistry`: `register`, `unregister`
- class `RequestDataRegistry`: `async set`, `async remove`

## `client_mod/session.py`
- class `ClientSession`: `player`, `async is_available`, `async call`, `async try_call`, `async send_data`, `async sync_scripts`

## `client_mod/transport.py`
- function `seconds_to_ms`
- function `as_object`
- function `call_sync`
- function `is_available`
- function `get_permissions`
- function `is_granted`
- function `set_permissions`
- function `command`
- function `send_data`
- function `sync_scripts`
- function `set_request_data`
- function `remove_request_data`

## `client_mod/types.py`
- class `Ok`: `is_ok`
- class `Err`: `is_ok`
- class `ClientTask`: (no public methods)
- function `as_mapping`
- function `as_sequence`
- function `task`

## `client_mod/ui.py`
- class `ConfirmResult`: (no public methods)
- class `Ui`: `async confirm`

## `client_mod/voice.py`
- class `Voice`: `async listen`, `async stop_listening`

## `client_mod/world.py`
- class `World`: `async raycast`, `async entities`, `async query_entities`, `async particles`, `async metrics`

## `connection.py`
- function `print`
- class `BridgeConnection`: `subscribe`, `register_command`, `on`, `off`, `call`, `call_fire_forget`, `call_sync`, `call_sync_raw`, `send_fire_forget`, `fire_event`, `wait`, `async flush`, `frame`, `atomic`, `send`, `completed_call`, `register_tab_complete`

## `decorators.py`
- function `print`
- function `event`
- function `task`
- function `command`
- function `preserve`

## `errors.py`
- class `BridgeError`: (no public methods)
- class `EntityGoneException`: (no public methods)
- class `ConnectionError`: (no public methods)
- class `TimeoutError`: (no public methods)
- class `AtomicAbortError`: (no public methods)
- class `PlayerOfflineException`: (no public methods)
- class `WorldNotLoadedException`: (no public methods)
- class `ChunkNotLoadedException`: (no public methods)
- class `InvalidLocationError`: (no public methods)
- class `InvalidMaterialError`: (no public methods)
- class `InvalidItemError`: (no public methods)
- class `MethodNotFoundError`: (no public methods)
- class `ClassNotFoundError`: (no public methods)
- class `AccessDeniedError`: (no public methods)
- class `InvalidEventError`: (no public methods)
- class `CommandRegistrationError`: (no public methods)
- class `ConfigError`: (no public methods)
- class `UnsupportedFormatError`: (no public methods)
- class `InvalidEnumError`: (no public methods)
- class `SlotOutOfRangeError`: (no public methods)
- class `PermissionError`: (no public methods)

## `extensions/ability.py`
- class `Ability`: `set_mana_store`, `on_use`, `can_use`, `last_used`, `remaining_cooldown`, `use`

## `extensions/bank.py`
- class `Bank`: `balance`, `deposit`, `withdraw`, `transfer`, `set_balance`, `on_transaction`, `get`

## `extensions/combat.py`
- class `CombatSystem`: `start`, `in_combat`, `in_combat_by_uuid`, `remaining`, `on_combat_log`

## `extensions/custom_item.py`
- class `CustomItem`: `give`, `get`, `all`

## `extensions/dialog.py`
- class `DialogEntry`: (no public methods)
- class `Dialog`: `start`, `stop`, `is_active`

## `extensions/dungeon.py`
- class `Exit`: `can_connect`, `parse`, `serialize`
- class `RoomTemplate`: `load`, `from_schematic`, `to_droom`, `transformed`
- class `PlacedRoom`: `aabb`, `center`, `on_enter`, `on_clear`, `mark_cleared`, `async paste`, `async restore`
- function `loot_pool`
- class `DungeonInstance`: `progress`, `is_complete`, `async paste_all`, `async complete`, `async destroy`, `start_tracking`
- class `Dungeon`: `reload_templates`, `templates`, `add_template`, `on_enter`, `on_complete`, `on_room_enter`, `on_room_clear`, `on_room_generate`, `reward`, `async create_instance`, `instances`

## `extensions/guild.py`
- class `Guild`: `leader_uuid`, `members`, `size`, `is_member`, `rank`, `join`, `leave`, `kick`, `promote`, `demote`, `transfer_leadership`, `disband`, `broadcast`, `on_join`, `on_leave`, `on_disband`, `load`, `of`, `get`

## `extensions/image_display.py`
- class `ImageDisplay`: `teleport`, `remove`, `update`

## `extensions/leaderboard.py`
- class `Leaderboard`: `start`, `stop`, `metric`

## `extensions/levels.py`
- class `LevelSystem`: `xp_for_level`, `level_from_xp`, `xp`, `level`, `add_xp`, `set_xp`, `set_level`, `xp_to_next`, `progress`, `on_level_up`

## `extensions/loot_table.py`
- class `LootEntry`: (no public methods)
- class `LootPool`: `add`, `entry`, `generate`, `generate_into`
- class `LootTable`: `add_pool`, `get_pool`, `remove_pool`, `pools`, `generate`, `generate_into`, `generate_stacked`

## `extensions/mana.py`
- class `ManaStore`: `max_mana`, `set_max_mana`, `regen_rate`, `set_regen_rate`, `consume`, `restore`, `start_regen`

## `extensions/mesh_display.py`
- class `MeshDisplay`: `update_geometry`, `remove`, `update`

## `extensions/npc.py`
- function `print`
- class `NPC`: `async spawn`, `entity`, `uuid`, `location`, `on_click`, `on_right_click`, `dialog`, `async move_to`, `async follow_path`, `stop_path`, `link_dialog`, `link_player`, `set_range`, `on_range_enter`, `on_range_exit`, `async remove`

## `extensions/party.py`
- class `Party`: `leader`, `members`, `member_uuids`, `size`, `is_member`, `is_leader`, `join`, `leave`, `kick`, `promote`, `disband`, `broadcast`, `on_join`, `on_leave`, `on_disband`, `of`

## `extensions/placeholder.py`
- class `PlaceholderRegistry`: `register`, `add`, `remove`, `has`, `names`, `resolve`, `resolve_many`

## `extensions/player_data.py`
- class `PlayerDataStore`: `get`, `set`, `delete`, `all_data`

## `extensions/quest.py`
- class `Quest`: `on_complete`, `progress_getter`, `status`, `progress`, `start_time`, `end_time`, `accept`, `start`, `complete`, `fail`, `end`, `show_bar`, `hide_bar`
- class `QuestTree`: `depth`, `current_depth`, `available`, `active`, `is_complete`, `all_quests`

## `extensions/region.py`
- class `Region`: `world`, `contains`, `is_inside`, `on_enter`, `on_exit`, `remove`

## `extensions/scheduler.py`
- class `ScheduledTask`: `cancelled`, `run_count`, `last_run`, `cancel`
- class `Scheduler`: `tasks`, `every`, `after`, `schedule`, `cancel`, `cancel_all`, `start`, `stop`

## `extensions/schematic.py`
- class `Marker`: `parse`, `serialize`
- class `Schematic`: `markers_by_type`, `load`, `save`, `transformed`
- class `PlacedSchematic`: `aabb`, `center`, `async paste`, `async restore`

## `extensions/shop.py`
- class `Shop`: `add_item`, `remove_item`, `on_purchase`, `items`, `open`, `close`

## `extensions/state_machine.py`
- class `State`: `on_enter`, `on_exit`, `on_tick`, `transition`
- class `StateMachine`: `add_state`, `get_state`, `initial_state`, `initial_state`, `current_state`, `attach`, `detach`, `async trigger`, `async force_state`, `start_ticking`, `stop_ticking`

## `extensions/tab_list.py`
- class `TabEntry`: (no public methods)
- class `TabGroup`: `add_entry`, `remove_entry`, `entries`
- class `TabList`: `header`, `header`, `footer`, `footer`, `create_group`, `get_group`, `remove_group`, `template`, `async apply`, `async apply_all`, `auto_update`

## `extensions/trade.py`
- class `TradeWindow`: `on_trade`, `open`, `close`

## `extensions/visual_effect.py`
- class `VisualEffect`: `step`, `add_step`, `async trigger`

## `helpers.py`
- function `print`
- class `ConsolePlayer`: `name`, `uuid`, `is_op`, `has_permission`, `send_message`, `play_sound`, `kick`
- class `Sidebar`: `show`, `title`, `title`
- class `Config`: `reload`, `save`, `get`, `get_int`, `get_float`, `get_bool`, `get_list`, `set`, `delete`, `data`, `path`
- class `State`: `load`, `save`, `get`, `keys`, `values`, `items`, `clear`, `update`, `data`, `path`
- class `Cooldown`: `check`, `remaining`, `reset`
- class `Hologram`: `append`, `teleport`, `remove`, `billboard`, `billboard`, `see_through`, `see_through`, `shadowed`, `shadowed`, `alignment`, `alignment`, `line_width`, `line_width`, `background`, `background`
- class `ActionBarDisplay`: (no public methods)
- class `BossBarDisplay`: `show`, `hide`, `text`, `text`, `color`, `color`, `style`, `style`, `value`, `value`, `max`, `max`, `progress`, `progress`, `visible`, `visible`, `link_cooldown`, `link_to`
- class `BlockDisplay`: `teleport`, `remove`, `billboard`, `billboard`
- class `ItemDisplay`: `teleport`, `remove`, `billboard`, `billboard`
- class `Menu`: `fill_border`, `open`, `title`, `rows`
- class `MenuItem`: (no public methods)
- class `Paginator`: `page_count`, `add_page`, `set_page_item`, `open`

## `types.py`
- class `RaycastResult`: (no public methods)
- class `EnumValue`: `from_name`
- class `BridgeCall`: (no public methods)
- function `async_task`
- class `BridgeMethod`: (no public methods)
- class `Material`: (no public methods)
- class `Biome`: (no public methods)
- class `EffectType`: (no public methods)
- class `AttributeType`: (no public methods)
- class `GameMode`: (no public methods)
- class `Sound`: (no public methods)
- class `Particle`: (no public methods)
- class `Difficulty`: (no public methods)
- class `DamageCause`: (no public methods)
- class `Enchantment`: `all`, `for_item`
- class `ItemFlag`: (no public methods)
- class `EquipmentSlot`: (no public methods)
- class `DyeColor`: (no public methods)
- class `SpawnReason`: (no public methods)
- class `EntityCategory`: (no public methods)
- class `EntityPose`: (no public methods)
- class `BlockFace`: (no public methods)
- class `TreeType`: (no public methods)
- class `WeatherType`: (no public methods)
- class `WorldType`: (no public methods)
- class `Action`: (no public methods)
- class `ChatColor`: (no public methods)
- class `EventPriority`: (no public methods)
- class `TeleportCause`: (no public methods)
- class `InventoryType`: (no public methods)
- class `Billboard`: (no public methods)
- class `BarFlag`: (no public methods)
- class `BarColor`: (no public methods)
- class `BarStyle`: (no public methods)
- class `EntityType`: (no public methods)

## `wrappers.py`
- function `print`
- class `ProxyBase`: (no public methods)
- class `Event`: `cancel`, `world`, `location`
- class `WorldTime`: `from_hours`, `hours`, `is_day`, `is_night`
- class `Server`: `broadcast`, `execute`, `players`, `worlds`, `world`, `scoreboard_manager`, `create_boss_bar`, `boss_bars`, `get_advancement`, `plugin_manager`, `scheduler`, `async after`, `frame`, `atomic`, `async flush`, `tps`, `mspt`, `last_tick_time`, `queue_len`, `name`, `version`, `motd`, `max_players`, `save_structure`, `load_structure`, `delete_structure`, `structures`, `create_world`, `unload_world`
- class `Entity`: `spawn`, `teleport`, `remove`, `velocity`, `velocity`, `is_dead`, `is_alive`, `is_valid`, `fire_ticks`, `fire_ticks`, `add_passenger`, `remove_passenger`, `passengers`, `custom_name`, `custom_name`, `custom_name`, `custom_name_visible`, `custom_name_visible`, `uuid`, `type`, `is_projectile`, `shooter`, `is_tamed`, `owner`, `owner_uuid`, `owner_name`, `source`, `location`, `yaw`, `pitch`, `look_direction`, `world`, `equipment`, `inventory`, `held_item`, `target`, `target`, `target`, `is_aware`, `is_aware`, `pathfind_to`, `stop_pathfinding`, `has_line_of_sight`, `look_at`, `goal_types`, `remove_goal`, `remove_all_goals`, `damage`, `add_tag`, `remove_tag`, `tags`, `is_tagged`, `gravity`, `gravity`, `glowing`, `glowing`, `invisible`, `invisible`, `invulnerable`, `invulnerable`, `silent`, `silent`, `persistent`, `persistent`, `collidable`, `collidable`, `portal_cooldown`, `portal_cooldown`, `max_fire_ticks`, `freeze_ticks`, `freeze_ticks`, `height`, `width`, `bounding_box`, `metadata`
- class `ArmorStand`: `small`, `small`, `visible`, `visible`, `arms`, `arms`, `base_plate`, `base_plate`, `marker`, `marker`, `head_pose`, `head_pose`, `body_pose`, `body_pose`, `left_arm_pose`, `left_arm_pose`, `right_arm_pose`, `right_arm_pose`, `left_leg_pose`, `left_leg_pose`, `right_leg_pose`, `right_leg_pose`
- class `Villager`: `profession`, `profession`, `villager_type`, `villager_type`, `villager_level`, `villager_level`, `villager_experience`, `villager_experience`, `recipes`, `recipes`, `recipe_count`, `add_recipe`, `clear_recipes`
- class `ItemFrame`: `item`, `item`, `item`, `rotation`, `rotation`, `fixed`, `fixed`, `item_drop_chance`, `item_drop_chance`
- class `FallingBlock`: `material`, `drop_item`, `drop_item`, `can_hurt_entities`, `can_hurt_entities`, `damage_per_block`, `damage_per_block`, `max_damage`, `max_damage`
- class `AreaEffectCloud`: `radius`, `radius`, `color`, `color`, `duration`, `duration`, `wait_time`, `wait_time`, `radius_on_use`, `radius_on_use`, `radius_per_tick`, `radius_per_tick`, `particle`, `particle`
- class `Player`: `send_message`, `chat`, `kick`, `teleport`, `give_exp`, `add_effect`, `remove_effect`, `effects`, `set_game_mode`, `scoreboard`, `set_scoreboard`, `has_permission`, `is_op`, `set_op`, `add_permission`, `remove_permission`, `permission_groups`, `primary_group`, `has_group`, `add_group`, `remove_group`, `play_sound`, `send_action_bar`, `close_inventory`, `send_title`, `tab_list_header`, `tab_list_header`, `tab_list_footer`, `tab_list_footer`, `set_tab_list_header_footer`, `tab_list_name`, `tab_list_name`, `set_health`, `set_food_level`, `level`, `level`, `exp`, `exp`, `is_flying`, `is_flying`, `is_sneaking`, `is_sneaking`, `is_sprinting`, `is_sprinting`, `is_hand_raised`, `hand_raised`, `is_blocking`, `item_in_use`, `item_in_use_ticks`, `is_sleeping`, `sleep_ticks`, `set_walk_speed`, `set_fly_speed`, `name`, `uuid`, `location`, `world`, `game_mode`, `health`, `food_level`, `set_resource_pack`, `inventory`, `held_item`, `selected_slot`, `freeze`, `unfreeze`, `is_frozen`, `vanish`, `unvanish`, `is_vanished`, `balance`, `deposit`, `withdraw`, `mana`, `mana`, `xp`, `player_level`, `absorption`, `absorption`, `saturation`, `saturation`, `exhaustion`, `exhaustion`, `attack_cooldown`, `allow_flight`, `allow_flight`, `locale`, `ping`, `client_brand`, `hide_player`, `show_player`, `can_see`, `open_book`, `send_block_change`, `send_particle`, `get_cooldown`, `set_cooldown`, `has_cooldown`, `get_statistic`, `set_statistic`, `max_health`, `max_health`, `bed_spawn_location`, `bed_spawn_location`, `bed_spawn_location`, `compass_target`, `compass_target`, `get_persistent_data`, `set_persistent_data`, `remove_persistent_data`, `has_persistent_data`
- class `World`: `block_at`, `spawn_entity`, `chunk_at`, `spawn`, `time`, `time`, `world_time`, `at_time`, `difficulty`, `difficulty`, `spawn_particle`, `play_sound`, `strike_lightning`, `strike_lightning_effect`, `spawn_location`, `spawn_location`, `full_time`, `full_time`, `has_storm`, `has_storm`, `is_thundering`, `is_thundering`, `weather_duration`, `weather_duration`, `thunder_duration`, `thunder_duration`, `players`, `entities`, `name`, `uuid`, `environment`, `set_block`, `fill`, `replace`, `fill_sphere`, `fill_cylinder`, `fill_line`, `particle_line`, `particle_sphere`, `particle_cube`, `particle_ring`, `spawn_at_player`, `spawn_projectile`, `spawn_with_nbt`, `create_explosion`, `entities_near`, `blocks_near`, `seed`, `pvp`, `pvp`, `get_game_rule`, `set_game_rule`, `game_rules`, `world_border`, `world_border`, `get_highest_block_at`, `generate_tree`, `get_nearby_entities`, `get_chunk_at_async`, `batch_spawn`, `ray_trace`, `find_entities`, `async async_fill`, `async async_replace`
- class `Firework`: `launch`
- class `FireworkEffect`: `colors`, `fade`, `flicker`, `trail`
- class `Effect`: `apply`, `type`, `duration`, `amplifier`, `ambient`, `particles`, `icon`, `with_duration`, `with_amplifier`
- class `Attribute`: `apply`, `attribute_type`, `value`, `base_value`, `base_value`
- class `Dimension`: `name`
- class `Location`: `x`, `y`, `z`, `yaw`, `pitch`, `world`, `add`, `clone`, `distance`, `distance_squared`, `normalize`, `midpoint`
- class `Block`: `create`, `break_naturally`, `set_type`, `is_solid`, `data`, `data`, `light_level`, `biome`, `biome`, `inventory`, `is_container`, `state_type`, `sign_lines`, `sign_lines`, `sign_back_lines`, `sign_back_lines`, `set_sign_line`, `set_sign_back_line`, `is_sign_glowing`, `is_sign_glowing`, `furnace_burn_time`, `furnace_burn_time`, `furnace_cook_time`, `furnace_cook_time`, `furnace_cook_time_total`, `x`, `y`, `z`, `location`, `type`, `world`, `hardness`, `blast_resistance`, `is_passable`, `is_liquid`, `get_drops`, `drops`, `get_persistent_data`, `set_persistent_data`, `remove_persistent_data`
- class `BlockSnapshot`: `capture`, `async restore`, `blocks`
- class `Chunk`: `x`, `z`, `world`, `load`, `unload`, `is_loaded`
- class `Inventory`: `open`, `add_item`, `remove_item`, `clear`, `close`, `first_empty`, `get_item`, `set_item`, `contains`, `size`, `contents`, `title`, `holder`, `viewers`, `type`
- class `Item`: `drop`, `give`, `type`, `amount`, `amount`, `name`, `name`, `set_name`, `lore`, `lore`, `set_lore`, `custom_model_data`, `custom_model_data`, `attributes`, `attributes`, `nbt`, `nbt`, `clone`, `is_similar`, `max_stack_size`, `durability`, `durability`, `max_durability`, `enchantments`, `add_enchantment`, `remove_enchantment`, `item_flags`, `item_flags`, `add_item_flags`, `remove_item_flags`, `is_unbreakable`, `is_unbreakable`
- class `ItemBuilder`: `amount`, `name`, `lore`, `add_lore`, `enchant`, `unbreakable`, `glow`, `custom_model_data`, `model`, `attributes`, `add_attribute`, `nbt`, `flag`, `build`, `from_item`
- class `BookBuilder`: `title`, `author`, `page`, `pages`, `build`
- class `Recipe`: `shaped`, `shapeless`, `furnace`, `remove`
- class `BossBar`: `create`, `add_player`, `remove_player`, `title`, `title`, `progress`, `progress`, `color`, `color`, `style`, `style`, `visible`, `visible`
- class `Scoreboard`: `create`, `register_objective`, `get_team`, `register_team`, `get_objective`, `objectives`, `teams`, `clear_slot`
- class `Team`: `create`, `add_entry`, `remove_entry`, `set_prefix`, `set_suffix`, `color`, `color`, `entries`
- class `Objective`: `create`, `set_display_name`, `get_score`, `name`, `criteria`, `display_slot`, `display_slot`
- class `Advancement`: `grant`, `revoke`, `key`
- class `AdvancementProgress`: `is_done`, `award_criteria`, `revoke_criteria`, `remaining_criteria`, `awarded_criteria`
- class `Potion`: `apply`, `type`, `level`
- class `Vector`: `x`, `y`, `z`
- class `ChatFacade`: `broadcast`
- class `TextComponent`: `text`, `bold`, `italic`, `underlined`, `strikethrough`, `obfuscated`, `color`, `gradient`, `click_url`, `click_command`, `click_suggest`, `click_copy`, `hover`, `newline`
- class `ReflectFacade`: `clazz`
- class `Datapack`: `register_model`, `register_advancement`, `register_predicate`, `register_worldgen`, `register_tag`, `register_registry_entry`, `register_damage_type`, `register_chat_type`, `apply_all`

