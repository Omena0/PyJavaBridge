import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { Vec3 } from 'vec3'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, blockName } from '../lib/bot.mjs'

describe('Furnace API behavior (oracle: Mineflayer inventory and property packets)', () => {
  let server, bot
  const x = 8, y = -60, z = 4

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
    await runCase(server, bot, 'player_teleport', { x: x - 2.5, y: -60, z: z + 0.5 })
    await runCase(server, bot, 'world_set_block', { x, y, z, material: 'FURNACE' })
    await waitUntil(() => blockName(bot, x, y, z) === 'furnace', { label: 'furnace placed' })
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('Python writes furnace inventory and timers replicated to the player', async () => {
    const result = await runCase(server, bot, 'world_furnace_state', { x, y, z })
    assert.equal(result.input, 'IRON_ORE')
    assert.ok(result.burn_time > 0 && result.burn_time <= 1200)
    assert.ok(result.cook_time >= 100)

    const properties = []
    const onProperty = packet => properties.push(packet)
    bot._client.on('craft_progress_bar', onProperty)
    const furnace = await bot.openFurnace(bot.blockAt(new Vec3(x, y, z)))
    try {
      assert.equal(furnace.inputItem()?.name, 'iron_ore')
      const currentFuel = await waitUntil(() => {
        const packet = properties.findLast(p => p.windowId === furnace.id && p.property === 0)
        return packet ?? null
      }, { label: 'burn-time property packet' })
      const currentCook = await waitUntil(() => {
        const packet = properties.findLast(p => p.windowId === furnace.id && p.property === 2)
        return packet ?? null
      }, { label: 'cook-time property packet' })
      assert.ok(currentFuel.value > 0 && currentFuel.value <= result.burn_time)
      assert.ok(currentCook.value >= result.cook_time && currentCook.value < result.cook_time + 100)
    } finally {
      bot._client.removeListener('craft_progress_bar', onProperty)
      await furnace.close()
    }
  })
})
