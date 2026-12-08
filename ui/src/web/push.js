// Web Push for the daily reminder (Zusatzfunktion "Erinnerung & Badge"): this device's subscription goes to the
// push_subscriptions table (supabase/migrations/20261208000000_push.sql); the server (web-api/reminders.py) sends
// the reminder at the chosen time, the service worker (public/sw.js) shows it and sets the icon badge.
import { sb, userId } from './db.js'

const KEY = import.meta.env.VITE_VAPID_PUBLIC_KEY

export const supported = () => !!(KEY && 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window)
// iPhone/iPad only allow push for web apps on the home screen
export const needsHomeScreen = () => /iPhone|iPad|iPod/.test(navigator.userAgent) && !matchMedia('(display-mode: standalone)').matches

const zone = () => Intl.DateTimeFormat().resolvedOptions().timeZone

function keyBytes(b64) {
  const s = atob((b64 + '='.repeat((4 - (b64.length % 4)) % 4)).replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from(s, (c) => c.charCodeAt(0))
}

async function store(sub) {
  const j = sub.toJSON()
  const { error } = await sb.from('push_subscriptions').upsert(
    { endpoint: j.endpoint, user_id: userId(), p256dh: j.keys.p256dh, auth: j.keys.auth, tz: zone() },
    { onConflict: 'endpoint' },
  )
  if (error) throw new Error(error.message)
}

/** Ask for permission (call from a click: Safari requires it) and register this device. Returns 'ok' | 'denied' | 'unsupported'. */
export async function subscribe() {
  if (!supported()) return 'unsupported'
  if ((await Notification.requestPermission()) !== 'granted') return 'denied'
  const reg = await navigator.serviceWorker.ready
  const sub = (await reg.pushManager.getSubscription()) ?? await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(KEY) })
  await store(sub)
  return 'ok'
}

export async function unsubscribe() {
  if (!supported()) return
  const sub = await (await navigator.serviceWorker.ready).pushManager.getSubscription()
  if (!sub) return
  await sb.from('push_subscriptions').delete().eq('endpoint', sub.endpoint)
  await sub.unsubscribe()
}

/** On start: a subscription the browser renewed, or a trip to another time zone, reaches the server again. */
export async function refresh(on) {
  if (!supported() || Notification.permission !== 'granted') return
  const sub = await (await navigator.serviceWorker.ready).pushManager.getSubscription()
  if (on && sub) await store(sub)
  else if (!on && sub) await unsubscribe()
}

let shown = null
/** The number on the installed app's icon (Badging API; no-op where unsupported). */
export function badge(n) {
  try {
    if (n > 0) navigator.setAppBadge?.(n)?.catch(() => {})
    else navigator.clearAppBadge?.()?.catch(() => {})
  } catch {}
  if (n !== shown) tellServer(n)
}

// the server clears a number left on the icon with a "nothing due" push (reminders.py worth_sending): it has to know
// what this device shows, also when the open app set it
async function tellServer(n) {
  if (!supported() || Notification.permission !== 'granted') return
  try {
    const sub = await (await navigator.serviceWorker.ready).pushManager.getSubscription()
    if (!sub) return
    const { error } = await sb.from('push_subscriptions').update({ last_count: n }).eq('endpoint', sub.endpoint)
    if (!error) shown = n
  } catch {} // offline: the next refresh tries again
}
