<script>
  // The page "Freunde": connect by invite code, choose what friends see, compare, take decks they sent.
  // Everything runs through api.friends(fn, args) → supabase/migrations/20261226000000_friends.sql.
  import { Check, Copy, Ellipsis } from '@lucide/svelte'
  import { api } from './api.js'
  import { lang, t, tmsg } from './i18n.js'
  import { codeOf, dropInvite, grouped, inviteLink, pendingInvite, SHARES } from './friends.js'
  import FriendCompare from './FriendCompare.svelte'

  let { flat, linked, enabled, online = [], notify, refresh, onPing, onSettings } = $props()

  let s = $state(null) // friends_state
  let error = $state(null)
  let compare = $state(null) // { id, name } or { id: null }: the preview
  let menuFor = $state(null)
  let confirmRemove = $state(null)
  let busy = $state(false)
  let sort = $state('name')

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
      else return (from = { code: c, name: r.name })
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

  const week = (x) => x.activity?.reviews
  const rows = $derived.by(() => {
    if (!s?.profile) return []
    const all = [{ id: null, name: t('Du'), me: true, ...s.me }, ...s.friends.map((f) => ({ ...f, online: online.includes(f.id) }))]
    if (sort === 'name') return all
    const by = { streak: (x) => x.activity?.streak, today: (x) => x.activity?.today, week }[sort]
    return all.toSorted((a, b) => (by(b) ?? -1) - (by(a) ?? -1))
  })
  const until = (d) => new Date(d).toLocaleDateString(lang, { day: 'numeric', month: 'long' })
  const decks = $derived(flat.filter((d) => !d.filtered && !d.archived))
  const parentHidden = (d) => decks.some((x) => hidden.includes(x.id) && d.name.startsWith(`${x.name}::`))
  const toggleHidden = (id) => (hidden = hidden.includes(id) ? hidden.filter((x) => x !== id) : [...hidden, id])
</script>

<svelte:window onclick={(e) => !(e.target instanceof Element && e.target.closest('.menu-wrap')) && (menuFor = confirmRemove = null)} />

