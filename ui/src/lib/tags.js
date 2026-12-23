// Two facts about a note live in tags (core.py SOURCE / REPORT), so Anki's note types stay as they are:
// where it comes from ("Quelle::Skript_DB2,_S._42") and that it needs fixing ("Meldung::unklar").
const SOURCE = 'Quelle::'
const REPORT = 'Meldung::'

export const REASONS = [
  { key: 'unklar', label: 'Unklar gefragt' },
  { key: 'zu_viel', label: 'Zu viel auf einmal' },
  { key: 'falsch', label: 'Inhalt falsch' },
  { key: 'doppelt', label: 'Gibt es doppelt' },
] // labels go through t()

const find = (tags, prefix) => tags.find((x) => x.toLowerCase().startsWith(prefix.toLowerCase()))?.slice(prefix.length) ?? ''
const without = (tags, prefix) => tags.filter((x) => !x.toLowerCase().startsWith(prefix.toLowerCase()))

export const sourceOf = (tags) => find(tags, SOURCE).replaceAll('_', ' ')
export const reasonOf = (tags) => find(tags, REPORT)
export const withoutSource = (tags) => without(tags, SOURCE)

/** The tags with this source; tags have no spaces, and "::" would open a sub-tag. Empty text: no source. */
export function withSource(tags, text) {
  const s = text.trim().replace(/:{2,}/g, ':').replace(/\s+/g, '_')
  return [...withoutSource(tags), ...(s ? [SOURCE + s] : [])]
}

export const withoutReport = (tags) => without(tags, REPORT)

/** One reason at a time; the same one again takes the report back. */
export const withReport = (tags, reason) => [...without(tags, REPORT), ...(reasonOf(tags) === reason ? [] : [REPORT + reason])]
