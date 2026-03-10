<script>
  import WorkspaceSidebar from '../components/workspace/WorkspaceSidebar.svelte'
  import WorkspaceHeader from '../components/workspace/WorkspaceHeader.svelte'
  import NotesRail from '../components/workspace/NotesRail.svelte'
  import NoteCanvasEditor from '../components/workspace/NoteCanvasEditor.svelte'
  import AgentPanel from '../components/workspace/AgentPanel.svelte'
  import FloatingAgentComposer from '../components/workspace/FloatingAgentComposer.svelte'
  import { buildNoteMeta, createBlock, getDefaultFontTokenForBlock, parseMarkdownToBlocks, serializeBlocksToMarkdown } from '../lib/blockEditor'
  import { getTheme } from '../lib/fontCatalog'

  const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
  const apiUrl = (path) => `${API_BASE}${path}`

  let notes = []
  let active = null
  let titleDraft = ''
  let markdownDraft = ''
  let noteMeta = { themeId: 'default-study' }
  let blocks = []
  let selectedBlockId = ''
  let focusRequest = { key: 0, blockId: '', caret: 'end' }
  let showRawMarkdown = false
  let newTitle = ''

  let history = []
  let assets = []
  let taskType = 'summarize'
  let taskInput = ''
  let lastTask = null

  export let me = null
  export let onLogout = async () => {}

  function inferMarkdownEditingState(currentType, text = '') {
    const trimmed = text.trimStart()
    const heading = trimmed.match(/^(#{1,3})\s+(.*)$/)
    if (currentType === 'paragraph' && heading) {
      return { type: 'heading', text: heading[2] }
    }

    const callout = trimmed.match(/^>\s+(.*)$/)
    if (currentType === 'paragraph' && callout) {
      return { type: 'callout', text: callout[1] }
    }

    const bullet = trimmed.match(/^[-*+]\s+(.*)$/)
    if (currentType === 'paragraph' && bullet) {
      return { type: 'bullet', text: bullet[1] }
    }

    const toggle = trimmed.match(/^>\s*\[\+\]\s*(.*)$/)
    if (currentType === 'paragraph' && toggle) {
      return { type: 'toggle', text: toggle[1] }
    }

    const math = trimmed.match(/^\$\$\s*(.*)\s*\$\$$/)
    if (currentType === 'paragraph' && math) {
      return { type: 'math', text: math[1] }
    }

    return { type: currentType, text }
  }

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
    noteMeta = active.note_meta ?? { themeId: 'default-study' }
    blocks = parseMarkdownToBlocks(active.current_markdown, noteMeta)
    selectedBlockId = blocks[0]?.id ?? ''
    focusRequest = { key: Date.now(), blockId: blocks[0]?.id ?? '', caret: 'end' }
    await loadNoteExtras(active.id)
  }

  async function createNote() {
    if (!newTitle.trim()) return
    const starterMeta = { themeId: 'default-study', noteFontToken: getTheme('default-study').note_font_token }
    const starterBlocks = [createBlock('heading', starterMeta), createBlock('paragraph', starterMeta)]
    starterBlocks[0].text = newTitle.trim()
    const res = await fetch(apiUrl('/notes'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: newTitle.trim(),
        markdown: serializeBlocksToMarkdown(starterBlocks),
        note_meta: buildNoteMeta(starterBlocks, starterMeta),
      }),
    })
    if (!res.ok) return
    const created = await res.json()
    newTitle = ''
    await loadNotes()
    await selectNote(created.id)
  }

  async function saveNote() {
    if (!active) return
    markdownDraft = serializeBlocksToMarkdown(blocks)
    noteMeta = buildNoteMeta(blocks, noteMeta)
    const res = await fetch(apiUrl(`/notes/${active.id}`), {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: titleDraft,
        markdown: markdownDraft,
        note_meta: noteMeta,
        base_revision: active.revision,
      }),
    })
    if (!res.ok) return
    active = await res.json()
    noteMeta = active.note_meta ?? noteMeta
    blocks = parseMarkdownToBlocks(active.current_markdown, noteMeta)
    selectedBlockId = blocks[0]?.id ?? ''
    await loadNotes()
    await loadNoteExtras(active.id)
  }

  function updateBlock(blockId, patch) {
    blocks = blocks.map((block) => {
      if (block.id !== blockId) return block
      const next = { ...block, ...patch }
      if (typeof patch.text === 'string') {
        const interpreted = inferMarkdownEditingState(block.type, patch.text)
        next.type = interpreted.type
        next.text = interpreted.text
      }
      return next
    })
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function addBlock(type) {
    const block = createBlock(type, noteMeta)
    blocks = [...blocks, block]
    selectedBlockId = block.id
    focusRequest = { key: Date.now(), blockId: block.id, caret: 'start' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function insertBlockAfter(blockId, type) {
    const block = createBlock(type, noteMeta)
    const index = blocks.findIndex((item) => item.id === blockId)
    if (index === -1) {
      addBlock(type)
      return
    }
    blocks = [...blocks.slice(0, index + 1), block, ...blocks.slice(index + 1)]
    selectedBlockId = block.id
    focusRequest = { key: Date.now(), blockId: block.id, caret: 'start' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function changeBlockType(blockId, type, nextText = null) {
    blocks = blocks.map((block) =>
      block.id === blockId
        ? {
            ...block,
            type,
            fontToken: getDefaultFontTokenForBlock(type, noteMeta),
            text: nextText ?? block.text,
          }
        : block
    )
    selectedBlockId = blockId
    focusRequest = { key: Date.now(), blockId, caret: 'start' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function splitBlock(blockId, beforeText, afterText) {
    const index = blocks.findIndex((block) => block.id === blockId)
    if (index === -1) return
    const current = blocks[index]
    const nextBlock = {
      ...createBlock(current.type, noteMeta),
      fontToken: current.fontToken,
      text: afterText,
    }
    blocks = [
      ...blocks.slice(0, index),
      { ...current, text: beforeText },
      nextBlock,
      ...blocks.slice(index + 1),
    ]
    selectedBlockId = nextBlock.id
    focusRequest = { key: Date.now(), blockId: nextBlock.id, caret: 'start' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function deleteBlock(blockId, focusDirection = 'prev') {
    if (blocks.length <= 1) {
      blocks = blocks.map((block) => (block.id === blockId ? { ...block, text: '' } : block))
      selectedBlockId = blockId
      focusRequest = { key: Date.now(), blockId, caret: 'start' }
      markdownDraft = serializeBlocksToMarkdown(blocks)
      return
    }
    const index = blocks.findIndex((block) => block.id === blockId)
    if (index === -1) return
    const nextFocusBlock =
      focusDirection === 'next'
        ? blocks[Math.min(index + 1, blocks.length - 1)]
        : blocks[Math.max(index - 1, 0)]
    blocks = blocks.filter((block) => block.id !== blockId)
    selectedBlockId = nextFocusBlock?.id ?? blocks[0]?.id ?? ''
    focusRequest = { key: Date.now(), blockId: selectedBlockId, caret: focusDirection === 'next' ? 'start' : 'end' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function moveFocus(blockId, direction) {
    const index = blocks.findIndex((block) => block.id === blockId)
    if (index === -1) return
    const target = direction === 'down' ? blocks[index + 1] : blocks[index - 1]
    if (!target) return
    selectedBlockId = target.id
    focusRequest = { key: Date.now(), blockId: target.id, caret: direction === 'down' ? 'start' : 'end' }
  }

  function applyTheme(themeId) {
    const theme = getTheme(themeId)
    noteMeta = {
      ...noteMeta,
      themeId,
      noteFontToken: theme.note_font_token,
    }
    blocks = blocks.map((block) => {
      if (block.type === 'heading') return { ...block, fontToken: theme.heading_font_token }
      if (block.type === 'memo' || block.type === 'callout') return { ...block, fontToken: theme.memo_font_token }
      if (block.type === 'paragraph' || block.type === 'bullet') return { ...block, fontToken: theme.note_font_token }
      return block
    })
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function selectBlock(blockId) {
    selectedBlockId = blockId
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
        <NotesRail
          {notes}
          {active}
          bind:newTitle
          onCreateNote={createNote}
          onSelectNote={selectNote}
        />

        <NoteCanvasEditor
          bind:titleDraft
          {blocks}
          {noteMeta}
          {selectedBlockId}
          {focusRequest}
          {showRawMarkdown}
          rawMarkdown={markdownDraft}
          on:save={saveNote}
          on:updateblock={(event) => updateBlock(event.detail.blockId, event.detail.patch)}
          on:addblock={(event) => addBlock(event.detail.type)}
          on:insertblockafter={(event) => insertBlockAfter(event.detail.blockId, event.detail.type)}
          on:changeblocktype={(event) => changeBlockType(event.detail.blockId, event.detail.type, event.detail.text ?? null)}
          on:splitblock={(event) => splitBlock(event.detail.blockId, event.detail.beforeText, event.detail.afterText)}
          on:deleteblock={(event) => deleteBlock(event.detail.blockId, event.detail.focusDirection)}
          on:movefocus={(event) => moveFocus(event.detail.blockId, event.detail.direction)}
          on:applytheme={(event) => applyTheme(event.detail.themeId)}
          on:selectblock={(event) => selectBlock(event.detail.blockId)}
          on:togglerawmarkdown={() => (showRawMarkdown = !showRawMarkdown)}
        />

        <AgentPanel
          {active}
          {assets}
          {history}
          onUploadAsset={uploadAsset}
          {lastTask}
        />
      </section>

      <FloatingAgentComposer bind:taskType bind:prompt={taskInput} onSubmit={runTask} />
    </main>
  </div>
</div>
