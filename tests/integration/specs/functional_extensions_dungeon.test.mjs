import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, blockName } from '../lib/bot.mjs'

describe('Dungeon extension (oracle: parsed files + real world blocks)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('builds/loads a .droom, pastes an instance, and completes when rooms clear', async () => {
    const x = 15, y = -60, z = 15
    await runCase(server, bot, 'player_teleport', { x: x - 3.5, y: -60, z: z - 3.5 })
    const r = await runCase(server, bot, 'ext_dungeon', { name: 'ProbeDungeon', x, y, z }, { timeout: 30_000 })

    assert.equal(r.templates, 1)
    assert.equal(r.template_type, 'probe')
    assert.equal(r.rooms, 1)
    assert.deepEqual(r.origin, [x, y, z])
    assert.deepEqual(r.blocks, [[
      ['minecraft:stone', 'minecraft:stone'],
      ['minecraft:gold_block', 'minecraft:gold_block'],
    ]])
    assert.deepEqual(r.before, { progress: 0, complete: false })
    assert.deepEqual(r.after, { progress: 1, complete: true })

    const droom = await fs.readFile(r.droom_path, 'utf8')
    assert.ok(droom.includes('type: probe'))
    assert.ok(droom.includes('width: 2'))
    assert.ok(droom.includes('depth: 2'))

    await waitUntil(() => blockName(bot, x, y, z) === 'stone', { label: 'dungeon room pasted' })
    assert.equal(blockName(bot, x + 1, y, z), 'stone')
    assert.equal(blockName(bot, x, y, z + 1), 'gold_block')
    assert.equal(blockName(bot, x + 1, y, z + 1), 'gold_block')
  })
})
