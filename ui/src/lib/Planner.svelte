<script>
  // The wall planner of the page "Freunde": one lane per person, one cell per day, the last eight calendar weeks.
  // Each lane is shaded against that person's own best day: it shows a rhythm, not a ranking.
  import { lang, t } from './i18n.js'

  let { people, menu, empty = null, onOpen } = $props() // people: { id, name, me, pen, online, muted, activity }

  const DAY = 864e5
  const today = new Date()
  today.setHours(12, 0, 0, 0)
  const weekday = (today.getDay() + 6) % 7 // Monday = 0
  const weeks = Array.from({ length: 8 }, (_, w) => Array.from({ length: 7 }, (_, d) => {
    const ago = (7 - w) * 7 + weekday - d
    return { ago, date: new Date(today.getTime() - ago * DAY) }
  }))
  const fmt = (d) => d.toLocaleDateString(lang, { weekday: 'short', day: 'numeric', month: 'short' })
  const num = (n) => Number(n).toLocaleString(lang)

  const count = (p, ago) => p.activity.daily.at(-1 - ago) ?? 0
  const level = (p, ago) => { const n = count(p, ago); return n ? Math.max(1, Math.ceil((3 * n) / Math.max(...p.activity.daily))) : 0 }
  const status = (p) => {
    if (!p.activity) return p.muted ? t('Du teilst gerade nichts') : t('Aktivität nicht geteilt')
    const now = p.activity.today ? t('{n} heute', { n: num(p.activity.today) }) : t('heute noch nichts')
    return p.activity.streak > 1 ? `${now}, ${t('{n} Tage in Folge', { n: p.activity.streak })}` : now
  }
</script>

{#snippet lane(p)}
  <div class="weeks">
    {#each weeks as week}
      <span class="week">
        {#each week as { ago, date }}
          {#if p && !p.activity}<i class="none"></i>
          {:else if ago < 0 || !p}<i class="open"></i>
          {:else}<i class="l{level(p, ago)}" class:today={ago === 0} title="{fmt(date)}: {t(count(p, ago) === 1 ? '{n} Wiederholung' : '{n} Wiederholungen', { n: num(count(p, ago)) })}"></i>{/if}
        {/each}
      </span>
    {/each}
  </div>
{/snippet}

<div class="planner">
  <div class="lane head" aria-hidden="true">
    <span></span>
    <div class="weeks">{#each weeks as week, w}<span class="date num">{w === 7 ? t('Diese Woche') : week[0].date.toLocaleDateString(lang, { day: 'numeric', month: 'numeric' })}</span>{/each}</div>
    <span></span>
  </div>
  {#each people as p (p.id)}
    <!-- the name is the button; the lane around it only makes the target bigger -->
    <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
    <div class="lane" class:link={!p.me} style:--pen={p.pen} onclick={(e) => !p.me && !(/** @type {Element} */ (e.target).closest('.menu-wrap')) && onOpen(p)}>
      <div class="person">
        {#if p.me}<b class="name">{p.name}</b>{:else}<button class="plain name">{p.name}</button>{/if}
        {#if p.online}<span class="dot" role="img" aria-label={t('online')} title={t('online')}></span>{/if}
        <small class="muted num">{status(p)}</small>
      </div>
      {@render lane(p)}
      <span class="act">{#if !p.me}{@render menu(p)}{/if}</span>
    </div>
  {/each}
  {#if empty}
    <div class="lane vacant"><div class="person">{@render empty()}</div>{@render lane(null)}<span></span></div>
  {/if}
</div>

<style>
  .planner { display: flex; flex-direction: column; }
  .lane { display: grid; grid-template-columns: 232px minmax(0, 1fr) 36px; align-items: center; column-gap: 16px; padding: 18px 0; border-bottom: 1px solid var(--rule); }
  .lane.head { padding: 0 0 8px; }
  .link { cursor: pointer; }
  .link:hover .name { text-decoration: underline; text-decoration-thickness: 2px; text-underline-offset: 4px; }
  .person { min-width: 0; }
  .name { font-size: 22px; line-height: 1.15; font-weight: 750; letter-spacing: -0.02em; color: var(--ink); overflow-wrap: anywhere; }
  button.name { display: inline; height: auto; padding: 0; border: 0; white-space: normal; text-align: left; }
  button.name:hover { background: none; }
  .dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: var(--m-green); margin-left: 8px; vertical-align: 2px; }
  small { display: block; font-size: 13px; padding-top: 4px; }
  .weeks { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 9px; }
  .week { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 2px; }
  .date { font-size: 12px; color: var(--ink-2); white-space: nowrap; }
  i { height: 40px; border-radius: 2px; background: var(--paper-3); }
  .l1 { background: color-mix(in oklab, var(--pen) 26%, var(--paper)); }
  .l2 { background: color-mix(in oklab, var(--pen) 58%, var(--paper)); }
  .l3 { background: var(--pen); }
  .today { outline: 2px solid var(--ink); outline-offset: 1px; }
  .open { background: none; border: 1px dashed var(--rule); }
  .none { background: var(--paper-2); }
  .vacant .open { border-color: var(--rule-2); }
  .act { display: flex; justify-content: flex-end; }

  @media (max-width: 860px) {
    .lane { grid-template-columns: minmax(0, 1fr) 36px; row-gap: 12px; padding: 16px 0; }
    .lane.head { display: none; }
    .weeks { grid-column: 1 / -1; grid-row: 2; gap: 6px; }
    .week { gap: 1.5px; }
    i { height: 30px; border-radius: 1.5px; }
    .today { outline-width: 1.5px; outline-offset: 0.5px; }
    .name { font-size: 20px; }
  }
</style>
