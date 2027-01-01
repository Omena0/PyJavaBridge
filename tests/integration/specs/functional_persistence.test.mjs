import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot } from '../lib/bot.mjs'

async function readJson (path) {
  return JSON.parse(await fs.readFile(path, 'utf8'))
}

describe('Config/State/Cooldown (oracle: files on disk + real timing)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('Config.save writes the real config file; a new instance reloads it', async () => {
    const r = await runCase(server, bot, 'config_roundtrip', {
      name: 'pjb_func_config', number: 42, text: 'hello-world',
    })

    const onDisk = await readJson(r.path)
    assert.equal(onDisk.seed, 'default')
    assert.equal(onDisk.nested.value, 42)
    assert.equal(onDisk.nested.text, 'hello-world')

    assert.equal(r.seed, 'default')
    assert.equal(r.number, 42)
    assert.equal(r.text, 'hello-world')
    assert.equal(r.missing, 'fallback')
  })

  test('Config.delete removes only the requested key from disk', async () => {
    const r = await runCase(server, bot, 'config_delete', { name: 'pjb_func_config_delete' })

    assert.equal(r.deleted, true)
    assert.equal(r.keep, 'yes')
    assert.equal(r.remove, 'ABSENT')
    const onDisk = await readJson(r.path)
    assert.equal(onDisk.keep, 'yes')
    assert.ok(!('remove' in onDisk), 'removed key is absent from the file')
  })

  test('State.save persists values that a fresh State instance loads', async () => {
    const r = await runCase(server, bot, 'state_roundtrip', {
      name: 'pjb_func_state', count: 3, label: 'persisted',
    })

    const onDisk = await readJson(r.path)
    assert.equal(onDisk.count, 3)
    assert.equal(onDisk.label, 'persisted')
    assert.equal(r.count, 3)
    assert.equal(r.label, 'persisted')
    assert.equal(r.missing, 'fallback')
  })

  test('Cooldown allows, denies, expires after real time, and resets', async () => {
    const r = await runCase(server, bot, 'cooldown_sequence', {
      seconds: 1.0, wait_ticks: 25,
    }, { timeout: 15_000 })

    assert.equal(r.first, true, 'first check allowed')
    assert.equal(r.second, false, 'immediate second check denied')
    assert.equal(r.remaining_positive, true, 'remaining time is positive')
    assert.equal(r.third, true, 'check allowed after expiry')
    assert.equal(r.fourth, true, 'reset clears the cooldown')
    assert.equal(r.remaining_after_reset, 0, 'reset clears remaining time')
    assert.equal(r.after_check_remaining_positive, true, 'check after reset starts a new cooldown')
  })

  test('typed PDC values round-trip on players and tile-state blocks', async () => {
    await bot.waitForChunksToLoad()
    const result = await runCase(server, bot, 'typed_pdc_roundtrip', {
      token: 'functional_typed_pdc',
      x: 12, y: -60, z: 12,
      world: 'world',
    })

    assert.deepEqual(result.player_values, {
      byte: 127,
      short: 32767,
      integer: 2147483647,
      long: 1234567890123,
      float: 1.25,
      double: 1.234567890123,
      string: 'persistent-value',
      byte_array: [1, -2, 127],
      integer_array: [1, -2, 2147483647],
      long_array: [1, -2, 1234567890123],
      container: {
        'pjb_test:score': 12,
        'pjb_test:nested': { 'pjb_test:label': 'deep' },
      },
      container_array: [
        { 'pjb_test:name': 'first' },
        { 'pjb_test:nested': { 'pjb_test:count': 2 } },
      ],
    })
    assert.deepEqual(result.player_has, {
      byte: true,
      short: true,
      integer: true,
      long: true,
      float: true,
      double: true,
      string: true,
      byte_array: true,
      integer_array: true,
      long_array: true,
      container: true,
      container_array: true,
    })
    assert.equal(result.mismatch_has, false)
    assert.equal(result.mismatch_value, null)
    assert.equal(result.string_map_value, 'persistent-value')
    assert.equal(result.invalid_range_rejected, true)
    assert.equal(result.invalid_value_stored, false)
    assert.equal(result.invalid_array_rejected, true)
    assert.equal(result.invalid_array_stored, false)
    assert.deepEqual(result.block_values, {
      long: 1234567890123,
      string: 'block-value',
      array: [4, -5, 6],
    })
    assert.deepEqual(result.block_has, { long: true, string: true, array: true })
    assert.equal(result.block_string_map_value, 'block-value')
    assert.equal(result.block_reset, 'AIR')
  })

  test('world PDC values round-trip and can be removed', async () => {
    const result = await runCase(server, bot, 'world_pdc_roundtrip', {
      token: `world_${Date.now()}`,
      world: 'world',
    })

    assert.equal(result.value, 'winter')
    assert.equal(result.has_before_remove, true)
    assert.equal(result.has_after_remove, false)
  })
})
