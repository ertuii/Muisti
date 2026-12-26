import { mount } from 'svelte'
import '@fontsource-variable/archivo'
import './app.css'
import App from './App.svelte'
import { setLang } from './lib/i18n.js'

const target = document.getElementById('app')

// language before the first render: stored in the collection like the theme; the first start saves the browser's
async function start() {
  const { api } = await import('./lib/api.js')
  const saved = await api.language().catch(() => null)
  const lang = setLang(saved)
  if (lang !== saved) api.set_language(lang).catch(() => {})
  // here and not in theme.js: that module already runs before the web app has loaded the collection
  const { applyTheme } = await import('./lib/theme.js')
  api.theme().then(applyTheme)
  mount(App, { target })
}

if (import.meta.env.MODE === 'web') {
  // web: sign in first, then load the collection from Supabase (src/web/db.js)
  navigator.serviceWorker?.register('/sw.js').catch((e) => console.warn('sw', e)) // offline: public/sw.js
  // friends' invite link: out of the address bar first, the page "Freunde" picks it up (also after signing in)
  const { stashInvite } = await import('./lib/friends.js')
  stashInvite()
  addEventListener('hashchange', () => location.hash.startsWith('#verbinden=') && (stashInvite(), location.reload())) // into an open tab
  const { sb, open } = await import('./web/db.js')
  const { data, error } = await sb.auth.getSession()
  // offline with an expired token the refresh fails: that is no logout, keep studying from the cache (web/db.js)
  let user = data.session?.user.id
  try {
    if (user) localStorage.setItem('muisti-user', user)
    else if (error) user = localStorage.getItem('muisti-user')
  } catch {}
  if (location.pathname === '/oauth/consent') {
    // Claude asks for access (web-api/connector.py); Login reloads this same address once signed in
    setLang(null)
    const { default: page } = await (data.session ? import('./lib/Consent.svelte') : import('./lib/Login.svelte'))
    mount(page, { target })
  } else if (user) {
    await open(user)
    await start()
    // the worker loads the collection once per server instance: do it now, not when statistics are first opened
    setTimeout(() => import('./web/core.js').then((c) => c.worker('warm')).catch(() => {}), 1500)
  } else {
    setLang(null)
    const { default: Login } = await import('./lib/Login.svelte')
    mount(Login, { target })
  }
} else {
  // macOS: WKWebView beeps on every key the page leaves unhandled (shortcuts like 1–4 included)
  addEventListener('keydown', (e) => {
    const editable = /** @type {Element} */ (e.target).closest?.('input, textarea, select, [contenteditable]')
    if (!editable && !e.metaKey && !e.ctrlKey && ((e.key.length === 1 && e.key !== ' ') || e.key === 'Escape')) e.preventDefault()
  })
  await start()
}
