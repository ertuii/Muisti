<script>
  // Two people side by side, only what both share (friends_compare). Without a friend: the preview of what friends see.
  import { ChevronLeft } from '@lucide/svelte'
  import { api } from './api.js'
  import { lang, t } from './i18n.js'
  import { daypart, sameName, SHARES, weekly } from './friends.js'
  import Bars from './Bars.svelte'
  import Line from './Line.svelte'
  import Meter from './Meter.svelte'

  let { friend = null, name, online = false, onBack } = $props()

  let days = $state(30)
  let r = $state(null)
  let error = $state(null)
  let metric = $state('activity')
  let open = $state(new Set()) // unfolded top-level decks
  let mine = $state(null), theirs = $state(null) // names of the decks put side by side

  $effect(() => {
    const d = days
    error = null
    api.friends('compare', { p_id: friend, p_days: d }).then((x) => {
      if (d !== days) return // an older answer arriving late
      r = x
      if (mine != null && x.me?.decks?.some((k) => k.name === mine) && x.them.decks?.some((k) => k.name === theirs)) return
      const pair = (x.them.decks ?? []).flatMap((o) => { const m = sameName(x.me?.decks ?? [], o.name); return m ? [[m, o]] : [] })[0]
      mine = (pair?.[0] ?? x.me?.decks?.[0])?.name ?? null
      theirs = (pair?.[1] ?? x.them.decks?.[0])?.name ?? null
    }, (e) => (error = String(e?.message ?? e)))
  })

  const PERIODS = [[7, t('7 Tage')], [30, t('30 Tage')], [365, t('1 Jahr')]]
  const ME = 'var(--p-me)', THEM = 'var(--p-them)'
  const people = $derived(r ? [...(r.me ? [{ who: t('Du'), color: ME, s: r.me }] : []), { who: name, color: THEM, s: r.them }] : [])
  const has = (k) => r.fields.includes(k)
  const num = (n) => Number(n).toLocaleString(lang)
  const pct = (a, b) => (b ? Math.round((100 * a) / b) : 0)
  const duration = (m) => (m < 60 ? t('{n} min', { n: Math.round(m) }) : t('{h} h {m} min', { h: Math.floor(m / 60), m: Math.round(m % 60) }))
  const dayCount = (n) => t(n === 1 ? '{n} Tag' : '{n} Tage', { n })
  const short = (n) => n.split('::').at(-1)

  // the headline numbers: [label, value per person, text, what a full bar stands for (else the higher value)]
  const facts = $derived(r ? [
    ...(has('activity') ? [
      [t('Wiederholungen'), (s) => s.activity.reviews, num],
      [t('Neue Karten'), (s) => s.activity.new, num],
      [t('Tage gelernt'), (s) => s.activity.days, num],
      [t('Aktuelle Serie'), (s) => s.activity.streak, dayCount],
      [t('Längste Serie'), (s) => s.activity.longest, dayCount],
    ] : []),
    ...(has('time') ? [[t('Lernzeit'), (s) => Number(s.time.minutes), duration]] : []),
    ...(has('retention') ? [[t('Erinnerung'), (s) => s.retention.pct, (v) => (v == null ? '–' : `${v} %`), 100]] : []),
    ...(has('cards') ? [[t('Karten insgesamt'), (s) => s.cards.total, num]] : []),
  ] : [])

  const metrics = $derived(r ? [['activity', t('Wiederholungen')], ['time', t('Lernzeit')]].filter(([k]) => has(k)) : [])
  const shown = $derived(metrics.some(([k]) => k === metric) ? metric : metrics[0]?.[0])
  const course = $derived(shown ? people.map((p) => (days === 365 ? weekly(p.s[shown].daily) : p.s[shown].daily.map(Number))) : [])
  const courseTop = $derived(Math.max(1, ...course.flat()))
  const step = $derived(days === 365 ? 7 : 1)
  const dayLabel = (ago) => new Date(Date.now() - ago * 864e5).toLocaleDateString(lang, { day: 'numeric', month: 'numeric' })
  const courseLabels = $derived(course[0]?.map((_, i) => dayLabel((course[0].length - 1 - i) * step)) ?? [])
  const value = $derived((v) => (shown === 'time' ? duration(v) : t(v === 1 ? '{n} Wiederholung' : '{n} Wiederholungen', { n: num(v) })))

  // hours and weekdays as shares of the own answers: when, not how much
  const share = (xs) => { const all = xs.reduce((a, b) => a + b, 0); return xs.map((n) => (all ? (100 * n) / all : 0)) }
  const hours = $derived(r && has('hours') ? people.map((p) => share(p.s.hours.hour)) : [])
  const weekdays = $derived(r && has('hours') ? people.map((p) => share(p.s.hours.weekday)) : [])
  const WEEKDAYS = Array.from({ length: 7 }, (_, i) => new Date(2024, 0, i + 1).toLocaleDateString(lang, { weekday: 'short' })) // a Monday
  const PARTS = [t('morgens'), t('mittags'), t('nachmittags'), t('abends'), t('nachts')]
  const habit = $derived.by(() => {
    if (!r?.me || !has('hours')) return null
    const [a, b] = [daypart(r.me.hours.hour), daypart(r.them.hours.hour)]
    if (a == null || b == null) return null
    return a === b ? t('Ihr lernt beide meist {part}.', { part: PARTS[a] }) : t('Du lernst meist {a}, {name} meist {b}.', { a: PARTS[a], b: PARTS[b], name })
  })

  const retentionLow = $derived(r && has('retention') ? Math.min(100, ...people.flatMap((p) => p.s.retention.weeks).filter((v) => v != null)) : 100)
  const STATES = [['new', t('Neu'), 'var(--s-new)'], ['young', t('In Arbeit'), 'var(--s-young)'], ['mature', t('Gefestigt'), 'var(--s-mature)']]
  const cardTop = $derived(r && has('cards') ? Math.max(1, ...people.map((p) => p.s.cards.total)) : 1)

  const hue = (d) => d.color || `var(--m-${['red', 'blue', 'green', 'ochre', 'violet', 'teal', 'pink'][d.hue]})`
  const theirDecks = $derived((r?.them.decks ?? []).map((d, _, all) => {
    const top = d.name.split('::')[0]
    return { ...d, top, depth: d.name.split('::').length - 1, hue: hue(all.find((x) => x.name === top) ?? d), kids: all.some((x) => x.name.startsWith(`${d.name}::`)) }
  }))
  const visibleDecks = $derived(theirDecks.filter((d) => !d.depth || open.has(d.top) || !theirDecks.some((x) => x.name === d.top)))
  const toggle = (n) => { const s = new Set(open); s.has(n) ? s.delete(n) : s.add(n); open = s }
  const versus = $derived(r?.me?.decks && r.them.decks ? [r.me.decks.find((d) => d.name === mine), r.them.decks.find((d) => d.name === theirs)] : [])

  const hiddenFields = $derived(r ? SHARES.filter((s) => !r.fields.includes(s.key)).map((s) => t(s.name)) : [])
  const nothing = $derived(r && !r.fields.some((f) => f !== 'online'))
  const date = (d) => new Date(`${d}T12:00`).toLocaleDateString(lang, { day: 'numeric', month: 'short', year: 'numeric' })
