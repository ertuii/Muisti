<script>
  import { Archive, ChevronRight, Ellipsis, GripVertical } from '@lucide/svelte'
  import { api, PASTELS, total, web } from './api.js'
  import Meter from './Meter.svelte'
  import Strip from './Strip.svelte'
  import AnkiMigration from './AnkiMigration.svelte'
  import SendDeck from './SendDeck.svelte'
  import { lang, t } from './i18n.js'

  let { decks, flat, overview, run, notify, onStudy, onAdd, onOptions, onPrelearn, onPlan, onInbox, onFriends } = $props()

  let menuFor = $state(null)
  let sending = $state(null) // the deck in the dialog "An Freund schicken"
  let renaming = $state(null)
  let renameText = $state('')
  let creating = $state(false)
  let newName = $state('')
  let confirmDelete = $state(null)
  let confirmReset = $state(null)
  let filtered = $state(null) // form state for a new filtered deck
  let planMinutes = $state(30)
  let empty = $state(false) // no cards yet: offer to bring them over from Anki
  api.stats().then((s) => (empty = s.cards === 0))

  const ORDERS = [
    [1, 'Zufällig'], [6, 'Nach Fälligkeit'], [8, 'Am stärksten überfällig'], [2, 'Kleinstes Intervall zuerst'],
    [3, 'Größtes Intervall zuerst'], [4, 'Meiste Fehler zuerst'], [5, 'Reihenfolge des Hinzufügens'], [0, 'Am längsten nicht gesehen'],
  ].map(([v, l]) => [v, t(l)])

  async function createFiltered() {
    const f = filtered
    if (!f.name.trim() || !f.search.trim()) return notify(t('Name und Suche angeben'), true)
    const id = await run(() => api.create_filtered_deck(f.name, f.search, f.limit, f.order, f.resched), t('Gefilterter Stapel angelegt'))
    if (id) filtered = null
  }


  const dateLabel = new Date().toLocaleDateString(lang, { weekday: 'long', day: 'numeric', month: 'long' })

  // Hide children of collapsed decks; archived decks sit in the archive below the table.
  const rows = $derived.by(() => {
    const out = []
    let hideBelow = Infinity
    for (const d of flat) {
      if (d.depth > hideBelow || d.archived) continue
      hideBelow = d.collapsed ? d.depth : Infinity
      out.push(d)
    }
    return out
  })

  const firstDue = $derived(flat.find((d) => d.depth === 0 && !d.archived && total(d) > 0))
  const archived = $derived(flat.filter((d) => d.archived && d.depth === 0))
  let showArchive = $state(false)

  // Drag & drop by the grip: onto a row's upper or lower edge = before or after it, onto its middle = into it,
  // onto the archive = archived. Pointer events, so it works with a finger too.
  // ponytail: the page does not scroll while dragging; add edge scrolling if deck lists outgrow the screen
  let drag = $state(null) // { d, x, y, over: deck id | 'archive' | null, pos: 'before' | 'into' | 'after' }
  const within = (x, d) => x.id === d.id || x.name.startsWith(d.name + '::')

  function dragStart(e, d) {
    if (e.button) return
    e.preventDefault()
    e.currentTarget.setPointerCapture(e.pointerId)
    menuFor = null
    drag = { d, x: e.clientX, y: e.clientY, over: null, pos: null }
  }

  function dragMove(e) {
    if (!drag) return
    const el = document.elementFromPoint(e.clientX, e.clientY)?.closest('[data-deck], [data-archive]')
    const target = el && flat.find((x) => String(x.id) === /** @type {HTMLElement} */ (el).dataset.deck)
    let over = null, pos = null
    if (el && !target) over = 'archive'
    else if (target && !within(target, drag.d)) {
      const r = el.getBoundingClientRect(), f = (e.clientY - r.top) / r.height
      // nothing goes into a filtered deck, and a filtered deck stays at the top level, as in Anki
      const into = !target.filtered && !drag.d.filtered
      pos = into ? (f < 0.3 ? 'before' : f > 0.7 ? 'after' : 'into') : f < 0.5 ? 'before' : 'after'
      if (into || target.depth === 0) over = target.id
    }
    drag = { ...drag, x: e.clientX, y: e.clientY, over, pos }
  }

  async function dragEnd() {
    if (!drag) return
    const { d, over, pos } = drag
    drag = null
    if (over === 'archive') return run(() => api.set_archived(d.id, true), t('„{name}“ ist jetzt im Archiv', { name: d.short }))
    const target = flat.find((x) => x.id === over)
    if (!target) return
    const rest = flat.filter((x) => !within(x, d))
    let i = rest.indexOf(target) // before the target, or behind it and everything in it
    if (pos !== 'before') do i++; while (rest[i]?.depth > target.depth)
    const ids = (xs) => xs.map((x) => x.id)
    await run(() => api.move_deck(d.id, pos === 'into' ? target.id : target.parent, [...ids(rest.slice(0, i)), ...ids(flat.filter((x) => within(x, d))), ...ids(rest.slice(i))]))
  }

  function onKey(e) {
    if ((e.target instanceof Element && e.target.closest('input, textarea, select')) || e.metaKey || e.ctrlKey) return
    if (e.key === ' ' && firstDue) {
      e.preventDefault()
      onStudy(firstDue)
    } else if (e.key === 'a') onAdd()
  }

  async function create() {
    if (newName.trim()) await run(() => api.create_deck(newName), t('Stapel angelegt'))
    creating = false
    newName = ''
  }

  async function rename(d) {
    if (renameText.trim() && renameText !== d.name) await run(() => api.rename_deck(d.id, renameText))
    renaming = null
  }

  async function exportDeck(d) {
    menuFor = null
    const path = await api.pick_export_file(d.short)
    if (path) await run(() => api.export_deck(path, d.id, true, true), (n) => t('{n} Notizen exportiert', { n }))
  }

  async function reset(d) {
    if (confirmReset !== d.id) return (confirmReset = d.id)
    menuFor = confirmReset = null
    await run(() => api.reset_deck(d.id), (n) => t(n === 1 ? '„{name}“: {n} Karte wieder neu' : '„{name}“: {n} Karten wieder neu', { name: d.name, n }))
  }

  async function remove(d) {
    if (confirmDelete !== d.id) {
      confirmDelete = d.id
      return
    }
    menuFor = confirmDelete = null
    await run(() => api.delete_deck(d.id), t('„{name}“ gelöscht', { name: d.name }))
  }
