import { test, describe } from 'node:test'
import assert from 'node:assert/strict'
import { getServer } from '../lib/server.mjs'
import { connectBot, runCase, closeBot, waitUntil } from '../lib/bot.mjs'

describe('Scoreboard and team API (oracle: Mineflayer scoreboard packets)', () => {
  let server, bot
  const token = `scoreboard-${Date.now()}`
  const scorePackets = []

  test.before(async () => {
    server = await getServer()
    bot = await connectBot(server)
    bot._client.on('scoreboard_score', packet => scorePackets.push(packet))
    await bot.waitForChunksToLoad()
  })

  test.after(async () => {
    await closeBot(bot)
  })

  test('sidebar scores and team membership replicate, update, and clean up', async () => {
    const created = await runCase(server, bot, 'scoreboard_create', { token, score: 17 })
    assert.equal(created.objective, 'pjb_score')
    assert.equal(created.score, 17)

    const sidebar = await waitUntil(() => bot.scoreboard?.sidebar ?? null, { label: 'sidebar objective packet' })
    assert.equal(sidebar.title.toString(), 'PJB Scoreboard')
    const initialPacket = await waitUntil(() => scorePackets.find(packet =>
      packet.scoreName === 'pjb_score' && packet.itemName === 'PJB_ENTRY' && packet.value === 17
    ) ?? null, { label: 'initial scoreboard score packet' })
    assert.equal(initialPacket.scoreName, 'pjb_score')
    assert.equal(initialPacket.itemName, 'PJB_ENTRY')
    assert.equal(initialPacket.value, 17)

    const team = await waitUntil(() => bot.teamMap?.[bot.username] ?? null, { label: 'team packet' })
    assert.ok(team.members.includes(bot.username))
    assert.ok(team.prefix.toString().includes('[PJB]'))

    const updated = await runCase(server, bot, 'scoreboard_update', { token, score: 4 })
    assert.equal(updated.score, 4)
    const updatedPacket = await waitUntil(() => scorePackets.find(packet =>
      packet.scoreName === 'pjb_score' && packet.itemName === 'PJB_ENTRY' && packet.value === 4
    ) ?? null, { label: 'updated scoreboard score packet' })
    assert.equal(updatedPacket.value, 4)

    await runCase(server, bot, 'scoreboard_cleanup', { token })
    await waitUntil(() => !bot.scoreboards.pjb_score, { label: 'objective removal packet' })
    await waitUntil(() => !bot.teamMap?.[bot.username], { label: 'team removal packet received' })
  })
})
