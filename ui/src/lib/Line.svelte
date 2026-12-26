<script>
  // A percentage over time as a line in plain SVG; null = no value there (a gap). Hover shows the nearest point.
  let { values, labels, tickEvery = 1, height = 150, tip, title, color = 'var(--heat-3)', other = null, otherColor = null } = $props() // other: a second person's line

  let width = $state(600)
  let hover = $state(null)

  const PAD_L = 40
  const PAD_R = 14
  const PAD_B = 22
  const TOP = 8
  const plotH = $derived(height - PAD_B)
  const known = $derived([...values, ...(other ?? [])].filter((v) => v != null))
  const lines = $derived([[values, color], ...(other ? [[other, otherColor]] : [])])
  const min = $derived(Math.max(0, Math.min(80, Math.floor((Math.min(100, ...known) - 5) / 10) * 10))) // not from 0: the changes are what counts
  const x = $derived((i) => PAD_L + (i * (width - PAD_L - PAD_R)) / Math.max(1, values.length - 1))
  const y = $derived((v) => TOP + ((100 - v) / (100 - min)) * (plotH - TOP))
  const path = (vs) => vs.map((v, i) => (v == null ? '' : `${vs[i - 1] == null ? 'M' : 'L'}${x(i)},${y(v)}`)).join('')
  const last = (vs) => vs.findLastIndex((v) => v != null)

  function move(e) {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left
    const i = Math.round(((px - PAD_L) / (width - PAD_L - PAD_R)) * (values.length - 1))
    hover = Math.max(0, Math.min(values.length - 1, i))
  }
</script>

<div class="chart" bind:clientWidth={width}>
  <svg {width} {height} role="img" aria-label={title} onpointermove={move} onpointerdown={move} onpointerleave={() => (hover = null)}>
    <rect {width} {height} fill="transparent" />
    {#each [100, (100 + min) / 2, min] as v}
      <line class={v === min ? 'base' : 'grid'} x1={PAD_L} x2={width} y1={y(v)} y2={y(v)} />
      <text class="tick" x={PAD_L - 6} y={y(v) + 4} text-anchor="end">{v} %</text>
    {/each}
    {#each labels as l, i}
      {#if (values.length - 1 - i) % tickEvery === 0 && x(i) > PAD_L + 14}<text class="tick" x={Math.min(x(i), width - 18)} y={height - 6} text-anchor="middle">{l}</text>{/if}
    {/each}
    {#if hover != null}<line class="cross" x1={x(hover)} x2={x(hover)} y1={TOP} y2={plotH} />{/if}
    {#each lines as [vs, stroke]}
      <path d={path(vs)} {stroke} />
      {#each vs as v, i}
        <!-- the latest point, the hovered one, and points without neighbours, which the line alone would not show -->
        {#if v != null && (i === last(vs) || i === hover || (vs[i - 1] == null && vs[i + 1] == null))}
          <circle cx={x(i)} cy={y(v)} r="4" fill={stroke} />
        {/if}
      {/each}
    {/each}
  </svg>
  {#if hover != null}
    {@const text = tip(hover)}
    <div class="tip" style:left="{Math.max(80, Math.min(x(hover), width - 80))}px"><b>{text[0]}</b>{#each text.slice(1) as l}<br />{l}{/each}</div>
  {/if}
</div>

<style>
  .chart { position: relative; margin-bottom: 10px; }
  svg { display: block; overflow: visible; touch-action: pan-y; }
  path { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
  circle { stroke: var(--paper); stroke-width: 2; }
  .grid { stroke: var(--rule); stroke-dasharray: 2 3; }
  .base { stroke: var(--rule-2); }
  .cross { stroke: var(--ink-3); }
  .tick { font-size: 11px; fill: var(--ink-3); font-variant-numeric: tabular-nums; }
  .tip {
    position: absolute; bottom: calc(100% - 4px); transform: translateX(-50%); pointer-events: none; z-index: 2;
    background: var(--ink); color: var(--paper); font-size: 12px; line-height: 1.4; padding: 6px 9px;
    border-radius: 6px; white-space: nowrap; box-shadow: 0 4px 14px rgb(0 0 0 / 0.16);
  }
</style>
