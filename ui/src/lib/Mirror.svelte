<script>
  // Two people on one time axis: the first grows up from the middle line, the second down. Same scale for both.
  // Without `down` (preview of what friends see) it is a plain bar chart. `a` and `b` are the captions beside the halves.
  let { up, down = null, colors, labels, tickEvery = 1, tip, a, b = null, label, tall = 104 } = $props()

  let hover = $state(null)
  const top = $derived(Math.max(1e-9, ...up, ...(down ?? [])))
  const h = (v) => (v > 0 ? `max(2px, ${(100 * v) / top}%)` : 0)
</script>

<div class="mirror" class:single={!down} style:--tall="{tall}px" style:--a={colors[0]} style:--b={colors[1]}>
  <div class="a">{@render a()}</div>
  <div class="plot" role="img" aria-label={label}>
    <div class="cols" class:dense={up.length > 40} role="presentation" onpointerleave={() => (hover = null)}>
      {#each up as v, i}
        <span class:dim={hover != null && hover !== i} role="presentation" onpointerenter={() => (hover = i)} onpointerdown={() => (hover = i)}>
          <i class="u"><b style:height={h(v)}></b></i>
          {#if down}<i class="d"><b style:height={h(down[i])}></b></i>{/if}
        </span>
      {/each}
    </div>
    {#if hover != null}<div class="tip" style:left="clamp(70px, {(100 * (hover + 0.5)) / up.length}%, calc(100% - 70px))">{#each tip(hover) as line, k}{#if k}<br />{line}{:else}<b>{line}</b>{/if}{/each}</div>{/if}
    <div class="ticks num" style:grid-template-columns="repeat({up.length}, 1fr)">
      {#each labels as l, i}{#if (labels.length - 1 - i) % tickEvery === 0}<span style:grid-column={i + 1}>{l}</span>{/if}{/each}
    </div>
  </div>
  {#if down}<div class="b">{@render b()}</div>{/if}
</div>

<style>
  .mirror { display: grid; grid-template-columns: 200px minmax(0, 1fr); column-gap: 24px; }
  .a { grid-column: 1; grid-row: 1; height: var(--tall); display: flex; flex-direction: column; justify-content: flex-end; padding-bottom: 10px; }
  .b { grid-column: 1; grid-row: 2; height: var(--tall); padding-top: 10px; }
  .plot { grid-column: 2; grid-row: 1 / span 2; position: relative; min-width: 0; }
  .single .plot { grid-row: 1; }
  .cols { display: flex; }
  .cols span { flex: 1 1 0; min-width: 0; padding: 0 1.5px; transition: opacity 120ms var(--ease); }
  .cols.dense span { padding: 0 1px; }
  .cols .dim { opacity: 0.4; }
  i { display: flex; justify-content: center; height: var(--tall); }
  .u { align-items: flex-end; margin: 0 -1.5px; padding: 0 1.5px 2px; border-bottom: 1px solid var(--ink-3); }
  .d { padding-top: 2px; }
  .dense .u { margin: 0 -1px; padding: 0 1px 2px; }
  i b { width: 100%; max-width: 48px; }
  .u b { background: var(--a); border-radius: 3px 3px 0 0; }
  .d b { background: var(--b); border-radius: 0 0 3px 3px; }
  .ticks { display: grid; font-size: 11px; color: var(--ink-3); padding-top: 8px; height: 26px; }
  .ticks span { grid-row: 1; justify-self: center; width: 0; display: flex; justify-content: center; white-space: nowrap; }
  .tip {
    position: absolute; bottom: calc(100% - 20px); transform: translateX(-50%); pointer-events: none; z-index: 2;
    background: var(--ink); color: var(--paper); font-size: 12px; line-height: 1.45; padding: 7px 10px; border-radius: 6px; white-space: nowrap;
  }
  @media (max-width: 860px) {
    .mirror { grid-template-columns: minmax(0, 1fr); --tall: 84px !important; }
    .a, .b { height: auto; }
    .plot, .single .plot { grid-column: 1; grid-row: 2; }
    .b { grid-row: 3; padding-top: 2px; }
    .ticks:has(:nth-child(13)) span:not(:nth-child(3n + 1)) { display: none; } /* 24 hours: every third */
  }
</style>
