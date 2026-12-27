import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { getServer } from '../lib/server.mjs'
import {
  connectBot, runCase, closeBot, waitUntil, blockName,
} from '../lib/bot.mjs'

async function sendAndCollect (bot, text, { timeout = 5_000 } = {}) {
  const before = bot.__chatHistory.length
  bot.chat(text)
  try {
    await waitUntil(() => bot.__chatHistory.length > before, { timeout, label: `feedback for ${text}` })
  } catch (error) {
    error.message += ` | history=${JSON.stringify(bot.__chatHistory.slice(-15))}`
    throw error
  }
  return bot.__chatHistory.slice(before)
}

describe('Real commands (registration, args, permissions, failures)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('registered command receives typed args and default values', async () => {
    const a = await sendAndCollect(bot, '/pjbgreet Alice 3')
    assert.ok(a.includes('GREET:Alice:3'), `saw ${JSON.stringify(a)}`)

    const b = await sendAndCollect(bot, '/pjbgreet Bob')
    assert.ok(b.includes('GREET:Bob:1'), `default times applied: ${JSON.stringify(b)}`)

    const alias = await sendAndCollect(bot, '/pjbhello Alias 2')
    assert.ok(alias.includes('GREET:Alias:2'), `alias dispatches to the original handler: ${JSON.stringify(alias)}`)
  })

  test('invalid numeric argument is rejected without running the command', async () => {
    const before = bot.__chatHistory.length
    bot.chat('/pjbgreet Bo not-a-number')
    await waitUntil(() => bot.__chatHistory.length > before, { label: 'arg error feedback' })
    const feedback = bot.__chatHistory.slice(before)
    assert.ok(!feedback.some(line => line.includes('GREET:Bo')), 'command body did not run')

    const ok = await sendAndCollect(bot, '/pjbgreet Recovery 2')
    assert.ok(ok.includes('GREET:Recovery:2'), 'runtime still executes commands')
  })

  test('user print() in a script does not corrupt the bridge protocol', async () => {
    const r = await sendAndCollect(bot, '/pjbprint')
    assert.ok(r.includes('PRINT-OK'), `saw ${JSON.stringify(r)}`)
    const ok = await sendAndCollect(bot, '/pjbgreet AfterPrint 1')
    assert.ok(ok.includes('GREET:AfterPrint:1'), 'bridge still works after a user print()')
  })

  test('command handler exception does not break the runtime', async () => {
    bot.chat('/pjbfail')
    const ok = await sendAndCollect(bot, '/pjbgreet AfterFail 1')
    assert.ok(ok.includes('GREET:AfterFail:1'))
  })

  test('permission-gated command is denied for a non-op and allowed for an op', async () => {
    const x = 15
    const y = -60
    const z = 15
    await runCase(server, bot, 'world_set_block', { x, y, z, material: 'AIR' })
    await waitUntil(() => blockName(bot, x, y, z) === 'air', { label: 'marker reset' })

    const guest = await connectBot(server, { username: 'PJBNonOp' })
    try {
      const denied = await sendAndCollect(guest, `/pjbmark ${x} ${y} ${z} REDSTONE_BLOCK`)
      assert.ok(!denied.some(line => line.includes('MARK-OK')), 'non-op never gets success feedback')
      assert.equal(blockName(bot, x, y, z), 'air', 'denied command had no world side effect')
    } finally {
      await closeBot(guest)
    }

    const allowed = await sendAndCollect(bot, `/pjbmark ${x} ${y} ${z} REDSTONE_BLOCK`)
    assert.ok(allowed.includes(`MARK-OK:${x},${y},${z},REDSTONE_BLOCK`))
    await waitUntil(() => blockName(bot, x, y, z) === 'redstone_block', { label: 'mark block applied' })
  })
})
