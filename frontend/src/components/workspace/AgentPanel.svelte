<script>
  import Panel from '../ui/Panel.svelte'
  import QueueItem from './QueueItem.svelte'
  import IconButton from '../ui/IconButton.svelte'

  export let active = null
  export let assets = []
  export let history = []
  export let taskType = 'summarize'
  export let taskInput = ''
  export let onRunTask = () => {}
  export let onUploadAsset = () => {}
  export let lastTask = null

  let tab = 'assets'

  $: queueItems = [
    { text: 'Handwriting to rendered output', status: 'ok' },
    { text: 'Automate agent with template', status: 'warn' },
    { text: 'Record task markdown', status: 'warn' },
    { text: 'Create important matrix', status: 'ok' },
  ]
</script>

<Panel className="agent-pane">
  <div class="agent-head">
    <span style="display:flex;align-items:center;gap:6px;"><span style="color:#55b8af;">✧</span> AI Agent</span>
    <IconButton label="Close panel" name="close" />
  </div>

  <div class="agent-activity">✧ AI Agent activity...</div>

  <div class="agent-title">Task Queue</div>
  <div class="queue-list" style="max-height:220px;">
    {#if lastTask}
      <QueueItem text={`Task #${lastTask.id} ${lastTask.status}`} status={lastTask.status === 'done' ? 'ok' : 'warn'} />
    {/if}
    {#each queueItems as item}
      <QueueItem text={item.text} status={item.status} />
    {/each}
  </div>

  <div style="display:grid;grid-template-columns:1fr auto;gap:6px;">
    <select class="field" bind:value={taskType}>
      <option value="summarize">summarize</option>
      <option value="rewrite">rewrite</option>
      <option value="action_items">action_items</option>
    </select>
    <button class="btn-dark focusable" type="button" on:click={onRunTask}>Run</button>
  </div>
  <textarea class="field" style="min-height:74px" bind:value={taskInput} placeholder="Ask AI Agent..." />

  <div style="display:flex;gap:8px;">
    <button class={`icon-btn focusable ${tab === 'assets' ? 'active' : ''}`} type="button" on:click={() => (tab = 'assets')}>Assets</button>
    <button class={`icon-btn focusable ${tab === 'history' ? 'active' : ''}`} type="button" on:click={() => (tab = 'history')}>History</button>
  </div>

  {#if !active}
    <div style="color:var(--text-muted);font-size:13px;">Select a note to manage assets/history.</div>
  {:else if tab === 'assets'}
    <label class="field focusable" style="display:block;cursor:pointer;" for="asset-upload-file">
      Drop or upload file
    </label>
    <input id="asset-upload-file" style="display:none;" type="file" on:change={onUploadAsset} />
    <div class="queue-list" style="max-height:162px;">
      {#if assets.length === 0}
        <div style="color:var(--text-muted);font-size:13px;">No assets uploaded.</div>
      {:else}
        {#each assets as asset}
          <QueueItem text={`${asset.original_name} (${asset.size_bytes} bytes)`} status="ok" />
        {/each}
      {/if}
    </div>
  {:else}
    <div class="queue-list" style="max-height:162px;">
      {#if history.length === 0}
        <div style="color:var(--text-muted);font-size:13px;">No revisions yet.</div>
      {:else}
        {#each history as rev}
          <QueueItem text={`Revision ${rev.revision}`} status="ok" />
        {/each}
      {/if}
    </div>
  {/if}
</Panel>
