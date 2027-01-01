import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { Vec3 } from 'vec3'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil } from '../lib/bot.mjs'

function nearestZombie (bot, x, y, z) {
  const target = new Vec3(x, y, z)
  return Object.values(bot.entities)
    .filter(e => e !== bot.entity && e.name === 'zombie')
    .map(e => ({ e, d: e.position.distanceTo(target) }))
    .filter(entry => entry.d < 4)
    .sort((a, b) => a.d - b.d)[0]?.e ?? null
}

describe('Entities (oracle: real bot entity view)', () => {
  let server, bot
  const token = `entity-${Date.now()}`

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('spawning an entity creates it in the real world', async () => {
    const x = 6.5, y = -59, z = 6.5
    const r = await runCase(server, bot, 'entity_spawn', { token, type: 'ZOMBIE', x, y, z })
    assert.equal(r.type, 'ZOMBIE')
    const entity = await waitUntil(() => nearestZombie(bot, x, y, z), { label: 'zombie visible to bot' })
    assert.ok(entity.position.distanceTo(new Vec3(x, y, z)) < 2)
  })

  test('Entity.is_on_ground reports true for a grounded entity', async () => {
    const r = await runCase(server, bot, 'entity_on_ground', {})
    assert.equal(r.is_on_ground, true)
  })

  test('Entity fall distance can be read synchronously after an async update', async () => {
    const r = await runCase(server, bot, 'entity_fall_distance', { distance: 3.25 })
    assert.equal(r.fall_distance, 3.25)
  })

  test('Entity invulnerability can be read and updated asynchronously', async () => {
    const r = await runCase(server, bot, 'entity_invulnerability', {})
    assert.equal(r.before, false)
    assert.equal(r.after, true)
  })

  test('Entity glowing state can be read and updated asynchronously', async () => {
    const r = await runCase(server, bot, 'entity_glowing', {})
    assert.equal(r.before, false)
    assert.equal(r.after, true)
  })

  test('Entity silent state can be read and updated asynchronously', async () => {
    const r = await runCase(server, bot, 'entity_silent', {})
    assert.equal(r.before, false)
    assert.equal(r.after, true)
  })

  test('teleporting the entity moves the real entity', async () => {
    const x = 10.5, y = -59, z = 10.5
    await runCase(server, bot, 'entity_teleport', { token, x, y, z })
    await waitUntil(() => {
      const zombie = nearestZombie(bot, x, y, z)
      return zombie && zombie.position.distanceTo(new Vec3(x, y, z)) < 2
    }, { label: 'zombie moved' })
  })

  test('removing the entity despawns it for the real client', async () => {
    const r = await runCase(server, bot, 'entity_remove', { token })
    assert.equal(r.removed.type, 'ZOMBIE')
    await waitUntil(() => nearestZombie(bot, 10.5, -59, 10.5) === null, { label: 'zombie despawned' })
    const stale = await runCase(server, bot, 'entity_stale_validity', { token })
    assert.equal(stale.valid, null)
    assert.equal(stale.error.type, 'EntityGoneException')

    const recoveryToken = `recovery-${Date.now()}`
    const recovery = await runCase(server, bot, 'entity_spawn', {
      token: recoveryToken, type: 'COW', x: 12.5, y: -59, z: 12.5,
    })
    assert.equal(recovery.type, 'COW')
    await runCase(server, bot, 'entity_remove', { token: recoveryToken })
  })
  test('custom name and visibility mutate the real entity and removal invalidates it', async () => {
    const token = `named-${Date.now()}`
    const x = 7.5, y = -59, z = 7.5
    await runCase(server, bot, 'entity_spawn', { token, type: 'COW', x, y, z })
    const result = await runCase(server, bot, 'entity_set_properties', { token, name: 'PJB Property Cow' })
    assert.equal(result.name, 'PJB Property Cow')
    assert.equal(result.visible, true)
    assert.equal(result.valid, true)

    const cow = await waitUntil(() => Object.values(bot.entities).find(entity => {
      if (entity === bot.entity || entity.name !== 'cow') return false
      return entity.position.distanceTo(new Vec3(x, y, z)) < 4
    }) ?? null, { label: 'named cow visible to Mineflayer' })
    assert.ok(JSON.stringify(cow.metadata).includes('PJB Property Cow'), JSON.stringify({ name: cow.displayName?.toString?.(), metadata: cow.metadata }))

    const removed = await runCase(server, bot, 'entity_remove', { token })
    assert.equal(removed.removed.type, 'COW')
    await waitUntil(() => !Object.values(bot.entities).some(entity =>
      entity !== bot.entity && entity.name === 'cow' && entity.position.distanceTo(new Vec3(x, y, z)) < 4
    ), { label: 'named cow removed from real client' })
  })
})

describe('Potion effects (oracle: real bot effect state)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('Effect.apply is visible on the real client and removable', async () => {
    await runCase(server, bot, 'effect_add', { effect: 'SPEED', duration: 600, amplifier: 2 })
    const listed = await runCase(server, bot, 'effect_list', {})
    const seen = await waitUntil(() => bot.entity?.effects?.['0'] ?? null, {
      label: 'speed effect (id 0) on bot',
    })
    assert.equal(seen.amplifier, 2)
    assert.ok(seen.duration > 0)

    const applied = listed.effects.find(e => e.amplifier === 2)
    assert.ok(applied, `Python reports the applied effect: ${JSON.stringify(listed.effects)}`)
    assert.ok(applied.duration > 0)

    await runCase(server, bot, 'effect_remove', { effect: 'SPEED' })
    await waitUntil(() => !bot.entity?.effects?.['0'], { label: 'speed effect removed from bot' })
  })
})
