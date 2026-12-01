import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { Vec3 } from 'vec3'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil, delay, inventoryItems } from '../lib/bot.mjs'

function entityNear (bot, entityName, x, y, z) {
  const target = new Vec3(x, y, z)
  return Object.values(bot.entities)
    .filter(e => e !== bot.entity && e.name === entityName)
    .map(e => ({ e, d: e.position.distanceTo(target) }))
    .filter(v => v.d < 4)
    .sort((a, b) => a.d - b.d)[0]?.e ?? null
}

function saw (bot, text, timeout = 10_000) {
  return waitUntil(() => bot.__chatHistory.some(l => l.includes(text)), { timeout, label: `chat ${text}` })
}

function customName (item) {
  return item?.components?.find(component => component.type === 'custom_name')?.data?.value ?? ''
}

describe('Gameplay/UI extensions (oracle: bot state, chat, tab list)', () => {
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

  test('mana consume/restore/cap and max updates behave exactly', async () => {
    const r = await runCase(server, bot, 'ext_mana', {})
    assert.equal(r.initial, 20)
    assert.equal(r.used, true)
    assert.equal(r.after_use, 14)
    assert.equal(r.too_much, false)
    assert.equal(r.after_fail, 14)
    assert.equal(r.after_restore, 18)
    assert.equal(r.capped, 20)
    assert.equal(r.capped_new, 30)
    assert.equal(r.max, 30)
  })

  test('ability enforces cooldown and mana, and fires its use callback', async () => {
    const r = await runCase(server, bot, 'ext_ability', {})
    assert.equal(r.first, true)
    assert.equal(r.second, false)
    assert.equal(r.denied, false)
    assert.deepEqual(r.uses, ['used'])
    assert.equal(r.mana_after_first, 8)
    assert.equal(r.mana_after_second, 8)
    assert.equal(r.remaining_positive, true)
    await saw(bot, 'ABILITY-USE:Probe Blast')
  })

  test('combat tracking reacts to a real player attack and expires', async () => {
    const x = 3.5, y = -60, z = 1.5
    await runCase(server, bot, 'player_teleport', { x: 2.5, y: -60, z: 2.5 })
    await runCase(server, bot, 'ext_combat_start', { x, y, z, timeout: 0.6, entity_type: 'COW' })
    try {
      const cow = await waitUntil(() => entityNear(bot, 'cow', x, y, z), { label: 'combat test cow visible' })
      await bot.attack(cow)
      await delay(250)
      const active = await runCase(server, bot, 'ext_combat_status', {})
      assert.equal(active.in_combat, true)
      assert.ok(active.remaining > 0)

      await delay(900)
      const expired = await runCase(server, bot, 'ext_combat_status', {})
      assert.equal(expired.in_combat, false)
    } finally {
      await runCase(server, bot, 'ext_combat_cleanup', {})
    }
  })

  test('tab list applies header/footer templates and a per-player tab name', async () => {
    const token = `TAB-${Date.now()}`
    await runCase(server, bot, 'ext_tab_list', { token })
    const header = await waitUntil(() => {
      const value = bot.tablist?.header?.toString?.() ?? ''
      return value.includes(token) ? value : null
    }, { label: 'tab header updated' })
    assert.ok(header.includes('MARKER'), header)
    const footer = bot.tablist?.footer?.toString?.() ?? ''
    assert.ok(footer.includes('Online:'), footer)
    const display = await waitUntil(() => {
      const value = bot.players['PJBBot']?.displayName?.toString?.() ?? ''
      return value.includes('[Staff]') ? value : null
    }, { label: 'tab name updated' })
    assert.ok(display.includes('PJBBot'), display)
  })

  test('minimal synthetic menu transmits its item to the real window', async () => {
    const r = await runCase(server, bot, 'ext_menu_probe', {})
    const window = await waitUntil(() => bot.currentWindow ?? null, { label: 'menu window' })
    assert.equal(window.slots['0']?.name, 'diamond')
    await bot.closeWindow(window)
  })

  test('shop purchase through the real GUI charges the bank and gives the item', async () => {
    const bank = `ext_shop_${Date.now()}`
    const r = await runCase(server, bot, 'ext_shop_open', { bank, balance: 100, price: 30 })
    assert.equal(r.balance, 100)
    const window = await waitUntil(() => bot.currentWindow ?? null, { label: 'shop window open' })
    assert.equal(window.type, 'minecraft:generic_9x6')

    const found = await waitUntil(() => {
      for (const [index, item] of Object.entries(window.slots || {})) {
        if (item?.name === 'diamond') return { slot: Number(index) }
      }
      return null
    }, { label: 'shop diamond slot' })
    await bot.clickWindow(found.slot, 0, 0)

    await saw(bot, 'SHOP-BUY:Shop Diamond:30')
    await saw(bot, 'Purchased Shop Diamond for 30 coins!')
    await waitUntil(() => inventoryItems(bot).some(i => i.name === 'diamond' && i.count === 1), {
      label: 'purchased diamond in bot inventory',
    })
    const after = await runCase(server, bot, 'ext_shop_balance', { bank })
    assert.equal(after.balance, 70)
    const disk = JSON.parse(await fs.readFile(r.path, 'utf8'))
    assert.deepEqual(Object.values(disk).map(Number), [70])
  })

  test('two-player trade opens real windows and cancel closes both without trading', async () => {
    const bank = `ext_trade_${Date.now()}`
    const r = await runCase(server, bot, 'ext_trade_open', { bank, balance1: 100, balance2: 100, delay: 0.2 })
    assert.equal(r.p1, 'PJBBot')
    assert.equal(r.p2, 'PJBBot2')

    await waitUntil(() => bot.currentWindow && bot2.currentWindow, { label: 'both trade windows open' })
    assert.equal(bot.currentWindow.type, 'minecraft:generic_9x6')
    assert.equal(bot2.currentWindow.type, 'minecraft:generic_9x6')

    await waitUntil(() => bot.currentWindow?.slots?.[53] ?? null, { label: 'cancel button present' })
    assert.equal(bot.currentWindow.slots[38]?.name, 'emerald_block')
    assert.equal(bot2.currentWindow.slots[45]?.name, 'emerald')

    const firstP1Window = bot.currentWindow
    const firstP2Window = bot2.currentWindow
    await bot.clickWindow(38, 0, 0)
    await waitUntil(() => bot.currentWindow !== firstP1Window && bot2.currentWindow !== firstP2Window &&
      customName(bot.currentWindow?.slots?.[36]).includes('10') &&
      customName(bot2.currentWindow?.slots?.[36]).includes('10'), {
      label: 'P1 +10 offer visible in both trade windows',
    })

    const secondP1Window = bot.currentWindow
    const secondP2Window = bot2.currentWindow
    await bot2.clickWindow(45, 0, 0)
    await waitUntil(() => bot.currentWindow !== secondP1Window && bot2.currentWindow !== secondP2Window &&
      customName(bot.currentWindow?.slots?.[44]).includes('1') &&
      customName(bot2.currentWindow?.slots?.[44]).includes('1'), {
      label: 'P2 +1 offer visible in both trade windows',
    })

    await bot.clickWindow(53, 0, 0)
    await waitUntil(() => !bot.currentWindow && !bot2.currentWindow, { label: 'both windows closed' })
    assert.ok(!bot.__chatHistory.some(l => l.includes('Trade complete!')))
    assert.ok(!bot2.__chatHistory.some(l => l.includes('Trade complete!')))

    const after = await runCase(server, bot, 'ext_trade_balances', { bank })
    assert.equal(after.p1, 100)
    assert.equal(after.p2, 100)
  })

  test('two real players must confirm before offered currency moves', async () => {
    const bank = `ext_trade_settle_${Date.now()}`
    const setup = await runCase(server, bot, 'ext_trade_open', {
      bank, balance1: 100, balance2: 100, delay: 0.2,
    })
    assert.equal(setup.p1, bot.username)
    assert.equal(setup.p2, bot2.username)

    await waitUntil(() => bot.currentWindow && bot2.currentWindow, { label: 'both settlement windows open' })
    await waitUntil(() => bot.currentWindow?.slots?.[38] && bot2.currentWindow?.slots?.[45], {
      label: 'offer buttons populated',
    })

    let oldP1 = bot.currentWindow
    let oldP2 = bot2.currentWindow
    await bot.clickWindow(38, 0, 0)
    await waitUntil(() => bot.currentWindow !== oldP1 && bot2.currentWindow !== oldP2 &&
      customName(bot.currentWindow?.slots?.[36]).includes('10') &&
      customName(bot2.currentWindow?.slots?.[36]).includes('10'), { label: 'P1 offers 10 coins' })

    oldP1 = bot.currentWindow
    oldP2 = bot2.currentWindow
    await bot2.clickWindow(45, 0, 0)
    await waitUntil(() => bot.currentWindow !== oldP1 && bot2.currentWindow !== oldP2 &&
      customName(bot.currentWindow?.slots?.[44]).includes('1') &&
      customName(bot2.currentWindow?.slots?.[44]).includes('1'), { label: 'P2 offers 1 coin' })

    oldP1 = bot.currentWindow
    oldP2 = bot2.currentWindow
    await bot.clickWindow(40, 0, 0)
    await waitUntil(() => bot.currentWindow !== oldP1 && bot2.currentWindow !== oldP2,
      { label: 'first confirmation acknowledged' })
    assert.ok(customName(bot.currentWindow?.slots?.[40]).includes('confirmed'))

    await bot2.clickWindow(40, 0, 0)
    await saw(bot, 'Trade complete!', 15_000)
    await saw(bot2, 'Trade complete!', 15_000)
    await waitUntil(() => bot.__chatHistory.some(line => line.includes('TRADE-DONE:10:1')),
      { label: 'trade callback reports accepted offers' })

    const result = await runCase(server, bot, 'ext_trade_balances', { bank })
    assert.equal(result.p1, 91)
    assert.equal(result.p2, 109)
    const balances = JSON.parse(await fs.readFile(setup.path, 'utf8'))
    assert.deepEqual(Object.values(balances).map(Number).sort((a, b) => a - b), [91, 109])
  })

  test('visual effect runs steps in order with real delays', async () => {

    const r = await runCase(server, bot, 'ext_visual_effect', { x: 2.5, y: -60, z: 2.5 })
    assert.deepEqual(r.order, [1, 2])
    await saw(bot, 'VFX-1')
    await saw(bot, 'VFX-2')
    const i1 = bot.__chatHistory.findIndex(l => l.includes('VFX-1'))
    const i2 = bot.__chatHistory.findIndex(l => l.includes('VFX-2'))
    assert.ok(i1 >= 0 && i2 > i1)
  })
})
