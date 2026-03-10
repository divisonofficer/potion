<script>
  export let prompt = ''
  export let taskType = 'summarize'
  export let onSubmit = () => {}

  function handleKeydown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      onSubmit()
    }
  }
</script>

<div class="floating-agent-composer">
  <div class="floating-agent-shell">
    <select class="floating-agent-select" bind:value={taskType}>
      <option value="summarize">summarize</option>
      <option value="rewrite">rewrite</option>
      <option value="action_items">action_items</option>
    </select>
    <textarea
      class="floating-agent-input"
      bind:value={prompt}
      rows="1"
      placeholder="Ask the note agent... Enter to send, Shift+Enter for newline"
      on:keydown={handleKeydown}
    ></textarea>
    <button type="button" class="btn-dark floating-agent-send" on:click={onSubmit}>Send</button>
  </div>
</div>