{#snippet switches(saved)}
  <div class="switches">
    {#each SHARES as x}
      <label class="switch"><input type="checkbox" bind:checked={shares[x.key]} onchange={saved} disabled={busy} />
        <span><b>{t(x.name)}</b><small class="muted">{t(x.hint)}</small></span>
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
  </div>
{/snippet}

<div class="friends" class:wide={compare}>
  {#if compare && s?.profile}
    <FriendCompare friend={compare.id} name={compare.id ? compare.name : s.profile.name} online={compare.id && online.includes(compare.id)} onBack={() => (compare = null)} />
  {:else}
    <header>
      <h1>{t('Freunde')}</h1>
      {#if s?.profile && enabled}<button onclick={createInvite} disabled={busy}>{t('Freund einladen')}</button>{/if}
    </header>

    {#if !linked}
      <p class="muted intro">{t('Verbinde dich mit Freunden, vergleicht eure Statistiken und schickt euch Stapel. Dafür brauchst du ein Muisti-Konto.')}</p>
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
          <p class="muted intro">{t('Die Zusatzfunktion „Freunde“ ist ausgeschaltet.')}</p>
          <button class="start" onclick={enable}>{t('Einschalten')}</button>
        {/if}
      {:else if error}
        <p class="muted" role="alert">{error}</p>
        <button class="ghost start" onclick={load}>{t('Noch einmal versuchen')}</button>
      {:else if !s}
        <section aria-busy="true" aria-label={t('Freunde werden geladen')}>{#each Array(4) as _}<span class="skel" style="height:38px"></span>{/each}</section>
      {:else if !s.profile}
        <form class="setup" onsubmit={(e) => { e.preventDefault(); saveShares() }}>
          <p class="muted intro">{t('Freunde verbinden sich über einen Link, den du selbst verschickst. Niemand kann dich suchen oder sehen, dass du hier ein Konto hast.')}</p>
          <label class="field">{t('So sehen dich deine Freunde')}
            <input bind:value={name} maxlength="40" placeholder={t('Name oder Spitzname')} autocomplete="nickname" required />
          </label>
          <section>
            <h2>{t('Das sehen deine Freunde')}</h2>
            <p class="muted">{t('Jeden Wert siehst du nur bei anderen, wenn du ihn auch selbst teilst. Du kannst alles jederzeit ändern.')}</p>
            {@render switches()}
          </section>
          <button class="start" disabled={busy || !name.trim()}>{t('Speichern und loslegen')}</button>
        </form>
      {:else}
        {#if invite}
          <section class="ask">
            <h2>{t('Schick diesen Link an eine Person')}</h2>
            <p class="link"><code>{inviteLink(invite.code)}</code></p>
            <div class="row">
              <button onclick={() => copy(inviteLink(invite.code))}><Copy size={16} />{t('Link kopieren')}</button>
              {#if canShare}<button class="ghost" onclick={share}>{t('Teilen')}</button>{/if}
              <button class="ghost" onclick={() => (invite = null)}>{t('Fertig')}</button>
            </div>
            <p class="muted small">{t('Gilt einmal und bis {date}. In der Desktop-App lässt sich auch der Code eingeben: {code}', { date: until(invite.expires), code: grouped(invite.code) })}</p>
          </section>
        {/if}

        {#if s.incoming.length}
          <section>
            <h2>{t('Für dich')}</h2>
            {#each s.incoming as d (d.id)}
              <div class="deck">
                <span><b>{d.name}</b><small class="muted">{t(d.cards === 1 ? '{n} Karte von {name}' : '{n} Karten von {name}', { n: d.cards, name: d.from })}</small></span>
                <button class="sm" disabled={busy} onclick={() => take(d)}>{t('Übernehmen')}</button>
                <button class="ghost sm" disabled={busy} onclick={() => decline(d)}>{t('Ablehnen')}</button>
              </div>
            {/each}
            <p class="muted small">{t('Es kommen nur neue Karten dazu. Deine eigenen bleiben, wie sie sind.')}</p>
          </section>
        {/if}

        <section>
          {#if s.friends.length}
            <table>
              <thead><tr>
                {#each [['name', t('Name')], ['streak', t('Serie')], ['today', t('Heute')], ['week', t('7 Tage')]] as [k, label]}
                  <th aria-sort={sort === k ? (k === 'name' ? 'ascending' : 'descending') : 'none'}><button class="plain sort" class:on={sort === k} onclick={() => (sort = k)}>{label[0].toUpperCase() + label.slice(1)}</button></th>
                {/each}
                <th class="w"></th>
              </tr></thead>
              <tbody>
                {#each rows as f (f.id)}
                  <tr class:me={f.me}>
                    <td><span class="fname">
                      {#if f.me}<b>{f.name}</b>{:else}
                        <button class="plain open" onclick={() => (compare = f)}>{f.name}</button>
                        {#if f.online}<span class="dot" role="img" aria-label={t('online')} title={t('online')}></span>{/if}
                      {/if}
                    </span></td>
                    {#if f.activity}
                      <td class="num">{t(f.activity.streak === 1 ? '{n} Tag' : '{n} Tage', { n: f.activity.streak })}</td>
                      <td class="num">{#if f.activity.today}<span class="done"><Check size={15} />{f.activity.today}</span>{:else}<span class="muted">–</span>{/if}</td>
                      <td class="num"><b>{week(f)}</b></td>
                    {:else}<td colspan="3" class="muted none">{t('nicht geteilt')}</td>{/if}
                    <td class="w">
                      {#if !f.me}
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
                      {/if}
                    </td>
                  </tr>
                {/each}
              </tbody>
            </table>
            <p class="muted small">{t('Tipp auf einen Namen, um euch zu vergleichen. Stapel verschickst du auf „Heute“ über das Menü des Stapels.')}</p>
          {:else if !invite}
            <div class="empty">
              <h2>{t('Noch keine Freunde')}</h2>
              <p class="muted">{t('Lade jemanden mit einem Link ein. Danach vergleicht ihr eure Statistiken und schickt euch Stapel.')}</p>
              <button class="start" onclick={createInvite} disabled={busy}>{t('Freund einladen')}</button>
            </div>
          {/if}
        </section>

        <section>
          <h2>{t('Einladung bekommen?')}</h2>
          <form class="row" onsubmit={(e) => { e.preventDefault(); look(code) }}>
            <input class="code" bind:value={code} placeholder={t('Link oder Code')} aria-label={t('Link oder Code')} autocomplete="off" spellcheck="false" />
            <button class="ghost" disabled={!code.trim()}>{t('Weiter')}</button>
          </form>
          {#each s.invites as i (i.id)}
            <div class="open-invite muted"><span>{t('Offene Einladung, gültig bis {date}', { date: until(i.expires) })}</span>
              <button class="plain sm" disabled={busy} onclick={() => act(async () => { await api.friends('revoke_invite', { p_id: i.id }); if (invite?.id === i.id) invite = null }, t('Einladung zurückgezogen'))}>{t('Zurückziehen')}</button></div>
          {/each}
        </section>

        <section>
          <div class="row"><h2>{t('Das sehen deine Freunde')}</h2><button class="ghost sm" onclick={() => (compare = { id: null })}>{t('Vorschau')}</button></div>
          <p class="muted">{t('Jeden Wert siehst du nur bei anderen, wenn du ihn auch selbst teilst.')}</p>
          <form class="row" onsubmit={(e) => { e.preventDefault(); saveShares() }}>
            <label class="field">{t('Dein Name')}<input bind:value={name} maxlength="40" autocomplete="nickname" /></label>
            {#if name.trim() && name.trim() !== s.profile.name}<button class="ghost end" disabled={busy}>{t('Speichern')}</button>{/if}
          </form>
          {@render switches(saveShares)}
        </section>
      {/if}
    {/if}
  {/if}
</div>

<style>
  .friends { padding: 32px 40px 56px; max-width: 940px; display: flex; flex-direction: column; gap: 32px; }
  .friends.wide { max-width: 1080px; }
  header { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
  h1 { font-size: 26px; font-weight: 750; letter-spacing: -0.02em; }
  h2 { font-size: 17px; font-weight: 700; overflow-wrap: anywhere; }
  section, .setup, .empty { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
  .setup { gap: 28px; }
  p { font-size: 14px; max-width: 65ch; }
  .intro { margin-top: -18px; }
  .setup .intro { margin-top: -18px; }
  .small { font-size: 13px; }
  .start { align-self: flex-start; }
  .row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .end { align-self: flex-end; }
  .field { display: flex; flex-direction: column; gap: 6px; font-size: 13px; font-weight: 600; width: min(320px, 100%); }
  .ask { background: var(--paper-2); border-radius: 14px; padding: 18px 20px; }
  .link { max-width: 100%; }
  code { font: 600 15px/1.4 ui-monospace, 'SF Mono', Menlo, Consolas, monospace; overflow-wrap: anywhere; user-select: all; }
  .code { flex: 0 1 360px; }
  form.row { flex-wrap: nowrap; }
  .open-invite { display: flex; align-items: center; gap: 10px; font-size: 13px; }

  .deck { display: flex; align-items: center; gap: 10px; padding: 10px 0; border-bottom: 1px solid var(--rule); font-size: 14px; }
  .deck > span { display: flex; flex-direction: column; margin-right: auto; min-width: 0; overflow-wrap: anywhere; }
  .deck small { font-size: 13px; }

  th { padding: 4px 12px; }
  th:first-child, td:first-child { padding-left: 0; }
  .sort { font-size: 12px; font-weight: 500; height: 28px; padding: 0; }
  .sort:hover { background: transparent; }
  .sort.on { color: var(--ink); font-weight: 650; }
  .w { width: 48px; padding-right: 0; }
  td.num { white-space: nowrap; }
  td { height: 52px; padding-top: 4px; padding-bottom: 4px; }
  .fname { display: inline-flex; align-items: center; gap: 8px; min-width: 0; }
  .open { color: var(--ink); font-size: 15px; font-weight: 650; padding: 6px 8px; margin-left: -8px; white-space: normal; text-align: left; height: auto; min-height: 36px; line-height: 1.25; overflow-wrap: anywhere; }
  .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--m-green); flex: none; }
  .done { display: inline-flex; align-items: center; gap: 5px; }
  .done :global(svg) { color: var(--m-green); }
  .none { font-size: 13px; }

  .menu-wrap { position: relative; }
  .menu { position: absolute; right: 0; top: 100%; z-index: 10; min-width: 200px; display: flex; flex-direction: column; padding: 6px; background: var(--paper); border: 1px solid var(--rule); border-radius: 10px; box-shadow: 0 8px 28px rgb(0 0 0 / 0.14); }
  .menu button { color: var(--ink); justify-content: flex-start; padding: 8px 10px; font-weight: 500; }
  .menu .del { color: var(--m-red); }

  .switches { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(360px, 100%), 1fr)); gap: 16px 40px; align-items: start; padding-top: 6px; }
  .switch { display: flex; gap: 12px; align-items: flex-start; font-size: 14px; cursor: pointer; }
  .switch input { margin-top: 3px; flex: none; }
  .switch span { display: flex; flex-direction: column; gap: 2px; }
  .switch small { font-size: 13px; }
  .private { font-size: 14px; padding-left: 28px; }
  .private summary { cursor: pointer; font-weight: 600; font-size: 13px; }
  .private div { display: flex; flex-direction: column; gap: 8px; padding-top: 10px; max-height: 260px; overflow: auto; }
  .private label { display: flex; align-items: center; gap: 10px; cursor: pointer; }

  @media (max-width: 860px) {
    .friends { padding: 20px 16px 40px; gap: 28px; }
    th, td { padding-left: 6px; padding-right: 6px; }
    td { font-size: 14px; }
    .deck { flex-wrap: wrap; }
    .deck > span { flex: 1 1 100%; }
  }
</style>
