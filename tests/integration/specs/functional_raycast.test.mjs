import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { Vec3 } from 'vec3'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, blockName } from '../lib/bot.mjs'

describe('Raycast API (oracle: Mineflayer world state)', () => {
  let server, bot
  const x = 5, y = -60, z = 10

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
    await runCase(server, bot, 'world_set_block', { x, y, z, material: 'STONE' })
    await waitUntil(() => blockName(bot, x, y, z) === 'stone', { label: 'raycast target stone placed' })
  })

  test.after(async () => {
    if (bot) {
      await runCase(server, bot, 'world_set_block', { x, y, z, material: 'AIR' }).catch(() => {})
      await closeBot(bot)
    }
  })

  test('hit returns the exact block and miss returns None', async () => {
    const start = [5.5, -59.5, 5.5]
    const result = await runCase(server, bot, 'world_raycast', {
      start, hit_yaw: 0, miss_yaw: 90, pitch: 0, max_distance: 8,
    })

    assert.equal(result.hit.block, 'STONE')
    assert.ok(Math.abs(result.hit.x - 5.5) < 0.01)
    assert.ok(Math.abs(result.hit.y - (-59.5)) < 0.01)
    assert.ok(Math.abs(result.hit.z - 10) < 0.05)
    assert.ok(Math.abs(result.hit.distance - 4.5) < 0.05)
    assert.equal(result.miss, null)
    assert.equal(blockName(bot, x, y, z), 'stone', 'both raycasts left world state unchanged')
    assert.ok(bot.blockAt(new Vec3(x, y, z)), 'Mineflayer independently sees the target block')
  })
})
