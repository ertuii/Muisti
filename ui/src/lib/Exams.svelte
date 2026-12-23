<script>
  import { api, hueFor } from './api.js'
  import { lang, t } from './i18n.js'
  import DatePicker from './DatePicker.svelte'
  import Meter from './Meter.svelte'

  // Exam dates per deck and the new-cards pace each one needs.
  let { flat, overview, run, notify, onReview } = $props()

  let examForm = $state(null) // { deckId, date } while adding an exam
  async function saveExam() {
    if (!examForm.deckId || !examForm.date) return notify(t('Stapel und Datum wählen'), true)
    await run(() => api.set_exam(examForm.deckId, examForm.date), t('Prüfung eingetragen'))
    examForm = null
  }

  // What will still be remembered on exam day. Loaded after the page: on the web the worker computes it, offline it stays away.
  let forecast = $state({}) // {deck_id: {learned, retention, weak}}
  const plan = $derived(overview.exams.map((e) => e.deck_id + e.date).join()) // again when an exam is added or removed
  $effect(() => {
    const asked = plan
    if (!asked) return
    api.exam_forecast().then((f) => asked === plan && (forecast = Object.fromEntries(f.map((x) => [x.deck_id, x]))), (e) => console.warn('forecast', e))
  })
  const topic = (w) => (w.kind === 'deck' ? w.name.split('::').at(-1) : w.name.split('::').at(-1).replaceAll('_', ' ')) // the title has the full path

  let starting = $state(null) // the topic whose cards are being gathered (the worker can take a while)
  async function review(e, w) {
    if (starting) return
    starting = w
    try {
      await onReview(e.deck_id, w.kind, w.name)
    } finally {
      starting = null
    }
  }

  // Over: offer the archive, unless the deck is there already or a part of it still has an exam ahead.
  const canArchive = (e) => {
    const d = flat.find((x) => x.id === e.deck_id)
    return d && !d.archived && !overview.exams.some((x) => x.days >= 0 && x.name.startsWith(`${e.name}::`))
  }
  const archive = (e) => run(async () => {
    await api.set_archived(e.deck_id, true)
    await api.set_exam(e.deck_id, null)
  }, t('„{name}“ ist jetzt im Archiv', { name: e.name.split('::').at(-1) }))

  const examDate = (iso) => new Date(iso + 'T12:00').toLocaleDateString(lang, { weekday: 'short', day: 'numeric', month: 'long' })
  const until = (days) => (days === 0 ? t('heute') : days === 1 ? t('morgen') : days < 0 ? t('vorbei') : t('in {d} Tagen', { d: days }))
</script>

