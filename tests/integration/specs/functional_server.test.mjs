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

  test('OfflinePlayer resolves UUID and name and reads account state', async () => {
    const result = await runCase(server, bot, 'offline_player_state', {})

    assert.match(result.uuid, /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i)
    assert.equal(result.uuid_by_name, result.uuid)
    assert.equal(result.name, bot.username)
    assert.equal(result.online_by_uuid, true)
    assert.equal(result.online_by_name, true)
    assert.equal(typeof result.has_played_before, 'boolean')
    assert.ok(Number.isInteger(result.first_played) && result.first_played >= 0)
    assert.ok(Number.isInteger(result.last_played) && result.last_played >= 0)
    assert.equal(result.is_op, true)
    assert.equal(result.operator_after_update, false)
    assert.equal(result.operator_after_restore, true)
    assert.equal(result.is_whitelisted, false)
    assert.equal(result.is_banned, false)
    assert.equal(result.whitelist_after_update, true)
    assert.equal(result.whitelist_after_restore, false)
    assert.equal(result.whitelist_contains_account, true)
    assert.equal(result.whitelist_enabled_after_update, !result.whitelist_enabled_before)
    assert.equal(result.whitelist_enabled_after_restore, result.whitelist_enabled_before)
    assert.equal(result.profile_ban_entry.target, result.profile_ban_target)
    assert.equal(result.profile_ban_entry.expires_at, null)
    assert.equal(result.profile_ban_lookup.reason, 'temporary profile test')
    assert.equal(result.profile_ban_list_contains, true)
    assert.equal(result.profile_is_banned, true)
    assert.equal(result.profile_is_banned_after_pardon, false)
    assert.equal(result.ip_ban_entry.target, result.ip_ban_target)
    assert.equal(result.ip_ban_entry.expires_at, result.ip_ban_expiration)
    assert.equal(result.ipv6_ban_target, '2001:db8::17')
    assert.equal(result.ip_ban_lookup.source, 'integration')
    assert.equal(result.ip_ban_list_contains, true)
    assert.equal(result.ip_is_banned, true)
    assert.equal(result.ip_is_banned_after_pardon, false)
    assert.equal(result.profile_uuid, result.uuid)
    assert.equal(result.profile_name, result.name)
    assert.equal(typeof result.profile_complete, 'boolean')
    assert.equal(result.created_profile_name, result.name)
    assert.equal(result.created_profile_uuid, result.uuid)
    assert.equal(result.created_profile_pair_uuid, result.uuid)
    assert.equal(result.modified_profile_name, 'PJBProfileNew')
    assert.match(result.modified_profile_uuid, /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i)
    assert.equal(result.profile_skin_url, 'https://textures.minecraft.net/texture/pjb-test-skin')
    assert.equal(result.profile_cape_url, 'https://textures.minecraft.net/texture/pjb-test-cape')
    assert.equal(result.profile_skin_model, 'SLIM')
    assert.equal(result.profile_textures_empty, false)
    assert.equal(result.profile_textures_empty_after_clear, true)
    assert.equal(result.profile_property_value, 'profile-property')
    assert.equal(result.profile_property_signature, 'test-signature')
    assert.equal(result.profile_property_present, true)
    assert.equal(result.profile_property_removed, true)
    assert.equal(result.profile_property_after_remove, false)
    assert.equal(result.pdc_value, 42)
    assert.equal(result.pdc_present, true)
    assert.equal(result.statistic_after_set, result.statistic_before + 7)
    assert.equal(result.statistic_after_increment, result.statistic_after_set + 2)
    assert.equal(result.statistic_after_decrement, result.statistic_after_set)
    assert.equal(result.statistic_after_restore, result.statistic_before)
    assert.equal(result.statistic_after_entity_increment, result.statistic_after_entity_restore + 1)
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
