import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
import { getServer, TEST_BOT_2_NAME } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitForChat } from '../lib/bot.mjs'

function parseProperties (text) {
  return Object.fromEntries(text.split(/\r?\n/).filter(line => line && !line.startsWith('#')).map(line => {
    const index = line.indexOf('=')
    return [line.slice(0, index), line.slice(index + 1)]
  }))
}

describe('Server/player listing and broadcast (oracle: connected bots + config)', () => {
  let server, bot, bot2

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    bot2 = await connectBot(server, { username: TEST_BOT_2_NAME })
    await bot.waitForChunksToLoad()
    await bot2.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot2)
    await closeBot(bot)
  })

  test('create_world deserializes settings and returns an already-loaded world by name', async () => {
    const result = await runCase(server, bot, 'server_create_existing_world', {})
    assert.equal(result.actual, result.requested)
  })

  test('server metadata and player list match the real server and broadcast reaches both players', async () => {
    const token = `PJB-SERVER-BROADCAST-${Date.now()}`
    const firstReceipt = waitForChat(bot, token, { label: 'broadcast received by first player' })
    const secondReceipt = waitForChat(bot2, token, { label: 'broadcast received by second player' })
    const result = await runCase(server, bot, 'server_metadata_broadcast', { token })
    const props = parseProperties(await fs.readFile(path.join(server.dir, 'server.properties'), 'utf8'))

    assert.match(result.version, /1\.21\.11/)
    assert.equal(result.motd, props.motd)
    assert.equal(result.max_players, Number(props['max-players']))
    assert.deepEqual(result.players, [bot.username, bot2.username].sort())
    assert.ok(result.worlds.includes(props['level-name']))
    assert.equal(result.broadcast, token)

    await Promise.all([firstReceipt, secondReceipt])
  })

  test('plugin manager lists and resolves typed plugin metadata', async () => {
    const result = await runCase(server, bot, 'server_plugin_metadata', {})

    assert.equal(result.found, true)
    assert.equal(result.listed, true)
    assert.equal(result.missing, true)
    assert.equal(result.name, 'PyJavaBridge')
    assert.equal(typeof result.version, 'string')
    assert.ok(result.version.length > 0)
    assert.equal(typeof result.data_folder, 'string')
    assert.match(result.data_folder, /(?:^|[\\/])PyJavaBridge$/)
    assert.equal(result.enabled, true)
    assert.equal(result.manager_enabled, true)
    assert.equal(result.missing_plugin_disable_rejected, true)
    assert.ok(result.description === null || typeof result.description === 'string')
  })
})