<div class="exams">
  <h1>{t('Prüfungen')}</h1>
  <p class="muted intro">{t('Trag ein, wann die Klausur zu einem Stapel ist. Die App rechnet aus, wie viele neue Karten du pro Tag lernen musst, und markiert die Prüfung im Zeitstrahl auf der Heute-Seite.')}</p>
  {#each overview.exams as e (e.deck_id)}
      {@const f = e.days > 0 && forecast[e.deck_id]}
      <div class="exam">
        <span class="ename">
          <span class="chip" style:background={flat.find((d) => d.id === e.deck_id)?.hue ?? hueFor(e.deck_id)}></span>
          <b>{e.name}</b>
          <span class="muted">{examDate(e.date)}, {until(e.days)}</span>
        </span>
        <span class="pace">
          {#if e.days < 0}
            {#if canArchive(e)}<button class="ghost sm" title={t('Der Stapel verschwindet aus „Heute“ und kommt ins Archiv, die Prüfung aus dieser Liste. Karten und Lernstand bleiben.')} onclick={() => archive(e)}>{t('Stapel archivieren')}</button>{/if}
          {:else if e.days === 0}
            <span class="muted">{t('Viel Erfolg!')}</span>
          {:else if !e.new_left}
            <span class="muted">{t('Alle Karten gelernt, jetzt nur noch wiederholen')}</span>
          {:else}
            <span class="num">{t(e.new_left === 1 ? '{n} neue Karte übrig' : '{n} neue Karten übrig', { n: e.new_left })} · <b>{t('{n} pro Tag', { n: e.per_day })}</b> {t('nötig')}</span>
            {#if e.auto || e.current === e.per_day}
              <span class="muted">{t('eingestellt')}</span>
            {:else}
              <button class="ghost sm" title={t('Setzt das Limit für neue Karten nur dieses Stapels (aktuell {n})', { n: e.current })}
                onclick={() => run(() => api.apply_exam_pace(e.deck_id), (n) => t('{name}: ab jetzt {n} neue Karten pro Tag', { name: e.name, n }))}>{t('Tempo übernehmen')}</button>
            {/if}
          {/if}
          {#if e.days > 0}
            <label class="auto" title={t('Passt das Limit für neue Karten dieses Stapels laufend an, auch wenn Karten dazukommen oder ausgesetzt werden.')}>
              <input type="checkbox" checked={e.auto} onchange={(ev) => run(() => api.set_exam_auto(e.deck_id, ev.currentTarget.checked), ev.currentTarget.checked ? t('{name}: Tempo passt sich jetzt automatisch an', { name: e.name }) : null)} />{t('Automatisch')}
            </label>
          {/if}
          <button class="plain sm remove" aria-label={t('Prüfung entfernen')} onclick={() => run(() => api.set_exam(e.deck_id, null))}>{t('Entfernen')}</button>
        </span>
        {#if f}
          <ul class="forecast">
            <li>
              <span class="what">{t('Sitzt am Prüfungstag')}</span>
              <Meter value={f.retention} />
              <span class="num val">{f.retention} %</span>
              <span class="muted num end">{t('von {n} gelernten', { n: f.learned })}</span>
            </li>
            {#each f.weak as w (w.kind + w.name)}
              <li>
                <span class="what topic" title={w.name}>{topic(w)}</span>
                <Meter value={w.retention} avg={f.retention} />
                <span class="num val">{w.retention} %</span>
                <button class="ghost sm end" disabled={!!starting || !w.cards} title={t('Die schwächsten Karten dieses Themas jetzt wiederholen')} onclick={() => review(e, w)}>{starting === w ? t('Wird vorbereitet …') : `${t('Wiederholen')} (${w.cards})`}</button>
              </li>
            {/each}
          </ul>
        {/if}
      </div>
    {/each}
    {#if examForm}
      <form class="exam-form" onsubmit={(e) => { e.preventDefault(); saveExam() }}>
        <select bind:value={examForm.deckId} aria-label={t('Stapel')}>
          <option value={null}>{t('Stapel wählen …')}</option>
          {#each flat.filter((d) => !d.filtered) as d}<option value={d.id}>{d.name}</option>{/each}
        </select>
        <DatePicker bind:value={examForm.date} label={t('Datum')} min={new Date().toLocaleDateString('sv')} />
        <button type="submit" class="sm">{t('Eintragen')}</button>
        <button type="button" class="ghost sm" onclick={() => (examForm = null)}>{t('Abbrechen')}</button>
      </form>
    {:else}
      <div class="add"><button class="ghost sm" onclick={() => (examForm = { deckId: null, date: '' })}>{t('Prüfung eintragen')}</button></div>
    {/if}
    {#if overview.exams.some((e) => e.days > 0 && forecast[e.deck_id])}
      <p class="muted small">{t('Die Prozentzahl gilt, wenn du ab heute nichts mehr wiederholst. Sie steigt mit jeder Wiederholung. Neue Karten zählen erst, wenn du sie gelernt hast. Darunter stehen die schwächsten Themen; der Strich ist der Schnitt der Prüfung.')}</p>
    {/if}
    {#if overview.exams.length}
      <label class="buffer">
        {t('Alle neuen Karten gelernt')}
        <input type="number" min="0" max="60" placeholder={t('auto')} value={overview.exam_buffer ?? ''}
          onchange={(ev) => run(() => api.set_exam_buffer(ev.currentTarget.value === '' ? null : Number(ev.currentTarget.value)))} />
        {t('Tage vorher')}
      </label>
      <p class="muted small">{t('Das Tempo verteilt die neuen Karten so, dass die letzten Tage vor der Prüfung nur noch zum Wiederholen bleiben.')} {t('Leer lassen, dann bleibt das letzte Fünftel der Zeit frei (1 bis 7 Tage).')} {t('Mit „Automatisch“ passt sich das Limit von selbst an, wenn Karten dazukommen oder ausgesetzt werden.')}</p>
    {/if}
</div>

<style>
  .exams { padding: 32px 40px 56px; max-width: 980px; display: flex; flex-direction: column; gap: 4px; }
  h1 { font-size: 26px; font-weight: 750; letter-spacing: -0.02em; }
  .intro { font-size: 14px; max-width: 65ch; margin: 6px 0 18px; }
  .exam { display: flex; flex-direction: column; gap: 4px; padding: 14px 0; border-bottom: 1px solid var(--rule); }
  .ename, .pace { display: flex; align-items: center; gap: 10px; font-size: 14px; flex-wrap: wrap; }
  .forecast { list-style: none; margin: 0; padding: 0 0 0 20px; }
  .forecast li { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 2fr) 48px 160px; align-items: center; gap: 14px; min-height: 40px; font-size: 14px; }
  .topic { color: var(--ink-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .val { font-weight: 650; text-align: right; }
  .end { justify-self: end; }
  .pace { padding-left: 20px; min-height: 34px; } /* below the name, past its chip */
  .remove { margin-left: auto; padding-right: 0; }
  .auto { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
  .exam-form { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; padding-top: 10px; }
  .exam-form select { width: auto; }
  .add { padding: 14px 0 6px; }
  .small { font-size: 13px; margin-top: 6px; }
  .buffer { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 14px; margin-top: 14px; }
  .buffer input { width: 72px; }
  @media (max-width: 860px) {
    .exams { padding: 20px 16px 40px; }
    .forecast, .pace { padding-left: 0; }
    .remove { padding-left: 4px; }
    .forecast li { grid-template-columns: minmax(0, 1fr) 48px auto; gap: 8px 10px; padding: 8px 0; }
    .forecast li :global(.meter) { grid-column: 1 / -1; grid-row: 2; }
    .exam-form select, .exam-form :global(.dp) { flex: 1 1 100%; }
  }
</style>
