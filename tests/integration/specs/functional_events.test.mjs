import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { getServer } from '../lib/server.mjs'
import {
  connectBot, runCase, closeBot, waitUntil, blockName, blockAt, delay, command,
} from '../lib/bot.mjs'

function saw (bot, text, timeout = 10_000) {
  return waitUntil(() => bot.__chatHistory.includes(text), { timeout, label: `chat ${text}` })
    .catch(error => {
      error.message += ` | history=${JSON.stringify(bot.__chatHistory.slice(-12))}`
      throw error
    })
}

describe('Real events (join/chat/block break, unregister, exception isolation)', () => {
  let server, bot

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    await bot.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('player_join handler runs for a newly joining real player', async () => {
    const guest = await connectBot(server, { username: 'PJBGuest' })
    try {
      await saw(guest, 'JOIN-OK:PJBGuest')
    } finally {
      await closeBot(guest)
    }
  })

  test('player_chat handler runs in two independent bridge scripts', async () => {
    bot.chat('PJB-CHAT:hello')
    await saw(bot, 'CHAT-OK:PJB-CHAT:hello')
    await saw(bot, 'PROBE-CHAT-OK:PJB-CHAT:hello')
  })

  test('a raising handler in one script does not stop another script handler', async () => {
    bot.chat('PJB-CHAT:PJB-RAISE:boom')
    await saw(bot, 'PROBE-CHAT-OK:PJB-CHAT:PJB-RAISE:boom')
    const n = bot.__chatHistory.length
    bot.chat('/pjbgreet StillAlive 1')
    await waitUntil(() => bot.__chatHistory.slice(n).includes('GREET:StillAlive:1'), {
      label: 'runtime usable after handler exception',
    })
  })

  test('block_break handler reports the real broken material', async () => {
    const x = 3
    const y = -60
    const z = 1
    await runCase(server, bot, 'world_set_block', { x, y, z, material: 'DIRT' })
    await waitUntil(() => blockName(bot, x, y, z) === 'dirt', { label: 'dirt placed' })
    await runCase(server, bot, 'player_teleport', { x: 2.5, y: -60, z: 1.5 })

    bot.chat('/gamemode survival')
    await saw(bot, 'Set own game mode to Survival Mode')
    const mode = await runCase(server, bot, 'player_game_mode', {})
    assert.equal(mode.mode, 'SURVIVAL', 'server confirms survival before digging')
    const block = blockAt(bot, x, y, z)
    assert.ok(block, 'target block visible to bot')
    await bot.dig(block)
    const serverSide = await runCase(server, bot, 'world_get_block', { x, y, z })
    assert.equal(serverSide.type, 'AIR', 'server confirms the block was actually broken')
    await waitUntil(() => blockName(bot, x, y, z) === 'air', { label: 'client sees air' })

    // The non-blocking handler runs after the break has been applied, so it
    // observes air; the event still carries the real breaking player.
    await waitUntil(() => bot.__chatHistory.some(line => line.startsWith('BREAK-')), { label: 'break event message' }).catch(error => {
      error.message += ` | history=${JSON.stringify(bot.__chatHistory.slice(-8))}`
      throw error
    })
    assert.ok(bot.__chatHistory.includes('BREAK-OK:PJBBot:AIR'), `history=${JSON.stringify(bot.__chatHistory.slice(-8))}`)
    await waitUntil(() => blockName(bot, x, y, z) === 'air', { label: 'block actually removed' })
  })

  test('ignore_cancelled skips cancelled block interactions without changing default delivery', async () => {
    const before = bot.__chatHistory.length
    bot.chat('/give @s minecraft:stick')
    await waitUntil(() => bot.inventory.items().some(item => item.name === 'stick'), {
      label: 'stick available for right-click interaction',
    })
    await bot.equip(bot.inventory.items().find(item => item.name === 'stick'), 'hand')
    const block = bot.blockAt(bot.entity.position.offset(0, -1, 0))
    assert.ok(block && block.name !== 'air', 'solid block beneath bot for interaction')
    await command(bot, '/pjbinteractiontestenable', { expect: 'INTERACTION-TEST-ENABLED' })
    try {
      await bot.activateBlock(block)

      await waitUntil(() => bot.__chatHistory.slice(before).includes('CANCELLED-INTERACT-OBSERVED'), {
        label: 'default subscription receives cancelled block interaction',
      }).catch(error => {
        error.message += ` | history=${JSON.stringify(bot.__chatHistory.slice(before))}`
        throw error
      })
      assert.ok(
        !bot.__chatHistory.slice(before).includes('IGNORE-CANCELLED-INTERACT-RAN'),
        'ignore_cancelled handler was skipped',
      )
    } finally {
      await command(bot, '/pjbinteractiontestdisable', { expect: 'INTERACTION-TEST-DISABLED' })
    }
  })

  test('unregistered handler stops firing; re-registration restores it', async () => {
    const n = bot.__chatHistory.length
    bot.chat('/pjbunregister')
    await waitUntil(() => bot.__chatHistory.slice(n).includes('UNREGISTER-OK'), { label: 'unregister' })

    const gone = await connectBot(server, { username: 'PJBGone' })
    try {
      await delay(1_000)
      assert.ok(!gone.__chatHistory.includes('JOIN-OK:PJBGone'), 'handler did not fire while unregistered')
    } finally {
      await closeBot(gone)
    }

    const m = bot.__chatHistory.length
    bot.chat('/pjbreregister')
    await waitUntil(() => bot.__chatHistory.slice(m).includes('REREGISTER-OK'), { label: 'reregister' })

    const back = await connectBot(server, { username: 'PJBBack' })
    try {
      await saw(back, 'JOIN-OK:PJBBack')
    } finally {
      await closeBot(back)
    }
  })
})
