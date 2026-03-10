<script>
  import { onMount } from 'svelte'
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
  let selectedBlockIds = []
  let focusRequest = { key: 0, blockId: '', caret: 'end' }
  let showRawMarkdown = false
  let newTitle = ''

  let history = []
  let assets = []
  let taskType = 'add'
  let taskInput = ''
  let lastTask = null
  let showNotesRail = true
  let showAgentPanel = true
  let isComposerOpen = false
  let composerFocusToken = 0

  export let me = null
  export let onLogout = async () => {}

  function setBlockSelection(blockId = '', blockIds = blockId ? [blockId] : []) {
    selectedBlockId = blockId
    selectedBlockIds = blockIds
  }

  function isEditableTarget(target) {
    return target instanceof HTMLElement && !!target.closest('textarea, input, select, [contenteditable="true"]')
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
    setBlockSelection(blocks[0]?.id ?? '')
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
    setBlockSelection(blocks[0]?.id ?? '')
    await loadNotes()
    await loadNoteExtras(active.id)
  }

  function updateBlock(blockId, patch) {
    blocks = blocks.map((block) => (block.id === blockId ? { ...block, ...patch } : block))
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function addBlock(type) {
    const block = createBlock(type, noteMeta)
    blocks = [...blocks, block]
    setBlockSelection(block.id)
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
    setBlockSelection(block.id)
    focusRequest = { key: Date.now(), blockId: block.id, caret: 'start' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function insertConfiguredBlockAfter(blockId, type, { text = '', caret = 'start' } = {}) {
    const block = { ...createBlock(type, noteMeta), text }
    const index = blocks.findIndex((item) => item.id === blockId)
    if (index === -1) {
      blocks = [...blocks, block]
    } else {
      blocks = [...blocks.slice(0, index + 1), block, ...blocks.slice(index + 1)]
    }
    setBlockSelection(block.id)
    focusRequest = { key: Date.now(), blockId: block.id, caret }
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
    setBlockSelection(blockId)
    focusRequest = { key: Date.now(), blockId, caret: 'start' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function applySlashCommand(blockId, command, cleanedText, hasMeaningfulText) {
    const nextType = command.type ?? 'paragraph'
    const nextText = command.insertText ?? ''
    const nextCaret = command.caret ?? 'end'

    if (!hasMeaningfulText) {
      blocks = blocks.map((block) =>
        block.id === blockId
          ? {
              ...block,
              type: nextType,
              fontToken: getDefaultFontTokenForBlock(nextType, noteMeta),
              text: nextText,
            }
          : block
      )
      setBlockSelection(blockId)
      focusRequest = { key: Date.now(), blockId, caret: nextCaret }
      markdownDraft = serializeBlocksToMarkdown(blocks)
      return
    }

    updateBlock(blockId, { text: cleanedText })
    insertConfiguredBlockAfter(blockId, nextType, { text: nextText, caret: nextCaret })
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
    setBlockSelection(nextBlock.id)
    focusRequest = { key: Date.now(), blockId: nextBlock.id, caret: 'start' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function deleteBlock(blockId, focusDirection = 'prev') {
    if (blocks.length <= 1) {
      blocks = blocks.map((block) => (block.id === blockId ? { ...block, text: '' } : block))
      setBlockSelection(blockId)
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
    setBlockSelection(nextFocusBlock?.id ?? blocks[0]?.id ?? '')
    focusRequest = { key: Date.now(), blockId: nextFocusBlock?.id ?? blocks[0]?.id ?? '', caret: focusDirection === 'next' ? 'start' : 'end' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
  }

  function moveFocus(blockId, direction) {
    const index = blocks.findIndex((block) => block.id === blockId)
    if (index === -1) return
    const target = direction === 'down' ? blocks[index + 1] : blocks[index - 1]
    if (!target) return
    setBlockSelection(target.id)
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
    setBlockSelection(blockId)
  }

  function selectBlocks(blockIds, primaryBlockId) {
    selectedBlockId = primaryBlockId
    selectedBlockIds = blockIds
  }

  async function copySelectedBlocks() {
    if (selectedBlockIds.length === 0) return
    const blockSet = new Set(selectedBlockIds)
    const markdown = serializeBlocksToMarkdown(blocks.filter((block) => blockSet.has(block.id)))
    if (!markdown) return
    try {
      await navigator.clipboard.writeText(markdown)
    } catch {
      // Ignore clipboard failures in unsupported contexts.
    }
  }

  function deleteSelectedBlocks() {
    if (selectedBlockIds.length === 0) return
    if (selectedBlockIds.length === 1) {
      deleteBlock(selectedBlockIds[0], 'prev')
      return
    }
    const blockSet = new Set(selectedBlockIds)
    const remainingBlocks = blocks.filter((block) => !blockSet.has(block.id))
    if (remainingBlocks.length === 0) {
      const fallback = createBlock('paragraph', noteMeta)
      blocks = [fallback]
      setBlockSelection(fallback.id)
      focusRequest = { key: Date.now(), blockId: fallback.id, caret: 'start' }
      markdownDraft = serializeBlocksToMarkdown(blocks)
      return
    }
    const firstSelectedIndex = blocks.findIndex((block) => blockSet.has(block.id))
    const focusBlock = remainingBlocks[Math.max(0, Math.min(firstSelectedIndex - 1, remainingBlocks.length - 1))]
    blocks = remainingBlocks
    setBlockSelection(focusBlock?.id ?? '')
    focusRequest = { key: Date.now(), blockId: focusBlock?.id ?? '', caret: 'end' }
    markdownDraft = serializeBlocksToMarkdown(blocks)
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
    isComposerOpen = false
  }

  function openComposer() {
    isComposerOpen = true
    composerFocusToken = Date.now()
  }

  function toggleComposer(forceOpen = !isComposerOpen) {
    isComposerOpen = forceOpen
    if (forceOpen) {
      composerFocusToken = Date.now()
    }
  }

  onMount(() => {
    const handleKeydown = (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'c' && selectedBlockIds.length > 0 && !isEditableTarget(event.target)) {
        event.preventDefault()
        copySelectedBlocks()
        return
      }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'f') {
        event.preventDefault()
        openComposer()
        return
      }
      if ((event.key === 'Backspace' || event.key === 'Delete') && selectedBlockIds.length > 0 && !isEditableTarget(event.target)) {
        event.preventDefault()
        deleteSelectedBlocks()
        return
      }
      if (event.key === 'Escape' && isComposerOpen) {
        isComposerOpen = false
      }
    }

    window.addEventListener('keydown', handleKeydown)
    return () => window.removeEventListener('keydown', handleKeydown)
  })

  loadNotes()
</script>

<div class="workspace-page">
  <div class="workspace-window">
    <WorkspaceSidebar />

    <main class="workspace-main">
      <WorkspaceHeader {me} {onLogout} />

      <section class={`workspace-content ${showNotesRail ? '' : 'left-collapsed'} ${showAgentPanel ? '' : 'right-collapsed'}`}>
        <div class={`panel-drawer panel-drawer-left ${showNotesRail ? 'is-open' : 'is-collapsed'}`}>
          <button
            type="button"
            class={`panel-tab-toggle panel-tab-toggle-left ${showNotesRail ? 'is-open' : ''}`}
            on:click={() => (showNotesRail = !showNotesRail)}
            aria-label={showNotesRail ? 'Close notes panel' : 'Open notes panel'}
          >
            <span class="panel-tab-icon">{showNotesRail ? '‹' : '›'}</span>
            <span class="panel-tab-label">Notes</span>
          </button>
          <div class="panel-drawer-body">
            <NotesRail
              {notes}
              {active}
              bind:newTitle
              onCreateNote={createNote}
              onSelectNote={selectNote}
            />
          </div>
        </div>

        <NoteCanvasEditor
          bind:titleDraft
          {blocks}
          {noteMeta}
          {selectedBlockId}
          {selectedBlockIds}
          {focusRequest}
          {showRawMarkdown}
          rawMarkdown={markdownDraft}
          on:save={saveNote}
          on:updateblock={(event) => updateBlock(event.detail.blockId, event.detail.patch)}
          on:addblock={(event) => addBlock(event.detail.type)}
          on:insertblockafter={(event) => insertBlockAfter(event.detail.blockId, event.detail.type)}
          on:changeblocktype={(event) => changeBlockType(event.detail.blockId, event.detail.type, event.detail.text ?? null)}
          on:applyslashcommand={(event) =>
            applySlashCommand(
              event.detail.blockId,
              event.detail.command,
              event.detail.cleanedText,
              event.detail.hasMeaningfulText
            )}
          on:splitblock={(event) => splitBlock(event.detail.blockId, event.detail.beforeText, event.detail.afterText)}
          on:deleteblock={(event) => deleteBlock(event.detail.blockId, event.detail.focusDirection)}
          on:movefocus={(event) => moveFocus(event.detail.blockId, event.detail.direction)}
          on:applytheme={(event) => applyTheme(event.detail.themeId)}
          on:selectblock={(event) => selectBlock(event.detail.blockId)}
          on:selectblocks={(event) => selectBlocks(event.detail.blockIds, event.detail.primaryBlockId)}
          on:togglerawmarkdown={() => (showRawMarkdown = !showRawMarkdown)}
        />

        <div class={`panel-drawer panel-drawer-right ${showAgentPanel ? 'is-open' : 'is-collapsed'}`}>
          {#if !showAgentPanel}
            <button
              type="button"
              class="panel-tab-toggle panel-tab-toggle-right"
              on:click={() => (showAgentPanel = true)}
              aria-label="Open agent panel"
            >
              <span class="panel-tab-label">Agent</span>
              <span class="panel-tab-icon">‹</span>
            </button>
          {/if}
          <div class="panel-drawer-body">
            {#if showAgentPanel}
              <div class="panel-inline-actions panel-inline-actions-right">
                <button
                  type="button"
                  class="panel-inline-close"
                  on:click={() => (showAgentPanel = false)}
                  aria-label="Close agent panel"
                >
                  <span>Agent</span>
                  <span class="panel-tab-icon">›</span>
                </button>
              </div>
            {/if}
            <AgentPanel
              {active}
              {assets}
              {history}
              onUploadAsset={uploadAsset}
              {lastTask}
            />
          </div>
        </div>
      </section>

      <FloatingAgentComposer
        bind:taskType
        bind:prompt={taskInput}
        isOpen={isComposerOpen}
        focusToken={composerFocusToken}
        onToggle={toggleComposer}
        onSubmit={runTask}
      />
    </main>
  </div>
</div>
