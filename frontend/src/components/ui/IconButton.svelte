<script>
  export let label = ''
  export let name = 'dot'
  export let active = false
  export let onClick = () => {}
</script>

<button
  class="icon-btn focusable {active ? 'active' : ''}"
  aria-label={label}
  title={label}
  on:click={onClick}
  type="button"
>
  {#if name === 'back'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M12.5 4.5 7 10l5.5 5.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
  {:else if name === 'settings'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M10 6.8a3.2 3.2 0 1 0 0 6.4 3.2 3.2 0 0 0 0-6.4Zm7.2 3.2-.9-.3a6.7 6.7 0 0 0-.4-1l.5-.8a.9.9 0 0 0-.1-1.1l-1.1-1.1a.9.9 0 0 0-1.1-.1l-.8.5c-.3-.2-.7-.3-1-.4L12 3a.9.9 0 0 0-.8-.6h-1.5A.9.9 0 0 0 8.8 3l-.3.9c-.3.1-.7.2-1 .4l-.8-.5a.9.9 0 0 0-1.1.1L4.5 5a.9.9 0 0 0-.1 1.1l.5.8c-.2.3-.3.7-.4 1L3.6 8a.9.9 0 0 0-.6.8v1.5c0 .4.2.7.6.8l.9.3c.1.3.2.7.4 1l-.5.8a.9.9 0 0 0 .1 1.1l1.1 1.1c.3.3.8.3 1.1.1l.8-.5c.3.2.7.3 1 .4l.3.9c.1.4.4.6.8.6h1.5c.4 0 .7-.2.8-.6l.3-.9c.3-.1.7-.2 1-.4l.8.5c.3.2.8.2 1.1-.1l1.1-1.1a.9.9 0 0 0 .1-1.1l-.5-.8c.2-.3.3-.7.4-1l.9-.3c.4-.1.6-.4.6-.8V8.8c0-.4-.2-.7-.6-.8Z" fill="none" stroke="currentColor" stroke-width="1.1" stroke-linejoin="round"/></svg>
  {:else if name === 'copy'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><rect x="7" y="6" width="9" height="10" rx="1.8" fill="none" stroke="currentColor" stroke-width="1.4"/><rect x="4" y="3" width="9" height="10" rx="1.8" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>
  {:else if name === 'share'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M10 13V4.5m0 0L7 7.5m3-3 3 3M5 9.5V15a1.5 1.5 0 0 0 1.5 1.5h7A1.5 1.5 0 0 0 15 15V9.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
  {:else if name === 'more'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><circle cx="5" cy="10" r="1.6" fill="currentColor"/><circle cx="10" cy="10" r="1.6" fill="currentColor"/><circle cx="15" cy="10" r="1.6" fill="currentColor"/></svg>
  {:else if name === 'home'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M4.5 9.3 10 4.8l5.5 4.5v6.2H12v-3.5H8v3.5H4.5z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>
  {:else if name === 'doc'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M6 3.5h5l3 3V16a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4.5a1 1 0 0 1 1-1Z" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M11 3.5V7h3" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>
  {:else if name === 'spark'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M10 3.8 11.5 8 16 9.5l-4.5 1.5L10 15.2 8.5 11 4 9.5 8.5 8z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/></svg>
  {:else if name === 'board'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><rect x="3.5" y="3.5" width="5.5" height="5.5" rx="1.1" fill="none" stroke="currentColor" stroke-width="1.3"/><rect x="11" y="3.5" width="5.5" height="5.5" rx="1.1" fill="none" stroke="currentColor" stroke-width="1.3"/><rect x="3.5" y="11" width="5.5" height="5.5" rx="1.1" fill="none" stroke="currentColor" stroke-width="1.3"/><rect x="11" y="11" width="5.5" height="5.5" rx="1.1" fill="none" stroke="currentColor" stroke-width="1.3"/></svg>
  {:else if name === 'note'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><rect x="4" y="3.5" width="12" height="13" rx="1.8" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M7 7h6M7 10h6M7 13h4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>
  {:else if name === 'help'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><circle cx="10" cy="10" r="7" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M8.8 8.2a1.5 1.5 0 1 1 2.6 1c-.4.5-1.2.8-1.4 1.7m0 2h.01" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
  {:else if name === 'logout'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M8 4.5H5.5A1.5 1.5 0 0 0 4 6v8a1.5 1.5 0 0 0 1.5 1.5H8m3-3 3-2.5L11 7.5m3 2.5H8.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
  {:else if name === 'close'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="m6 6 8 8m0-8-8 8" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
  {:else if name === 'edit'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="m5 14.8 2.8-.6 6-6a1.2 1.2 0 0 0-1.7-1.7l-6 6L5 14.8Z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/></svg>
  {:else if name === 'expand'}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><path d="M7 3.5H3.5V7M13 3.5h3.5V7M7 16.5H3.5V13M13 16.5h3.5V13" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
  {:else}
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true"><circle cx="10" cy="10" r="2" fill="currentColor"/></svg>
  {/if}
</button>
