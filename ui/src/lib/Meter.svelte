<script>
  // A percentage as a bar; `avg` draws the line to compare it with.
  let { value, avg = null, title = undefined, color = 'var(--heat-3)' } = $props()
</script>

<span class="meter" {title}>
  <i style:width="{value}%" style:background={color}></i>
  {#if avg != null}<span class="avg" style:left="{avg}%"></span>{/if}
</span>

<style>
  .meter { position: relative; height: 10px; background: var(--paper-3); border-radius: 4px; }
  .meter i { position: absolute; inset: 0 auto 0 0; border-radius: 4px; }
  .avg { position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--ink); }
</style>
