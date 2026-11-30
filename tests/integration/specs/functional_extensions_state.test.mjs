import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil } from '../lib/bot.mjs'

async function readJson (path) {
  return JSON.parse(await fs.readFile(path, 'utf8'))
}

function saw (bot, text, timeout = 10_000) {
  return waitUntil(() => bot.__chatHistory.some(line => line.includes(text)), { timeout, label: `chat ${text}` })
}

describe('Stateful extensions (oracle: files, exact values, real players)', () => {
  let server, bot, bot2

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    bot2 = await connectBot(server, { username: 'PJBBot2' })
    await bot.waitForChunksToLoad()
    await bot2.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot2)
    await closeBot(bot)
  })

  test('placeholder registry resolves player-aware values and removal', async () => {
    const r = await runCase(server, bot, 'ext_placeholder', {})
    assert.equal(r.before, 'hello PJBBot fixed-value %missing%')
    assert.equal(r.after, '%static%')
    assert.equal(r.had, true)
    assert.deepEqual(r.names.sort(), ['player'])
  })

  test('scheduler runs repeating and one-shot tasks on real time, then cancels', async () => {
    const r = await runCase(server, bot, 'ext_scheduler', {}, { timeout: 15_000 })
    assert.ok(r.repeats_running >= 3, `repeats=${r.repeats_running}`)
    assert.equal(r.once_running, 1)
    assert.ok(r.run_count >= 3)
    assert.ok(r.repeats_after_cancel >= r.repeats_running, 'cancel stops further runs')
    assert.ok(r.repeats_after_cancel <= r.repeats_running + 1, `one in-flight tick at most: ${r.repeats_after_cancel}`)
    assert.equal(r.tasks_left, 0)
  })

  test('state machine transitions, callbacks, unknown events, and detach', async () => {
    const r = await runCase(server, bot, 'ext_state_machine', {})
    assert.equal(r.initial, 'idle')
    assert.equal(r.first, true)
    assert.equal(r.second, true)
    assert.equal(r.unknown, false)
    assert.equal(r.current, 'dead')
    assert.equal(r.forced, 'idle')
    assert.equal(r.detached, null)
    assert.equal(r.initial_state, 'idle')
    assert.deepEqual(r.log, [
      'exit:idle:combat',
      'enter:combat:idle',
      'enter:dead:combat',
      'enter:idle:dead',
    ])
  })

  test('bank operations persist real JSON and reject invalid amounts', async () => {
    const r = await runCase(server, bot, 'ext_bank', { name: 'ext_func_bank' })
    assert.equal(r.player, '50')
    assert.equal(r.target, '20')
    assert.equal(r.insufficient, false)
    assert.equal(r.negative_raised, true)
    assert.equal(r.transferred, true)
    assert.equal(r.reloaded_player, '50')

    const disk = await readJson(r.path)
    const values = Object.values(disk).map(Number).sort((a, b) => a - b)
    assert.deepEqual(values, [20, 50])
  })

  test('level system persists XP, computes exact levels, and fires level-ups', async () => {
    const r = await runCase(server, bot, 'ext_levels', { name: 'ext_func_levels' })
    assert.equal(r.xp_for_1, 100)
    assert.ok(Math.abs(r.xp_for_2 - 100 * Math.pow(2, 1.5)) < 1e-6)
    assert.equal(r.first_level, 1)
    assert.equal(r.second_level, 2)
    assert.ok(Math.abs(r.xp - 350) < 1e-6)
    assert.ok(r.progress > 0 && r.progress < 1)
    assert.ok(r.to_next > 0)
    assert.deepEqual(r.level_ups, [1, 2])
    assert.equal(r.reloaded_level, 2)

    const disk = await readJson(r.path)
    const stored = Object.values(disk).map(Number)
    assert.deepEqual(stored, [350])
  })

  test('player data store persists fields and reloads them', async () => {
    const r = await runCase(server, bot, 'ext_player_data', { name: 'ext_func_playerdata' })
    assert.equal(r.kills, 5)
    assert.equal(r.title, 'veteran')
    assert.equal(r.missing, 'fallback')
    assert.equal(r.all.kills, 5)
    const disk = await readJson(r.path)
    assert.equal(disk.kills, 5)
    assert.equal(disk.title, 'veteran')
  })

  test('party joins a real second player, broadcasts, and leaves', async () => {
    const token = `PARTY-${Date.now()}`
    const r = await runCase(server, bot, 'ext_party', { name: 'ExtParty', member: 'PJBBot2', token })
    assert.equal(r.joined, true)
    assert.equal(r.duplicate, false)
    assert.deepEqual(r.members, ['PJBBot', 'PJBBot2'])
    assert.equal(r.is_member, true)
    assert.equal(r.size_after_leave, 1)
    assert.equal(r.of_leader, null)
    await saw(bot, token)
    await saw(bot2, token)
  })

  test('guild persists members/ranks and lets a second player use its bank', async () => {
    const token = `GUILD-${Date.now()}`
    const r = await runCase(server, bot, 'ext_guild', { name: 'ExtGuild', member: 'PJBBot2', token })
    assert.equal(r.joined, true)
    assert.equal(r.rank, 'officer')
    assert.equal(r.size, 2)
    assert.equal(r.bank, 40)
    assert.deepEqual(Object.values(r.member_names).sort(), ['PJBBot', 'PJBBot2'])
    await saw(bot, token)
    await saw(bot2, token)

    const disk = await readJson(r.path)
    assert.equal(disk.name, 'ExtGuild')
    assert.equal(disk.max_size, 50)
    assert.equal(Object.keys(disk.members).length, 2)
    assert.equal(Object.values(disk.members).filter(rank => rank === 'officer').length, 1)
  })
})
