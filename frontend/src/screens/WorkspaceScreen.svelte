<script>
  import WorkspaceSidebar from '../components/workspace/WorkspaceSidebar.svelte'
  import WorkspaceHeader from '../components/workspace/WorkspaceHeader.svelte'
  import EditorPane from '../components/workspace/EditorPane.svelte'
  import DocumentCanvas from '../components/workspace/DocumentCanvas.svelte'
  import AgentPanel from '../components/workspace/AgentPanel.svelte'

  const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
  const apiUrl = (path) => `${API_BASE}${path}`

  let notes = []
  let active = null
  let titleDraft = ''
  let markdownDraft = ''
  let newTitle = ''

  let history = []
  let assets = []
  let taskType = 'summarize'
  let taskInput = ''
  let lastTask = null

  export let me = null
  export let onLogout = async () => {}

  async function loadNotes() {
    const res = await fetch(apiUrl('/notes'))
    if (!res.ok) return
    notes = await res.json()
  }

  async function loadNoteExtras(noteId) {
    const [historyRes, assetsRes] = await Promise.all([
      fetch(apiUrl(`/notes/${noteId}/history`)),
      fetch(apiUrl(`/notes/${noteId}/assets`)),
    ])
    history = historyRes.ok ? await historyRes.json() : []
    assets = assetsRes.ok ? await assetsRes.json() : []
  }

  async function selectNote(id) {
    const res = await fetch(apiUrl(`/notes/${id}`))
    if (!res.ok) return
    active = await res.json()
    titleDraft = active.title
    markdownDraft = active.current_markdown
    await loadNoteExtras(active.id)
  }

  async function createNote() {
    if (!newTitle.trim()) return
    const res = await fetch(apiUrl('/notes'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: newTitle.trim(), markdown: '' }),
    })
    if (!res.ok) return
    const created = await res.json()
    newTitle = ''
    await loadNotes()
    await selectNote(created.id)
  }

  async function saveNote() {
    if (!active) return
    const res = await fetch(apiUrl(`/notes/${active.id}`), {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: titleDraft,
        markdown: markdownDraft,
        base_revision: active.revision,
      }),
    })
    if (!res.ok) return
    active = await res.json()
    await loadNotes()
    await loadNoteExtras(active.id)
  }

  async function uploadAsset(event) {
    if (!active) return
    const file = event.target.files?.[0]
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    form.append('note_id', String(active.id))
    const res = await fetch(apiUrl('/assets/upload'), { method: 'POST', body: form })
    if (!res.ok) return
    await loadNoteExtras(active.id)
    event.target.value = ''
  }

  async function runTask() {
    if (!active || !taskInput.trim()) return
    const res = await fetch(apiUrl('/agent/tasks'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        note_id: active.id,
        task_type: taskType,
        input_text: taskInput.trim(),
      }),
    })
    if (!res.ok) return
    lastTask = await res.json()
  }

  loadNotes()
</script>

<div class="workspace-page">
  <div class="workspace-window">
    <WorkspaceSidebar />

    <main class="workspace-main">
      <WorkspaceHeader {me} {onLogout} />

      <section class="workspace-content">
        <EditorPane
          {notes}
          {active}
          bind:newTitle
          bind:titleDraft
          bind:markdownDraft
          onCreateNote={createNote}
          onSelectNote={selectNote}
          onSave={saveNote}
        />

        <DocumentCanvas markdown={markdownDraft} />

        <AgentPanel
          {active}
          {assets}
          {history}
          bind:taskType
          bind:taskInput
          onRunTask={runTask}
          onUploadAsset={uploadAsset}
          {lastTask}
        />
      </section>
    </main>
  </div>
</div>