</script>

<svelte:window onkeydown={onKey} onclick={(e) => !(e.target instanceof Element && e.target.closest('.menu-wrap')) && (menuFor = confirmDelete = confirmReset = null)} />

{#if sending}<SendDeck deck={sending} {notify} onClose={() => (sending = null)} {onFriends} />{/if}

<div class="today">
  <header>
    <div>
      <div class="muted">{dateLabel}</div>
      <div class="big num">{overview?.due ?? '–'}</div>
      <div class="muted">{overview?.due === 1 ? t('Karte fällig heute') : t('Karten fällig heute')}</div>
    </div>
    {#if overview}
      <dl>
        <div><dt class="num">{overview.minutes} min</dt><dd>{t('geschätzt')}</dd></div>
        <div><dt class="num">{t(overview.streak === 1 ? '{n} Tag' : '{n} Tage', { n: overview.streak })}</dt><dd>{t('Serie')}</dd></div>
        <div><dt class="num">{overview.retention != null ? `${overview.retention} %` : '–'}</dt><dd>{t('Erinnerung, 30 Tage')}</dd></div>
      </dl>
    {/if}
    <div class="actions">
      <button class="ghost" onclick={onAdd}>{t('Karten hinzufügen')} <kbd>A</kbd></button>
      <button disabled={!firstDue} onclick={() => onStudy(firstDue)}>
        {firstDue ? t('{name} lernen', { name: firstDue.name }) : t('Alles erledigt')} {#if firstDue}<kbd class="inv">{t('Leertaste')}</kbd>{/if}
      </button>
    </div>
  </header>

  {#if empty}
    <section class="welcome">
      <h2>{t('Schon Karten in Anki?')}</h2>
      {#if web}
        <p class="muted">{t('Exportiere sie in Anki (Datei → Exportieren, „Anki-Sammlungspaket (.colpkg)“) und importiere die Datei hier über „Importieren“ oder per Drag & Drop. Oder nutze die')} <a href="https://github.com/ertuii/Muisti/releases/latest">{t('Desktop-App')}</a>{t(': Sie übernimmt Anki direkt und gleicht über dein Konto ab.')}</p>
      {:else}
        <p class="muted">{t('Übernimm deine Sammlung mit Lernstand. Oder ziehe eine .apkg- oder .colpkg-Datei ins Fenster, bzw. bitte Claude, Karten zu erstellen.')}</p>
        <AnkiMigration {notify} compact onDone={() => { empty = false; run(async () => {}) }} />
      {/if}
    </section>
  {/if}

  {#if overview?.inbox}
    <div class="notice">
      <span><b>{t(overview.inbox === 1 ? '{n} Notiz von Claude' : '{n} Notizen von Claude', { n: overview.inbox })}</b> {overview.inbox === 1 ? t('wartet im Eingang darauf, dass du sie durchsiehst.') : t('warten im Eingang darauf, dass du sie durchsiehst.')}</span>
      <button class="ghost sm" onclick={onInbox}>{t('Ansehen')}</button>
    </div>
  {/if}

  {#if overview?.goal}
    {@const g = overview.goal}
    <div class="notice goal">
      <span><b>{t('Tagesziel')}</b> <span class="muted num">{g.kind === 'cards' ? t('{done} von {n} Karten', g) : t('{done} von {n} Minuten', g)}{g.done >= g.n ? ` – ${t('geschafft')}` : ''}</span></span>
      <Meter value={Math.min(100, (100 * g.done) / g.n)} />
    </div>
  {/if}

  {#if overview?.features.plan}
    <div class="notice plan">
      <span><b>{t('Lernplan')}</b> <span class="muted">{t('Mischt alle Stapel, nahe Prüfungen zuerst.')}</span></span>
      <span class="row">
        <select bind:value={planMinutes} aria-label={t('Dauer')}>
          {#each [10, 15, 20, 30, 45, 60, 90] as m}<option value={m}>{t('{n} Minuten', { n: m })}</option>{/each}
        </select>
        <button class="sm" disabled={!overview.due} onclick={() => onPlan(planMinutes)}>{t('Starten')}</button>
      </span>
    </div>
  {/if}

  {#if overview}
    <Strip past={overview.past} future={overview.future} exams={overview.exams} {onPrelearn} />
  {/if}

  <section>
    <table>
      <thead>
        <tr><th>{t('Stapel')}</th><th>{t('Neu')}</th><th>{t('Lernen (Status)')}</th><th><span class="long">{t('Wiederholen')}</span><span class="short">{t('Wdh.')}</span></th><th class="w"></th></tr>
      </thead>
      <tbody>
        {#each rows as d (d.id)}
          <tr data-deck={d.id} class:dragged={drag?.d.id === d.id} class={drag?.over === d.id ? `drop-${drag.pos}` : ''}>
            <td class="name-cell">
              <span class="deck" style:padding-left="{d.depth * 22}px">
                <span class="grip" role="button" tabindex="-1" aria-label={t('Stapel verschieben')} title={t('Ziehen zum Verschieben')}
                  onpointerdown={(e) => dragStart(e, d)} onpointermove={dragMove} onpointerup={dragEnd} onpointercancel={() => (drag = null)}><GripVertical size={15} /></span>
                {#if d.children.length}
                  <button class="plain twist" class:open={!d.collapsed} aria-label={d.collapsed ? t('Aufklappen') : t('Zuklappen')}
                    onclick={() => run(() => api.set_collapsed(d.id, !d.collapsed))}><ChevronRight size={15} /></button>
                {:else}<span class="twist"></span>{/if}
                {#if d.depth === 0}
                  <span class="menu-wrap">
                    <button class="plain pick" aria-label={t('Farbe ändern')} title={t('Farbe ändern')} onclick={() => (menuFor = menuFor === `c${d.id}` ? null : `c${d.id}`)}><span class="chip" style:background={d.hue}></span></button>
                    {#if menuFor === `c${d.id}`}
                      <div class="menu swatches" role="menu">
                        {#each PASTELS as c}
                          <button class="plain sw" class:on={d.color === c} style:background={c} aria-label={c} onclick={() => { menuFor = null; run(() => api.set_deck_color(d.id, c)) }}></button>
                        {/each}
                        <button class="plain reset" onclick={() => { menuFor = null; run(() => api.set_deck_color(d.id, null)) }}>{t('Standardfarbe')}</button>
                      </div>
                    {/if}
                  </span>
                {/if}
                {#if renaming === d.id}
                  <!-- svelte-ignore a11y_autofocus -->
                  <input bind:value={renameText} autofocus onblur={() => rename(d)}
                    onkeydown={(e) => e.key === 'Enter' ? rename(d) : e.key === 'Escape' && (renaming = null)} />
                {:else}
                  <button class="plain dname" class:top={d.depth === 0} onclick={() => onStudy(d)}>{d.short}</button>
                {/if}
                {#if overview?.overdue[d.id] && d.depth === 0}
                  <span class="warn">{t('{n} überfällig', { n: overview.overdue[d.id] })}</span>
                {/if}
              </span>
            </td>
            <td class="num c-new" class:zero={!d.new}>{d.new}</td>
            <td class="num c-learn" class:zero={!d.learn}>{d.learn}</td>
            <td class="num c-review" class:zero={!d.review}>{d.review}</td>
            <td class="w">
              <span class="row-actions">
                <button class={d.depth === 0 && total(d) ? '' : 'ghost'} disabled={d.filtered && !total(d)} onclick={() => onStudy(d)}>{t('Lernen')}</button>
                <span class="menu-wrap">
                  <button class="plain" aria-label={t('Stapel-Aktionen')} onclick={() => (menuFor = menuFor === d.id ? null : d.id)}><Ellipsis size={18} /></button>
                  {#if menuFor === d.id}
                    <div class="menu" role="menu">
                      {#if d.filtered}
                        <button class="plain" onclick={() => { menuFor = null; run(() => api.rebuild_filtered_deck(d.id), (n) => t('{n} Karten gesammelt', { n })) }}>{t('Neu aufbauen')}</button>
                        <button class="plain" onclick={() => { menuFor = null; run(() => api.empty_filtered_deck(d.id), t('Karten zurück in ihre Stapel')) }}>{t('Leeren')}</button>
                      {:else}
                        <button class="plain" onclick={() => onOptions(d)}>{t('Optionen')}</button>
                        <button class="plain" onclick={() => { creating = true; newName = d.name + '::'; menuFor = null }}>{t('Unterstapel anlegen')}</button>
                        <button class="plain" onclick={() => exportDeck(d)}>{t('Als .apkg exportieren')}</button>
                        {#if overview?.features.friends && onFriends}<button class="plain" onclick={() => { menuFor = null; sending = d }}>{t('An Freund schicken')}</button>{/if}
                        <button class="plain" onclick={() => { menuFor = null; run(() => api.set_archived(d.id, true), t('„{name}“ ist jetzt im Archiv', { name: d.short })) }}>{t('Archivieren')}</button>
                        <button class="plain del" onclick={() => reset(d)} title={t('Alle Karten (auch in Unterstapeln) werden wieder neu, Lernverlauf bleibt in der Statistik')}>
                          {confirmReset === d.id ? t('Wirklich alles zurücksetzen?') : t('Lernstand zurücksetzen')}
                        </button>
                      {/if}
                      <button class="plain" onclick={() => { renaming = d.id; renameText = d.name; menuFor = null }}>{t('Umbenennen')}</button>
                      <button class="plain del" onclick={() => remove(d)}>{confirmDelete === d.id ? t('Wirklich löschen?') : t('Löschen')}</button>
                    </div>
                  {/if}
                </span>
              </span>
            </td>
          </tr>
        {:else}
          <tr><td colspan="5" class="empty">{t('Noch keine Stapel. Lege einen an, importiere eine .apkg-Datei, oder bitte Claude, Karten zu erstellen.')}</td></tr>
        {/each}
      </tbody>
    </table>
    {#if archived.length || drag}
      <div class="archive" class:over={drag?.over === 'archive'} data-archive>
        <button class="plain ahead" aria-expanded={showArchive} disabled={!archived.length} onclick={() => (showArchive = !showArchive)}>
          <Archive size={16} />{t('Archiv')} <span class="num">{archived.length || ''}</span>
          {#if drag}<span class="hint">{t('Hier ablegen zum Archivieren')}</span>{/if}
        </button>
        {#if showArchive}
          {#each archived as d (d.id)}
            <div class="arow">
              <span class="chip" style:background={d.hue}></span>
              <button class="plain dname" onclick={() => onStudy(d)} title={t('{name} lernen', { name: d.name })}>{d.short}</button>
              <span class="num muted">{total(d) ? t('{n} fällig', { n: total(d) }) : ''}</span>
              <button class="ghost sm" onclick={() => run(() => api.set_archived(d.id, false), t('„{name}“ ist wieder bei den Stapeln', { name: d.short }))}>{t('Zurückholen')}</button>
            </div>
          {/each}
          <p class="muted small">{t('Archivierte Stapel zählen nicht zu den fälligen Karten und fehlen im Lernplan. Ihre Karten und ihr Lernstand bleiben erhalten.')}</p>
        {/if}
      </div>
    {/if}
    {#if drag}
      <div class="ghost-row" style:left="{drag.x + 14}px" style:top="{drag.y + 10}px" aria-hidden="true">{drag.d.short}</div>
    {/if}
    <div class="new-deck">
      {#if creating}
        <!-- svelte-ignore a11y_autofocus -->
        <input bind:value={newName} placeholder={t('Name, z. B. Analysis II::Integrale')} autofocus
          onkeydown={(e) => e.key === 'Enter' ? create() : e.key === 'Escape' && (creating = false)} onblur={create} />
      {:else if !filtered}
        <button class="ghost" onclick={() => (creating = true)}>{t('Neuer Stapel')}</button>
        <button class="ghost" onclick={() => (filtered = { name: t('Gefilterter Stapel'), search: 'is:due', limit: 100, order: 1, resched: true })}>{t('Gefilterter Stapel')}</button>
      {/if}
    </div>
    {#if filtered}
      <form class="filtered" onsubmit={(e) => { e.preventDefault(); createFiltered() }}>
        <h2>{t('Gefilterter Stapel')}</h2>
        <p class="muted">{t('Sammelt Karten per Suche vorübergehend in einen eigenen Stapel, z. B. zum Pauken vor der Klausur. Leeren schickt sie zurück.')}</p>
        <div class="ff">
          <label>{t('Name')}<input bind:value={filtered.name} /></label>
          <label class="wide">{t('Suche (Anki-Syntax)')}<input bind:value={filtered.search} placeholder={'"deck:Analysis II" is:due'} /></label>
          <label>{t('Höchstens')}<input type="number" min="1" bind:value={filtered.limit} /></label>
          <label>{t('Reihenfolge')}
            <select bind:value={filtered.order}>{#each ORDERS as [v, l]}<option value={v}>{l}</option>{/each}</select>
          </label>
        </div>
        <label class="check"><input type="checkbox" bind:checked={filtered.resched} />{t('Antworten planen Karten um (sonst nur Übung)')}</label>
        <div class="fbar">
          <button type="button" class="ghost" onclick={() => (filtered = null)}>{t('Abbrechen')}</button>
          <button type="submit">{t('Anlegen')}</button>
        </div>
      </form>
    {/if}
  </section>
</div>

<style>
  .today { padding: 32px 40px 48px; display: flex; flex-direction: column; gap: 28px; max-width: 1280px; }
  header { display: flex; align-items: flex-end; gap: 40px; flex-wrap: wrap; }
  .big { font-size: clamp(72px, 9vw, 112px); font-weight: 800; line-height: 0.85; letter-spacing: -0.04em; margin: 6px 0 8px; }
  dl { display: flex; gap: 32px; margin: 0; }
  dl div { display: flex; flex-direction: column; }
  dt { font-size: 20px; font-weight: 700; }
  dd { margin: 0; color: var(--ink-2); font-size: 14px; }
  .actions { margin-left: auto; display: flex; gap: 8px; }
  kbd.inv { color: var(--paper); border-color: color-mix(in srgb, var(--paper) 40%, transparent); }
  .deck { display: flex; align-items: center; gap: 8px; }
  .twist { width: 26px; height: 26px; padding: 0; justify-content: center; flex: none; }
  .twist :global(svg) { transition: transform 160ms var(--ease); }
  .twist.open :global(svg) { transform: rotate(90deg); }
  /* the deck column takes what's left; long names wrap instead of widening the table */
  .name-cell { width: 100%; min-width: 9em; }
  .deck { min-width: 0; }
  .dname {
    color: var(--ink); font-size: 15px; font-weight: 500; padding: 4px 6px;
    height: auto; min-height: 30px; min-width: 0; white-space: normal; text-align: left; line-height: 1.3; overflow-wrap: break-word;
  }
  .short { display: none; }
  .grip { display: grid; place-items: center; width: 18px; height: 30px; margin: 0 -4px 0 -6px; flex: none; color: var(--ink-3); cursor: grab; touch-action: none; opacity: 0; transition: opacity 120ms var(--ease); }
  tr:hover .grip, .grip:focus-visible { opacity: 1; }
  @media (hover: none) { .grip { opacity: 0.6; } }
  tr.dragged { opacity: 0.4; }
  tr.drop-before td { box-shadow: inset 0 2px 0 var(--ink); }
  tr.drop-after td { box-shadow: inset 0 -2px 0 var(--ink); }
  tr.drop-into td { background: var(--paper-3); }
  .ghost-row { position: fixed; z-index: 50; pointer-events: none; padding: 6px 12px; border-radius: var(--radius); background: var(--ink); color: var(--paper); font-size: 14px; font-weight: 600; box-shadow: 0 8px 24px rgb(0 0 0 / 0.2); max-width: 240px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .archive { margin-top: 14px; border: 1px dashed transparent; border-radius: 12px; display: flex; flex-direction: column; gap: 2px; max-width: 860px; transition: background 120ms var(--ease), border-color 120ms var(--ease); }
  .archive:has(.hint) { border-color: var(--rule-2); }
  .archive.over { background: var(--paper-3); border-color: var(--ink); }
  .ahead { justify-content: flex-start; color: var(--ink-2); font-weight: 600; width: 100%; height: 40px; }
  .ahead:disabled { opacity: 1; }
  .ahead .hint { margin-left: auto; font-weight: 500; }
  .arow { display: flex; align-items: center; gap: 8px; padding: 4px 8px 4px 12px; }
  .arow .dname { margin-right: auto; }
  .archive .small { font-size: 13px; padding: 6px 12px 10px; }
  .dname.top { font-weight: 650; }
  td { font-size: 16px; padding: 10px 12px; }
  .c-new { color: var(--new); font-weight: 650; }
  .c-learn { color: var(--learn); font-weight: 650; }
  .c-review { color: var(--review); font-weight: 650; }
  .zero { color: var(--ink-3); font-weight: 400; }
  .warn { font-size: 12px; background: var(--warn-bg); color: var(--warn-ink); padding: 2px 8px; border-radius: 99px; font-weight: 500; white-space: nowrap; }
  .w { width: 1%; white-space: nowrap; }
  .row-actions { display: inline-flex; align-items: center; gap: 4px; }
  .menu-wrap { position: relative; }
  .menu {
    position: absolute; right: 0; top: calc(100% + 4px); z-index: 10; min-width: 200px;
    background: var(--paper); border: 1px solid var(--rule); border-radius: 10px; padding: 6px;
    box-shadow: 0 8px 28px rgb(0 0 0 / 0.14); display: flex; flex-direction: column;
  }
  .menu button { color: var(--ink); justify-content: flex-start; padding: 8px 10px; font-weight: 500; }
  .menu .del { color: var(--m-red); }
  .pick { width: 22px; height: 22px; min-height: 0; padding: 0; justify-content: center; flex: none; }
  .pick .chip { transition: transform 120ms var(--ease); }
  .pick:hover .chip { transform: scale(1.3); }
  .swatches { left: -6px; right: auto; min-width: 0; display: grid; grid-template-columns: repeat(4, 28px); gap: 6px; padding: 10px; }
  .menu .sw { width: 28px; height: 28px; min-height: 0; padding: 0; border-radius: 7px; }
  .menu .sw.on { outline: 2px solid var(--ink); outline-offset: 2px; }
  .menu .reset { grid-column: 1 / -1; justify-content: center; padding: 6px; font-size: 13px; color: var(--ink-2); }
  .empty { text-align: left; color: var(--ink-2); padding: 32px 12px; }
  .new-deck { padding-top: 16px; display: flex; gap: 8px; }
  .welcome { border: 1px solid var(--rule); border-radius: 12px; padding: 18px 20px; display: flex; flex-direction: column; gap: 8px; max-width: 860px; }
  .welcome h2 { font-size: 16px; font-weight: 700; }
  .welcome p { font-size: 14px; }
  .filtered { margin-top: 20px; padding: 20px; border: 1px solid var(--rule); border-radius: 12px; display: flex; flex-direction: column; gap: 12px; max-width: 860px; }
  .filtered h2 { font-size: 16px; font-weight: 700; }
  .filtered p { font-size: 13px; }
  .ff { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 12px; }
  .ff label { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--ink-2); }
  .ff .wide { grid-column: span 2; }
  .check { display: flex; align-items: center; gap: 10px; font-size: 14px; }
  .fbar { display: flex; justify-content: flex-end; gap: 8px; }
  .new-deck input { width: 360px; }
  .notice { display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; padding: 12px 16px; border-radius: 12px; background: var(--paper-2); font-size: 14px; max-width: 860px; }
  .notice.goal :global(.meter) { flex: 1 1 200px; max-width: 360px; }
  .notice .row { display: flex; gap: 8px; align-items: center; }
  .notice select { width: auto; }
  @media (max-width: 720px) {
    .today { padding: 20px 16px 32px; gap: 22px; }
    header { gap: 18px; }
    dl { gap: 20px; width: 100%; }
    dt { font-size: 17px; }
    dd { font-size: 12px; }
    .actions { margin-left: 0; width: 100%; }
    .actions button { flex: 1 1 0; min-width: 0; justify-content: center; }
    th { font-size: 11px; padding-left: 4px; padding-right: 4px; }
    .long { display: none; }
    .short { display: inline; }
    td { padding: 8px 4px; font-size: 15px; }
    .row-actions > button:first-child { display: none; } /* tapping the deck name starts studying */
    .warn { display: none; }
    .new-deck input { width: 100%; }
    .ff .wide { grid-column: auto; }
  }
</style>
