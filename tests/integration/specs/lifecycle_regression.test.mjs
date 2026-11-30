import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { getServer } from '../lib/server.mjs'
import { connectBot, closeBot, waitUntil, delay } from '../lib/bot.mjs'

function hasLine (bot, needle) {
  return bot.__chatHistory.some(line => line.includes(needle))
}

async function waitForLog (server, needle, timeout = 20_000) {
  return waitUntil(() => server.stdout.join('').includes(needle), { timeout, label: `log ${needle}` })
}

describe('Script lifecycle regressions (delete, listener and permission cleanup)', () => {
  let server, bot, guest, lifecycle

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    guest = await connectBot(server, { username: 'PJBLifeGuest' })
    lifecycle = path.join(server.dataDir, 'scripts', 'pjb_lifecycle.py')
    bot.chat('/bridge watch')
    await waitUntil(() => hasLine(bot, 'File watching enabled'), { label: 'file watcher enabled' })
    await waitForLog(server, 'Registering command /pjblife')
    await waitForLog(server, 'Registering command /pjbpermcheck')
  })

  test.after(async () => {
    await closeBot(guest)
    await closeBot(bot)
  })

  test('deleting a script removes commands, listeners, and permission attachments', async () => {
    bot.chat('/pjblife')
    await waitUntil(() => hasLine(bot, 'LIFE-OK'), { label: 'lifecycle command works' })

    bot.chat('LIFE-CHAT')
    await waitUntil(() => hasLine(bot, 'LIFE-CHAT-OK'), { label: 'lifecycle listener works' })

    guest.chat('/pjblifegrant')
    await waitUntil(() => hasLine(guest, 'LIFE-GRANT-OK'), { label: 'grant command works' })

    guest.chat('/pjbpermcheck')
    await waitUntil(() => hasLine(guest, 'LIFEPERM:True'), { label: 'permission attached while script loaded' })

    // The watcher must notice deletion and remove the instance without an
    // explicit reload command.
    fs.unlinkSync(lifecycle)
    await waitForLog(server, 'Script deleted, removed from live instances: pjb_lifecycle.py', 15_000)
    await delay(700)

    const mark = bot.__chatHistory.length
    bot.chat('/pjblife')
    bot.chat('LIFE-CHAT')
    guest.chat('/pjbpermcheck')
    await waitUntil(() => guest.__chatHistory.slice(mark).some(line => line.includes('LIFEPERM:')),
      { label: 'permission check after unload' })
    await delay(400)

    const after = guest.__chatHistory.slice(mark)
    assert.ok(!after.some(line => line.includes('LIFE-OK')),
      'deleted script command must not run')
    assert.ok(!after.some(line => line.includes('LIFE-CHAT-OK')),
      'deleted script listener must not fire')
    const permLine = after.find(line => line.includes('LIFEPERM:'))
    assert.ok(permLine.includes('LIFEPERM:False'),
      `permission attachment survived unload: ${permLine}`)
  })
})
