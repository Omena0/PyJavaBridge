import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { Vec3 } from 'vec3'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, inventoryItems } from '../lib/bot.mjs'

function countOf (bot, name) {
  return inventoryItems(bot).filter(i => i.name === name).reduce((n, i) => n + i.count, 0)
}

function nearest (bot, name, x, y, z) {
  const target = new Vec3(x, y, z)
  return Object.values(bot.entities)
    .filter(e => e !== bot.entity && e.name === name)
    .map(e => ({ e, d: e.position.distanceTo(target) }))
    .filter(x => x.d < 5)
    .sort((a, b) => a.d - b.d)[0]?.e ?? null
}

function saw (bot, text, timeout = 12_000) {
  return waitUntil(() => bot.__chatHistory.some(l => l.includes(text)), { timeout, label: `chat ${text}` })
}

describe('World/item/quest extensions (oracle: bot state, chat, inventories)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('CustomItem registers, resolves by id, and gives a real item', async () => {
    const r = await runCase(server, bot, 'ext_custom_item', { id: 'probe_sword', name: 'Probe Sword' })
    assert.equal(r.found, true)
    assert.equal(r.all_has, true)
    const stack = await waitUntil(() => inventoryItems(bot).find(i => i.name === 'diamond' && i.count === 2) ?? null, {
      label: 'custom item stack in bot inventory',
    })
    const custom = (stack.components || []).find(c => c.type === 'custom_name')
    assert.ok(custom && custom.data.value === 'Probe Sword', JSON.stringify(stack.components))
  })

  test('NPC.spawn creates a real named entity and remove despawns it', async () => {
    const x = 12.5, y = -59, z = 12.5
    const r = await runCase(server, bot, 'ext_npc', { x, y, z, name: 'Probe NPC', keep: true })
    assert.equal(r.x, x)
    await waitUntil(() => nearest(bot, 'zombie', x, y, z), { label: 'npc visible' })
    await runCase(server, bot, 'ext_npc_remove', {})
    await waitUntil(() => nearest(bot, 'zombie', x, y, z) === null, { label: 'npc despawned' })
  })

  test('Region tracks real enter and exit movement', async () => {
    const r = await runCase(server, bot, 'ext_region', {
      name: 'probe_region',
      x1: 30, y1: -65, z1: 30, x2: 35, y2: -55, z2: 35,
      in_x: 32.5, in_y: -60, in_z: 32.5,
      out_x: 40.5, out_y: -60, out_z: 40.5,
    }, { timeout: 20_000 })
    assert.equal(r.initial, false)
    assert.equal(r.after_enter, true)
    assert.equal(r.after_exit, false)
    assert.deepEqual(r.events, ['enter', 'exit'])
    await saw(bot, 'REGION-ENTER:probe_region')
    await saw(bot, 'REGION-EXIT:probe_region')
  })

  test('Quest lifecycle exposes correct statuses, progress, and completion callback', async () => {
    const r = await runCase(server, bot, 'ext_quest', { name: 'Probe Quest' })
    assert.equal(r.before, 'not_started')
    assert.equal(r.accepted, 'accepted')
    assert.equal(r.started, 'active')
    assert.equal(r.progress, 0.75)
    assert.equal(r.start_time_positive, true)
    assert.equal(r.completed, 'completed')
    assert.equal(r.end_after_start, true)
    assert.equal(r.failed, 'failed')
    assert.deepEqual(r.callback_players, ['PJBBot'])
    await saw(bot, 'QUEST-COMPLETE:Probe Quest')
  })

  test('LootPool.generate and generate_into produce and insert real items', async () => {
    const r = await runCase(server, bot, 'ext_loot', {})
    assert.equal(r.generated, 3)
    assert.equal(r.inserted, 3)
    for (const amount of r.amounts) assert.ok(amount >= 2 && amount <= 4, `amount=${amount}`)
    for (const amount of r.inserted_amounts) assert.ok(amount >= 2 && amount <= 4, `inserted amount=${amount}`)
    const expected = r.inserted_amounts.reduce((a, b) => a + b, 0)
    assert.ok(r.snapshot.every(item => item.slot < 36), `player storage only: ${JSON.stringify(r.snapshot)}`)
    assert.ok((bot.entity.equipment ?? []).every(item => item?.name !== 'netherite_ingot'), 'loot must not equip armor slots')
    await waitUntil(() => countOf(bot, 'netherite_ingot') === expected, {
      label: `bot received ${expected} netherite ingots`,
    }).catch(error => {
      error.message += ` | result=${JSON.stringify(r)} | bot=${JSON.stringify(inventoryItems(bot).map(i => [i.name, i.count]))}`
      throw error
    })
  })
})
