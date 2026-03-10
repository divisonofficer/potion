<script>
  import Panel from '../ui/Panel.svelte'
  import QueueItem from './QueueItem.svelte'

  export let active = null
  export let assets = []
  export let history = []
  export let onUploadAsset = () => {}
  export let lastTask = null

  let section = 'queue'

  $: queueItems = [
    { text: 'Queued: convert audio segment to clean notes', status: 'warn' },
    { text: 'Running: classify recent image attachment', status: 'ok' },
    { text: 'Needs review: quiz patch for selected section', status: 'warn' },
    { text: 'Done: key formula extraction', status: 'ok' },
  ]
</script>

<Panel className="agent-pane">
  <div class="agent-head">
    <div>
      <div class="rail-kicker">Agent System</div>
      <span>Background tools</span>
    </div>
    <div class="agent-head-status">Background</div>
  </div>

  <div class="agent-activity">The main prompt lives in the floating composer. This panel is for queue, patches, assets, and history.</div>

  <div class="agent-accordion">
    <button
      type="button"
      class={`agent-section-toggle ${section === 'queue' ? 'active' : ''}`}
      on:click={() => (section = section === 'queue' ? '' : 'queue')}
    >
      <span>Task queue</span>
      <span>{section === 'queue' ? '−' : '+'}</span>
    </button>
    {#if section === 'queue'}
      <div class="queue-list agent-section-body">
        {#if lastTask}
          <QueueItem text={`Task #${lastTask.id} ${lastTask.status}`} status={lastTask.status === 'done' ? 'ok' : 'warn'} />
        {/if}
        {#each queueItems as item}
          <QueueItem text={item.text} status={item.status} />
        {/each}
      </div>
    {/if}
  </div>

  <div class="agent-accordion">
    <button
      type="button"
      class={`agent-section-toggle ${section === 'patches' ? 'active' : ''}`}
      on:click={() => (section = section === 'patches' ? '' : 'patches')}
    >
      <span>Suggested patches</span>
      <span>{section === 'patches' ? '−' : '+'}</span>
    </button>
    {#if section === 'patches'}
      <div class="queue-list agent-section-body">
        <QueueItem text="Patch: convert selected bullets into exam checklist" status="warn" />
        <QueueItem text="Patch: attach image explanation under theorem block" status="ok" />
        <QueueItem text="Patch: generate short AI summary block" status="warn" />
      </div>
    {/if}
  </div>

  <div class="agent-accordion">
    <button
      type="button"
      class={`agent-section-toggle ${section === 'assets' ? 'active' : ''}`}
      on:click={() => (section = section === 'assets' ? '' : 'assets')}
    >
      <span>Assets</span>
      <span>{section === 'assets' ? '−' : '+'}</span>
    </button>
    {#if section === 'assets'}
      {#if !active}
        <div class="agent-section-empty">Select a note to manage assets.</div>
      {:else}
        <div class="agent-section-body">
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
        </div>
      {/if}
    {/if}
  </div>

  <div class="agent-accordion">
    <button
      type="button"
      class={`agent-section-toggle ${section === 'history' ? 'active' : ''}`}
      on:click={() => (section = section === 'history' ? '' : 'history')}
    >
      <span>History</span>
      <span>{section === 'history' ? '−' : '+'}</span>
    </button>
    {#if section === 'history'}
      {#if !active}
        <div class="agent-section-empty">Select a note to inspect history.</div>
      {:else}
        <div class="queue-list agent-section-body" style="max-height:162px;">
          {#if history.length === 0}
            <div style="color:var(--text-muted);font-size:13px;">No revisions yet.</div>
          {:else}
            {#each history as rev}
              <QueueItem text={`Revision ${rev.revision}`} status="ok" />
            {/each}
          {/if}
        </div>
      {/if}
    {/if}
  </div>
</Panel>
