<script>
  // Two people side by side, only what both share (friends_compare). Without a friend: the preview of what friends see.
  import { ChevronDown, ChevronLeft } from '@lucide/svelte'
  import { api } from './api.js'
  import { lang, t } from './i18n.js'
  import { daypart, sameName, SHARES, weekly } from './friends.js'
  import Line from './Line.svelte'
  import Meter from './Meter.svelte'
  import Mirror from './Mirror.svelte'

  let { friend = null, name, pen = 'var(--p-me)', online = false, onBack } = $props()

  let days = $state(30)
  let r = $state(null)
  let error = $state(null)
  let metric = $state('activity')
  let tab = $state('learn')
  let open = $state(null) // name of the unfolded deck
  let picked = $state({}) // their deck → the own deck put beside it, where the names don't match

  $effect(() => {
    const d = days
    error = null
    api.friends('compare', { p_id: friend, p_days: d }).then((x) => {
      if (d === days) r = x // else an older answer arriving late
    }, (e) => (error = String(e?.message ?? e)))
  })

  const PERIODS = [[7, t('7 Tage')], [30, t('30 Tage')], [365, t('1 Jahr')]]
  const ME = 'var(--p-me)', THEM = $derived(pen)
  const people = $derived(r ? [...(r.me ? [{ who: t('Du'), color: ME, s: r.me }] : []), { who: name, color: THEM, s: r.them }] : [])
  const has = (k) => r.fields.includes(k)
  const num = (n) => Number(n).toLocaleString(lang)
  const pct = (a, b) => (b ? Math.round((100 * a) / b) : 0)
  const duration = (m) => (m < 60 ? t('{n} min', { n: Math.round(m) }) : t('{h} h {m} min', { h: Math.floor(m / 60), m: Math.round(m % 60) }))
  const dayCount = (n) => t(n === 1 ? '{n} Tag' : '{n} Tage', { n })
  const short = (n) => n.split('::').at(-1)

  // the numbers beside each other: [label, value per person, text, what a full bar stands for (else the higher value)]
  const facts = $derived(r ? [
    ...(has('activity') ? [
      [t('Aktuelle Serie'), (s) => s.activity.streak, dayCount],
      [t('Längste Serie'), (s) => s.activity.longest, dayCount],
      [t('Tage gelernt'), (s) => s.activity.days, num],
      [t('Neue Karten'), (s) => s.activity.new, num],
    ] : []),
    ...(has('retention') ? [[t('Erinnerung'), (s) => s.retention.pct, (v) => (v == null ? '–' : `${v} %`), 100]] : []),
    ...(has('cards') ? [[t('Karten insgesamt'), (s) => s.cards.total, num]] : []),
  ] : [])

  const metrics = $derived(r ? [['activity', t('Wiederholungen')], ['time', t('Lernzeit')]].filter(([k]) => has(k)) : [])
  const shown = $derived(metrics.some(([k]) => k === metric) ? metric : metrics[0]?.[0])
  const course = $derived(shown ? people.map((p) => (days === 365 ? weekly(p.s[shown].daily) : p.s[shown].daily.map(Number))) : [])
  const step = $derived(days === 365 ? 7 : 1)
  const dayLabel = (ago) => new Date(Date.now() - ago * 864e5).toLocaleDateString(lang, { day: 'numeric', month: 'numeric' })
  const courseLabels = $derived(course[0]?.map((_, i) => dayLabel((course[0].length - 1 - i) * step)) ?? [])
  const sum = (s) => (shown === 'time' ? duration(Number(s.time.minutes)) : num(s.activity.reviews))
  const value = $derived((v) => (shown === 'time' ? duration(v) : t(v === 1 ? '{n} Wiederholung' : '{n} Wiederholungen', { n: num(v) })))

  // hours and weekdays as shares of the own answers: when, not how much
  const share = (xs) => { const all = xs.reduce((a, b) => a + b, 0); return xs.map((n) => (all ? (100 * n) / all : 0)) }
  const hours = $derived(r && has('hours') ? people.map((p) => share(p.s.hours.hour)) : [])
  const weekdays = $derived(r && has('hours') ? people.map((p) => share(p.s.hours.weekday)) : [])
  const WEEKDAYS = Array.from({ length: 7 }, (_, i) => new Date(2024, 0, i + 1).toLocaleDateString(lang, { weekday: 'short' })) // a Monday
  const PARTS = [t('morgens'), t('mittags'), t('nachmittags'), t('abends'), t('nachts')]
  const favourite = (s) => (s.hours.weekday.some((n) => n) ? new Date(2024, 0, 1 + s.hours.weekday.indexOf(Math.max(...s.hours.weekday))).toLocaleDateString(lang, { weekday: 'long' }) : '–')
  const usual = (s) => PARTS[daypart(s.hours.hour)] ?? '–'
  const STATES = [['new', t('Neu'), 'var(--s-new)'], ['young', t('In Arbeit'), 'var(--s-young)'], ['mature', t('Gefestigt'), 'var(--s-mature)']]
  const cardTop = $derived(r && has('cards') ? Math.max(1, ...people.map((p) => p.s.cards.total)) : 1)

  const hue = (d) => d.color || `var(--m-${['red', 'blue', 'green', 'ochre', 'violet', 'teal', 'pink'][d.hue]})`
  const theirDecks = $derived((r?.them.decks ?? []).filter((d, _, all) => !all.some((x) => d.name.startsWith(`${x.name}::`))))
  const partsOf = (d) => r.them.decks.filter((x) => x.name.startsWith(`${d.name}::`))
  const myDeck = (d) => (d.name in picked ? r.me?.decks?.find((x) => x.name === picked[d.name]) : sameName(r.me?.decks ?? [], d.name))
  const deckFacts = [
    [t('Karten'), (d) => d.cards, num],
    [t('Gelernt'), (d) => pct(d.learned, d.cards), (v) => `${v} %`, 100],
    [t('Gefestigt'), (d) => pct(d.mature, d.cards), (v) => `${v} %`, 100],
    [t('Wiederholungen'), (d) => Number(d.reviews), num],
    [t('Lernzeit'), (d) => Number(d.minutes), duration],
  ]
  const exams = $derived(r && has('exams') ? people.flatMap((p) => p.s.exams.map((e) => ({ ...e, p }))).toSorted((a, b) => a.days - b.days) : [])

  const TABS = $derived(r ? [
    ['learn', t('Lernen'), shown || facts.length],
    ['rhythm', t('Rhythmus'), has('hours') || has('retention')],
    ['decks', t('Stapel'), has('cards') || has('decks') || has('sent') && r.sent?.length || has('exams')],
  ].filter((x) => x[2]) : [])
  const at = $derived(TABS.some(([k]) => k === tab) ? tab : TABS[0]?.[0])

  const hiddenFields = $derived(r ? SHARES.filter((s) => !r.fields.includes(s.key)).map((s) => t(s.name)) : [])
  const date = (d) => new Date(`${d}T12:00`).toLocaleDateString(lang, { day: 'numeric', month: 'short' })
