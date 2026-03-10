<script>
  export let prompt = ''
  export let taskType = 'add'
  export let onSubmit = () => {}

  const taskOptions = [
    {
      value: 'add',
      label: 'Add',
      hint: 'Append or expand the current note',
    },
    {
      value: 'rewrite',
      label: 'Rewrite',
      hint: 'Restructure existing content in place',
    },
    {
      value: 'summarize',
      label: 'Summary',
      hint: 'Compress the current content',
    },
  ]

  function handleKeydown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      onSubmit()
    }
  }
</script>

<div class="floating-agent-composer">
  <div class="floating-agent-shell">
    <div class="floating-agent-select-wrap">
      <label class="floating-agent-label" for="agent-task-type">Mode</label>
      <select id="agent-task-type" class="floating-agent-select" bind:value={taskType}>
        {#each taskOptions as option}
          <option value={option.value}>{option.label}</option>
        {/each}
      </select>
      <div class="floating-agent-hint">
        {taskOptions.find((option) => option.value === taskType)?.hint}
      </div>
    </div>
    <textarea
      class="floating-agent-input"
      bind:value={prompt}
      rows="1"
      placeholder="Tell the agent what to add, rewrite, or summarize. Enter to send."
      on:keydown={handleKeydown}
    ></textarea>
    <button type="button" class="btn-dark floating-agent-send" on:click={onSubmit}>Send</button>
  </div>
</div>
