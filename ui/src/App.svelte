<script>
  import { CalendarDays, Plus, Search, Download, ChartColumn, Shapes, Settings as Gear, Inbox as InboxIcon, GraduationCap, Ellipsis, RefreshCw, Users } from '@lucide/svelte'
  import { api, flatten, total, web } from './lib/api.js'
  import { t, tmsg } from './lib/i18n.js'
  import Today from './lib/Today.svelte'
  import Study from './lib/Study.svelte'
  import Editor from './lib/Editor.svelte'
  import Browser from './lib/Browser.svelte'
  import Stats from './lib/Stats.svelte'
  import DeckOptions from './lib/DeckOptions.svelte'
  import NoteTypes from './lib/NoteTypes.svelte'
  import Settings from './lib/Settings.svelte'
  import ImportDialog from './lib/ImportDialog.svelte'
  import Inbox from './lib/Inbox.svelte'
  import Exams from './lib/Exams.svelte'
  import Friends from './lib/Friends.svelte'
  import { pendingInvite } from './lib/friends.js'
  import Onboarding from './lib/Onboarding.svelte'

  const mac = new URLSearchParams(location.search).has('mac') // title bar hidden, see app.py
  let view = $state(/** @type {any} */ ({ name: 'today' }))
  let decks = $state([])
  let overview = $state(null)
  let toast = $state(null)
  let toastTimer
  let update = $state(null)
  let updating = $state(false)

  const flat = $derived(flatten(decks))

  const checkUpdate = (manual = false) => api.check_update(manual).then((u) => (update = u))
  checkUpdate().catch(() => {})
  api.update_failure().then((why) => why && notify(t('Update fehlgeschlagen, die bisherige Version läuft weiter: {why}', { why: tmsg(why) }), true))

  async function installUpdate() {
    updating = true
    try {
      await api.install_update() // the app closes and restarts itself in the new version
    } catch (e) {
      updating = false
      notify(String(e?.message ?? e), true)
    }
  }

  let linked = $state(web) // a Muisti account is connected (the web app always has one)
  let syncing = $state(false)
  let openDecks = $state(new Set()) // top-level decks unfolded in the rail

  let onboarding = $state(null) // 'choose': first start, features then tour; 'tour': the tour again, from the settings

  async function refresh() {
    ;[decks, overview] = await Promise.all([api.decks(), api.overview()])
    if (overview.first_run && view.name === 'today') onboarding ??= 'choose'
    if (!web) api.cloud_account().then((a) => (linked = !!a), () => {})
    if (web) webBadge() // the desktop sets its Dock/taskbar badge itself (core.py → notify.py)
  }

  // installed web app: the due count on the icon (Zusatzfunktion "Erinnerung & Badge")
  async function webBadge() {
    const push = await import('./web/push.js')
    const r = await api.reminder()
    push.badge(overview.features.reminder && r.badge ? overview.due : 0)
  }
  // a renewed push subscription or a new time zone reaches the server (web/push.js)
  if (web) Promise.all([import('./web/push.js'), api.features()]).then(([push, f]) => push.refresh(f.reminder)).catch(() => {})

  async function syncNow() {
    if (syncing) return
    syncing = true
    try {
      const r = await api.cloud_sync()
      notify(r.sent || r.received || r.media ? t('Synchronisiert: {sent} gesendet, {received} empfangen', r) : t('Alles aktuell'))
      await refresh()
    } catch (e) {
      notify(String(e?.message ?? e), true)
    } finally {
      syncing = false
    }
  }

  function toggleDeck(id) {
    const s = new Set(openDecks)
    s.has(id) ? s.delete(id) : s.add(id)
    openDecks = s
  }

  function notify(text, error = false) {
    toast = { text: tmsg(text), error } // tmsg: errors and messages from the core arrive in German
    clearTimeout(toastTimer)
    toastTimer = setTimeout(() => (toast = null), error ? 6000 : 2600)
  }

  // Wraps a Python call: shows the error instead of failing silently.
  async function run(fn, okText) {
    try {
      const r = await fn()
      if (okText) notify(typeof okText === 'function' ? okText(r) : okText)
      await refresh()
      return r
    } catch (e) {
      notify(String(e?.message ?? e), true)
    }
  }

  let importing = $state(null) // path of the file in the import dialog
  let dragging = $state(false)

  async function importFile() {
    try {
      const path = await api.pick_import_file()
      if (path) importing = path
    } catch (e) {
      notify(String(e?.message ?? e), true)
    }
  }

  // app.py calls this when a file is dropped onto the window
  /** @type {any} */ (window).__baImport = (path) => {
    dragging = false
    importing = path
  }

  async function prelearn(daysAhead) {
    const r = await run(() => api.prelearn(daysAhead))
    if (r) go('study', { deckId: r.deck_id, deckName: r.name, temporary: true })
  }

  async function practice(kind, name, days, deckId) {
    const r = await run(() => api.practice(kind, name, days, deckId))
    if (r) go('study', { deckId: r.deck_id, deckName: r.name, temporary: true, practice: true })
  }

  async function reviewWeak(deckId, kind, name) {
    const r = await run(() => api.review_weak(deckId, kind, name))
    if (r) go('study', { deckId: r.deck_id, deckName: r.name, temporary: true })
  }

  const studyPlan = (minutes) => go('study', { plan: true, minutes, deckName: t('Lernplan') })

  function go(name, extra = {}) {
    view = { name, ...extra }
    if (name === 'today') refresh()
  }

  // Zusatzfunktion "Freunde": a sign of life every minute while the window is visible, and who else is there
  let friends = $state({ online: [], incoming: 0 })
  async function pingFriends() {
    if (!overview?.features.friends || !linked || document.visibilityState !== 'visible') return
    try {
      friends = await api.friends('ping', { p_tz: Intl.DateTimeFormat().resolvedOptions().timeZone })
    } catch (e) {
      friends = { ...friends, online: [] } // offline: nobody is known to be there
      console.warn('friends', e)
    }
  }
  const friendsOn = $derived(!!overview?.features.friends && linked)
  $effect(() => { if (friendsOn) pingFriends() })
  setInterval(pingFriends, 60 * 1000)
  document.addEventListener('visibilitychange', pingFriends)
  if (web && pendingInvite()) view = { name: 'friends' } // opened with an invite link (main.js)

  refresh()
  // Muisti account: on start and every 5 minutes, but never in the middle of a study session
  async function cloudSync() {
    if (view.name === 'study') return
    try {
      const r = await api.cloud_sync()
      if (r.received) await refresh()
    } catch (e) {
      console.warn('sync', e) // offline is fine, the next round catches up; the settings show errors
    }
  }
  cloudSync()
  // web: the desktop's changes arrive within a minute, and right away when the tab comes back
  setInterval(cloudSync, (web ? 1 : 5) * 60 * 1000)
  if (web) addEventListener('online', cloudSync) // answers given offline go out right away
  if (web) document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && cloudSync())
  // app.py calls this after Claude changed something; an edited note may be the card being studied
  ;/** @type {any} */ (window).__baRefresh = (method) => {
    refresh()
    if (method === 'update_note') window.dispatchEvent(new Event('ba-note-changed'))
  }
  // Claude may add cards via MCP while the app is open; pick them up when the window regains focus.
  window.addEventListener('focus', () => view.name === 'today' && refresh())
