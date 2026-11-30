import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { Vec3 } from 'vec3'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, blockName } from '../lib/bot.mjs'

describe('Furnace workflow (oracle: real Mineflayer furnace window)', () => {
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

  test('Python inserts ore/fuel and Paper smelts an ingot', async () => {
    const requested = await runCase(server, bot, 'world_furnace_smelt', { x, y, z })
    assert.equal(requested.input, 'IRON_ORE')
    assert.equal(requested.fuel, 'COAL')
    assert.ok(requested.burn_time > 0)

    const furnace = await bot.openFurnace(bot.blockAt(new Vec3(x, y, z)))
    try {
      assert.equal(furnace.inputItem()?.name, 'iron_ore')
      assert.equal(furnace.fuelItem()?.name, 'coal')
      const ingot = await waitUntil(() => {
        const item = furnace.outputItem()
        return item?.name === 'iron_ingot' ? item : null
      }, { timeout: 45_000, interval: 100, label: 'smelted iron ingot in furnace output' })
      assert.equal(ingot.count, 1)
      assert.equal(furnace.inputItem(), null, 'ore consumed by the real smelt')
    } finally {
      await furnace.close()
    }
  })
})
