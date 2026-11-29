// What the watch shows and when it buzzes, kept free of device APIs so it can be tested
// with plain Node (tools/test_logic.mjs).

export const GREEN = '#73c773'
export const YELLOW = '#f2c440'
export const RED = '#e85a4f'

export function ringColor(pct) {
  if (pct >= 90) return RED
  if (pct >= 70) return YELLOW
  return GREEN
}

function level(pct) {
  return pct >= 90 ? 2 : pct >= 70 ? 1 : 0
}

const WORDS = {
  es: {
    idle: 'Esperando', thinking: 'Pensando', typing: 'Escribiendo', building: 'Ejecutando',
    reading: 'Leyendo', groove: 'Subagente', juggling: 'Subagentes', sweeping: 'Compactando',
    notification: 'Te necesita', error: '¡Algo falló!', happy: '¡Terminó!', offline: 'Sin conexión',
    setup: 'Configura la PC', permission: 'Pide permiso'
  },
  en: {
    idle: 'Waiting', thinking: 'Thinking', typing: 'Writing', building: 'Running',
    reading: 'Reading', groove: 'Subagent', juggling: 'Subagents', sweeping: 'Compacting',
    notification: 'Needs you', error: 'Something failed!', happy: 'Done!', offline: 'Offline',
    setup: 'Set up your PC', permission: 'Asks permission'
  }
}

export function words(lang) {
  return WORDS[(lang || '').slice(0, 2) === 'es' ? 'es' : 'en']
}

// Screen shape from device.getInfo(): 'circle', 'rect' or 'pill-shaped' (older firmwares may
// not say; then guess from the size). Heights are in design units: the app is drawn on a
// 480-wide canvas (manifest designWidth) that the system scales to the real screen.
export function layoutFor(info) {
  const w = (info && info.screenWidth) || 480
  const h = (info && info.screenHeight) || 480
  let shape = info && info.screenShape
  if (shape !== 'circle' && shape !== 'rect' && shape !== 'pill-shaped') {
    shape = Math.abs(w - h) < 8 ? 'circle' : w / h < 0.5 ? 'pill-shaped' : 'rect'
  }
  return { shape: shape, height: Math.round((480 * h) / w) }
}

// Compare a new snapshot from the PC with what we knew; say how to buzz.
// mem: { done, ask, levels: {key: level} } or null at first (never buzz on the first sample).
export function react(mem, snap) {
  const levels = {}
  const rings = (snap && snap.rings) || []
  rings.forEach(function (r) { levels[r.k] = level(r.pct) })
  const next = { done: (snap && snap.done) || 0, ask: (snap && snap.ask) || 0, levels: levels }
  if (!mem) return { mem: next, buzz: null, why: null }
  let buzz = null
  let why = null
  if (next.ask > mem.ask) { buzz = 'long'; why = 'permission' }
  else if (rings.some(function (r) { return levels[r.k] > (mem.levels[r.k] || 0) })) { buzz = 'long'; why = 'limit' }
  else if (next.done > mem.done) { buzz = 'short'; why = 'done' }
  return { mem: next, buzz: buzz, why: why }
}

const KNOWN = ['idle', 'thinking', 'typing', 'building', 'reading', 'groove', 'juggling', 'sweeping',
  'notification', 'error', 'happy', 'offline']

// The state to act out: the PC's, 'offline' when it can't be reached, and a finish that
// happened in the last 8 seconds shows as 'happy' even if the PC already moved on.
export function shownState(snap, online) {
  if (!online) return 'offline'
  if (!snap) return 'idle'
  const s = KNOWN.indexOf(snap.state) >= 0 ? snap.state : 'idle'
  if ((s === 'idle' || s === 'thinking') && snap.done && snap.now && snap.now - snap.done < 8) return 'happy'
  return s
}

export function ringRows(snap) {
  return ((snap && snap.rings) || []).slice(0, 3).map(function (r) {
    const pct = Math.max(0, Math.min(100, Math.round(r.pct)))
    return { k: r.k, pct: pct, text: pct + '%', color: ringColor(pct), reset: r.reset || '' }
  })
}
