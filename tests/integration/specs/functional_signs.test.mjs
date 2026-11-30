import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { Vec3 } from 'vec3'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, blockName } from '../lib/bot.mjs'

describe('Sign public API (oracle: Mineflayer sign update packet)', () => {
  let server, bot
  const x = 7, y = -59, z = 4

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
    await runCase(server, bot, 'world_set_block', { x, y: y - 1, z, material: 'STONE' })
    await runCase(server, bot, 'world_set_block', { x, y, z, material: 'OAK_SIGN' })
    await waitUntil(() => blockName(bot, x, y, z) === 'oak_sign', { label: 'sign placed' })
    await runCase(server, bot, 'player_teleport', { x: x - 2.5, y: -59, z: z + 0.5 })
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('front/back lines are saved and the client receives the expected front text', async () => {
    const front = ['PJB sign', 'Unicode: λ', 'Line 3', 'Line 4']
    const back = ['Back side', 'Keep state', 'Line 3', 'Line 4']
    const r = await runCase(server, bot, 'world_sign_write', { x, y, z, front, back })

    assert.deepEqual(r.front, front)
    assert.deepEqual(r.back, back)

    const sign = await waitUntil(() => {
      const block = bot.blockAt(new Vec3(x, y, z))
      return block?.entity ?? null
    }, { label: 'Mineflayer receives sign block entity' })
    assert.deepEqual(sign.value.front_text.value.messages.value.value, front)
    assert.deepEqual(sign.value.back_text.value.messages.value.value, back)
  })
})
