// Small helpers for the page "Freunde" (Friends.svelte, FriendCompare.svelte, SendDeck.svelte).

/** The switches of "Das sehen deine Freunde", in display order; texts go through t(). `on`: the default. */
export const SHARES = [
  { key: 'online', on: true, name: 'Online', hint: 'Grüner Punkt, solange Muisti bei dir offen ist.' },
  { key: 'activity', on: true, name: 'Aktivität', hint: 'Wiederholungen, neue Karten, Lerntage und Serie.' },
  { key: 'time', on: true, name: 'Lernzeit', hint: 'Minuten pro Tag.' },
  { key: 'cards', on: true, name: 'Kartenzahl', hint: 'Wie viele Karten du hast und wie viele davon gefestigt sind.' },
  { key: 'sent', on: true, name: 'Verschickte Stapel', hint: 'Fortschritt in Stapeln, die ihr euch geschickt habt.' },
  { key: 'decks', on: false, name: 'Alle Stapel', hint: 'Namen, Kartenzahl und Fortschritt deiner Stapel, nie die Karten selbst. Archivierte bleiben privat.' },
  { key: 'hours', on: false, name: 'Tageszeiten', hint: 'Zu welchen Stunden und an welchen Wochentagen du lernst.' },
  { key: 'retention', on: false, name: 'Erinnerung', hint: 'Anteil der gewussten Wiederholungen.' },
  { key: 'exams', on: false, name: 'Prüfungen', hint: 'Stapelname und Tage bis zur Prüfung.' },
]

const INVITE = 'muisti-invite' // an opened invite link, kept across signing in

/** The code in a pasted link or typed text: 12 characters, any case, spaces and dashes ignored. Null if it isn't one. */
export function codeOf(text) {
  const c = String(text ?? '').split(/#verbinden=/).pop().replace(/[^A-Za-z0-9]/g, '').toUpperCase()
  return c.length === 12 ? c : null
}
export const inviteLink = (code) => `https://app.muisti.de/#verbinden=${code}`
export const grouped = (code) => code.match(/.{1,4}/g).join('\u2011') // no line break inside; codeOf ignores the dashes

/** Web, on start: an invite link leaves the address bar (history, screenshots) and waits for the page "Freunde". */
export function stashInvite() {
  if (!location.hash.startsWith('#verbinden=')) return
  const code = codeOf(location.hash)
  try { if (code) localStorage.setItem(INVITE, code) } catch {}
  history.replaceState(null, '', location.pathname + location.search)
}
export function pendingInvite() {
  try { return localStorage.getItem(INVITE) } catch { return null }
}
export function dropInvite() {
  try { localStorage.removeItem(INVITE) } catch {}
}

/** Days → weeks ending today, for a year of bars. */
export function weekly(daily) {
  const out = []
  for (let end = daily.length; end > 0; end -= 7) out.unshift(daily.slice(Math.max(0, end - 7), end).reduce((a, b) => a + Number(b), 0))
  return out
}

/** When someone studies most: 0 morning, 1 noon, 2 afternoon, 3 evening, 4 night; null with too few answers to say. */
export function daypart(hours) {
  const parts = [[5, 11], [11, 14], [14, 18], [18, 23], [23, 29]]
  if (hours.reduce((a, b) => a + b, 0) < 20) return null
  const sums = parts.map(([a, b]) => Array.from({ length: b - a }, (_, i) => hours[(a + i) % 24]).reduce((x, y) => x + y, 0))
  return sums.indexOf(Math.max(...sums))
}

/** The deck of `theirs` or `mine` with the same name as another, ignoring case and parents; else none. */
export const sameName = (decks, name) => {
  const short = (n) => n.split('::').pop().trim().toLowerCase()
  return decks.find((d) => d.name.toLowerCase() === name.toLowerCase()) ?? decks.find((d) => short(d.name) === short(name))
}
