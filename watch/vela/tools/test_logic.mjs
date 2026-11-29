// node watch/vela/tools/test_logic.mjs [url]
// Checks the watch app's logic; with a URL (from `clawdy --watch-app`), also reads the live
// answer from Clawdy and shows what the watch would display.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const src = readFileSync(fileURLToPath(new URL('../src/common/logic.js', import.meta.url)), 'utf8')
const L = await import('data:text/javascript,' + encodeURIComponent(src))

// colours
assert.equal(L.ringColor(10), L.GREEN)
assert.equal(L.ringColor(70), L.YELLOW)
assert.equal(L.ringColor(89.9), L.YELLOW)
assert.equal(L.ringColor(90), L.RED)

// layouts for every documented Vela screen
const screens = {
  'Watch S1 Pro / S5 (480x480)': [{ screenWidth: 480, screenHeight: 480, screenShape: 'circle' }, 'circle', 480],
  'Watch S3 / S4 / H1 (466x466, no shape)': [{ screenWidth: 466, screenHeight: 466 }, 'circle', 480],
  'Redmi Watch 5 (432x514)': [{ screenWidth: 432, screenHeight: 514, screenShape: 'rect' }, 'rect', 571],
  'Band 8 Pro / 9 Pro (336x480)': [{ screenWidth: 336, screenHeight: 480 }, 'rect', 686],
  'Band 9 (192x490)': [{ screenWidth: 192, screenHeight: 490, screenShape: 'pill-shaped' }, 'pill-shaped', 1225],
  'Band 10 (212x520, no shape)': [{ screenWidth: 212, screenHeight: 520 }, 'pill-shaped', 1177]
}
for (const [name, [info, shape, h]] of Object.entries(screens)) {
  const l = L.layoutFor(info)
  assert.equal(l.shape, shape, name)
  assert.equal(l.height, h, name)
}

// buzzing: never on the first sample; permission and limits buzz long, a finish short
const base = { v: 1, now: 1000, state: 'thinking', done: 500, ask: 400, rings: [{ k: '5h', pct: 60 }] }
let r = L.react(null, base)
assert.equal(r.buzz, null)
r = L.react(r.mem, { ...base, done: 990 })
assert.deepEqual([r.buzz, r.why], ['short', 'done'])
r = L.react(r.mem, { ...base, done: 990, ask: 995 })
assert.deepEqual([r.buzz, r.why], ['long', 'permission'])
r = L.react(r.mem, { ...base, done: 990, ask: 995, rings: [{ k: '5h', pct: 72 }] })
assert.deepEqual([r.buzz, r.why], ['long', 'limit'])
r = L.react(r.mem, { ...base, done: 990, ask: 995, rings: [{ k: '5h', pct: 75 }] })
assert.equal(r.buzz, null, 'same level: no buzz')
r = L.react(r.mem, { ...base, done: 990, ask: 995, rings: [{ k: '5h', pct: 91 }] })
assert.equal(r.why, 'limit')

// states
assert.equal(L.shownState(base, false), 'offline')
assert.equal(L.shownState({ ...base, state: 'weird' }, true), 'idle')
assert.equal(L.shownState({ ...base, state: 'idle', done: 995 }, true), 'happy')
assert.equal(L.words('es-PE').thinking, 'Pensando')
assert.equal(L.words('en').thinking, 'Thinking')
console.log('logic: ok')

const url = process.argv[2]
if (url) {
  const snap = await (await fetch(url)).json()
  console.log('from Clawdy:', JSON.stringify(snap))
  const w = L.words(snap.lang)
  const state = L.shownState(snap, true)
  console.log('watch shows:', w[state], '|', L.ringRows(snap).map(x => `${x.k} ${x.text} (${x.color})`).join('  '))
}
