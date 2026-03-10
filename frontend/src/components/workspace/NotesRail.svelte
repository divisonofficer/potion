<script>
  export let notes = []
  export let active = null
  export let newTitle = ''
  export let onCreateNote = () => {}
  export let onSelectNote = () => {}
</script>

<aside class="notes-rail">
  <div class="notes-rail-head">
    <div>
      <div class="rail-kicker">Workspace</div>
      <h3>Lecture Notes</h3>
    </div>
    <button class="ghost-rail-btn" type="button">Filter</button>
  </div>

  <div class="notes-create-box">
    <input
      class="field"
      placeholder="New lecture note"
      bind:value={newTitle}
      on:keydown={(event) => event.key === 'Enter' && onCreateNote()}
    />
    <button class="btn-dark focusable" type="button" on:click={onCreateNote}>Create</button>
  </div>

  <div class="notes-section-title">Recent notes</div>
  <div class="notes-list">
    {#each notes as note}
      <button
        type="button"
        class:active={active && active.id === note.id}
        class="note-list-item"
        on:click={() => onSelectNote(note.id)}
      >
        <span class="note-list-title">{note.title}</span>
        <span class="note-list-meta">rev {note.revision}</span>
      </button>
    {/each}
  </div>

  <div class="notes-rail-foot">
    <div class="notes-section-title">Views</div>
    <div class="rail-view-list">
      <button type="button" class="ghost-rail-btn active">Canvas</button>
      <button type="button" class="ghost-rail-btn">Attached</button>
      <button type="button" class="ghost-rail-btn">Archive</button>
    </div>
  </div>
</aside>
