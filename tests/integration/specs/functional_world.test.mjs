import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, blockName } from '../lib/bot.mjs'

const X = 8
const Y = -60
const Z = 8

async function resetAir (server, bot, x1, z1, x2 = x1, z2 = z1) {
  await runCase(server, bot, 'world_fill', {
    x1, y1: Y, z1, x2, y2: Y, z2, material: 'AIR',
  }, { timeout: 10_000 })
  await waitUntil(() => blockName(bot, x1, Y, z1) === 'air', { label: 'reset to air' })
}

describe('World/block operations (oracle: Mineflayer block view)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('set_block writes the real block at the requested coordinates', async () => {
    await resetAir(server, bot, X, Z)
    assert.equal(blockName(bot, X, Y, Z), 'air', 'precondition: target starts as air')

    const r = await runCase(server, bot, 'world_set_block', { x: X, y: Y, z: Z, material: 'STONE' })

    assert.equal(r.before, 'AIR')
    assert.equal(r.after, 'STONE')
    assert.equal(blockName(bot, X, Y, Z), 'stone', 'Mineflayer sees the stone block')
  })

  test('Block.set_type changes an existing block in the real world', async () => {
    await resetAir(server, bot, X, Z)
    await runCase(server, bot, 'world_set_block', { x: X, y: Y, z: Z, material: 'STONE' })
    await waitUntil(() => blockName(bot, X, Y, Z) === 'stone', { label: 'stone setup' })

    const r = await runCase(server, bot, 'world_block_set_type', { x: X, y: Y, z: Z, material: 'DIAMOND_BLOCK' })

    assert.equal(r.before, 'STONE')
    assert.equal(r.after, 'DIAMOND_BLOCK')
    assert.equal(blockName(bot, X, Y, Z), 'diamond_block')
  })

  test('world.fill fills every corner of the region', async () => {
    await resetAir(server, bot, X, Z, X + 2, Z + 2)

    const r = await runCase(server, bot, 'world_fill', {
      x1: X, y1: Y, z1: Z, x2: X + 2, y2: Y, z2: Z + 2, material: 'GLASS',
    })

    assert.ok(r.corners.length === 8)
    for (const corner of r.corners) assert.equal(corner.type, 'GLASS')
    for (const x of [X, X + 2]) {
      for (const z of [Z, Z + 2]) {
        assert.equal(blockName(bot, x, Y, z), 'glass', `corner ${x},${Y},${z}`)
      }
    }
    await waitUntil(() => blockName(bot, X + 1, Y, Z + 1) === 'glass', { label: 'interior glass' })
  })

  test('world.replace changes matching blocks and leaves others untouched', async () => {
    await resetAir(server, bot, X, Z, X + 2, Z + 2)
    await runCase(server, bot, 'world_fill', {
      x1: X, y1: Y, z1: Z, x2: X + 2, y2: Y, z2: Z + 2, material: 'GLASS',
    })
    await runCase(server, bot, 'world_set_block', { x: X + 1, y: Y, z: Z + 1, material: 'STONE' })
    await waitUntil(() => blockName(bot, X + 1, Y, Z + 1) === 'stone', { label: 'center stone' })

    const r = await runCase(server, bot, 'world_replace', {
      x1: X, y1: Y, z1: Z, x2: X + 2, y2: Y, z2: Z + 2,
      from: 'GLASS', to: 'GOLD_BLOCK',
    })

    assert.equal(r.types.length, 9)
    assert.deepEqual(
      [...new Set(r.types)].sort(),
      ['GOLD_BLOCK', 'STONE'],
      'only glass became gold; stone remained',
    )
    assert.equal(blockName(bot, X, Y, Z), 'gold_block')
    assert.equal(blockName(bot, X + 1, Y, Z + 1), 'stone')
    assert.equal(blockName(bot, X + 2, Y, Z + 2), 'gold_block')
  })

  test('Chunk.set_force_loaded keeps a chunk loaded until released', async () => {
    const r = await runCase(server, bot, 'world_chunk_force_loaded', { x: X, z: Z })

    assert.equal(r.during, true)
    assert.equal(r.after, false)
  })

  test('Chunk.set_inhabited_time updates the real chunk counter', async () => {
    const r = await runCase(server, bot, 'world_chunk_inhabited_time', { x: X, z: Z })

    assert.ok(r.observed >= r.requested)
  })

  test('Chunk.entities includes a spawned entity in that chunk', async () => {
    const r = await runCase(server, bot, 'world_chunk_entities', { x: X, z: Z })

    assert.equal(r.found, true, `chunk entity list contains ${r.entity_uuid}`)
  })

  test('World.batch_spawn creates every mapped entity spec', async () => {
    const r = await runCase(server, bot, 'world_batch_spawn', { x: X, z: Z })
    assert.equal(r.count, 2)
    assert.equal(r.all_present, true)
  })

  test('world biome lookup and modification read back the selected biome', async () => {
    const r = await runCase(server, bot, 'world_biome', { x: X, y: Y, z: Z })

    assert.equal(r.observed, 'DESERT')
  })

  test('World exposes the server world build-height boundaries', async () => {
    const r = await runCase(server, bot, 'world_build_height', {})
    assert.equal(r.min_height, -64)
    assert.equal(r.max_height, 320)
    assert.ok(Number.isInteger(r.sea_level))
    assert.ok(r.sea_level >= r.min_height)
    assert.ok(r.sea_level < r.max_height)
  })

  test('World reports the already-generated spawn chunk without loading it', async () => {
    const r = await runCase(server, bot, 'world_chunk_generated', {})
    assert.equal(r.generated, true)
  })

  test('World.is_inside_border distinguishes points inside and outside the current border', async () => {
    const r = await runCase(server, bot, 'world_border_contains', {})
    assert.equal(r.size, 20)
    assert.equal(r.inside, true)
    assert.equal(r.outside, false)
  })
})
