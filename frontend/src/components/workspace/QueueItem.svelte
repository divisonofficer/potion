<script>
  export let text = ''
  export let status = 'ok'
</script>

<div class="queue-item">
  <div style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{text}</div>
  <div class={`queue-dot ${status === 'warn' ? 'warn' : 'ok'}`}></div>
</div>
