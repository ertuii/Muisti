<script>
  // "An Freund schicken" from a deck's menu: pick one friend, send a one-time copy.
  import { X } from '@lucide/svelte'
  import { api } from './api.js'
  import { t, tmsg } from './i18n.js'

  let { deck, notify, onClose, onFriends } = $props()
  let friends = $state(null)
  let error = $state(null)
  let to = $state(null)
  let busy = $state(false)

  api.friends('state').then((s) => { friends = s.friends; if (friends.length === 1) to = friends[0].id }, (e) => (error = tmsg(String(e?.message ?? e))))

  async function send() {
    busy = true
    error = null
    try {
      const n = await api.share_deck(to, deck.id)
      const name = friends.find((f) => f.id === to).name
      notify(t(n === 1 ? '„{deck}“ mit {n} Karte an {name} geschickt' : '„{deck}“ mit {n} Karten an {name} geschickt', { deck: deck.short, n, name }))
      onClose()
    } catch (e) {
      error = tmsg(String(e?.message ?? e))
      busy = false
    }
  }
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && !busy && onClose()} />

<div class="backdrop" role="presentation" onclick={(e) => e.target === e.currentTarget && !busy && onClose()}>
  <div class="dialog" role="dialog" aria-modal="true" aria-label={t('An Freund schicken')}>
    <header>
      <h2>{t('„{name}“ verschicken', { name: deck.short })}</h2>
      <button class="plain sm" aria-label={t('Schließen')} disabled={busy} onclick={onClose}><X size={18} /></button>
    </header>
    {#if friends?.length}
      <fieldset>
        <legend>{t('An wen?')}</legend>
        {#each friends as f (f.id)}<label class:on={to === f.id}><input type="radio" name="to" value={f.id} bind:group={to} disabled={busy} />{f.name}</label>{/each}
      </fieldset>
      <p class="muted">{t('Eine einmalige Kopie mit Unterstapeln, Bildern und Quellen. Dein Lernstand, deine Optionen und Meldungen gehen nicht mit.')}</p>
    {:else if friends}
      <p>{t('Du bist noch mit niemandem verbunden.')}</p>
    {:else if !error}<p class="muted">{t('Freunde werden geladen')} …</p>{/if}
    {#if error}<p class="err" role="alert">{error}</p>{/if}
    <footer>
      <button class="ghost" disabled={busy} onclick={onClose}>{t('Abbrechen')}</button>
      {#if friends && !friends.length}<button onclick={onFriends}>{t('Freund einladen')}</button>
      {:else}<button disabled={!to || busy} onclick={send}>{busy ? t('Wird verschickt …') : t('Verschicken')}</button>{/if}
    </footer>
  </div>
</div>

<style>
  .backdrop { position: fixed; inset: 0; background: rgb(0 0 0 / 0.32); display: grid; place-items: center; z-index: 30; padding: 24px; }
  .dialog {
    width: min(440px, 100%); max-height: 100%; overflow: auto; background: var(--paper); border-radius: 14px;
    padding: 22px 24px; display: flex; flex-direction: column; gap: 14px; box-shadow: 0 20px 60px rgb(0 0 0 / 0.25); animation: pop 200ms var(--ease);
  }
  @keyframes pop { from { transform: translateY(8px); opacity: 0; } }
  header { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
  h2 { font-size: 20px; font-weight: 750; overflow-wrap: anywhere; min-width: 0; }
  p { font-size: 14px; }
  .err { color: var(--m-red); }
  fieldset { border: 0; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 4px; }
  legend { font-size: 13px; color: var(--ink-2); padding: 0 0 6px; }
  label { display: flex; align-items: center; gap: 10px; min-height: 42px; padding: 0 12px; border-radius: var(--radius); cursor: pointer; font-weight: 600; overflow-wrap: anywhere; }
  label:hover { background: var(--paper-2); }
  label.on { background: var(--paper-3); }
  input { accent-color: var(--ink); width: 16px; height: 16px; min-width: 16px; padding: 0; margin: 0; }
  footer { display: flex; justify-content: flex-end; gap: 8px; }
</style>
