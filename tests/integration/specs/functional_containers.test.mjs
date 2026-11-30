import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { Vec3 } from 'vec3'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, blockName } from '../lib/bot.mjs'

describe('Chest inventory integration (oracle: Mineflayer container)', () => {
  let server, bot
  const x = 5, y = -60, z = 2

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
    await runCase(server, bot, 'world_set_block', { x, y, z, material: 'CHEST' })
    await waitUntil(() => blockName(bot, x, y, z) === 'chest', { label: 'chest placed' })
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('container_add mutates the real chest and bot observes it', async () => {
    await runCase(server, bot, 'player_teleport', { x: 3.5, y: -60, z: 2.5 })
    const snapshot = await runCase(server, bot, 'container_add', {
      x, y, z, material: 'EMERALD', amount: 3,
    }, { timeout: 10_000 })
    assert.equal(snapshot.size, 27)
    assert.deepEqual(snapshot.items.map(({ material, amount }) => [material, amount]), [['EMERALD', 3]])

    const block = bot.blockAt(new Vec3(x, y, z))
    const window = await bot.openContainer(block)
    try {
      await waitUntil(() => window.containerItems().some(item => item.name === 'emerald' && item.count === 3), {
        label: 'three emeralds in chest window',
      })
      assert.equal(window.containerItems().find(item => item.name === 'emerald').count, 3)
      await window.withdraw(window.containerItems()[0].type, null, 2)
    } finally {
      await window.close()
    }

    await waitUntil(() => bot.inventory.items().filter(item => item.name === 'emerald').reduce((n, item) => n + item.count, 0) === 2, {
      label: 'two withdrawn emeralds in player inventory',
    })
    const remaining = await runCase(server, bot, 'container_snapshot', { x, y, z })
    assert.deepEqual(remaining.items.map(({ material, amount }) => [material, amount]), [['EMERALD', 1]])
  })

  test('clearing the chest removes its remaining item on the server', async () => {
    const result = await runCase(server, bot, 'container_clear', { x, y, z })
    assert.equal(result.size, 27)
    assert.deepEqual(result.items, [])

    const block = bot.blockAt(new Vec3(x, y, z))
    const window = await bot.openContainer(block)
    try {
      assert.deepEqual(window.containerItems(), [])
    } finally {
      await window.close()
    }
  })
})
