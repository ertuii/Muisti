<script>
  // The page "Freunde": connect by invite code, choose what friends see, compare, take decks they sent.
  // Everything runs through api.friends(fn, args) → supabase/migrations/20261226000000_friends.sql.
  import { ChevronLeft, Copy, Ellipsis, Eye, X } from '@lucide/svelte'
  import { api } from './api.js'
  import { lang, t, tmsg } from './i18n.js'
  import { codeOf, dropInvite, grouped, inviteLink, pendingInvite, SHARES } from './friends.js'
  import FriendCompare from './FriendCompare.svelte'
  import Planner from './Planner.svelte'

  let { flat, linked, enabled, online = [], notify, refresh, onPing, onSettings } = $props()

  let s = $state(null) // friends_state
  let error = $state(null)
  let compare = $state(null) // { id, name } or { id: null }: the preview
  let menuFor = $state(null)
  let confirmRemove = $state(null)
  let busy = $state(false)
  let page = $state('planner') // 'planner' | 'visibility': what friends see
  let inviting = $state(false) // the dialog: make a link or enter a code

  // the form: display name, switches, private decks
  let name = $state('')
  let shares = $state(Object.fromEntries(SHARES.map((x) => [x.key, x.on])))
  let hidden = $state([])

  let invite = $state(null) // the invite just made: { id, code, expires }; its code is shown this once
  let code = $state('') // typed or pasted by the person invited
  let from = $state(null) // whose invite waits for a yes: { code, name }

  const fail = (e) => notify(String(e?.message ?? e), true)

  async function load() {
    try {
      s = await api.friends('state')
      error = null
      if (s.profile) {
        name = s.profile.name
        shares = { ...shares, ...s.profile.shares }
        hidden = s.profile.hidden_decks
      }
      onPing?.()
    } catch (e) {
      error = tmsg(String(e?.message ?? e))
    }
  }

  // every action: run, reload the page's data, report
  async function act(fn, okText) {
    if (busy) return
    busy = true
    try {
      const r = await fn()
      await load()
      if (okText) notify(typeof okText === 'function' ? okText(r) : okText)
      return r ?? true
    } catch (e) {
      fail(e)
    } finally {
      busy = false
    }
  }

  async function look(text) {
    const c = codeOf(text)
    if (!c) return notify(t('Das ist kein Einladungscode. Er hat 12 Zeichen.'), true)
    try {
      const r = await api.friends('peek', { p_code: c })
      if (r.own) notify(t('Das ist deine eigene Einladung. Schick sie an die Person, mit der du dich verbinden willst.'))
      else if (r.connected) notify(t('Du bist schon mit {name} verbunden.', { name: r.name }))
      else { inviting = false; page = 'planner'; return (from = { code: c, name: r.name }) }
    } catch (e) {
      fail(e)
    }
    dropInvite()
    code = ''
  }

  $effect(() => {
    if (linked && enabled) load()
  })
  $effect(() => {
    if (linked && pendingInvite()) look(pendingInvite())
  })

  async function enable() {
    try {
      await api.save_features({ ...(await api.features()), friends: true })
      await refresh()
    } catch (e) {
      fail(e)
    }
  }

  const save = () => api.friends('save_profile', { p_name: name, p_shares: $state.snapshot(shares), p_hidden: $state.snapshot(hidden) })
  const saveShares = () => act(save, t('Gespeichert'))

  async function accept() {
    const f = from
    if (await act(() => api.friends('accept', { p_code: f.code }), t('Du bist jetzt mit {name} verbunden', { name: f.name }))) dismiss()
  }
  function dismiss() {
    from = null
    code = ''
    dropInvite()
  }
  const closeInvite = () => { inviting = false; invite = null; code = '' }
  const createInvite = () => act(async () => (invite = await api.friends('invite')))
  async function copy(text) {
    try {
      await navigator.clipboard.writeText(text)
      notify(t('Kopiert'))
    } catch {
      notify(t('Kopieren hat nicht geklappt. Markiere den Text und kopiere ihn selbst.'), true)
    }
  }
  const canShare = typeof navigator.share === 'function'
  const share = () => navigator.share({ text: t('Verbinde dich mit mir auf Muisti:'), url: inviteLink(invite.code) }).catch(() => {})

  const take = (d) => act(async () => { const r = await api.take_deck(d.id); await refresh(); return r }, (r) => r)
  const decline = (d) => act(() => api.friends('answer_deck', { p_send: d.id, p_accept: false }), t('Abgelehnt'))
  const mute = (f) => { menuFor = null; act(() => api.friends('mute', { p_id: f.id, p_mute: !f.muted }), f.muted ? t('{name} sieht wieder, was du teilst', { name: f.name }) : t('{name} sieht nur noch deinen Namen', { name: f.name })) }
  function remove(f) {
    if (confirmRemove !== f.id) return (confirmRemove = f.id)
    menuFor = confirmRemove = null
    act(() => api.friends('remove', { p_id: f.id }), t('Verbindung zu {name} getrennt', { name: f.name }))
  }

  // a friend keeps the pen of the order in which you connected
  const PENS = ['var(--p-0)', 'var(--p-1)', 'var(--p-2)']
  const people = $derived.by(() => {
    if (!s?.profile) return []
    const order = s.friends.toSorted((a, b) => a.since.localeCompare(b.since)).map((f) => f.id)
    return [{ id: null, name: t('Du'), me: true, pen: 'var(--p-me)', ...s.me },
      ...s.friends.map((f) => ({ ...f, online: online.includes(f.id), pen: PENS[order.indexOf(f.id) % PENS.length] }))]
  })
  const GROUPS = [[t('Lernen'), ['online', 'activity', 'time']], [t('Karten und Stapel'), ['cards', 'sent', 'decks']], [t('Genauer hingesehen'), ['hours', 'retention', 'exams']]]
  const until = (d) => new Date(d).toLocaleDateString(lang, { day: 'numeric', month: 'long' })
  const decks = $derived(flat.filter((d) => !d.filtered && !d.archived))
  const parentHidden = (d) => decks.some((x) => hidden.includes(x.id) && d.name.startsWith(`${x.name}::`))
  const toggleHidden = (id) => (hidden = hidden.includes(id) ? hidden.filter((x) => x !== id) : [...hidden, id])
