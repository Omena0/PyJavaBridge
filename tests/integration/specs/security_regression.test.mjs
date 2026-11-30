import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { getServer } from '../lib/server.mjs'
import { connectBot, closeBot, waitUntil } from '../lib/bot.mjs'

function hasLine (bot, needle) {
  return bot.__chatHistory.some(line => line.includes(needle))
}

describe('Security regressions (test-only interfaces and probe paths)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('/pjbtest is unavailable without the server-side test-mode flag', async () => {
    const before = bot.__chatHistory.length
    bot.chat('/pjbtest matrix traversal-probe')
    await waitUntil(() => bot.__chatHistory.length > before, { label: 'command feedback' })
    assert.ok(!hasLine(bot, 'Matrix probe dispatched'), 'test command must not run in production')
    assert.ok(!hasLine(bot, 'Test case dispatched'), 'test command must not run in production')

    const resultDir = server.resultDir
    if (fs.existsSync(resultDir)) {
      const matrixFiles = fs.readdirSync(resultDir).filter(name => name.startsWith('matrix-traversal-probe'))
      assert.deepEqual(matrixFiles, [], 'test probe must not write result files')
    }
  })

  test('/pjbperm rejects unknown or stale permission request ids', async () => {
    const before = bot.__chatHistory.length
    bot.chat('/pjbperm 999999 accept')
    await waitUntil(() => bot.__chatHistory.length > before, { label: 'pjbperm feedback' })
    assert.ok(hasLine(bot, 'No pending permission request'), 'no success for an unknown request')
    assert.ok(!hasLine(bot, 'Permission decision sent'), 'must not claim success')
  })

  test('probe command rejects traversal and absolute request paths', async () => {
    const parent = path.dirname(server.dataDir)
    const escaped = path.join(parent, 'escaped-probe.json')
    try { fs.unlinkSync(escaped) } catch {}

    const before = bot.__chatHistory.length
    bot.chat('/pjbprobe world_get_block ../../escaped-probe')
    await waitUntil(() => bot.__chatHistory.length > before, { label: 'traversal feedback' })
    await waitUntil(() => hasLine(bot, 'PJBIT:../../escaped-probe:fail'), { label: 'traversal rejected' })
    assert.equal(fs.existsSync(escaped), false, 'no file may be written outside the result directory')

    const absolute = '/etc/pjb-escape-test'
    const beforeAbsolute = bot.__chatHistory.length
    bot.chat(`/pjbprobe world_get_block ${absolute}`)
    await waitUntil(() => bot.__chatHistory.length > beforeAbsolute, { label: 'absolute feedback' })
    await waitUntil(() => hasLine(bot, `PJBIT:${absolute}:fail`), { label: 'absolute path rejected' })
    assert.equal(fs.existsSync(absolute), false)
  })
})
