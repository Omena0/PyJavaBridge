import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { getServer } from '../lib/server.mjs'
import {
  connectBot, runCase, closeBot, waitUntil, inventoryItems, position, delay,
} from '../lib/bot.mjs'

function countOf (bot, name) {
  return inventoryItems(bot)
    .filter(item => item.name === name)
    .reduce((sum, item) => sum + item.count, 0)
}

describe('Player operations (oracle: real bot state)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
    const before = inventoryItems(bot).map(item => [item.name, item.count]).sort()
    const cleared = await runCase(server, bot, 'player_reset_inventory', {})
    assert.deepEqual(cleared.before.map(item => [item.material.toLowerCase(), item.amount]).sort(), before)
    assert.deepEqual(cleared.after, [])
    await waitUntil(() => inventoryItems(bot).length === 0, { label: 'dedicated test inventory cleared' })
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('inventory.add_item puts the item in the real player inventory', async () => {
    const empty = await waitUntil(() => countOf(bot, 'emerald') === 0, {
      label: 'empty emerald slots',
    })
    assert.equal(empty, true)

    const r = await runCase(server, bot, 'player_give_item', {
      material: 'EMERALD', amount: 7, name: 'PJB Emerald',
    })

    const stack = await waitUntil(() => {
      const found = inventoryItems(bot).find(item => item.name === 'emerald')
      return found && found.count === 7 ? found : null
    }, { label: '7 emeralds in bot inventory' })

    assert.equal(stack.count, 7)
    const pythonEmerald = r.snapshot.find(item => item.material === 'EMERALD')
    assert.ok(pythonEmerald, 'Python API sees the emerald')
    assert.equal(pythonEmerald.amount, 7)
    const custom = (stack.components || []).find(c => c.type === 'custom_name')
    assert.ok(custom, 'custom name component present on the real item')
    assert.equal(custom.data.value, 'PJB Emerald')
  })

  test('a bot dropping the item is visible through the Python inventory API', async () => {
    const stack = inventoryItems(bot).find(item => item.name === 'emerald')
    assert.ok(stack, 'emerald stack exists before drop')
    await bot.tossStack(stack)

    await waitUntil(() => countOf(bot, 'emerald') === 0, { label: 'bot inventory empty' })
    const r = await runCase(server, bot, 'player_inventory', {})
    assert.equal(
      r.snapshot.filter(item => item.material === 'EMERALD').length,
      0,
      'Python sees the drop performed by the real client',
    )
  })

  test('send_message is actually received by the player', async () => {
    const token = `PJB-MSG-${Date.now()}`
    await runCase(server, bot, 'player_send_message', { token })
    assert.ok(bot.__chatHistory.includes(token), `bot received ${token}`)
  })

  test('teleport moves the real player to the requested coordinates', async () => {
    const r = await runCase(server, bot, 'player_teleport', { x: 20.5, y: -59, z: 20.5 })
    assert.ok(Math.abs(r.x - 20.5) < 0.01, `x=${r.x}`)
    assert.ok(Math.abs(r.y - (-59)) < 0.25, `y=${r.y}`)
    assert.ok(Math.abs(r.z - 20.5) < 0.01, `z=${r.z}`)
    const pos = await waitUntil(() => {
      const p = position(bot)
      return p && Math.abs(p.x - 20.5) < 0.75 ? p : null
    }, { label: 'bot teleported' })
    assert.ok(Math.abs(pos.z - 20.5) < 0.75)
  })

  test('set_health/set_food_level change real player state', async () => {
    await runCase(server, bot, 'player_health', { health: 7.5, food: 10 })
    const state = await waitUntil(() => {
      const ok = Math.abs((bot.health ?? -1) - 7.5) < 0.01 && bot.food === 10
      return ok ? { health: bot.health, food: bot.food } : null
    }, { label: 'health=7.5 food=10' })
    assert.equal(state.food, 10)

    const restored = await runCase(server, bot, 'player_health', { health: 20, food: 20 })
    assert.equal(restored.health, 20)
  })

  test('per-player time and weather can be changed and reset', async () => {
    const result = await runCase(server, bot, 'player_time_weather', {})

    assert.equal(result.time, 6000)
    assert.equal(result.time_offset, 6000)
    assert.equal(result.time_relative, false)
    assert.equal(result.weather, 'DOWNFALL')
  })

  test('health scaling changes the displayed maximum without changing base health', async () => {
    const result = await runCase(server, bot, 'player_health_scaling', {})

    assert.equal(result.scale, 40)
    assert.equal(result.scaled, true)
    assert.equal(bot.health, 20)
  })

  test('view and simulation distances are readable and configurable per player', async () => {
    const result = await runCase(server, bot, 'player_distances', {})

    assert.equal(result.view_distance, 3)
    assert.equal(result.simulation_distance, 2)
    assert.ok(result.client_view_distance > 0)
  })

  test('client settings expose booleans, enums, and skin-part state', async () => {
    const result = await runCase(server, bot, 'player_client_options', {})

    assert.equal(typeof result.allowing_server_listings, 'boolean')
    assert.equal(typeof result.chat_colors_enabled, 'boolean')
    assert.equal(typeof result.text_filtering_enabled, 'boolean')
    assert.ok(['FULL', 'SYSTEM', 'HIDDEN', 'UNKNOWN'].includes(result.chat_visibility))
    assert.ok(['LEFT', 'RIGHT'].includes(result.main_hand))
    assert.ok(['ALL', 'DECREASED', 'MINIMAL'].includes(result.particle_visibility))
    assert.deepEqual(Object.keys(result.skin_parts).sort(), [
      'cape', 'hat', 'jacket', 'left_pants', 'left_sleeve', 'right_pants', 'right_sleeve'
    ])
    assert.ok(Object.values(result.skin_parts).every(value => typeof value === 'boolean'))
    assert.equal(typeof result.has_resource_pack, 'boolean')
    assert.ok(result.resource_pack_status === null || [
      'SUCCESSFULLY_LOADED', 'DECLINED', 'FAILED_DOWNLOAD', 'ACCEPTED',
      'DOWNLOADED', 'INVALID_URL', 'FAILED_RELOAD', 'DISCARDED'
    ].includes(result.resource_pack_status))
  })

  test('resource-pack set/add/remove operations complete and clean up', async () => {
    const result = await runCase(server, bot, 'player_resource_pack_controls', {})
    assert.equal(result.completed, true)
    assert.equal(result.invalid_hash_rejected, true)
  })

  test('cookies are stored using Paper client cookie API', async () => {
    const result = await runCase(server, bot, 'player_cookie', {})
    assert.equal(result.stored, true)
  })

  test('current input reports movement controls pressed by the client', async () => {
    bot.setControlState('sneak', true)
    try {
      await delay(100)
      const currentInput = await runCase(server, bot, 'player_current_input', {})
      assert.equal(currentInput.sneak, true)
      for (const key of ['forward', 'backward', 'left', 'right', 'jump', 'sprint']) {
        assert.equal(typeof currentInput[key], 'boolean', `${key} input is boolean`)
      }
    } finally {
      bot.setControlState('sneak', false)
    }
  })

  test('walk and flight speed properties report current player values', async () => {
    const result = await runCase(server, bot, 'player_movement_speeds', {})
    assert.ok(Number.isFinite(result.walk_speed))
    assert.ok(Number.isFinite(result.fly_speed))
    assert.ok(result.walk_speed >= -1 && result.walk_speed <= 1)
    assert.ok(result.fly_speed >= -1 && result.fly_speed <= 1)
    assert.equal(typeof result.is_gliding, 'boolean')
    assert.equal(typeof result.is_swimming, 'boolean')
  })

  test('spectator target follows an entity and restores the original game mode', async () => {
    const result = await runCase(server, bot, 'player_spectator_target', {})

    assert.ok(result.target_uuid)
    assert.equal(result.target_uuid, result.expected_uuid)
    assert.equal(result.restored_mode, result.original_mode)
  })

  test('player-list order can be changed and read back', async () => {
    const result = await runCase(server, bot, 'player_list_order', {})

    assert.equal(result.order, 42)
  })

  test('custom chat completions reach the client with set, add, and remove actions', async () => {
    const packets = []
    const onPacket = (data, meta) => {
      if (meta.name === 'chat_suggestions') packets.push(data)
    }
    bot._client.on('packet', onPacket)
    try {
      const result = await runCase(server, bot, 'player_custom_chat_completions', {})
      assert.equal(result.updated, true)
      await waitUntil(() => packets.length === 4, { label: 'custom chat completion packets' })
      assert.deepEqual(packets, [
        { action: 2, entries: ['pjb:test:base'] },
        { action: 0, entries: ['pjb:test:added'] },
        { action: 1, entries: ['pjb:test:base'] },
        { action: 2, entries: [] },
      ])
    } finally {
      bot._client.off('packet', onPacket)
    }
  })

  test('idle duration resets and then increases with elapsed time', async () => {
    const result = await runCase(server, bot, 'player_idle_duration', {})

    assert.ok(result.before >= 0)
    assert.ok(result.immediately_after_reset <= 0.1)
    assert.ok(result.elapsed_after_reset >= 0.15)
  })
})