</script>

{#if mac}<div class="titlebar pywebview-drag-region" aria-hidden="true"></div>{/if}
<div class="shell" class:mac class:studying={view.name === 'study'}>
  <aside>
    <div class="brand">
      <img src="/icon.svg" alt="" width="28" height="28" />Muisti
      {#if linked}
        <button class="plain sync" class:spin={syncing} disabled={syncing} onclick={syncNow} aria-label={t('Jetzt synchronisieren')} title={t('Jetzt synchronisieren')}><RefreshCw size={15} /></button>
      {/if}
    </div>
    <nav>
      <button class="nav" class:on={view.name === 'today'} onclick={() => go('today')}><CalendarDays size={17} />{t('Heute')}</button>
      <button class="nav" class:on={view.name === 'add'} data-tour="add" onclick={() => go('add')}><Plus size={17} />{t('Hinzufügen')}</button>
      <button class="nav" class:on={view.name === 'browse'} data-tour="browse" onclick={() => go('browse')}><Search size={17} />{t('Browser')}</button>
      <button class="nav" class:on={view.name === 'stats'} data-tour="stats" onclick={() => go('stats')}><ChartColumn size={17} />{t('Statistik')}</button>
      {#if overview?.features.exams}
        <button class="nav extra" data-tour="exams" class:on={view.name === 'exams'} onclick={() => go('exams')}><GraduationCap size={17} />{t('Prüfungen')}</button>
      {/if}
      {#if overview?.features.friends || view.name === 'friends'}
        <button class="nav extra" class:on={view.name === 'friends'} onclick={() => go('friends')}>
          <Users size={17} />{t('Freunde')}<span class="count num badge">{friends.incoming || ''}</span>
        </button>
      {/if}
      {#if overview?.inbox || view.name === 'inbox'}
        <button class="nav extra" class:on={view.name === 'inbox'} onclick={() => go('inbox')}>
          <InboxIcon size={17} />{t('Eingang')}<span class="count num badge">{overview?.inbox || ''}</span>
        </button>
      {/if}
    </nav>
    <div class="label">{t('Stapel')}</div>
    <nav class="decks">
      {#each flat.filter((d) => !d.archived && (d.depth === 0 || openDecks.has(d.top))) as d (d.id)}
        <div class="deckrow" style:padding-left="{Math.max(0, d.depth - 1) * 14}px">
          {#if d.depth === 0 && d.children.length}
            <button class="plain fold" aria-expanded={openDecks.has(d.id)} aria-label={openDecks.has(d.id) ? t('Zuklappen') : t('Aufklappen')} title={openDecks.has(d.id) ? t('Zuklappen') : t('Aufklappen')} onclick={() => toggleDeck(d.id)}>
              <span class="chip" class:open={openDecks.has(d.id)} style:background={d.hue}></span>
            </button>
          {/if}
          <button class="nav" class:sub={d.depth} onclick={() => go('study', { deckId: d.id, deckName: d.name })} title={t('{name} lernen', { name: d.name })}>
            {#if d.depth === 0 && !d.children.length}<span class="chip" style:background={d.hue}></span>{/if}
            <span class="name">{d.depth ? d.short : d.name}</span>
            <span class="count num">{total(d) || ''}</span>
          </button>
        </div>
      {/each}
    </nav>
    {#if update}
      <div class="update" role="status">
        <b>{t('Version {v} ist da', { v: update.version })}</b>
        <button class="sm" disabled={updating} onclick={installUpdate}>{updating ? t('Lade Update …') : t('Aktualisieren')}</button>
      </div>
    {/if}
    <button class="nav foot" class:on={view.name === 'notetypes'} onclick={() => go('notetypes')}><Shapes size={17} />{t('Notiztypen')}</button>
    <button class="nav foot" data-tour="settings" class:on={view.name === 'settings'} onclick={() => go('settings')}><Gear size={17} />{t('Einstellungen')}</button>
    <button class="nav foot" onclick={importFile}><Download size={17} />{t('Importieren')}</button>
    <!-- phones: the tab bar holds five; the rest sits behind "Mehr" -->
    <button class="nav more" data-tour="more" popovertarget="more" class:on={['exams', 'friends', 'inbox', 'notetypes', 'settings'].includes(view.name)}>
      <Ellipsis size={17} />{t('Mehr')}{#if overview?.inbox || friends.incoming}<span class="count num badge">{(overview?.inbox || 0) + friends.incoming}</span>{/if}
    </button>
    <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
    <div id="more" popover class="menu" onclick={(e) => e.currentTarget.hidePopover()}>
      {#if overview?.features.exams}<button class="plain" onclick={() => go('exams')}><GraduationCap size={18} />{t('Prüfungen')}</button>{/if}
      {#if overview?.features.friends}<button class="plain" onclick={() => go('friends')}><Users size={18} />{t('Freunde')}{#if friends.incoming}<span class="count num badge">{friends.incoming}</span>{/if}</button>{/if}
      {#if overview?.inbox}<button class="plain" onclick={() => go('inbox')}><InboxIcon size={18} />{t('Eingang')}<span class="count num badge">{overview.inbox}</span></button>{/if}
      <button class="plain" onclick={() => go('notetypes')}><Shapes size={18} />{t('Notiztypen')}</button>
      <button class="plain" onclick={() => go('settings')}><Gear size={18} />{t('Einstellungen')}</button>
      <button class="plain" onclick={importFile}><Download size={18} />{t('Importieren')}</button>
      {#if linked}<button class="plain" disabled={syncing} onclick={syncNow}><RefreshCw size={18} />{syncing ? t('Synchronisiere …') : t('Jetzt synchronisieren')}</button>{/if}
    </div>
  </aside>

  <main>
    {#if view.name === 'today'}
      <Today {decks} {flat} {overview} {run} {notify} onPlan={studyPlan} onInbox={() => go('inbox')} onFriends={linked ? () => go('friends') : null} onOptions={(d) => go('options', { deckId: d.id })} onPrelearn={prelearn} onStudy={(d) => go('study', { deckId: d.id, deckName: d.name })} onAdd={() => go('add')} />
    {:else if view.name === 'study'}
      <Study deckId={view.deckId} deckName={view.deckName} temporary={view.temporary} practice={view.practice} plan={view.plan} minutes={view.minutes} pomodoro={overview?.features.pomodoro} {flat} {notify} onExit={() => go('today')} onOptions={(id) => go('options', { deckId: id })} />
    {:else if view.name === 'add'}
      <div class="page"><h1>{t('Karten hinzufügen')}</h1><Editor {flat} {notify} onSaved={refresh} /></div>
    {:else if view.name === 'browse'}
      <Browser {flat} {run} {notify} />
    {:else if view.name === 'notetypes'}
      <NoteTypes {notify} />
    {:else if view.name === 'settings'}
      <Settings tab={view.tab} {notify} {refresh} {checkUpdate} onTour={() => { go('today'); onboarding = 'tour' }} />
    {:else if view.name === 'exams' && overview}
      <Exams {flat} {overview} {run} {notify} onReview={reviewWeak} />
    {:else if view.name === 'friends' && overview}
      <Friends {flat} {linked} enabled={overview.features.friends} online={friends.online} {notify} {refresh} onPing={pingFriends} onSettings={() => go('settings', { tab: 'account' })} />
    {:else if view.name === 'inbox'}
      <Inbox {flat} {notify} {refresh} />
    {:else if view.name === 'stats'}
      <Stats {flat} {notify} weak={overview?.features.weak} onPractice={practice} />
    {:else if view.name === 'options'}
      {#key view.deckId}<DeckOptions deckId={view.deckId} {notify} onBack={() => go('today')} />{/key}
    {/if}
  </main>
</div>

{#if onboarding && overview && view.name === 'today'}
  <Onboarding features={overview.features} choose={onboarding === 'choose'} {refresh} {notify} onDone={() => (onboarding = null)} />
{/if}

{#if importing}
  <ImportDialog path={importing} {flat} {notify} onDone={() => { importing = null; refresh() }} onClose={() => (importing = null)} />
{/if}

<svelte:window
  ondragover={(e) => { if (!e.dataTransfer?.types.includes('Files')) return; e.preventDefault(); dragging = true }}
  ondragleave={(e) => !e.relatedTarget && (dragging = false)}
  ondrop={(e) => {
    e.preventDefault()
    dragging = false
    const file = web && e.dataTransfer?.files?.[0] // the desktop gets the path from app.py instead
    if (file) api.upload_import(file).then((p) => (importing = p), (err) => notify(String(err?.message ?? err), true))
  }} />

{#if dragging}
  <div class="drop" aria-hidden="true"><div>{t('Zum Importieren loslassen')}<span>{t('.apkg, .colpkg oder CSV')}</span></div></div>
{/if}

{#if toast}
  <div class="toast" class:error={toast.error} role="status">{toast.text}</div>
{/if}

<style>
  .shell { display: grid; grid-template-columns: 248px 1fr; height: 100%; transition: grid-template-columns 240ms var(--ease); }
  .shell.studying { grid-template-columns: 0 1fr; }
  /* macOS without title bar: the window buttons sit above the rail, the strip on top moves the window */
  .titlebar { position: fixed; top: 0; left: 0; right: 0; height: 28px; z-index: 15; }
  .mac aside { padding-top: 48px; }
  .mac main { padding-top: 28px; }
  .shell.studying aside { opacity: 0; pointer-events: none; }
  aside {
    border-right: 1px solid var(--rule);
    padding: 24px 14px 16px;
    display: flex; flex-direction: column; gap: 2px;
    overflow: hidden auto; transition: opacity 200ms var(--ease);
  }
  .brand { font-weight: 800; font-size: 18px; letter-spacing: -0.02em; padding: 0 10px 22px 4px; display: flex; align-items: center; gap: 8px; }
  .brand img { margin: -3px; }
  .sync { margin-left: auto; width: 28px; height: 28px; padding: 0; justify-content: center; color: var(--ink-3); }
  .sync:disabled { opacity: 1; }
  .sync.spin :global(svg) { animation: spin 900ms linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  .deckrow { display: flex; align-items: center; }
  .fold { width: 28px; height: 34px; padding: 0 0 0 10px; flex: none; justify-content: flex-start; }
  .fold + .nav { padding-left: 0; }
  .fold .chip { transition: transform 160ms var(--ease), border-radius 160ms var(--ease); }
  .fold:hover .chip { transform: scale(1.3); }
  .fold .chip.open { border-radius: 50%; }
  .nav.sub { color: var(--ink-2); font-size: 13px; padding-left: 42px; }
  nav { display: flex; flex-direction: column; gap: 2px; }
  .nav {
    background: transparent; color: var(--ink); border: 0; font-weight: 500;
    padding: 8px 10px; width: 100%; justify-content: flex-start; text-align: left;
  }
  .nav:hover { background: var(--paper-2); opacity: 1; }
  .nav.on { background: var(--paper-3); font-weight: 650; }
  .nav :global(svg) { color: var(--ink-2); flex: none; }
  .label { font-size: 12px; color: var(--ink-2); margin: 22px 10px 6px; }
  .decks { flex: 1; }
  .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .count { margin-left: auto; color: var(--ink-2); font-size: 13px; font-weight: 500; }
  .update { margin: 8px 0 10px; padding: 12px; border-radius: var(--radius); background: var(--paper-2); display: flex; flex-direction: column; gap: 8px; font-size: 13px; }
  .badge { color: var(--paper); background: var(--ink); border-radius: 99px; padding: 0 7px; font-size: 12px; }
  .badge:empty { display: none; }
  .foot { color: var(--ink-2); }
  .foot.on { color: var(--ink); }
  main { overflow: auto; overflow-x: clip; min-width: 0; } /* never scroll the whole page sideways */
  .page { padding: 32px 40px; max-width: 880px; display: flex; flex-direction: column; gap: 24px; }
  h1 { font-size: 26px; font-weight: 750; letter-spacing: -0.02em; }
  .toast {
    position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%);
    background: var(--ink); color: var(--paper); padding: 10px 16px; border-radius: var(--radius);
    font-weight: 500; box-shadow: 0 6px 24px rgb(0 0 0 / 0.18); max-width: 70ch;
    animation: rise 220ms var(--ease);
  }
  .drop { position: fixed; inset: 12px; border: 2px dashed var(--ink-2); border-radius: 16px; background: color-mix(in srgb, var(--paper) 88%, transparent); display: grid; place-items: center; z-index: 40; pointer-events: none; }
  .drop div { font-size: 22px; font-weight: 700; display: flex; flex-direction: column; align-items: center; gap: 6px; }
  .drop span { font-size: 14px; font-weight: 500; color: var(--ink-2); }
  .toast.error { background: var(--m-red); color: #fff; }
  @keyframes rise { from { transform: translate(-50%, 8px); opacity: 0; } }
  .more, .menu { display: none; }
  /* phones and portrait tablets: the rail becomes a tab bar at the bottom; decks are listed on "Heute" anyway */
  @media (max-width: 860px) {
    .shell, .shell.studying { grid-template-columns: 1fr; grid-template-rows: 1fr auto; }
    main { grid-row: 1; }
    aside {
      grid-row: 2; flex-direction: row; align-items: stretch; gap: 0; overflow: visible;
      padding: 4px 4px calc(4px + env(safe-area-inset-bottom)); border-right: 0; border-top: 1px solid var(--rule);
    }
    .shell.studying aside { display: none; }
    aside nav { display: contents; }
    aside nav.decks, .brand, .label { display: none; }
    .nav, .foot {
      flex: 1 1 0; min-width: 0; flex-direction: column; justify-content: center; gap: 3px; position: relative;
      height: auto; padding: 6px 2px; font-size: 11px; font-weight: 500; text-align: center;
    }
    .nav.on { background: transparent; color: var(--ink); font-weight: 650; }
    .nav.on :global(svg) { color: var(--ink); }
    .nav :global(svg) { width: 20px; height: 20px; }
    .badge { position: absolute; top: 2px; left: calc(50% + 6px); margin: 0; padding: 0 5px; font-size: 10px; }
    .update { position: fixed; top: 8px; left: 8px; right: 8px; z-index: 30; margin: 0; flex-direction: row; align-items: center; justify-content: space-between; box-shadow: 0 6px 24px rgb(0 0 0 / 0.14); }
    .page { padding: 20px 16px 32px; }
    .toast { bottom: calc(80px + env(safe-area-inset-bottom)); max-width: calc(100vw - 32px); }
    .foot, .extra { display: none; }
    .more { display: flex; }
    .menu:popover-open {
      display: flex; flex-direction: column; min-width: 220px; padding: 6px; margin: 0;
      inset: auto 8px calc(68px + env(safe-area-inset-bottom)) auto;
      background: var(--paper); color: var(--ink); border: 1px solid var(--rule); border-radius: 12px; box-shadow: 0 10px 32px rgb(0 0 0 / 0.18);
    }
    .menu button { display: flex; align-items: center; gap: 12px; height: 46px; padding: 0 12px; font-size: 16px; font-weight: 500; border-radius: var(--radius); justify-content: flex-start; }
    .menu button :global(svg) { color: var(--ink-2); }
    .menu .badge { position: static; margin-left: auto; }
  }
</style>
