import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, inventoryItems } from '../lib/bot.mjs'

function stacks (bot, name) {
  return inventoryItems(bot).filter(item => item.name === name)
}

function count (bot, name) {
  return stacks(bot, name).reduce((sum, item) => sum + item.count, 0)
}

describe('Item/inventory behavior (oracle: real Mineflayer inventory)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
  })

  test.beforeEach(async () => {
    await runCase(server, bot, 'player_reset_inventory', {})
    await waitUntil(() => inventoryItems(bot).length === 0, { label: 'inventory reset between item scenarios' })
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('an overstacked ItemBuilder amount splits into legal stacks without loss', async () => {
    const result = await runCase(server, bot, 'player_add_stack', { material: 'STONE', amount: 70 })
    assert.equal(result.leftover, 0)
    const actual = await waitUntil(() => {
      const items = stacks(bot, 'stone')
      return items.reduce((sum, item) => sum + item.count, 0) === 70 ? items : null
    }, { label: '70 stone in player inventory' })
    assert.deepEqual(actual.map(item => item.count).sort((a, b) => b - a), [64, 6])
    assert.deepEqual(
      result.snapshot.filter(item => item.material === 'STONE').map(item => item.amount).sort((a, b) => b - a),
      [64, 6],
    )
  })

  test('full 36-slot storage returns the uninserted item and changes nothing', async () => {
    const result = await runCase(server, bot, 'player_fill_storage', {})
    assert.equal(result.leftover, 1)
    await waitUntil(() => count(bot, 'stone') === 36 * 64, { label: 'all player storage slots full of stone' })
    assert.equal(stacks(bot, 'stone').length, 36)
    assert.ok(stacks(bot, 'stone').every(item => item.count === 64))
    assert.equal(count(bot, 'diamond'), 0, 'overflow diamond was not inserted')
    assert.equal(result.snapshot.length, 36)
    assert.ok(result.snapshot.every(item => item.material === 'STONE' && item.amount === 64))
  })

  test('ItemBuilder metadata survives insertion into the real inventory', async () => {
    await runCase(server, bot, 'player_give_metadata_item', {})
    const sword = await waitUntil(() => stacks(bot, 'diamond_sword')[0] ?? null, {
      label: 'diamond sword appears in player inventory',
    })
    const components = sword.components ?? []
    const name = components.find(component => component.type === 'custom_name')
    const lore = components.find(component => component.type === 'lore')
    const enchantments = components.find(component => component.type === 'enchantments')
    const unbreakable = components.find(component => component.type === 'unbreakable')

    assert.equal(name?.data?.value, 'PJB Test Blade')
    assert.ok(lore, `lore component missing: ${JSON.stringify(components)}`)
    assert.ok(enchantments, `enchantment component missing: ${JSON.stringify(components)}`)
    assert.ok(unbreakable, `unbreakable component missing: ${JSON.stringify(components)}`)
    assert.deepEqual(lore.data.map(line => line.value), ['Line one', 'Line two'])
    assert.deepEqual(enchantments.data.enchantments, [{ id: 33, level: 3 }])
    assert.equal(unbreakable.data, undefined)
  })

  test('negative slot is rejected without inventory changes and runtime recovers', async () => {
    const result = await runCase(server, bot, 'player_invalid_slot', {})
    assert.equal(result.error.type, 'BridgeError')
    assert.match(result.error.message, /Slot out of range: -1/)
    assert.deepEqual(result.snapshot, [])
    assert.equal(inventoryItems(bot).length, 0)

    await runCase(server, bot, 'player_give_item', { material: 'DIAMOND', amount: 1 })
    await waitUntil(() => count(bot, 'diamond') === 1, { label: 'runtime continued after invalid slot' })
  })
})