</script>

<svelte:window onclick={(e) => !(e.target instanceof Element && e.target.closest('.menu-wrap')) && (menuFor = confirmRemove = null)}
  onkeydown={(e) => e.key === 'Escape' && inviting && closeInvite()} />

{#snippet switches(saved)}
  <div class="groups">
    {#each GROUPS as [title, keys]}
      <section>
        <h2>{title}</h2>
        {#each SHARES.filter((x) => keys.includes(x.key)) as x (x.key)}
          <label class="switch"><span><b>{t(x.name)}</b><small class="muted">{t(x.hint)}</small></span>
            <input type="checkbox" role="switch" bind:checked={shares[x.key]} onchange={saved} disabled={busy} />
          </label>
          {#if x.key === 'decks' && shares.decks && decks.length}
            <details class="private">
              <summary>{t('Einzelne Stapel ausblenden')}{#if hidden.length}<span class="num muted"> ({hidden.length})</span>{/if}</summary>
              <div>
                {#each decks as d (d.id)}
                  <label style:padding-left="{d.depth * 18}px"><input type="checkbox" checked={hidden.includes(d.id) || parentHidden(d)} disabled={busy || parentHidden(d)}
                    onchange={() => { toggleHidden(d.id); saved?.() }} />{d.short}</label>
                {/each}
              </div>
            </details>
          {/if}
        {/each}
      </section>
    {/each}
  </div>
{/snippet}

{#snippet menu(f)}
  <span class="menu-wrap">
    <button class="plain" aria-label={t('Aktionen für {name}', { name: f.name })} onclick={() => { confirmRemove = null; menuFor = menuFor === f.id ? null : f.id }}><Ellipsis size={18} /></button>
    {#if menuFor === f.id}
      <div class="menu" role="menu">
        <button class="plain" onclick={() => (compare = f)}>{t('Vergleichen')}</button>
        <button class="plain" onclick={() => mute(f)}>{f.muted ? t('Wieder teilen') : t('Nichts mehr teilen')}</button>
        <button class="plain del" onclick={() => remove(f)}>{confirmRemove === f.id ? t('Wirklich trennen?') : t('Verbindung trennen')}</button>
      </div>
    {/if}
  </span>
{/snippet}

<div class="friends">
  {#if compare && s?.profile}
    <FriendCompare friend={compare.id} name={compare.id ? compare.name : s.profile.name} pen={compare.pen} online={compare.id && online.includes(compare.id)} onBack={() => (compare = null)} />
  {:else if page === 'visibility' && s?.profile && enabled}
    <div class="narrow">
      <button class="plain sm back" onclick={() => (page = 'planner')}><ChevronLeft size={16} />{t('Freunde')}</button>
      <header>
        <h1>{t('Das sehen deine Freunde')}</h1>
        <button class="ghost" onclick={() => (compare = { id: null })}><Eye size={16} />{t('Vorschau')}</button>
      </header>
      <p class="muted lead">{t('Jeden Wert siehst du nur bei anderen, wenn du ihn auch selbst teilst.')}</p>
      <form class="row" onsubmit={(e) => { e.preventDefault(); saveShares() }}>
        <label class="field">{t('Dein Name')}<input bind:value={name} maxlength="40" autocomplete="nickname" /></label>
        {#if name.trim() && name.trim() !== s.profile.name}<button class="ghost" disabled={busy}>{t('Speichern')}</button>{/if}
      </form>
      {@render switches(saveShares)}
    </div>
  {:else}
    <header>
      <h1>{t('Freunde')}</h1>
      {#if s?.profile && enabled}
        <div class="row">
          <button class="ghost" aria-label={t('Sichtbarkeit')} onclick={() => (page = 'visibility')}><Eye size={16} /><span class="wide">{t('Sichtbarkeit')}</span></button>
          {#if s.friends.length}<button onclick={() => (inviting = true)}>{t('Freund einladen')}</button>{/if}
        </div>
      {/if}
    </header>

    {#if !linked}
      <p class="muted lead">{t('Verbinde dich mit Freunden, vergleicht eure Statistiken und schickt euch Stapel. Dafür brauchst du ein Muisti-Konto.')}</p>
      <button class="start" onclick={onSettings}>{t('Zum Muisti-Konto')}</button>
    {:else}
      {#if from}
        <section class="ask">
          <h2>{t('{name} möchte sich mit dir verbinden', { name: from.name })}</h2>
          {#if !enabled}
            <p class="muted">{t('Dafür brauchst du die Zusatzfunktion „Freunde“. Was andere sehen, legst du danach selbst fest.')}</p>
            <div class="row"><button onclick={enable}>{t('Einschalten')}</button><button class="ghost" onclick={dismiss}>{t('Nein, danke')}</button></div>
          {:else if s?.profile}
            <p class="muted">{t('Ihr seht dann voneinander, was ihr beide teilt.')}</p>
            <div class="row"><button onclick={accept} disabled={busy}>{t('Verbinden')}</button><button class="ghost" onclick={dismiss}>{t('Nein, danke')}</button></div>
          {:else}
            <p class="muted">{t('Leg zuerst fest, wie du heißt und was Freunde sehen.')}</p>
          {/if}
        </section>
      {/if}

      {#if !enabled}
        {#if !from}
          <p class="muted lead">{t('Die Zusatzfunktion „Freunde“ ist ausgeschaltet.')}</p>
          <button class="start" onclick={enable}>{t('Einschalten')}</button>
        {/if}
      {:else if error}
        <p class="muted" role="alert">{error}</p>
        <button class="ghost start" onclick={load}>{t('Noch einmal versuchen')}</button>
      {:else if !s}
        <section aria-busy="true" aria-label={t('Freunde werden geladen')}>{#each Array(3) as _}<span class="skel" style="height:64px"></span>{/each}</section>
      {:else if !s.profile}
        <form class="narrow" onsubmit={(e) => { e.preventDefault(); saveShares() }}>
          <p class="muted lead">{t('Freunde verbinden sich über einen Link, den du selbst verschickst. Niemand kann dich suchen oder sehen, dass du hier ein Konto hast.')}</p>
          <label class="field">{t('So sehen dich deine Freunde')}
            <input bind:value={name} maxlength="40" placeholder={t('Name oder Spitzname')} autocomplete="nickname" required />
          </label>
          <p class="muted">{t('Jeden Wert siehst du nur bei anderen, wenn du ihn auch selbst teilst. Du kannst alles jederzeit ändern.')}</p>
          {@render switches()}
          <button class="start" disabled={busy || !name.trim()}>{t('Speichern und loslegen')}</button>
        </form>
      {:else}
        {#each s.incoming as d (d.id)}
          <div class="parcel">
            <span>{t('{name} schickt dir', { name: d.from })} <b>{d.name}</b> <span class="muted num">{t(d.cards === 1 ? '{n} Karte' : '{n} Karten', { n: d.cards })}</span>
              <small class="muted">{t('Es kommen nur neue Karten dazu. Deine eigenen bleiben, wie sie sind.')}</small></span>
            <div class="row"><button class="sm" disabled={busy} onclick={() => take(d)}>{t('Übernehmen')}</button>
              <button class="ghost sm" disabled={busy} onclick={() => decline(d)}>{t('Ablehnen')}</button></div>
          </div>
        {/each}

        {#snippet vacant()}
          <button onclick={() => (inviting = true)}>{t('Freund einladen')}</button>
          <small class="muted">{t('Hier lernt bald jemand mit dir.')}</small>
        {/snippet}
        <Planner {people} {menu} onOpen={(f) => (compare = f)} empty={s.friends.length ? null : vacant} />
      {/if}
    {/if}
  {/if}
</div>

{#if inviting}
  <div class="backdrop" role="presentation" onclick={(e) => e.target === e.currentTarget && closeInvite()}>
    <div class="dialog" role="dialog" aria-modal="true" aria-label={t('Freund einladen')}>
      <header>
        <h2>{t('Freund einladen')}</h2>
        <button class="plain sm" aria-label={t('Schließen')} onclick={closeInvite}><X size={18} /></button>
      </header>
      {#if invite}
        <p class="muted">{t('Schick diesen Link an eine Person. Er gilt einmal und bis {date}.', { date: until(invite.expires) })}</p>
        <code>{inviteLink(invite.code)}</code>
        <div class="row">
          <button onclick={() => copy(inviteLink(invite.code))}><Copy size={16} />{t('Link kopieren')}</button>
          {#if canShare}<button class="ghost" onclick={share}>{t('Teilen')}</button>{/if}
        </div>
        <p class="muted small">{t('In der Desktop-App lässt sich auch der Code eingeben: {code}', { code: grouped(invite.code) })}</p>
      {:else}
        <p class="muted">{t('Du bekommst einen Link für eine Person. Niemand sonst erfährt, dass du hier bist.')}</p>
        <button class="start" onclick={createInvite} disabled={busy}>{t('Link erstellen')}</button>
        <form onsubmit={(e) => { e.preventDefault(); look(code) }}>
          <label for="friend-code">{t('Selbst eine Einladung bekommen?')}</label>
          <div class="enter">
            <input id="friend-code" bind:value={code} placeholder={t('Link oder Code')} autocomplete="off" spellcheck="false" />
            <button class="ghost" disabled={!code.trim()}>{t('Weiter')}</button>
          </div>
        </form>
      {/if}
      {#if s.invites.some((i) => i.id !== invite?.id)}
        <div class="invites">
          {#each s.invites.filter((i) => i.id !== invite?.id) as i (i.id)}
            <div class="muted"><span>{t('Offene Einladung, gültig bis {date}', { date: until(i.expires) })}</span>
              <button class="plain sm" disabled={busy} onclick={() => act(() => api.friends('revoke_invite', { p_id: i.id }), t('Einladung zurückgezogen'))}>{t('Zurückziehen')}</button></div>
          {/each}
        </div>
      {/if}
    </div>
  </div>
{/if}

<style>
  .friends { padding: 32px 40px 64px; max-width: 1080px; display: flex; flex-direction: column; gap: 32px; }
  .narrow { max-width: 620px; display: flex; flex-direction: column; gap: 24px; }
  header { display: flex; align-items: center; justify-content: space-between; gap: 12px 16px; }
  h1 { font-size: 26px; line-height: 1.2; font-weight: 750; letter-spacing: -0.02em; }
  h2 { font-size: 17px; font-weight: 700; overflow-wrap: anywhere; }
  .back { align-self: flex-start; margin: 0 0 -18px -8px; }
  section { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  p { font-size: 14px; max-width: 65ch; }
  .lead { margin-top: -18px; }
  .small, small { font-size: 13px; }
  small { display: block; }
  button + small { padding-top: 8px; }
  .start { align-self: flex-start; }
  .row { display: flex; align-items: flex-end; gap: 8px; }
  .field { display: flex; flex-direction: column; gap: 6px; font-size: 13px; font-weight: 600; width: min(320px, 100%); }
  .ask { background: var(--paper-2); border-radius: 14px; padding: 20px 22px; }
  .ask h2 { font-size: 20px; font-weight: 750; letter-spacing: -0.01em; }

  .parcel { display: flex; align-items: center; justify-content: space-between; gap: 12px 24px; padding: 14px 18px; border-radius: 12px; background: var(--paper-2); font-size: 15px; }
  .parcel > span { min-width: 0; overflow-wrap: anywhere; }
  .parcel small { display: block; padding-top: 2px; }

  .menu-wrap { position: relative; }
  .menu { position: absolute; right: 0; top: 100%; z-index: 10; min-width: 200px; display: flex; flex-direction: column; padding: 6px; background: var(--paper); border: 1px solid var(--rule); border-radius: 10px; box-shadow: 0 8px 28px rgb(0 0 0 / 0.14); }
  .menu button { color: var(--ink); justify-content: flex-start; padding: 8px 10px; font-weight: 500; }
  .menu .del { color: var(--m-red); }

  .groups { display: flex; flex-direction: column; gap: 32px; padding-top: 6px; }
  .groups section { gap: 0; }
  .groups h2 { padding-bottom: 6px; }
  .switch { display: flex; justify-content: space-between; gap: 24px; align-items: center; padding: 12px 0; border-bottom: 1px solid var(--rule); font-size: 15px; cursor: pointer; }
  .switch span { display: flex; flex-direction: column; gap: 2px; }
  .switch b { font-weight: 600; }
  .switch input { appearance: none; -webkit-appearance: none; flex: none; width: 38px; height: 22px; border-radius: 11px; background: var(--rule-2); position: relative; transition: background 160ms var(--ease); }
  .switch input::after { content: ''; position: absolute; left: 3px; top: 3px; width: 16px; height: 16px; border-radius: 50%; background: var(--paper); transition: transform 160ms var(--ease); }
  .switch input:checked { background: var(--ink); }
  .switch input:checked::after { transform: translateX(16px); }
  .switch input:focus-visible { border-radius: 11px; }
  .private { font-size: 14px; padding: 12px 0; border-bottom: 1px solid var(--rule); }
  .private summary { cursor: pointer; font-weight: 600; font-size: 14px; }
  .private div { display: flex; flex-direction: column; gap: 10px; padding: 12px 0 2px 16px; max-height: 280px; overflow: auto; }
  .private label { display: flex; align-items: center; gap: 10px; cursor: pointer; }

  .backdrop { position: fixed; inset: 0; background: rgb(0 0 0 / 0.32); display: grid; place-items: center; z-index: 30; padding: 24px; }
  .dialog { width: min(460px, 100%); max-height: 100%; overflow: auto; background: var(--paper); border-radius: 14px; padding: 22px 24px; display: flex; flex-direction: column; gap: 14px; box-shadow: 0 20px 60px rgb(0 0 0 / 0.25); animation: pop 200ms var(--ease); }
  @keyframes pop { from { transform: translateY(8px); opacity: 0; } }
  .dialog h2 { font-size: 20px; font-weight: 750; }
  code { font: 600 14px/1.45 ui-monospace, 'SF Mono', Menlo, Consolas, monospace; overflow-wrap: anywhere; user-select: all; background: var(--paper-2); border-radius: var(--radius); padding: 12px 14px; }
  .dialog form { border-top: 1px solid var(--rule); margin-top: 6px; padding-top: 18px; display: flex; flex-direction: column; gap: 8px; font-size: 14px; font-weight: 600; }
  .enter { display: flex; gap: 8px; }
  .enter input { flex: 1; }
  .invites { font-size: 13px; }
  .invites div { display: flex; align-items: center; justify-content: space-between; gap: 10px; }

  @media (max-width: 860px) {
    .friends { padding: 20px 16px 40px; gap: 24px; }
    .wide { display: none; }
    .parcel { flex-direction: column; align-items: stretch; }
  }
</style>
