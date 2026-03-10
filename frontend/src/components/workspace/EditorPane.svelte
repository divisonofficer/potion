<script>
  import Panel from '../ui/Panel.svelte'

  export let notes = []
  export let active = null
  export let newTitle = ''
  export let titleDraft = ''
  export let markdownDraft = ''
  export let onCreateNote = () => {}
  export let onSelectNote = () => {}
  export let onSave = () => {}

  $: lineCount = Math.max((markdownDraft || '').split('\n').length, 20)
  $: lineNumbers = Array.from({ length: lineCount }, (_, i) => i + 1)
</script>

<Panel className="editor-pane">
  <div class="editor-toolbar">
    <div class="editor-file">
      <span>††</span>
      <span>{active ? `${active.title}.md` : 'Handwriting.md'}</span>
      <small>×</small>
    </div>
    <span>⋯</span>
  </div>

  <div style="padding:10px;border-bottom:1px solid #30343c;display:grid;grid-template-columns:1fr auto;gap:8px;">
    <input
      class="field"
      placeholder="New note title"
      bind:value={newTitle}
      on:keydown={(e) => e.key === 'Enter' && onCreateNote()}
    />
    <button class="btn-dark focusable" type="button" on:click={onCreateNote}>+ Note</button>
  </div>

  <div style="padding:8px 10px;border-bottom:1px solid #30343c;display:flex;gap:8px;overflow:auto;">
    {#each notes as note}
      <button
        class="focusable"
        type="button"
        on:click={() => onSelectNote(note.id)}
        style="border-radius:10px;border:1px solid #3a3f4a;padding:6px 10px;white-space:nowrap;background:{active && active.id === note.id ? '#343b4b' : '#232732'};color:#edf1f8;"
      >
        {note.title}
      </button>
    {/each}
  </div>

  <div style="padding:10px;border-bottom:1px solid #30343c;display:grid;grid-template-columns:1fr auto auto;gap:8px;">
    <input class="field" placeholder="Title" bind:value={titleDraft} />
    <div style="display:flex;align-items:center;color:#8c94a7;font-size:13px;">rev {active?.revision ?? '-'}</div>
    <button class="btn-dark focusable" type="button" on:click={onSave}>Save</button>
  </div>

  <div class="editor-body">
    <div class="line-numbers">
      {#each lineNumbers as n}
        <div>{n}</div>
      {/each}
    </div>
    <textarea
      class="editor-text"
      bind:value={markdownDraft}
      placeholder="Write markdown..."
      aria-label="Markdown editor"
    ></textarea>
  </div>
</Panel>
