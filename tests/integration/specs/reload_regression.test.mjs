import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { getServer } from '../lib/server.mjs'
import { connectBot, closeBot, waitUntil, delay } from '../lib/bot.mjs'

function hasLine (bot, needle) {
  return bot.__chatHistory.some(line => line.includes(needle))
}

async function waitForNewLog (server, fromIndex, needle, timeout = 20_000) {
  return waitUntil(() => server.stdout.slice(fromIndex).join('').includes(needle), { timeout, label: needle })
}

describe('Script reload restores commands and event listeners', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await waitForNewLog(server, 0, 'Registering command /pjbreloadcmd')
  })

  test.after(async () => {
    await closeBot(bot)
  })

  async function ask (message, reply) {
    const mark = bot.__chatHistory.length
    const find = () => bot.__chatHistory.slice(mark).map(line => line.match(reply)).find(Boolean)
    bot.chat(message)
    await waitUntil(() => !!find(), { label: `reply to ${message}` })
    return find()
  }
  const readTicks = async () => Number((await ask('RELOAD-TICKS', /RELOAD-TICKS=(\d+)/))[1])

  async function assertTicking (label) {
    const first = await readTicks()
    await delay(600)
    const second = await readTicks()
    assert.ok(second > first, `${label}: expected ticks to advance, got ${first} then ${second}`)
  }

  test('a tick handler can be cancelled, restarted, and survives a script reload', async () => {
    await assertTicking('initial load')

    await ask('RELOAD-CANCEL', /RELOAD-CANCELLED/)
    const stopped = await readTicks()
    await delay(600)
    assert.equal(await readTicks(), stopped)

    await ask('RELOAD-START', /RELOAD-STARTED/)
    await assertTicking('after restart')

    const logStart = server.stdout.length
    bot.chat('/bridge reload pjb_reload.py')
    await waitForNewLog(server, logStart, 'Registering command /pjbreloadcmd')
    await delay(600)
    await assertTicking('after reload')
  })

  test('per-script reload removes old listeners and re-registers working ones', async () => {
    bot.chat('RELOAD-CHAT')
    await waitUntil(() => hasLine(bot, 'RELOAD-CHAT-OK'), { label: 'chat listener before reload' })

    const before = bot.__chatHistory.length
    const logStart = server.stdout.length
    bot.chat('/bridge reload pjb_reload.py')
    await waitForNewLog(server, logStart, 'Registering command /pjbreloadcmd')

    const mark = bot.__chatHistory.length
    bot.chat('RELOAD-CHAT')
    await waitUntil(() => bot.__chatHistory.slice(mark).some(line => line.includes('RELOAD-CHAT-OK')),
      { label: 'chat listener after reload' })
    await delay(300)

    const after = bot.__chatHistory.slice(mark)
    assert.equal(after.filter(line => line.includes('RELOAD-CHAT-OK')).length, 1,
      `expected exactly one reloaded listener, got ${JSON.stringify(after)}`)

    const cmdMark = bot.__chatHistory.length
    bot.chat('/pjbreloadcmd')
    await waitUntil(() => bot.__chatHistory.slice(cmdMark).some(line => line.includes('RELOAD-CMD-OK')),
      { label: 'command after reload' })
    assert.ok(bot.__chatHistory.length >= before)
  })

  test('reload-all restores commands and event listeners', async () => {
    const logStart = server.stdout.length
    bot.chat('/bridge reload')
    await waitForNewLog(server, logStart, 'Registering command /pjbreloadcmd')

    const mark = bot.__chatHistory.length
    bot.chat('RELOAD-CHAT')
    await waitUntil(() => bot.__chatHistory.slice(mark).some(line => line.includes('RELOAD-CHAT-OK')),
      { label: 'chat listener after reload-all' })
    await delay(300)
    assert.equal(bot.__chatHistory.slice(mark).filter(line => line.includes('RELOAD-CHAT-OK')).length, 1)

    const cmdMark = bot.__chatHistory.length
    bot.chat('/pjbreloadcmd')
    await waitUntil(() => bot.__chatHistory.slice(cmdMark).some(line => line.includes('RELOAD-CMD-OK')),
      { label: 'command after reload-all' })
  })
})
