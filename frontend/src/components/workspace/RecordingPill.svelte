<script>
  export let timer = '0:21'
</script>

<div class="recording-pill" role="status" aria-live="polite">
  <div class="recording-main">
    <svg viewBox="0 0 20 20" width="15" height="15" aria-hidden="true">
      <path d="M10 3.5a2.5 2.5 0 0 1 2.5 2.5v4a2.5 2.5 0 1 1-5 0V6A2.5 2.5 0 0 1 10 3.5Zm-4 6.2a4 4 0 0 0 8 0m-4 4v2.5m-2.5 0h5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>
    </svg>
    <span>Recording</span>
  </div>
  <div class="recording-time">{timer}</div>
</div>