</script>

{#snippet who(p)}<span class="who"><i style:background={p.color}></i>{p.who}</span>{/snippet}

<!-- caption beside one half of a mirrored chart -->
{#snippet side(p, big, below)}
  <div class="side" class:below>{#if below}<b class="num">{big}</b>{/if}{@render who(p)}{#if !below}<b class="num">{big}</b>{/if}</div>
{/snippet}

<!-- numbers face to face: bars grow outwards from the label in the middle -->
{#snippet duel(rows, two)}
  {#if two.length === 2}
    <div class="duel" role="table">
      {#each rows as [label, get, text, full]}
        {@const [a, b] = two.map((p) => get(p.s))}
        {@const top = full ?? Math.max(1, a ?? 0, b ?? 0)}
        <div role="row">
          <b class="num" role="cell">{text(a)}</b>
          <span class="bar left"><i style:width="{(100 * (a ?? 0)) / top}%" style:background={two[0].color}></i></span>
          <span class="what" role="rowheader">{label[0].toUpperCase() + label.slice(1)}</span>
          <span class="bar"><i style:width="{(100 * (b ?? 0)) / top}%" style:background={two[1].color}></i></span>
          <b class="num" role="cell">{text(b)}</b>
        </div>
      {/each}
    </div>
  {:else}
    <dl>{#each rows as [label, get, text]}<div><dd class="num">{text(get(two[0].s))}</dd><dt>{label}</dt></div>{/each}</dl>
  {/if}
{/snippet}

<!-- learned share of one deck, one bar per person -->
{#snippet shares(list)}
  <span class="shares">
    {#each list as [p, d]}
      <span><Meter value={pct(d.learned, d.cards)} color={p.color} title="{p.who}: {t('{n} gelernt, {m} gefestigt', { n: num(d.learned), m: num(d.mature) })}" /><b class="num">{pct(d.learned, d.cards)} %</b></span>
    {/each}
  </span>
{/snippet}

<div class="compare">
  <button class="plain sm back" onclick={onBack}><ChevronLeft size={16} />{t('Freunde')}</button>
  <header>
    <h1>{friend ? t('Du und {name}', { name }) : t('So sehen dich Freunde')}{#if online}<span class="online"><i></i>{t('online')}</span>{/if}</h1>
    <div class="bar-row">
      <div class="tabs" role="tablist">
        {#each TABS as [k, label]}<button class="plain" role="tab" aria-selected={at === k} class:on={at === k} onclick={() => (tab = k)}>{label}</button>{/each}
      </div>
      {#if TABS.length}
       <div class="segs">
        {#if at === 'learn' && metrics.length > 1}
          <div class="seg" role="radiogroup" aria-label={t('Verlauf')}>
            {#each metrics as [k, label]}<button role="radio" aria-checked={shown === k} class:on={shown === k} onclick={() => (metric = k)}>{label}</button>{/each}
          </div>
        {/if}
        <div class="seg" role="radiogroup" aria-label={t('Zeitraum')}>
          {#each PERIODS as [d, label]}
            <button role="radio" aria-checked={days === d} class:on={days === d} onclick={() => (days = d)}>{label}</button>
          {/each}
        </div>
       </div>
      {/if}
    </div>
  </header>

  {#if error}
    <p class="muted" role="alert">{t(error)}</p>
  {:else if !r}
    <section aria-busy="true" aria-label={t('Vergleich wird geladen')}>
      <span class="skel" style="height:230px"></span>
      {#each Array(4) as _}<span class="skel" style="height:34px"></span>{/each}
    </section>
  {:else if !TABS.length}
    <p class="muted">{friend ? t('Hier gibt es noch nichts zu vergleichen: Ihr seht nur, was ihr beide teilt.') : t('Freunde sehen gerade nur deinen Namen.')}</p>
  {:else if at === 'learn'}
    {#if shown}
      <section>
        <Mirror up={course[0]} down={course[1]} colors={people.map((p) => p.color)} tall={132} label={people.map((p) => `${p.who}: ${sum(p.s)}`).join(', ')}
          labels={courseLabels} tickEvery={days === 7 ? 1 : days === 30 ? 7 : 9}
          tip={(i) => [days === 365 ? t('Woche bis {d}', { d: courseLabels[i] }) : courseLabels[i], ...people.map((p, k) => `${p.who}: ${value(course[k][i])}`)]}>
          {#snippet a()}{@render side(people[0], sum(people[0].s))}{/snippet}
          {#snippet b()}{@render side(people[1], sum(people[1].s), true)}{/snippet}
        </Mirror>
      </section>
    {/if}
    {#if facts.length}<section>{@render duel(facts, people)}</section>{/if}
  {:else if at === 'rhythm'}
    {#if hours.length}
      <section>
        <h2>{t('Uhrzeit')}</h2>
        <Mirror up={hours[0]} down={hours[1]} colors={people.map((p) => p.color)} label={people.map((p) => `${p.who}: ${usual(p.s)}`).join(', ')}
          labels={hours[0].map((_, h) => `${h}`)} tickEvery={1}
          tip={(h) => [t('{a}–{b} Uhr', { a: h, b: h + 1 }), ...people.map((p, k) => `${p.who}: ${Math.round(hours[k][h])} %`)]}>
          {#snippet a()}{@render side(people[0], usual(people[0].s))}{/snippet}
          {#snippet b()}{@render side(people[1], usual(people[1].s), true)}{/snippet}
        </Mirror>
      </section>
      <section>
        <h2>{t('Wochentag')}</h2>
        <Mirror up={weekdays[0]} down={weekdays[1]} colors={people.map((p) => p.color)} tall={76} label={people.map((p) => `${p.who}: ${favourite(p.s)}`).join(', ')}
          labels={WEEKDAYS} tip={(d) => [WEEKDAYS[d], ...people.map((p, k) => `${p.who}: ${Math.round(weekdays[k][d])} %`)]}>
          {#snippet a()}{@render side(people[0], favourite(people[0].s))}{/snippet}
          {#snippet b()}{@render side(people[1], favourite(people[1].s), true)}{/snippet}
        </Mirror>
      </section>
    {/if}
    {#if has('retention')}
      <section>
        <h2>{t('Erinnerung')}</h2>
        <div class="beside">
          <div>{#each people as p}{@render side(p, p.s.retention.pct == null ? '–' : `${p.s.retention.pct} %`)}{/each}</div>
          <Line values={people[0].s.retention.weeks} color={people[0].color} other={people[1]?.s.retention.weeks} otherColor={people[1]?.color} height={190} title={t('Erinnerung')}
            labels={people[0].s.retention.weeks.map((_, i, all) => dayLabel((all.length - 1 - i) * 7))} tickEvery={people[0].s.retention.weeks.length > 12 ? 13 : 4}
            tip={(i) => [t('Woche bis {d}', { d: dayLabel((people[0].s.retention.weeks.length - 1 - i) * 7) }), ...people.map((p) => `${p.who}: ${p.s.retention.weeks[i] != null ? `${p.s.retention.weeks[i]} %` : t('zu wenige Antworten')}`)]} />
        </div>
      </section>
    {/if}
  {:else}
    {#if has('cards')}
      <section>
        <div class="stocks">
          {#each people as p}
            <div class="stock">
              <span><b class="who">{p.who}</b><span class="num muted">{t(p.s.cards.total === 1 ? '{n} Karte' : '{n} Karten', { n: num(p.s.cards.total) })}</span></span>
              <span class="hbar" role="img" aria-label={STATES.map(([k, label]) => `${label}: ${p.s.cards[k]}`).join(', ')}>
                {#each STATES as [k, label, color]}
                  {#if p.s.cards[k]}<i style:width="{(100 * p.s.cards[k]) / cardTop}%" style:background={color} title="{label}: {num(p.s.cards[k])}"></i>{/if}
                {/each}
              </span>
            </div>
          {/each}
        </div>
        <p class="legend">{#each STATES as [, label, color]}<span><i style:background={color}></i>{label}</span>{/each}</p>
      </section>
    {/if}

    {#if r.them.decks}
      <section>
        <h2>{friend ? t('Stapel von {name}', { name }) : t('Deine Stapel')}</h2>
        {#each theirDecks as d (d.name)}
          {@const own = r.me && myDeck(d)}
          <div class="deck" class:open={open === d.name}>
            <button class="plain line" aria-expanded={open === d.name} onclick={() => (open = open === d.name ? null : d.name)}>
              <span class="dname"><span class="chip" style:background={hue(d)}></span><span class="cut" title={d.name}>{short(d.name)}</span></span>
              <span class="num muted">{t(d.cards === 1 ? '{n} Karte' : '{n} Karten', { n: num(d.cards) })}</span>
              {@render shares([...(own ? [[people[0], own]] : []), [people.at(-1), d]])}
              <ChevronDown size={16} />
            </button>
            {#if open === d.name}
              <div class="more">
                {#if r.me?.decks?.length}
                  <label>{t('Daneben dein Stapel')}
                    <select value={own?.name ?? ''} onchange={(e) => (picked = { ...picked, [d.name]: e.currentTarget.value })}>
                      <option value="">{t('keiner')}</option>
                      {#each r.me.decks as m}<option value={m.name}>{m.name}</option>{/each}
                    </select>
                  </label>
                {/if}
                {@render duel(deckFacts, own ? [{ ...people[0], s: own }, { ...people[1], s: d }] : [{ ...people.at(-1), s: d }])}
                {#each partsOf(d) as x (x.name)}
                  <div class="part"><span class="cut">{x.name.slice(d.name.length + 2)}</span><span class="num muted">{t(x.cards === 1 ? '{n} Karte' : '{n} Karten', { n: num(x.cards) })}</span>{@render shares([[people.at(-1), x]])}</div>
                {/each}
              </div>
            {/if}
          </div>
        {:else}<p class="muted">{t('Noch keine Stapel.')}</p>{/each}
      </section>
    {/if}

    {#if r.sent?.length}
      <section>
        <h2>{t('Verschickte Stapel')}</h2>
        {#each r.sent as s}
          <div class="deck line">
            <span class="dname"><span class="cut">{s.name}</span></span>
            <span class="muted">{s.by_me ? t('von dir') : t('von {name}', { name })}</span>
            {@render shares([[people[0], s.me], [people[1], s.them]])}
          </div>
        {/each}
      </section>
    {/if}

    {#if exams.length}
      <section>
        <h2>{t('Prüfungen')}</h2>
        {#each exams as e}
          <div class="exam"><span class="num">{date(e.date)}</span><b class="cut">{short(e.name)}</b>{@render who(e.p)}<span class="num muted">{e.days ? t(e.days === 1 ? 'in {d} Tag' : 'in {d} Tagen', { d: e.days }) : t('heute')}</span></div>
        {/each}
      </section>
    {/if}
  {/if}

  {#if r && !error && hiddenFields.length}
    <p class="muted small">{t('Nicht geteilt: {list}.', { list: hiddenFields.join(', ') })}{friend ? ` ${t('Ihr seht nur, was ihr beide teilt.')}` : ''}</p>
  {/if}
</div>

<style>
  .compare { display: flex; flex-direction: column; gap: 44px; }
  .back { align-self: flex-start; margin: 0 0 -38px -8px; }
  header { display: flex; flex-direction: column; gap: 18px; }
  h1 { font-size: 36px; line-height: 1.1; font-weight: 800; letter-spacing: -0.03em; overflow-wrap: anywhere; }
  h2 { font-size: 17px; font-weight: 700; margin-bottom: 6px; }
  .online { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 500; letter-spacing: 0; color: var(--ink-2); margin-left: 14px; vertical-align: middle; }
  .online i { width: 8px; height: 8px; border-radius: 50%; background: var(--m-green); }
  .bar-row { display: flex; align-items: flex-end; justify-content: space-between; gap: 10px 16px; flex-wrap: wrap; border-bottom: 1px solid var(--rule); }
  .tabs { display: flex; gap: 22px; }
  .tabs button { height: 40px; padding: 0; border: 0; border-bottom: 2px solid transparent; border-radius: 0; margin-bottom: -1px; font-size: 15px; }
  .tabs button:hover { background: none; }
  .tabs button.on { color: var(--ink); border-color: var(--ink); }
  .segs { display: flex; gap: 10px; margin-bottom: 8px; }
  section { display: flex; flex-direction: column; min-width: 0; }
  p { font-size: 14px; max-width: 65ch; }
  .small { font-size: 13px; }
  .seg { display: inline-flex; border: 1px solid var(--rule-2); border-radius: var(--radius); padding: 2px; }
  .seg button { background: transparent; color: var(--ink-2); border: 0; height: 28px; padding: 0 11px; font-size: 13px; font-weight: 500; }
  .seg button.on { background: var(--ink); color: var(--paper); }

  .who { display: inline-flex; align-items: center; gap: 7px; font-size: 14px; font-weight: 600; min-width: 0; overflow-wrap: anywhere; }
  .who i, .legend i { width: 10px; height: 10px; border-radius: 3px; flex: none; }
  .side { display: flex; flex-direction: column; gap: 4px; }
  .side b { font-size: 32px; line-height: 1; font-weight: 800; letter-spacing: -0.03em; overflow-wrap: anywhere; }

  .duel { display: flex; flex-direction: column; }
  .duel > div { display: grid; grid-template-columns: 92px 1fr 150px 1fr 92px; align-items: center; gap: 14px; min-height: 46px; }
  .duel b { font-size: 17px; font-weight: 700; white-space: nowrap; }
  .duel b:last-child { text-align: right; }
  .what { text-align: center; font-size: 14px; color: var(--ink-2); }
  .bar { height: 8px; display: flex; }
  .bar.left { justify-content: flex-end; }
  .bar i { border-radius: 0 3px 3px 0; transition: width 240ms var(--ease); }
  .bar.left i { border-radius: 3px 0 0 3px; }
  dl { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 24px; margin: 0; }
  dl div { display: flex; flex-direction: column; gap: 2px; }
  dd { margin: 0; font-size: 22px; font-weight: 750; letter-spacing: -0.02em; }
  dt { font-size: 14px; color: var(--ink-2); }

  .beside { display: grid; grid-template-columns: 200px minmax(0, 1fr); gap: 24px; align-items: center; padding-top: 10px; }
  .beside > div:first-child { display: flex; flex-direction: column; gap: 26px; }

  .stocks { display: flex; flex-direction: column; gap: 16px; }
  .stock { display: grid; grid-template-columns: 200px 1fr; align-items: center; gap: 24px; }
  .stock > span:first-child { display: flex; flex-direction: column; font-size: 14px; }
  .hbar { display: flex; gap: 2px; height: 28px; }
  .hbar i { border-radius: 3px; min-width: 2px; }
  .legend { display: flex; gap: 16px; flex-wrap: wrap; font-size: 13px; color: var(--ink-2); padding: 14px 0 0 224px; max-width: none; }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }

  .deck { border-bottom: 1px solid var(--rule); }
  .line { display: grid; grid-template-columns: minmax(0, 1fr) 110px minmax(0, 1.5fr) 16px; align-items: center; gap: 20px; width: 100%; height: auto; min-height: 60px; padding: 8px 0; border-radius: 0; font-size: 14px; font-weight: 400; text-align: left; white-space: normal; color: var(--ink); }
  button.line:hover { background: none; }
  button.line:hover .cut { text-decoration: underline; text-underline-offset: 3px; }
  .line :global(svg) { color: var(--ink-3); transition: transform 160ms var(--ease); }
  .open .line :global(svg) { transform: rotate(180deg); }
  .dname { display: flex; align-items: center; gap: 10px; min-width: 0; font-size: 15px; font-weight: 650; }
  .cut { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; line-height: 1.4; }
  .shares { display: flex; flex-direction: column; gap: 5px; }
  .shares > span { display: grid; grid-template-columns: 1fr 46px; align-items: center; gap: 12px; }
  .shares b { font-size: 13px; text-align: right; line-height: 1.2; }
  .more { display: flex; flex-direction: column; gap: 14px; padding: 6px 0 26px 20px; }
  .more label { display: flex; align-items: center; gap: 12px; font-size: 14px; color: var(--ink-2); }
  .more select { max-width: 280px; }
  .part { display: grid; grid-template-columns: minmax(0, 1fr) 110px minmax(0, 1.5fr); gap: 20px; align-items: center; font-size: 14px; padding-right: 36px; }
  .exam { display: grid; grid-template-columns: 90px minmax(0, 1fr) auto 110px; gap: 20px; align-items: center; min-height: 48px; border-bottom: 1px solid var(--rule); font-size: 14px; }
  .exam > :last-child { text-align: right; }

  @media (max-width: 860px) {
    .compare { gap: 34px; }
    h1 { font-size: 28px; }
    .bar-row { border: 0; }
    .tabs { width: 100%; border-bottom: 1px solid var(--rule); }
    .segs { width: 100%; justify-content: space-between; gap: 6px; }
    .segs .seg button { padding: 0 8px; font-size: 12px; }
    .side { flex-direction: row; align-items: baseline; justify-content: space-between; padding-bottom: 6px; }
    .side.below { flex-direction: row-reverse; }
    .side b { font-size: 24px; }
    .duel > div { grid-template-columns: 1fr 1fr; gap: 5px 3px; padding: 9px 0; }
    .duel .what { grid-column: 1 / -1; grid-row: 1; }
    .duel b { grid-row: 1; grid-column: 1; }
    .duel b:last-child { grid-column: 2; }
    .duel .bar { grid-row: 2; }
    .beside, .stock { grid-template-columns: minmax(0, 1fr); gap: 8px; }
    .beside > div:first-child { gap: 4px; }
    .stock > span:first-child { flex-direction: row; justify-content: space-between; }
    .legend { padding-left: 0; }
    .line, .part { grid-template-columns: minmax(0, 1fr) auto 16px; gap: 8px 12px; padding: 12px 0; }
    .shares { grid-column: 1 / -1; grid-row: 2; }
    .part { padding: 0; }
    .more { padding-left: 0; }
    .more label { flex-direction: column; align-items: stretch; gap: 6px; }
    .more select { max-width: none; }
    .exam { grid-template-columns: 58px minmax(0, 1fr) auto; gap: 4px 12px; padding: 10px 0; }
    .exam > :last-child { grid-column: 2; text-align: left; }
  }
</style>
