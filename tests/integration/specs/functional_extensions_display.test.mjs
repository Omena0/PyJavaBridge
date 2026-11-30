import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { Vec3 } from 'vec3'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, blockName } from '../lib/bot.mjs'

function displaysNear (bot, x, y, z, radius = 5) {
  const target = new Vec3(x, y, z)
  return Object.values(bot.entities)
    .filter(e => e !== bot.entity && /display/i.test(e.name || ''))
    .filter(e => e.position.distanceTo(target) < radius)
}

function saw (bot, text, timeout = 10_000) {
  return waitUntil(() => bot.__chatHistory.some(l => l.includes(text)), { timeout, label: `chat ${text}` })
}

describe('Display/schematic/dialog extensions (oracle: entities, world, chat)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('ImageDisplay spawns one display entity per pixel and removes cleanly', async () => {
    const x = 25.5, y = -60, z = 25.5
    await runCase(server, bot, 'player_teleport', { x: 22.5, y: -60, z: 22.5 })
    const r = await runCase(server, bot, 'ext_image_display', { x, y, z })
    assert.equal(r.entities, 4)
    const found = await waitUntil(() => {
      const list = displaysNear(bot, x, y, z)
      return list.length >= 4 ? list : null
    }, { label: 'four display entities' })
    assert.ok(found.length >= 4)
    await runCase(server, bot, 'ext_image_display_remove', {})
    await waitUntil(() => displaysNear(bot, x, y, z).length === 0, { label: 'image removed' })
  })

  test('MeshDisplay spawns real display entities and removes cleanly', async () => {
    const x = 30.5, y = -60, z = 30.5
    await runCase(server, bot, 'player_teleport', { x: 27.5, y: -60, z: 27.5 })
    const r = await runCase(server, bot, 'ext_mesh_display', { x, y, z })
    assert.ok(r.entities > 0)
    await waitUntil(() => displaysNear(bot, x, y, z).length > 0, { label: 'mesh displays' })
    await runCase(server, bot, 'ext_mesh_display_remove', {})
    await waitUntil(() => displaysNear(bot, x, y, z).length === 0, { label: 'mesh removed' })
  })

  test('Leaderboard spawns a hologram and stops cleanly', async () => {
    const x = 20.5, y = -60, z = 20.5
    await runCase(server, bot, 'player_teleport', { x: 17.5, y: -60, z: 17.5 })
    await runCase(server, bot, 'ext_leaderboard', { x, y, z })
    await waitUntil(() => displaysNear(bot, x, y, z).length > 0, { label: 'leaderboard hologram' })
    await runCase(server, bot, 'ext_leaderboard_stop', {})
    await waitUntil(() => displaysNear(bot, x, y, z).length === 0, { label: 'leaderboard removed' })
  })

  test('Schematic loads a .bschem and pastes it into the real world, then restores', async () => {
    const x = 10, y = -60, z = 10
    const r = await runCase(server, bot, 'ext_schematic', { x, y, z })
    assert.equal(r.width, 2)
    assert.equal(r.depth, 2)
    assert.deepEqual(r.aabb, [[x, y, z], [x + 1, y, z + 1]])

    await waitUntil(() => blockName(bot, x, y, z) === 'stone', { label: 'schematic stone' })
    assert.equal(blockName(bot, x + 1, y, z), 'stone')
    assert.equal(blockName(bot, x, y, z + 1), 'gold_block')
    assert.equal(blockName(bot, x + 1, y, z + 1), 'gold_block')

    await runCase(server, bot, 'ext_schematic_restore', {})
    await waitUntil(() => blockName(bot, x, y, z) === 'air', { label: 'schematic restored' })
  })

  test('Dialog shows branching text and advances from real chat input', async () => {
    const r = await runCase(server, bot, 'ext_dialog_start', {})
    assert.equal(r.active, true)
    await saw(bot, '<Bob> Hello')
    await saw(bot, '[1] Yes')
    bot.chat('1')
    await saw(bot, '<Bob> Bye')
    assert.ok(!bot.__chatHistory.some(l => l.includes('DIALOG-NO')), 'wrong branch not taken')
    const status = await runCase(server, bot, 'ext_dialog_status', {})
    assert.equal(status.active, false)
  })
})
