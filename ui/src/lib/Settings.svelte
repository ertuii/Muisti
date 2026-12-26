<script>
  import { Bell, Copy, GraduationCap, Inbox, Keyboard, ListChecks, Target, Timer, Trophy, Users } from '@lucide/svelte'
  import { api, web, EXTRAS as ALL_EXTRAS } from './api.js'
  import AnkiMigration from './AnkiMigration.svelte'
  import { applyTheme } from './theme.js'
  import { LANGUAGES, lang, t } from './i18n.js'

  let { notify, refresh, checkUpdate, onTour, tab: startTab = 'general' } = $props()

  const TABS = [['general', t('Allgemein')], ['study', t('Lernen')], ['extras', t('Extras')], ['account', t('Konto')], ['claude', 'Claude'], ['data', t('Daten')]]
  // svelte-ignore state_referenced_locally
  let tab = $state(startTab)
  function tabKey(e) {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key]
    if (!step) return
    e.preventDefault()
    const i = (TABS.findIndex(([k]) => k === tab) + step + TABS.length) % TABS.length
    tab = TABS[i][0]
    e.currentTarget.children[i].focus()
  }

  let cloud = $state(null) // e-mail of the Muisti account
  let cEmail = $state('')
  let cPass = $state('')
  let cSyncing = $state(false)
  let newPass = $state('')
  let account = $state(null)
  let user = $state('')
  let pass = $state('')
  let syncing = $state(false)
  let full = $state(null) // {direction, message} when AnkiWeb needs a one-way sync
  let backups = $state([])
  let backingUp = $state(false)
  let confirmRestore = $state(null)
  let storage = $state(null)
  let moveTarget = $state(null) // {folder, has_collection, synced_folder}
  let moving = $state(false)
  let claude = $state(null)
  let connecting = $state(null)
  const connectorUrl = `${web ? location.origin : 'https://app.muisti.de'}/mcp` // web-api/connector.py
  let grants = $state(null) // web: Claude connectors the user allowed (Supabase OAuth grants)
  let prefs = $state(null)
  let cardCount = $state(0)
  let prefTimer
  let features = $state(null)
  let version = $state('')
  let theme = $state('system')
  api.theme().then((t) => (theme = t))
  // same keys as the onKey handlers in Study, Today, Editor, IOEditor and Browser
  const KEYS = [
    [t('Lernen'), [
      [[t('Leertaste'), '↵'], t('Antwort zeigen, danach „Gut“')],
      [['1', '2', '3', '4'], [t('Nochmal'), t('Schwer'), t('Gut'), t('Einfach')].join(', ')],
      [['E'], t('Notiz bearbeiten')],
      [['-'], t('Bis morgen zurückstellen')],
      [['@'], t('Karte aussetzen')],
      [['!'], t('Notiz aussetzen')],
      [['A'], t('Automatisch weiter')],
      [['O'], t('Stapel-Optionen')],
      [['I'], t('Kartenstatistik')],
      [['⌥⌘I'], t('Vorherige Kartenstatistik')],
      [['⌘1', '…', '⌘7'], t('Markierung setzen')],
      [['⌘0'], t('Keine Markierung')],
      [['⇧⌘D'], t('Fälligkeitsdatum setzen …')],
      [['⌥⌘N'], t('Lernfortschritt zurücksetzen …')],
      [['⌘Z'], t('Letzte Antwort rückgängig')],
      [['Esc'], t('Zurück zur Übersicht')],
    ]],
    [t('Heute'), [
      [[t('Leertaste')], t('Nächsten fälligen Stapel lernen')],
      [['A'], t('Karten hinzufügen')],
    ]],
    [t('Editor'), [
      [['⌘↵'], t('Speichern bzw. hinzufügen')],
      [['⌘⇧C'], t('Markierten Text zur Lücke machen')],
      [['⌘V'], t('Bild einfügen')],
      [['⌫'], t('Bild-Verdeckung') + ': ' + t('ausgewählten Bereich löschen')],
      [['Esc'], t('Schließen')],
    ]],
    [t('Browser'), [
      [['⌘A'], t('Alle Karten auswählen')],
      [['⌘', t('Klick')], t('Mehrere Karten auswählen')],
    ]],
  ]
  let keysDialog = $state()
  const THEMES = [{ v: 'system', label: t('Wie System') }, { v: 'light', label: t('Hell') }, { v: 'dark', label: t('Dunkel') }]

  // every string is picked once per page load (i18n.js): save, then reload
  async function setLanguage(l) {
    try {
      await api.set_language(l)
      location.reload()
    } catch (e) {
      fail(e)
    }
  }

  async function setTheme(t) {
    theme = t
    applyTheme(t)
    try {
      await api.set_theme(t)
    } catch (e) {
      fail(e)
    }
  }

  let view = $state(null) // core.card_view: size of the cards, what swipes do
  const SIZES = [[85, t('Klein')], [100, t('Normal')], [125, t('Groß')], [150, t('Sehr groß')]]
  const SWIPES = [['off', t('Nichts tun')], ['again', t('Nochmal')], ['hard', t('Schwer')], ['good', t('Gut')], ['easy', t('Einfach')], ['bury', t('Bis morgen zurückstellen')]]
  async function saveView() {
    try {
      await api.set_card_view($state.snapshot(view))
      notify(t('Gespeichert'))
    } catch (e) {
      fail(e)
      view = await api.card_view()
    }
  }

  async function saveFeatures() {
    try {
      await api.save_features($state.snapshot(features))
      await refresh()
      notify(t('Gespeichert'))
    } catch (e) {
      fail(e)
    }
  }
  let pomo = $state(null) // pomodoro durations in minutes
  const POMO_FIELDS = [
    ['focus', 'Lernen (Minuten)', 120], ['short', 'Kurze Pause (Minuten)', 120],
    ['long', 'Lange Pause (Minuten)', 120], ['every', 'Lange Pause nach … Runden', 10],
  ]
  async function savePomodoro() {
    try {
      await api.set_pomodoro($state.snapshot(pomo))
      notify(t('Gespeichert'))
    } catch (e) {
      fail(t('Bitte eine ganze Zahl im erlaubten Bereich eingeben.'))
      pomo = await api.pomodoro()
    }
  }
  let goal = $state(null) // daily goal: {kind, n}
  async function saveGoal() {
    try {
      await api.set_goal($state.snapshot(goal))
      await refresh()
      notify(t('Gespeichert'))
    } catch (e) {
      fail(t('Bitte eine ganze Zahl im erlaubten Bereich eingeben.'))
      goal = await api.goal()
    }
  }
  // 0 = Monday, as core.reminder; 1 January 2024 was one
  const DAYS = [0, 1, 2, 3, 4, 5, 6].map((d) => ({ d, short: new Date(2024, 0, 1 + d).toLocaleDateString(lang, { weekday: 'short' }), long: new Date(2024, 0, 1 + d).toLocaleDateString(lang, { weekday: 'long' }) }))
  function toggleDay(d) {
    rem.days = rem.days.includes(d) ? rem.days.filter((x) => x !== d) : [...rem.days, d]
    saveReminder()
  }
  let rem = $state(null) // daily reminder: {time, badge, days}
  let pushState = $state('') // web: '', 'ok', 'denied', 'unsupported', 'error'
  const push = web ? import('../web/push.js') : null
  async function toggleExtra(key) {
    if (web && key === 'reminder') {
      // first, still inside the click: Safari only asks for permission from a user gesture
      try {
        const p = await push
        if (features.reminder) pushState = await p.subscribe()
        else await p.unsubscribe()
      } catch (e) {
        console.warn('push', e)
        pushState = 'error'
      }
    }
    await saveFeatures()
  }
  async function saveReminder() {
    try {
      await api.set_reminder($state.snapshot(rem))
      await refresh()
      notify(t('Gespeichert'))
    } catch (e) {
      fail(e)
      rem = await api.reminder()
    }
  }
  if (web) push.then((p) => {
    if (!p.supported()) pushState = 'unsupported'
    else if (Notification.permission === 'denied') pushState = 'denied'
    else if (Notification.permission === 'granted') pushState = 'ok'
  })
  let checking = $state(false)

  async function lookForUpdate() {
    checking = true
    try {
      const u = await checkUpdate(true)
      notify(u ? t('Version {v} ist verfügbar. Klicke links auf „Aktualisieren“.', { v: u.version }) : t('Du hast die neueste Version.'))
    } catch (e) {
      fail(e)
    } finally {
      checking = false
    }
  }

  async function load() {
    cloud = await api.cloud_account()
    ;[account, backups, storage, claude, prefs, cardCount] = await Promise.all([
      api.sync_account(), api.backups(), api.storage(), api.claude_status(), api.preferences(), api.stats().then((s) => s.cards),
    ])
    if (web) loadGrants().catch(() => {})
  }

  // Preferences save themselves shortly after each change.
  function savePrefs() {
    clearTimeout(prefTimer)
    prefTimer = setTimeout(async () => {
      try {
        await api.save_preferences($state.snapshot(prefs))
        notify(t('Einstellung gespeichert'))
      } catch (e) {
        fail(e)
      }
    }, 400)
  }

  async function chooseFolder() {
    try {
      const folder = await api.pick_folder()
      if (!folder) return
      const check = await api.check_storage_target(folder)
      if (check.same) return notify(t('Das ist bereits der Speicherort.'))
      moveTarget = { folder, ...check }
    } catch (e) {
      fail(e)
    }
  }

  async function applyStorage(mode, folder = moveTarget.folder) {
    moving = true
    try {
      notify(await api.change_storage(folder, mode))
      moveTarget = null
      await Promise.all([load(), refresh()])
    } catch (e) {
      fail(e)
    } finally {
      moving = false
    }
  }

  async function connect(target) {
    connecting = target
    try {
      notify(await api.connect_claude(target))
      claude = await api.claude_status()
    } catch (e) {
      fail(e)
    } finally {
      connecting = null
    }
  }

  async function loadGrants() {
    const { sb } = await import('../web/db.js')
    grants = (await sb.auth.oauth.listGrants()).data ?? [] // empty until the OAuth server is on
  }

  async function revoke(clientId) {
    const { sb } = await import('../web/db.js')
    const { error } = await sb.auth.oauth.revokeGrant({ clientId })
    if (error) return fail(error)
    notify(t('Zugriff entzogen'))
    await loadGrants()
  }

  async function disconnect(target) {
    try {
      await api.disconnect_claude(target)
      claude = await api.claude_status()
    } catch (e) {
      fail(e)
    }
  }

  const fail = (e) => notify(String(e?.message ?? e), true)

  async function cloudLogin(register) {
    try {
      if (register === 'google') await api.cloud_login_google()
      else if (register && !(await api.cloud_register(cEmail, cPass))) {
        notify(t('Fast fertig: Bestätige deine E-Mail über den Link im Postfach und melde dich dann hier an.'))
        return
      }
      else if (!register) await api.cloud_login(cEmail, cPass)
      cPass = ''
      await load()
      await cloudSync()
    } catch (e) {
      fail(e)
    }
  }

  async function cloudSync() {
    cSyncing = true
    try {
      const r = await api.cloud_sync()
      notify(r.sent || r.received || r.media ? t('Synchronisiert: {sent} gesendet, {received} empfangen', r) : t('Alles aktuell'))
      await refresh()
    } catch (e) {
      fail(e)
    } finally {
      cSyncing = false
    }
  }

  async function changePassword() {
    try {
      await api.change_password(newPass)
      newPass = ''
      notify(t('Passwort geändert'))
    } catch (e) {
      fail(e)
    }
  }

  let deleting = $state(null) // "Konto löschen": the typed e-mail while the question is open
  let deleteBusy = $state(false)
  async function deleteAccount() {
    deleteBusy = true
    try {
      await api.cloud_delete_account() // the web app reloads into the sign-in
      deleting = null
      notify(t('Konto gelöscht'))
      await Promise.all([load(), refresh()])
    } catch (e) {
      fail(e)
    } finally {
      deleteBusy = false
    }
  }

  async function cloudLogout() {
    await api.cloud_logout()
    await load()
  }

  async function login() {
    try {
      await api.sync_login(user, pass)
      pass = ''
      notify(t('Bei AnkiWeb angemeldet'))
      await load()
    } catch (e) {
      fail(e)
    }
  }

  async function sync() {
    syncing = true
    full = null
    try {
      const r = await api.sync()
      if (r.full_required) full = r
      else notify(r.message || t('Synchronisiert'))
      await refresh()
    } catch (e) {
      fail(e)
    } finally {
      syncing = false
    }
  }

  async function fullSync(upload) {
    syncing = true
    try {
      await api.full_sync(upload)
      full = null
      notify(upload ? t('Zu AnkiWeb hochgeladen') : t('Von AnkiWeb heruntergeladen'))
      await refresh()
    } catch (e) {
      fail(e)
    } finally {
      syncing = false
    }
  }

  async function logout() {
    await api.sync_logout()
    full = null
    await load()
  }

  async function backupNow() {
    backingUp = true
    try {
      await api.backup(true)
      notify(t('Sicherung erstellt'))
      await load()
    } catch (e) {
      fail(e)
    } finally {
      backingUp = false
    }
  }

  async function restore(b) {
    if (confirmRestore !== b.path) return (confirmRestore = b.path)
    confirmRestore = null
    try {
      await api.restore_backup(b.path)
      notify(t('Sicherung wiederhergestellt'))
      await Promise.all([load(), refresh()])
    } catch (e) {
      fail(e)
    }
  }

  async function exportAll() {
    const path = await api.pick_export_file(t('Muisti-Sammlung'), 'colpkg')
    if (!path) return
    try {
      await api.export_collection(path, true)
      notify(t('Sammlung exportiert'))
    } catch (e) {
      fail(e)
    }
  }

  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text)
      notify(t('Kopiert'))
    } catch {
      notify(t('Kopieren nicht möglich – bitte markieren und kopieren'), true)
    }
  }

  const when = (secs) => new Date(secs * 1000).toLocaleString(lang, { dateStyle: 'medium', timeStyle: 'short' })
  const CLIENTS = [
    { key: 'desktop', name: 'Claude Desktop', hint: t('Die Claude-App für Mac und Windows. Danach Claude Desktop einmal neu starten.') },
    { key: 'code', name: 'Claude Code', hint: t('Claude im Terminal oder in der IDE. Gilt für alle neuen Sitzungen.') },
  ]

  load()
  api.app_version().then((v) => (version = v))
  api.features().then((f) => (features = f))
  api.pomodoro().then((p) => (pomo = p))
  api.reminder().then((r) => (rem = r))
  api.goal().then((g) => (goal = g))
  api.card_view().then((v) => (view = v))

  const ICONS = { exams: GraduationCap, plan: ListChecks, weak: Target, inbox: Inbox, pomodoro: Timer, reminder: Bell, goal: Trophy, friends: Users }
  const EXTRAS = ALL_EXTRAS.map((x) => ({ ...x, name: t(x.name), hint: t(x.hint) }))
