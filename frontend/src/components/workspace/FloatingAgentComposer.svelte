<script>
  import { tick } from 'svelte'

  export let prompt = ''
  export let taskType = 'add'
  export let isOpen = false
  export let focusToken = 0
  export let onToggle = () => {}
  export let onSubmit = () => {}

  const taskOptions = [
    {
      value: 'add',
      label: 'Add',
    },
    {
      value: 'rewrite',
      label: 'Rewrite',
    },
    {
      value: 'summarize',
      label: 'Summary',
    },
  ]

  let textareaRef

  $: if (isOpen && focusToken) {
    focusComposer(focusToken)
  }

  $: if (isOpen && textareaRef) {
    autoResize(textareaRef)
  }

  function autoResize(node) {
    if (!node) return
    node.style.height = '0px'
    node.style.height = `${Math.max(node.scrollHeight, 56)}px`
  }

  function handleKeydown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      onSubmit()
      return
    }
    if (event.key === 'Escape') {
      onToggle(false)
    }
  }

  async function focusComposer() {
    await tick()
    requestAnimationFrame(() => {
      autoResize(textareaRef)
      textareaRef?.focus()
    })
  }
</script>

<div class="floating-agent-composer">
  {#if isOpen}
    <div class="floating-agent-shell">
      <button type="button" class="floating-agent-dismiss" on:click={() => onToggle(false)} aria-label="Close agent composer">
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <path d="M4 4 12 12M12 4 4 12" />
        </svg>
      </button>
      <div class="floating-agent-select-wrap">
        <label class="floating-agent-label" for="agent-task-type">Mode</label>
        <select id="agent-task-type" class="floating-agent-select" bind:value={taskType}>
          {#each taskOptions as option}
            <option value={option.value}>{option.label}</option>
          {/each}
        </select>
      </div>
      <textarea
        bind:this={textareaRef}
        class="floating-agent-input"
        bind:value={prompt}
        rows="1"
        placeholder="Ask the agent"
        on:input={(event) => autoResize(event.currentTarget)}
        on:keydown={handleKeydown}
      ></textarea>
      <button type="button" class="btn-dark floating-agent-send" on:click={onSubmit}>Send</button>
    </div>
  {:else}
    <button type="button" class="floating-agent-fab" on:click={() => onToggle(true)}>
      <span class="floating-agent-fab-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24">
          <path d="M7 17.5h4.25l5.9-5.9a1.5 1.5 0 0 0 0-2.1l-2.65-2.65a1.5 1.5 0 0 0-2.1 0L6.5 12.75V17.5Z" />
          <path d="M14 8l2 2" />
          <path d="M5 20h14" />
        </svg>
      </span>
      <span>Agent</span>
      <small>Ctrl+F</small>
    </button>
  {/if}
</div>