</script>

{#snippet who(p)}<span class="who"><i style:background={p.color}></i>{p.who}</span>{/snippet}

{#snippet duel(rows, two)}
  <table class="duel" class:single={two.length < 2}>
    <thead><tr><th></th>{#each two as p}<th>{@render who(p)}</th>{/each}</tr></thead>
    <tbody>
      {#each rows as [label, get, text, full]}
        {@const vals = two.map((p) => get(p.s))}
        {@const top = full ?? Math.max(1, ...vals.map((v) => v ?? 0))}
        <tr>
          <th scope="row">{label[0].toUpperCase() + label.slice(1)}</th>
          {#each two as p, i}
            <td><b class="num">{text(vals[i])}</b><span class="bar"><i style:width="{(100 * (vals[i] ?? 0)) / top}%" style:background={p.color}></i></span></td>
          {/each}
        </tr>
      {/each}
    </tbody>
  </table>
{/snippet}

<div class="compare">
  <button class="plain sm back" onclick={onBack}><ChevronLeft size={16} />{t('Freunde')}</button>
  <header>
    <h1>{friend ? t('Du und {name}', { name }) : t('So sehen dich Freunde')}{#if online}<span class="online"><i></i>{t('online')}</span>{/if}</h1>
    <div class="seg" role="radiogroup" aria-label={t('Zeitraum')}>
      {#each PERIODS as [d, label]}
        <button role="radio" aria-checked={days === d} class:on={days === d} onclick={() => (days = d)}>{label}</button>
      {/each}
    </div>
  </header>

  {#if error}
    <p class="muted" role="alert">{t(error)}</p>
  {:else if !r}
    <section aria-busy="true" aria-label={t('Vergleich wird geladen')}>
      {#each Array(6) as _}<span class="skel" style="height:34px"></span>{/each}
      <span class="skel" style="height:220px;margin-top:24px"></span>
    </section>
  {:else if nothing}
    <p class="muted">{friend ? t('Hier gibt es noch nichts zu vergleichen: Ihr seht nur, was ihr beide teilt.') : t('Freunde sehen gerade nur deinen Namen.')}</p>
  {:else}
    {#if facts.length}<section>{@render duel(facts, people)}</section>{/if}

    {#if shown}
      <section>
        <div class="headline">
          <h2>{t('Verlauf')}</h2>
          {#if metrics.length > 1}
            <div class="seg small" role="radiogroup" aria-label={t('Verlauf')}>
              {#each metrics as [k, label]}<button role="radio" aria-checked={shown === k} class:on={shown === k} onclick={() => (metric = k)}>{label}</button>{/each}
            </div>
          {/if}
        </div>
        <p class="muted">{days === 365 ? t('Pro Woche, alle mit gleicher Skala.') : t('Pro Tag, alle mit gleicher Skala.')}</p>
        {#each people as p, i}
          <div class="lane">{@render who(p)}
            <Bars rows={course[i].map((n) => ({ n }))} series={[{ key: 'n', color: p.color }]} top={courseTop} height={110} name={p.who}
              labels={courseLabels} tickEvery={days === 7 ? 1 : days === 30 ? 7 : 9}
              tip={(row, j) => `<b>${days === 365 ? t('Woche bis {d}', { d: courseLabels[j] }) : courseLabels[j]}</b><br>${value(row.n)}`} />
          </div>
        {/each}
      </section>
    {/if}

    {#if hours.length}
      <section>
        <h2>{t('Wann ihr lernt')}</h2>
        <p class="muted">{habit ?? t('Anteil der eigenen Antworten pro Stunde und Wochentag.')}</p>
        <div class="split">
          <div>
            {#each people as p, i}
              <div class="lane">{@render who(p)}
                <Bars rows={hours[i].map((n) => ({ n }))} series={[{ key: 'n', color: p.color }]} top={Math.max(1, ...hours.flat())} height={100} name={p.who}
                  labels={hours[i].map((_, h) => `${h}`)} tickEvery={6} unit=" %"
                  tip={(row, h) => `<b>${t('{a}–{b} Uhr', { a: h, b: h + 1 })}</b><br>${Math.round(row.n)} %`} />
              </div>
            {/each}
          </div>
          <div>
            {#each people as p, i}
              <div class="lane">{@render who(p)}
                <Bars rows={weekdays[i].map((n) => ({ n }))} series={[{ key: 'n', color: p.color }]} top={Math.max(1, ...weekdays.flat())} height={100} name={p.who}
                  labels={WEEKDAYS} unit=" %" tip={(row, d) => `<b>${WEEKDAYS[d]}</b><br>${Math.round(row.n)} %`} />
              </div>
            {/each}
          </div>
        </div>
      </section>
    {/if}

    {#if has('retention') && people.some((p) => p.s.retention.weeks.some((v) => v != null))}
      <section>
        <h2>{t('Erinnerung')}</h2>
        <p class="muted">{t('Gewusste Wiederholungen pro Woche. „Schwer“ zählt bei allen als gewusst.')}</p>
        <div class="split">
          {#each people as p}
            <div class="lane">{@render who(p)}
              <Line values={p.s.retention.weeks} floor={retentionLow} color={p.color} title={p.who}
                labels={p.s.retention.weeks.map((_, i, all) => dayLabel((all.length - 1 - i) * 7))} tickEvery={p.s.retention.weeks.length > 12 ? 13 : 4}
                tip={(i) => [p.s.retention.weeks[i] != null ? t('{p} % richtig', { p: p.s.retention.weeks[i] }) : t('zu wenige Antworten'), t('Woche bis {d}', { d: dayLabel((p.s.retention.weeks.length - 1 - i) * 7) })]} />
            </div>
          {/each}
        </div>
      </section>
    {/if}

    {#if has('cards')}
      <section>
        <h2>{t('Kartenzahlen')}</h2>
        <p class="legend">{#each STATES as [, label, color]}<span><i style:background={color}></i>{label}</span>{/each}</p>
        {#each people as p}
          <div class="stock">
            <b class="cut">{p.who}</b><!-- without the color chip: blue means "new" here, as in the statistics -->
            <span class="hbar" role="img" aria-label={STATES.map(([k, label]) => `${label}: ${p.s.cards[k]}`).join(', ')}>
              {#each STATES as [k, label, color]}
                {#if p.s.cards[k]}<i style:width="{(100 * p.s.cards[k]) / cardTop}%" style:background={color} title="{label}: {num(p.s.cards[k])}"></i>{/if}
              {/each}
            </span>
            <span class="num parts">{STATES.map(([k]) => num(p.s.cards[k])).join(' · ')}</span>
          </div>
        {/each}
        <p class="muted small">{t('Gefestigt heißt: Abstand bis zur nächsten Wiederholung mindestens 21 Tage.')}</p>
      </section>
    {/if}

    {#if r.them.decks}
      <section>
        <h2>{friend ? t('Stapel von {name}', { name }) : t('Deine Stapel')}</h2>
        {#if theirDecks.length}
          <p class="muted">{t('Anteil gelernter Karten.')}</p>
          <ul>
            {#each visibleDecks as d (d.name)}
              <li style:--depth={d.depth}>
                <span class="dname">
                  {#if !d.depth && d.kids}
                    <button class="plain fold" aria-expanded={open.has(d.name)} onclick={() => toggle(d.name)}><span class="chip" class:open={open.has(d.name)} style:background={d.hue}></span>{short(d.name)}</button>
                  {:else}
                    {#if !d.depth}<span class="chip" style:background={d.hue}></span>{/if}<span class="cut" title={d.name}>{short(d.name)}</span>
                  {/if}
                </span>
                <Meter value={pct(d.learned, d.cards)} color={THEM} title={t('{n} gelernt, {m} gefestigt', { n: num(d.learned), m: num(d.mature) })} />
                <b class="num">{pct(d.learned, d.cards)} %</b>
                <span class="num muted">{t(d.cards === 1 ? '{n} Karte' : '{n} Karten', { n: num(d.cards) })}</span>
                <span class="num muted act">{d.reviews ? `${t(d.reviews === 1 ? '{n} Wiederholung' : '{n} Wiederholungen', { n: num(d.reviews) })} · ${duration(d.minutes)}` : t('nichts gelernt')}</span>
              </li>
            {/each}
          </ul>
        {:else}<p class="muted">{t('Noch keine Stapel.')}</p>{/if}
      </section>
    {/if}

    {#if versus[0] && versus[1]}
      <section>
        <h2>{t('Stapel gegen Stapel')}</h2>
        <div class="pick">
          <label>{@render who(people[0])}<select bind:value={mine}>{#each r.me.decks as d}<option value={d.name}>{d.name}</option>{/each}</select></label>
          <label>{@render who(people[1])}<select bind:value={theirs}>{#each r.them.decks as d}<option value={d.name}>{d.name}</option>{/each}</select></label>
        </div>
        {@render duel([
          [t('Karten'), (d) => d.cards, num],
          [t('Gelernt'), (d) => pct(d.learned, d.cards), (v) => `${v} %`, 100],
          [t('Gefestigt'), (d) => pct(d.mature, d.cards), (v) => `${v} %`, 100],
          [t('Wiederholungen'), (d) => Number(d.reviews), num],
          [t('Lernzeit'), (d) => Number(d.minutes), duration],
        ], people.map((p, i) => ({ ...p, s: versus[i] })))}
      </section>
    {/if}

    {#if r.sent?.length}
      <section>
        <h2>{t('Verschickte Stapel')}</h2>
        <p class="muted">{t('Anteil gelernter Karten, gezählt an den Karten, die ihr beide habt.')}</p>
        {#each r.sent as s}
          <div class="sent">
            <span class="cut"><b>{s.name}</b> <span class="muted">{s.by_me ? t('von dir') : t('von {name}', { name })}</span></span>
            {#each [[people[0], s.me], [people[1], s.them]] as [p, x]}
              <span class="pair">{@render who(p)}<Meter value={pct(x.learned, x.cards)} color={p.color} title={t('{n} gelernt, {m} gefestigt', { n: num(x.learned), m: num(x.mature) })} /><b class="num">{pct(x.learned, x.cards)} %</b></span>
            {/each}
          </div>
        {/each}
      </section>
    {/if}

    {#if has('exams')}
      <section>
        <h2>{t('Prüfungen')}</h2>
        <div class="split">
          {#each people as p}
            <div class="exams">{@render who(p)}
              {#each p.s.exams as e}
                <div><b class="cut">{short(e.name)}</b><span class="muted">{date(e.date)} · {e.days ? t(e.days === 1 ? 'in {d} Tag' : 'in {d} Tagen', { d: e.days }) : t('heute')}</span></div>
              {:else}<p class="muted">{t('Keine Prüfung eingetragen.')}</p>{/each}
            </div>
          {/each}
        </div>
      </section>
    {/if}
  {/if}

  {#if r && !error && hiddenFields.length}
    <p class="muted small">{t('Nicht geteilt: {list}.', { list: hiddenFields.join(', ') })}{friend ? ` ${t('Ihr seht nur, was ihr beide teilt.')}` : ''}</p>
  {/if}
</div>

<style>
  .compare { display: flex; flex-direction: column; gap: 36px; }
  .back { align-self: flex-start; margin: 0 0 -28px -8px; }
  header, .headline { display: flex; align-items: center; gap: 12px 16px; flex-wrap: wrap; }
  h1 { font-size: 26px; font-weight: 750; letter-spacing: -0.02em; margin-right: auto; overflow-wrap: anywhere; }
  h2 { font-size: 17px; font-weight: 700; margin-right: auto; }
  .online { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 500; letter-spacing: 0; color: var(--ink-2); margin-left: 12px; vertical-align: middle; }
  .online i { width: 8px; height: 8px; border-radius: 50%; background: var(--m-green); }
  section { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
  p { font-size: 14px; max-width: 65ch; }
  .small { font-size: 13px; }
  .seg { display: inline-flex; border: 1px solid var(--rule-2); border-radius: var(--radius); padding: 2px; }
  .seg button { background: transparent; color: var(--ink-2); border: 0; height: 30px; padding: 0 12px; font-weight: 500; }
  .seg button.on { background: var(--ink); color: var(--paper); }
  .seg.small button { height: 26px; font-size: 13px; padding: 0 10px; }

  .who { display: inline-flex; align-items: center; gap: 7px; font-size: 13px; font-weight: 600; color: var(--ink); min-width: 0; overflow-wrap: anywhere; }
  .who i, .legend i { width: 10px; height: 10px; border-radius: 3px; flex: none; }
  .legend { display: flex; gap: 14px; flex-wrap: wrap; font-size: 12px; color: var(--ink-2); }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }

  .duel { max-width: 760px; table-layout: fixed; }
  .duel.single { max-width: 480px; }
  .duel th, .duel td { text-align: left; padding: 10px 16px 10px 0; }
  .duel tbody th { font-size: 14px; border-bottom: 1px solid var(--rule); }
  .duel td b { font-size: 22px; font-weight: 700; letter-spacing: -0.01em; line-height: 1.2; display: block; }
  .bar { display: block; height: 4px; margin-top: 6px; }
  .bar i { display: block; height: 100%; border-radius: 2px; min-width: 0; transition: width 240ms var(--ease); }

  .lane { display: flex; flex-direction: column; gap: 4px; padding-top: 10px; min-width: 0; }
  .split { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(340px, 100%), 1fr)); gap: 8px 48px; }

  .stock { display: grid; grid-template-columns: 110px 1fr auto; align-items: center; gap: 14px; min-height: 36px; font-size: 14px; }
  .hbar { display: flex; gap: 2px; height: 16px; }
  .hbar i { border-radius: 3px; min-width: 2px; }

  ul { list-style: none; margin: 0; padding: 0; }
  li { display: grid; grid-template-columns: minmax(140px, 1.3fr) 1.6fr 48px 96px 210px; align-items: center; gap: 14px; min-height: 42px; border-bottom: 1px solid var(--rule); font-size: 14px; }
  li b, li > .muted { text-align: right; }
  .act { font-size: 13px; }
  .dname { display: flex; align-items: center; gap: 10px; min-width: 0; font-weight: 600; padding-left: calc(var(--depth) * 18px); }
  .cut { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
  .fold { padding: 6px 8px 6px 0; gap: 10px; color: var(--ink); min-width: 0; overflow: hidden; text-overflow: ellipsis; }
  .chip { transition: border-radius 160ms var(--ease); }
  .chip.open { border-radius: 50%; }

  .pick { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; max-width: 760px; }
  .pick label { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
  .sent { display: grid; grid-template-columns: minmax(140px, 1fr) 1.2fr 1.2fr; gap: 8px 28px; align-items: center; min-height: 44px; border-bottom: 1px solid var(--rule); font-size: 14px; }
  .pair { display: grid; grid-template-columns: minmax(40px, auto) 1fr 44px; align-items: center; gap: 10px; }
  .pair b { text-align: right; }
  .exams { display: flex; flex-direction: column; gap: 4px; padding-top: 8px; font-size: 14px; }
  .exams div { display: flex; justify-content: space-between; gap: 12px; padding: 8px 0; border-bottom: 1px solid var(--rule); }
  .exams .muted { white-space: nowrap; }

  @media (max-width: 860px) {
    .duel tbody th { width: 34%; font-size: 13px; }
    .duel td b { font-size: 18px; }
    .stock { grid-template-columns: 1fr auto; gap: 4px 12px; padding: 6px 0; }
    .stock .hbar { grid-column: 1 / -1; grid-row: 2; }
    li { grid-template-columns: minmax(0, 1fr) auto 44px; gap: 6px 12px; padding: 10px 0; }
    li :global(.meter) { grid-column: 1 / -1; grid-row: 2; }
    li b { grid-column: 3; grid-row: 1; }
    li > .muted { grid-column: 2; grid-row: 1; }
    li > .act { grid-column: 1 / -1; grid-row: 3; text-align: left; }
    .sent { grid-template-columns: 1fr; padding: 10px 0; }
    .pair { grid-template-columns: 90px 1fr 44px; }
  }
</style>