</script>

<div class="settings">
  <header class="head">
    <h1>{t('Einstellungen')}</h1>
    <button class="ghost sm keys-btn" onclick={() => keysDialog.showModal()}><Keyboard size={15} />{t('Tastenkürzel')}</button>
  </header>

  <dialog bind:this={keysDialog} class="keys" aria-label={t('Tastenkürzel')} onclick={(e) => e.target === keysDialog && keysDialog.close()}
    onkeydown={(e) => e.key === 'Escape' && keysDialog.close()}>
    <div class="keys-head"><h2>{t('Tastenkürzel')}</h2><button class="ghost sm" onclick={() => keysDialog.close()}>{t('Schließen')}</button></div>
    <p class="muted small">{t('Unter Windows steht Strg für ⌘.')}</p>
    <div class="keys-grid">
      {#each KEYS as [title, rows]}
        <div>
          <h3>{title}</h3>
          <dl>
            {#each rows as [combo, label]}
              <div><dt>{#each combo as k}{#if k === '…' || k === t('Klick')}{k}{:else}<kbd>{k}</kbd>{/if}{/each}</dt><dd>{label}</dd></div>
            {/each}
          </dl>
        </div>
      {/each}
    </div>
  </dialog>

  <div class="tabs" role="tablist" tabindex="-1" aria-label={t('Einstellungen')} onkeydown={tabKey}>
    {#each TABS as [k, label]}
      <button role="tab" id="tab-{k}" aria-controls="set-{k}" aria-selected={tab === k} tabindex={tab === k ? 0 : -1} class:on={tab === k} onclick={() => (tab = k)}>{label}</button>
    {/each}
  </div>

  <div class="panel" role="tabpanel" id="set-general" aria-labelledby="tab-general" hidden={tab !== 'general'}>
  <section>
    <h2>{t('Darstellung')}</h2>
    <div class="look">
      <span class="muted">{t('Farbschema')}</span>
      <div class="seg" role="radiogroup" aria-label={t('Farbschema')}>
        {#each THEMES as th}
          <button role="radio" aria-checked={theme === th.v} class:on={theme === th.v} onclick={() => setTheme(th.v)}>{th.label}</button>
        {/each}
      </div>
      <span class="muted">{t('Sprache')}</span>
      <div class="seg" role="radiogroup" aria-label={t('Sprache')}>
        {#each Object.entries(LANGUAGES) as [code, name]}
          <button role="radio" aria-checked={lang === code} class:on={lang === code} {lang} onclick={() => setLanguage(code)}>{name}</button>
        {/each}
      </div>
      {#if view}
        <span class="muted">{t('Kartenschrift')}</span>
        <div class="seg" role="radiogroup" aria-label={t('Kartenschrift')}>
          {#each SIZES as [size, label]}
            <button role="radio" aria-checked={view.size === size} class:on={view.size === size} onclick={() => { view.size = size; saveView() }}>{label}</button>
          {/each}
        </div>
      {/if}
    </div>
  </section>

  <section>
    <h2>{t('Version')}</h2>
    <div class="row">
      <span class="num">Muisti {version}</span>
      {#if !web}<button class="ghost sm" disabled={checking} onclick={lookForUpdate}>{checking ? t('Suche …') : t('Nach Updates suchen')}</button>{/if}
    </div>
    <p class="muted small">{web ? t('Gibt es eine neue Version, erscheint links „Aktualisieren“: ein Klick lädt die Seite neu.') : t('Die App sucht beim Start selbst nach neuen Versionen. Deine Karten bleiben beim Update unberührt.')}</p>
    <p class="muted small"><a href="https://muisti.de/impressum.html" target="_blank" rel="noopener">{t('Impressum')}</a> · <a href="https://muisti.de/datenschutz.html" target="_blank" rel="noopener">{t('Datenschutz')}</a></p>
  </section>
  </div>

  <div class="panel" role="tabpanel" id="set-study" aria-labelledby="tab-study" hidden={tab !== 'study'}>
  {#if prefs}
    <section oninput={savePrefs} onchange={savePrefs}>
      <h2>{t('Lernen')}</h2>
      <div class="fields">
        <label>{t('Neuer Tag beginnt um')}
          <select bind:value={prefs.scheduling.rollover}>{#each Array(24) as _, h}<option value={h}>{t('{h}:00 Uhr', { h })}</option>{/each}</select>
        </label>
        <label>{t('Vorauslernen bis (Minuten)')}
          <input type="number" min="0" value={Math.round(prefs.scheduling.learn_ahead_secs / 60)}
            oninput={(e) => (prefs.scheduling.learn_ahead_secs = Number(e.currentTarget.value) * 60)} />
          <small>{t('Lernkarten, die bald fällig werden, schon vorher zeigen.')}</small>
        </label>
        <label>{t('Zeitlimit pro Sitzung (Minuten, 0 = aus)')}
          <input type="number" min="0" value={Math.round(prefs.reviewing.time_limit_secs / 60)}
            oninput={(e) => (prefs.reviewing.time_limit_secs = Number(e.currentTarget.value) * 60)} />
        </label>
      </div>
      <div class="checks">
        <label class="check"><input type="checkbox" bind:checked={prefs.scheduling.day_learn_first} />{t('Lernkarten (über Tage) vor Wiederholungen zeigen')}</label>
        <label class="check"><input type="checkbox" bind:checked={prefs.reviewing.show_remaining_due_counts} />{t('Verbleibende Karten beim Lernen anzeigen')}</label>
        <label class="check"><input type="checkbox" bind:checked={prefs.reviewing.show_intervals_on_buttons} />{t('Nächstes Intervall über den Antworttasten anzeigen')}</label>
        <label class="check"><input type="checkbox" bind:checked={prefs.reviewing.hide_audio_play_buttons} />{t('Wiedergabeknöpfe auf Karten ausblenden')}</label>
        <label class="check"><input type="checkbox" bind:checked={prefs.reviewing.load_balancer_enabled} />{t('Wiederholungen gleichmäßig auf Tage verteilen (Lastverteilung)')}</label>
        <label class="check"><input type="checkbox" bind:checked={prefs.reviewing.fsrs_short_term_with_steps_enabled} />{t('FSRS auch für Lernschritte am selben Tag nutzen')}</label>
        {#if features}
          <label class="extra"><input type="checkbox" bind:checked={features.hard_wrong} onchange={saveFeatures} />
            <span>{t('„Schwer“ als falsch werten')}<small class="muted">{t('Antworten mit „Schwer“ zählen in Statistik und Schwachstellen als falsch und kommen beim Üben dran. Wann Karten wieder fällig werden, ändert sich nicht.')}</small></span>
          </label>
        {/if}
      </div>
    </section>

    {#if view}
      <section>
        <h2>{t('Wischgesten')}</h2>
        <p class="muted">{t('Auf Handy und Tablet: So bewertest du eine Karte durch Wischen, sobald die Antwort zu sehen ist.')}</p>
        <div class="fields">
          {#each [['left', t('Nach links wischen')], ['right', t('Nach rechts wischen')]] as [side, label]}
            <label>{label}
              <select bind:value={view[side]} onchange={saveView}>{#each SWIPES as [v, name]}<option value={v}>{name}</option>{/each}</select>
            </label>
          {/each}
        </div>
      </section>
    {/if}

    <section oninput={savePrefs} onchange={savePrefs}>
      <h2>{t('Editor und Suche')}</h2>
      <div class="fields">
        <label>{t('Standardsuche im Browser')}<input bind:value={prefs.editing.default_search_text} placeholder={t('z. B. is:due')} /></label>
      </div>
      <div class="checks">
        <label class="check"><input type="checkbox" bind:checked={prefs.editing.adding_defaults_to_current_deck} />{t('Beim Hinzufügen den zuletzt benutzten Stapel vorschlagen')}</label>
        <label class="check"><input type="checkbox" bind:checked={prefs.editing.paste_strips_formatting} />{t('Formatierung beim Einfügen entfernen')}</label>
        <label class="check"><input type="checkbox" bind:checked={prefs.editing.ignore_accents_in_search} />{t('Akzente bei der Suche ignorieren (é = e)')}</label>
      </div>
    </section>
  {/if}
  </div>

  <div class="panel" role="tabpanel" id="set-extras" aria-labelledby="tab-extras" hidden={tab !== 'extras'}>
  {#if features}
    <section>
      <div class="head"><h2>{t('Zusatzfunktionen')}</h2><button class="plain sm tour" onclick={onTour}>{t('Einführung ansehen')}</button></div>
      <p class="muted">{t('Funktionen, die es in Anki nicht gibt. Schalte nur ein, was du brauchst.')}</p>
      <div class="tiles">
        {#each EXTRAS as x (x.key)}
          {@const Icon = ICONS[x.key]}
          <div class="tile" class:on={features[x.key]}>
            <label>
              <Icon size={18} aria-hidden="true" /><b>{x.name}</b>
              <input class="switch" type="checkbox" role="switch" bind:checked={features[x.key]} onchange={() => toggleExtra(x.key)} />
              <small class="muted">{x.hint}</small>
            </label>
            {#if x.key === 'pomodoro' && features.pomodoro && pomo}
              <div class="pomo">
                {#each POMO_FIELDS as [k, label, max]}
                  <label>{t(label)}<input type="number" min="1" {max} step="1" bind:value={pomo[k]} onchange={savePomodoro} /></label>
                {/each}
              </div>
            {/if}
            {#if x.key === 'goal' && features.goal && goal}
              <div class="pomo">
                <label>{t('Pro Tag')}<input type="number" min="1" max="9999" step="1" bind:value={goal.n} onchange={saveGoal} /></label>
                <label>{t('Gezählt werden')}
                  <select bind:value={goal.kind} onchange={saveGoal}><option value="cards">{t('Karten')}</option><option value="minutes">{t('Minuten')}</option></select>
                </label>
              </div>
            {/if}
            {#if x.key === 'reminder' && features.reminder && rem}
              <div class="pomo reminder">
                <label>{t('Erinnern um')}<input type="time" bind:value={rem.time} onchange={saveReminder} /></label>
                <div class="days" role="group" aria-label={t('Wochentage')}>
                {#each DAYS as x}
                  <button class="ghost" class:on={rem.days.includes(x.d)} aria-pressed={rem.days.includes(x.d)} aria-label={x.long}
                    disabled={rem.days.length === 1 && rem.days[0] === x.d} onclick={() => toggleDay(x.d)}>{x.short}</button>
                {/each}
              </div>
              <label class="extra"><input type="checkbox" bind:checked={rem.badge} onchange={saveReminder} />
                  <span>{t('Offene Karten am App-Symbol zeigen')}</span>
                </label>
              </div>
              <div class="pomo-note">
                {#if !web}
                  <small class="muted">{t('Die Erinnerung kommt auch, wenn Muisti geschlossen ist.')}</small>
                {:else if pushState === 'ok'}
                  <small class="muted">{t('Dieses Gerät bekommt die Erinnerung, auch wenn Muisti geschlossen ist.')}</small>
                {:else if pushState === 'unsupported'}
                  {#await push then p}
                    <small class="muted">{p.needsHomeScreen()
                      ? t('Auf iPhone und iPad: Muisti erst über „Teilen → Zum Home-Bildschirm“ hinzufügen und von dort öffnen.')
                      : t('Dieser Browser kann keine Mitteilungen empfangen.')}</small>
                  {/await}
                {:else if pushState === 'denied'}
                  <small class="muted">{t('Mitteilungen sind für Muisti blockiert. Erlaube sie in den Einstellungen des Browsers bzw. des Systems.')}</small>
                {:else}
                  <button class="ghost sm" onclick={() => toggleExtra('reminder')}>{t('Auf diesem Gerät erinnern')}</button>
                  {#if pushState === 'error'}<small class="muted">{t('Das hat nicht geklappt. Bitte später noch einmal versuchen.')}</small>{/if}
                {/if}
              </div>
            {/if}
          </div>
        {/each}
      </div>
    </section>
  {/if}
  </div>

  <div class="panel" role="tabpanel" id="set-account" aria-labelledby="tab-account" hidden={tab !== 'account'}>
  <section>
    <h2>{t('Muisti-Konto')}</h2>
    {#if web}
      <p class="muted">{t('Änderungen gehen sofort online. Was du in der Desktop-App lernst, erscheint hier, sobald sie synchronisiert hat.')}</p>
    {:else}
      <p class="muted">{t('Lernen im Browser und auf mehreren Rechnern: Mit Konto gleicht Muisti deine Karten beim Start, alle paar Minuten und beim Beenden ab.')}</p>
    {/if}
    {#if cloud}
      <div class="row">
        <span>{t('Angemeldet als')} <b>{cloud}</b></span>
        <button disabled={cSyncing} onclick={cloudSync}>{cSyncing ? t('Synchronisiere …') : t('Jetzt synchronisieren')}</button>
        <button class="ghost" onclick={cloudLogout}>{t('Abmelden')}</button>
      </div>
      {#if web}
        <form class="login" onsubmit={(e) => { e.preventDefault(); changePassword() }}>
          <input type="password" bind:value={newPass} placeholder={t('Neues Passwort')} autocomplete="new-password" aria-label={t('Neues Passwort')} />
          <button type="submit" class="ghost" disabled={newPass.length < 8}>{t('Passwort ändern')}</button>
        </form>
      {/if}
      {#if deleting === null}
        <div class="row"><button class="danger sm" onclick={() => (deleting = '')}>{t('Konto löschen …')}</button></div>
      {:else}
        <form class="choice" onsubmit={(e) => { e.preventDefault(); deleteAccount() }}>
          <b>{t('Konto endgültig löschen?')}</b>
          <p>{web ? t('Alle Karten, Medien, der Lernverlauf und deine Freunde werden online gelöscht. Das lässt sich nicht rückgängig machen. Exportiere vorher deine Sammlung unter „Daten“, wenn du sie behalten willst.')
            : t('Alle Karten, Medien, der Lernverlauf und deine Freunde werden online gelöscht. Das lässt sich nicht rückgängig machen. Die Sammlung auf diesem Computer bleibt.')}</p>
          <label class="confirm">{t('Gib zur Bestätigung deine E-Mail ein:')} <input type="email" autocomplete="off" bind:value={deleting} placeholder={cloud} /></label>
          <div class="row">
            <button type="submit" disabled={deleteBusy || deleting.trim().toLowerCase() !== cloud.toLowerCase()}>{deleteBusy ? t('Lösche …') : t('Endgültig löschen')}</button>
            <button type="button" class="ghost" disabled={deleteBusy} onclick={() => (deleting = null)}>{t('Abbrechen')}</button>
          </div>
        </form>
      {/if}
    {:else if account}
      <p class="muted small">{t('Du bist bei AnkiWeb angemeldet. Melde dich dort ab, um stattdessen ein Muisti-Konto zu nutzen.')}</p>
    {:else}
      <form class="login" onsubmit={(e) => { e.preventDefault(); cloudLogin(false) }}>
        <input type="email" bind:value={cEmail} placeholder={t('E-Mail')} autocomplete="username" aria-label={t('E-Mail fürs Muisti-Konto')} />
        <input type="password" bind:value={cPass} placeholder={t('Passwort')} autocomplete="current-password" aria-label={t('Passwort fürs Muisti-Konto')} />
        <button type="submit" disabled={!cEmail || !cPass}>{t('Anmelden')}</button>
        <button type="button" class="ghost" disabled={!cEmail || cPass.length < 8} onclick={() => cloudLogin(true)}>{t('Konto erstellen')}</button>
        <button type="button" class="ghost" onclick={() => cloudLogin('google')}>{t('Weiter mit Google')}</button>
      </form>
      <p class="muted small">{t('Passwort mit mindestens 8 Zeichen. Gespeichert wird nur ein Anmeldeschlüssel.')}</p>
    {/if}
  </section>

  {#if !cloud && !web}
  <section>
    <h2>{t('AnkiWeb-Synchronisierung')}</h2>
    <p class="muted">{t('Optional. Hält diese Sammlung mit AnkiWeb und der Anki-App auf dem Handy abgeglichen. Ohne Anmeldung bleibt alles nur auf diesem Laptop.')}</p>
    {#if account}
      <div class="row">
        <span>{t('Angemeldet als')} <b>{account}</b></span>
        <button disabled={syncing} onclick={sync}>{syncing ? t('Synchronisiere …') : t('Jetzt synchronisieren')}</button>
        <button class="ghost" onclick={logout}>{t('Abmelden')}</button>
      </div>
      {#if full}
        <div class="choice" role="alert">
          <b>{t('Einmalige Komplettsynchronisierung nötig.')}</b>
          <p>{full.message || t('Die Sammlungen auf AnkiWeb und hier lassen sich nicht zusammenführen. Wähle, welche Seite gilt; die andere wird ersetzt.')}</p>
          <div class="row">
            <button class={full.direction === 'download' ? '' : 'ghost'} disabled={syncing} onclick={() => fullSync(false)}>{t('Von AnkiWeb laden (ersetzt diese Sammlung)')}</button>
            <button class={full.direction === 'upload' ? '' : 'ghost'} disabled={syncing} onclick={() => fullSync(true)}>{t('Hochladen (ersetzt AnkiWeb)')}</button>
          </div>
        </div>
      {/if}
    {:else}
      <form class="login" onsubmit={(e) => { e.preventDefault(); login() }}>
        <input type="email" bind:value={user} placeholder={t('E-Mail')} autocomplete="username" aria-label={t('AnkiWeb-E-Mail')} />
        <input type="password" bind:value={pass} placeholder={t('Passwort')} autocomplete="current-password" aria-label={t('AnkiWeb-Passwort')} />
        <button type="submit" disabled={!user || !pass}>{t('Anmelden')}</button>
      </form>
      <p class="muted small">{t('Das Passwort wird nicht gespeichert, nur ein Anmeldeschlüssel von AnkiWeb.')}</p>
    {/if}
  </section>
  {/if}
  </div>

  <div class="panel" role="tabpanel" id="set-claude" aria-labelledby="tab-claude" hidden={tab !== 'claude'}>
  <section>
    <h2>{t('Claude verbinden')}</h2>
    <p class="muted">{web ? t('Einmal einrichten, dann kann Claude deine Karten anlegen, durchsuchen und bearbeiten. Frag danach einfach: „Erstelle 10 Karten zu Integralrechnung im Stapel Analysis II.“') : t('Ein Klick, und Claude kann deine Karten anlegen, durchsuchen und bearbeiten. Frag danach einfach: „Erstelle 10 Karten zu Integralrechnung im Stapel Analysis II.“')}</p>
    {#if web}
      <ol class="steps muted">
        <li>{t('Öffne in Claude (claude.ai oder die App) Einstellungen → Konnektoren → Eigenen Konnektor hinzufügen.')}</li>
        <li>{t('Gib als Namen „Muisti“ ein und füge diese Adresse ein:')}</li>
      </ol>
      <div class="cmd"><code>{connectorUrl}</code><button class="plain sm" aria-label={t('Adresse kopieren')} onclick={() => copy(connectorUrl)}><Copy size={16} /></button></div>
      <ol class="steps muted" start="3"><li>{t('Melde dich mit deinem Muisti-Konto an und tippe auf „Zulassen“. Danach geht es auch in der Claude-App auf dem Handy.')}</li></ol>
      {#if grants?.length}
        <ul class="clients">
          {#each grants as g}
            <li>
              <div><b>{g.client.name || 'Claude'}</b><span class="state on">{t('verbunden')}</span></div>
              <button class="ghost sm" onclick={() => revoke(g.client.id)}>{t('Zugriff entziehen')}</button>
            </li>
          {/each}
        </ul>
      {/if}
    {/if}
    {#if !web && cloud}
      <p class="muted small">{t('Mit deinem Muisti-Konto geht Claude auch online, im Browser und auf dem Handy: In Claude unter Einstellungen → Konnektoren einen eigenen Konnektor mit dieser Adresse hinzufügen. Nutze in Claude nur eins von beidem: Die Verbindung hier meint die Sammlung auf diesem Laptop, die online dein Konto. Trenne dann hier Claude Desktop und Claude Code.')}</p>
      <div class="cmd"><code>{connectorUrl}</code><button class="plain sm" aria-label={t('Adresse kopieren')} onclick={() => copy(connectorUrl)}><Copy size={16} /></button></div>
    {/if}
    {#if claude?.unstable_location}
      <p class="choice">{t('Verschiebe Muisti zuerst in den Ordner „Programme“ und öffne es von dort. Sonst zeigt Claude ins Leere, sobald die App verschoben wird.')}</p>
    {/if}
    {#if claude}
      <ul class="clients">
        {#each CLIENTS as c}
          {@const st = claude[c.key]}
          <li>
            <div>
              <b>{c.name}</b>
              <span class="state {st.state}">{!st.installed ? t('nicht installiert') : st.state === 'on' ? t('verbunden') : st.state === 'outdated' ? t('Pfad veraltet') : t('nicht verbunden')}</span>
              <p class="muted small">{c.hint}</p>
            </div>
            {#if st.state === 'on'}
              <button class="ghost sm" onclick={() => disconnect(c.key)}>{t('Trennen')}</button>
            {:else}
              <button class="sm" disabled={!st.installed || connecting === c.key} onclick={() => connect(c.key)}>
                {connecting === c.key ? t('Verbinde …') : st.state === 'outdated' ? t('Aktualisieren') : t('Verbinden')}
              </button>
            {/if}
          </li>
        {/each}
      </ul>
      <details>
        <summary class="muted small">{t('Andere MCP-Clients')}</summary>
        <div class="cmd"><code>{claude.command}</code><button class="plain sm" aria-label={t('Befehl kopieren')} onclick={() => copy(claude.command)}><Copy size={16} /></button></div>
      </details>
    {/if}
  </section>
  </div>

  <div class="panel" role="tabpanel" id="set-data" aria-labelledby="tab-data" hidden={tab !== 'data'}>
  {#if web}
  <section>
    <h2>{t('Export')}</h2>
    <p class="muted">{t('Deine ganze Sammlung mit Lernstand und Medien als Datei, zum Beispiel für Anki oder als eigene Sicherung.')}</p>
    <div class="row"><button class="ghost" onclick={exportAll}>{t('Ganze Sammlung exportieren (.colpkg)')}</button></div>
  </section>
  {/if}

  {#if !web}
  <section>
    <h2>{t('Sicherungen')}</h2>
    <p class="muted">{t('Beim Beenden sichert Muisti automatisch. Vor jedem Wiederherstellen und jeder Übernahme wird der aktuelle Stand zusätzlich gesichert.')}</p>
    {#if prefs}
      <div class="fields" oninput={savePrefs} onchange={savePrefs}>
        <label>{t('Höchstens alle (Minuten)')}<input type="number" min="5" bind:value={prefs.backups.minimum_interval_mins} /></label>
        <label>{t('Tägliche behalten')}<input type="number" min="0" bind:value={prefs.backups.daily} /></label>
        <label>{t('Wöchentliche behalten')}<input type="number" min="0" bind:value={prefs.backups.weekly} /></label>
        <label>{t('Monatliche behalten')}<input type="number" min="0" bind:value={prefs.backups.monthly} /></label>
      </div>
    {/if}
    <div class="row">
      <button class="ghost" disabled={backingUp} onclick={backupNow}>{backingUp ? t('Sichere …') : t('Jetzt sichern')}</button>
      <button class="ghost" onclick={exportAll}>{t('Ganze Sammlung exportieren (.colpkg)')}</button>
    </div>
    {#if backups.length}
      <table>
        <thead><tr><th>{t('Sicherung')}</th><th>{t('Größe')}</th><th></th></tr></thead>
        <tbody>
          {#each backups as b (b.path)}
            <tr>
              <td>{when(b.mtime)}</td>
              <td class="num muted">{b.size_kb < 1024 ? `${b.size_kb} KB` : `${(b.size_kb / 1024).toFixed(1)} MB`}</td>
              <td class="w"><button class="ghost sm" onclick={() => restore(b)} onblur={() => (confirmRestore = null)}>{confirmRestore === b.path ? t('Aktuellen Stand ersetzen?') : t('Wiederherstellen')}</button></td>
            </tr>
          {/each}
        </tbody>
      </table>
    {:else}
      <p class="muted small">{t('Noch keine Sicherungen.')}</p>
    {/if}
  </section>
  {/if}

  {#if !web}
  <section>
    <h2>{t('Speicherort')}</h2>
    <p class="muted">{t('Hier liegen deine Karten, Medien und Sicherungen. Du kannst einen anderen Ordner wählen, z. B. eine externe Festplatte.')}</p>
    {#if storage}
      <div class="cmd"><code>{storage.dir}</code><button class="plain sm" aria-label={t('Pfad kopieren')} onclick={() => copy(storage.dir)}><Copy size={16} /></button></div>
      {#if storage.synced_folder}
        <p class="choice">{t('Dieser Ordner wird von einem Cloud-Dienst synchronisiert (OneDrive, iCloud, Dropbox …). Das kann die geöffnete Datenbank beschädigen. Für den Abgleich zwischen Geräten ist AnkiWeb sicherer.')}</p>
      {/if}
      <div class="row">
        <button class="ghost" disabled={moving} onclick={chooseFolder}>{t('Anderen Ordner wählen …')}</button>
        {#if !storage.is_default}
          <button class="plain" disabled={moving} onclick={() => applyStorage('move', storage.default)}>{t('Zurück zum Standardordner')}</button>
        {/if}
      </div>
      {#if moveTarget}
        <div class="choice">
          <b>{moveTarget.folder}</b>
          {#if moveTarget.synced_folder}<p>{t('Achtung: Dieser Ordner wird von einem Cloud-Dienst synchronisiert, das kann die Datenbank beschädigen.')}</p>{/if}
          {#if moveTarget.has_collection}
            <p>{t('Dort liegt bereits eine Sammlung. Muisti kann sie öffnen; deine aktuelle Sammlung bleibt unverändert am alten Ort.')}</p>
            <div class="row">
              <button disabled={moving} onclick={() => applyStorage('open')}>{t('Vorhandene Sammlung öffnen')}</button>
              <button class="ghost" onclick={() => (moveTarget = null)}>{t('Abbrechen')}</button>
            </div>
          {:else}
            <p>{t('Deine Sammlung wird mit Medien und Sicherungen dorthin kopiert und ab sofort dort verwendet. Die alten Dateien bleiben als Kopie liegen.')}</p>
            <div class="row">
              <button disabled={moving} onclick={() => applyStorage('move')}>{moving ? t('Kopiere …') : t('Hierhin verschieben')}</button>
              <button class="ghost" onclick={() => (moveTarget = null)}>{t('Abbrechen')}</button>
            </div>
          {/if}
        </div>
      {/if}
    {/if}
  </section>
  {/if}

  {#if !web}
  <section>
    <h2>{t('Von Anki übernehmen')}</h2>
    <p class="muted">{t('Bringt deine Anki-Sammlung mit Lernstand in Muisti. Anki vorher schließen.')}</p>
    <AnkiMigration {notify} hasCards={cardCount > 0} onDone={async () => { await refresh(); await load() }} />
  </section>
  {/if}
  </div>
</div>

<style>
  .settings { padding: 32px 40px 56px; max-width: 820px; display: flex; flex-direction: column; gap: 28px; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
  .keys-btn { display: inline-flex; align-items: center; gap: 6px; }
  dialog.keys {
    width: min(760px, calc(100% - 32px)); max-height: calc(100% - 48px); border: 0; border-radius: 14px; padding: 22px 24px;
    background: var(--paper); color: var(--ink); box-shadow: 0 20px 60px rgb(0 0 0 / 0.25);
  }
  dialog.keys::backdrop { background: rgb(0 0 0 / 0.32); }
  .keys-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px; }
  .keys-head h2 { font-size: 20px; font-weight: 750; }
  .keys-grid { columns: 2; column-gap: 32px; margin-top: 4px; }
  .keys-grid > div { break-inside: avoid; padding-top: 8px; }
  .keys h3 { font-size: 14px; font-weight: 700; padding: 10px 0 6px; border-bottom: 1px solid var(--ink); }
  .keys dl { margin: 0; }
  .keys dl div { display: grid; grid-template-columns: 110px 1fr; gap: 12px; align-items: center; padding: 6px 0; border-bottom: 1px solid var(--rule); font-size: 13px; }
  .keys dt { display: flex; align-items: center; gap: 3px; flex-wrap: wrap; color: var(--ink-2); }
  .keys dd { margin: 0; }
  h1 { font-size: 26px; font-weight: 750; letter-spacing: -0.02em; }
  .tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--rule); overflow-x: auto; scrollbar-width: none; }
  .tabs button { flex: none; background: transparent; color: var(--ink-2); border: 0; border-bottom: 2px solid transparent; border-radius: 0; font-weight: 500; }
  .tabs button.on { color: var(--ink); border-bottom-color: var(--ink); font-weight: 650; }
  .tabs button:focus-visible { outline-offset: -2px; }
  .panel:not([hidden]) { display: flex; flex-direction: column; gap: 28px; }
  .panel > section:first-child { border-top: 0; padding-top: 0; }
  section { display: flex; flex-direction: column; gap: 12px; padding-top: 20px; border-top: 1px solid var(--rule); }
  h2 { font-size: 16px; font-weight: 700; }
  section > p { font-size: 14px; max-width: 65ch; }
  .small { font-size: 13px !important; }
  .row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .tour { text-decoration: underline; padding: 0 4px; }
  .tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(300px, 100%), 1fr)); gap: 12px; }
  .tile { display: flex; flex-direction: column; border: 1px solid var(--rule); border-radius: 10px; transition: background 160ms var(--ease), border-color 160ms var(--ease); }
  .tile.on { background: var(--paper-2); border-color: var(--rule-2); }
  .tile > label:last-child { flex: 1; }
  .tile > label { display: grid; grid-template-columns: 18px 1fr auto; align-content: start; align-items: center; gap: 6px 10px; padding: 14px 16px; font-size: 14px; cursor: pointer; }
  .tile > label :global(svg) { color: var(--ink-2); }
  .tile.on > label :global(svg) { color: var(--ink); }
  .tile > label small { grid-column: 1 / -1; font-size: 13px; }
  .tile .switch { appearance: none; -webkit-appearance: none; width: 34px; height: 20px; border-radius: 10px; background: var(--rule-2); position: relative; transition: background 160ms var(--ease); }
  .tile .switch::after { content: ''; position: absolute; inset: 2px auto auto 2px; width: 16px; height: 16px; border-radius: 50%; background: var(--paper); transition: transform 160ms var(--ease); }
  .tile .switch:checked { background: var(--ink); }
  .tile .switch:checked::after { transform: translateX(14px); }
  .tile .switch:focus-visible { border-radius: 10px; }
  .look { display: grid; grid-template-columns: max-content 1fr; align-items: center; gap: 12px 20px; font-size: 14px; }
  .seg { display: inline-flex; justify-self: start; align-self: flex-start; border: 1px solid var(--rule-2); border-radius: var(--radius); padding: 2px; }
  .seg button { background: transparent; color: var(--ink-2); border: 0; height: 30px; padding: 0 12px; font-weight: 500; }
  .seg button.on { background: var(--ink); color: var(--paper); }
  .extra { display: flex; gap: 12px; align-items: flex-start; font-size: 14px; }
  .extra input { margin-top: 3px; }
  .extra input, .check input { flex: none; }
  .extra span { display: flex; flex-direction: column; gap: 2px; max-width: 62ch; }
  .extra small { font-size: 13px; }
  .pomo { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); align-items: end; gap: 10px 14px; margin: 0 16px; padding: 12px 0 14px; border-top: 1px solid var(--rule-2); }
  .pomo label { display: flex; flex-direction: column; gap: 4px; font-size: 13px; color: var(--ink-2); }
  .reminder { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 10px 24px; }
  .reminder input[type='time'] { width: 8.5em; }
  .pomo label.extra { flex-direction: row; align-items: center; gap: 8px; align-self: end; padding-bottom: 6px; }
  .days { display: flex; gap: 4px; flex-basis: 100%; }
  .days button { flex: 1; justify-content: center; padding: 0; height: 32px; font-size: 13px; font-weight: 500; color: var(--ink-2); }
  .days button.on { background: var(--ink); color: var(--paper); border-color: var(--ink); opacity: 1; }
  .confirm { display: flex; flex-direction: column; gap: 6px; font-size: 14px; }
  .choice .ghost { color: inherit; border-color: currentColor; }
  .pomo-note { padding: 0 16px 14px; display: flex; flex-direction: column; align-items: flex-start; gap: 6px; }
  .row span { margin-right: 8px; }
  .login { display: flex; gap: 8px; flex-wrap: wrap; }
  .login input { flex: 1 1 200px; }
  .choice { background: var(--warn-bg); color: var(--warn-ink); border-radius: 10px; padding: 14px 16px; display: flex; flex-direction: column; gap: 8px; }
  .choice p { font-size: 14px; }
  .steps { margin: 0; padding-left: 20px; display: flex; flex-direction: column; gap: 4px; }
  .cmd { display: flex; align-items: center; gap: 8px; background: var(--paper-2); border-radius: var(--radius); padding: 8px 8px 8px 12px; }
  .cmd code { flex: 1; font: 13px/1.5 ui-monospace, 'SF Mono', Menlo, Consolas, monospace; overflow-wrap: anywhere; }
  .w { width: 1%; white-space: nowrap; }
  .fields { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 16px; }
  .fields label { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--ink-2); }
  .fields small { font-size: 12px; color: var(--ink-3); }
  .checks { display: flex; flex-direction: column; gap: 8px; }
  label.check { display: flex; align-items: center; gap: 10px; font-size: 14px; }
  .clients { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; }
  .clients li { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 12px 0; border-bottom: 1px solid var(--rule); }
  .clients li:last-child { border-bottom: 0; }
  .clients b { margin-right: 8px; }
  .state { font-size: 12px; font-weight: 600; padding: 2px 8px; border-radius: 99px; background: var(--paper-3); color: var(--ink-2); }
  .state.on { background: color-mix(in srgb, var(--m-green) 16%, var(--paper)); color: var(--m-green); }
  .state.outdated { background: var(--warn-bg); color: var(--warn-ink); }
  details summary { cursor: pointer; margin-bottom: 8px; }
  .choice b { overflow-wrap: anywhere; }
  @media (hover: none), (max-width: 720px) { .keys-btn { display: none; } }
  @media (max-width: 720px) { .settings { padding: 20px 16px 40px; gap: 20px; } .tabs { gap: 0; justify-content: space-between; } .tabs button { padding: 0 6px; } .row span { overflow-wrap: anywhere; } .look { grid-template-columns: 1fr; gap: 6px; } .look .seg { margin-bottom: 8px; } }
</style>
