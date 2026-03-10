<script>
  import { createEventDispatcher, tick } from 'svelte'
  import { fontCatalog, getFont, getRecommendedFonts, getTheme, noteFontThemes } from '../../lib/fontCatalog'
  import { renderMarkdownPreview } from '../../lib/markdown'

  export let titleDraft = ''
  export let blocks = []
  export let noteMeta = { themeId: 'default-study' }
  export let selectedBlockId = ''
  export let selectedBlockIds = []
  export let focusRequest = { key: 0, blockId: '', caret: 'end' }
  export let showRawMarkdown = false
  export let rawMarkdown = ''

  const dispatch = createEventDispatcher()

  const blockMenu = [
    { id: 'heading', type: 'heading', label: '/heading', aliases: ['heading', 'title', '제목', '헤딩'], hint: 'Heading block' },
    { id: 'paragraph', type: 'paragraph', label: '/text', aliases: ['text', 'paragraph', 'body', '본문', '텍스트'], hint: 'Paragraph block' },
    { id: 'callout', type: 'callout', label: '/callout', aliases: ['callout', 'note', '콜아웃', '메모'], hint: 'Callout block' },
    { id: 'toggle', type: 'toggle', label: '/toggle', aliases: ['toggle', '접기', '토글'], hint: 'Toggle block' },
    { id: 'image', type: 'image', label: '/photo', aliases: ['photo', 'image', '사진', '이미지'], hint: 'Image block' },
    { id: 'audio', type: 'audio', label: '/audio segment', aliases: ['audio', 'voice', '오디오', '음성'], hint: 'Audio block' },
    { id: 'ink', type: 'ink', label: '/ink overlay', aliases: ['ink', 'draw', '필기', '잉크'], hint: 'Ink overlay block' },
    { id: 'math', type: 'math', label: '/equation', aliases: ['equation', 'math', '수식'], hint: 'Math block' },
    { id: 'ai_summary', type: 'ai_summary', label: '/ai summary', aliases: ['summary', 'ai', '요약', '정리'], hint: 'AI summary block' },
    { id: 'h1', type: 'paragraph', label: '/h1', aliases: ['h1', 'head1', 'heading1', 'title1', '제목1', '헤드1'], insertText: '# ', hint: 'Markdown H1' },
    { id: 'h2', type: 'paragraph', label: '/h2', aliases: ['h2', 'head2', 'heading2', 'title2', '제목2', '헤드2'], insertText: '## ', hint: 'Markdown H2' },
    { id: 'h3', type: 'paragraph', label: '/h3', aliases: ['h3', 'head3', 'heading3', 'title3', '제목3', '헤드3'], insertText: '### ', hint: 'Markdown H3' },
    { id: 'body1', type: 'paragraph', label: '/body1', aliases: ['body1', '본문1', '문단1'], insertText: '', hint: 'Plain paragraph' },
    { id: 'body2', type: 'paragraph', label: '/body2', aliases: ['body2', '본문2', '문단2'], insertText: '> ', hint: 'Quote paragraph' },
    { id: 'bullet', type: 'paragraph', label: '/bullet', aliases: ['bullet', 'list', '목록', '리스트'], insertText: '- ', hint: 'Bullet list' },
    { id: 'code', type: 'paragraph', label: '/code', aliases: ['code', '코드', '코드블럭'], insertText: '```text\n\n```', caret: 8, hint: 'Code fence' },
  ]

  const quickActions = ['요약', '퀴즈 생성', '시험 포인트', '표로 정리', '연결 노트']
  let textareaRefs = {}
  let slashState = { blockId: '', query: '', index: 0, tokenStart: 0, tokenEnd: 0 }
  let appliedFocusKey = 0
  let editingBlockId = ''
  let selectionDragActive = false
  let selectionAnchorBlockId = ''

  $: activeBlock = blocks.find((block) => block.id === selectedBlockId) ?? blocks[0] ?? null
  $: starterMenu = blockMenu.filter((item) => !item.insertText)
  $: recommendedFonts = getRecommendedFonts(activeBlock?.type ?? 'paragraph')
  $: themeId = noteMeta?.themeId ?? 'default-study'
  $: theme = getTheme(themeId)
  $: isEmptyCanvas = blocks.every((block) => !(block.text ?? '').trim())
  $: slashCandidates = blockMenu.filter((item) => {
    if (!slashState.query) return true
    const query = slashState.query.toLowerCase()
    return [item.label.replace('/', ''), ...(item.aliases ?? []), item.hint ?? '']
      .some((term) => term.toLowerCase().includes(query))
  })
  $: if (focusRequest?.blockId && focusRequest?.key && focusRequest.key !== appliedFocusKey) {
    applyFocusRequest(focusRequest)
  }

  function autoResize(node) {
    if (!node) return
    node.style.height = '0px'
    node.style.height = `${Math.max(node.scrollHeight, 34)}px`
  }

  async function applyFocusRequest(request) {
    appliedFocusKey = request.key
    editingBlockId = request.blockId
    await tick()
    const node = textareaRefs[request.blockId]
    if (!node) return
    requestAnimationFrame(() => {
      node.focus()
      const pos =
        request.caret === 'start'
          ? 0
          : request.caret === 'end'
            ? node.value.length
            : Math.max(0, Math.min(Number(request.caret) || node.value.length, node.value.length))
      node.setSelectionRange(pos, pos)
      autoResize(node)
    })
  }

  async function startEditing(blockId) {
    editingBlockId = blockId
    dispatch('selectblock', { blockId })
    await tick()
    const node = textareaRefs[blockId]
    if (node) {
      node.focus()
      const pos = node.value.length
      node.setSelectionRange(pos, pos)
      autoResize(node)
    }
  }

  function updateSlashState(blockId, value, selectionStart) {
    const beforeCaret = value.slice(0, selectionStart)
    const match = beforeCaret.match(/(?:^|\s)\/([^\s/]*)$/)
    if (!match) {
      slashState = { blockId: '', query: '', index: 0, tokenStart: 0, tokenEnd: 0 }
      return
    }
    const matchText = match[0] ?? ''
    const tokenStart = beforeCaret.length - matchText.length + (matchText.startsWith(' ') ? 1 : 0)
    slashState = {
      blockId,
      query: match[1] ?? '',
      index: 0,
      tokenStart,
      tokenEnd: selectionStart,
    }
  }

  function handleSlashInput(block, value, selectionStart) {
    updateBlock(block.id, { text: value })
    updateSlashState(block.id, value, selectionStart)
  }

  function applySlashCommand(command) {
    if (!slashState.blockId) return
    const target = blocks.find((block) => block.id === slashState.blockId)
    if (!target) return
    const beforeToken = (target.text ?? '').slice(0, slashState.tokenStart)
    const afterToken = (target.text ?? '').slice(slashState.tokenEnd)
    const cleanedText = `${beforeToken}${afterToken}`
    dispatch('applyslashcommand', {
      blockId: target.id,
      command,
      cleanedText,
      hasMeaningfulText: cleanedText.trim().length > 0,
    })
    slashState = { blockId: '', query: '', index: 0, tokenStart: 0, tokenEnd: 0 }
  }

  function updateBlock(blockId, patch) {
    dispatch('updateblock', { blockId, patch })
  }

  function handlePaperClick(event) {
    if (event.target !== event.currentTarget) return
    dispatch('addblock', { type: 'paragraph' })
  }

  function handlePaperKeydown(event) {
    if (event.target !== event.currentTarget) return
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      handlePaperClick(event)
    }
  }

  function handleBlockBlur(blockId) {
    if (editingBlockId === blockId) {
      editingBlockId = ''
    }
    if (slashState.blockId === blockId) {
      slashState = { blockId: '', query: '', index: 0, tokenStart: 0, tokenEnd: 0 }
    }
  }

  function onBlockKeydown(block, event) {
    const node = event.currentTarget
    const value = node.value ?? ''
    const start = node.selectionStart ?? 0
    const end = node.selectionEnd ?? 0
    const isFencedCodeBlock = value.trimStart().startsWith('```')

    if (slashState.blockId === block.id && slashCandidates.length > 0) {
      if (event.key === 'ArrowDown') {
        event.preventDefault()
        slashState = { ...slashState, index: (slashState.index + 1) % slashCandidates.length }
        return
      }
      if (event.key === 'ArrowUp') {
        event.preventDefault()
        slashState = { ...slashState, index: (slashState.index - 1 + slashCandidates.length) % slashCandidates.length }
        return
      }
      if (event.key === 'Enter') {
        event.preventDefault()
        const activeCandidate = slashCandidates[Math.min(slashState.index, slashCandidates.length - 1)]
        if (activeCandidate) applySlashCommand(activeCandidate)
        return
      }
      if (event.key === 'Escape') {
        slashState = { blockId: '', query: '', index: 0, tokenStart: 0, tokenEnd: 0 }
        return
      }
    }

    if (event.key === 'Enter' && !event.shiftKey) {
      if (isFencedCodeBlock) {
        return
      }
      event.preventDefault()
      dispatch('splitblock', {
        blockId: block.id,
        beforeText: value.slice(0, start),
        afterText: value.slice(end),
      })
      return
    }

    if (event.key === 'Backspace' && !value && blocks.length >= 1) {
      event.preventDefault()
      dispatch('deleteblock', { blockId: block.id, focusDirection: 'prev' })
      return
    }

    if (event.key === 'ArrowUp' && start === 0 && end === 0) {
      event.preventDefault()
      dispatch('movefocus', { blockId: block.id, direction: 'up' })
      return
    }

    if (event.key === 'ArrowDown' && start === value.length && end === value.length) {
      event.preventDefault()
      dispatch('movefocus', { blockId: block.id, direction: 'down' })
    }
  }

  function getBlockRangeIds(fromId, toId) {
    const fromIndex = blocks.findIndex((block) => block.id === fromId)
    const toIndex = blocks.findIndex((block) => block.id === toId)
    if (fromIndex === -1 || toIndex === -1) return [toId]
    const [startIndex, endIndex] = fromIndex <= toIndex ? [fromIndex, toIndex] : [toIndex, fromIndex]
    return blocks.slice(startIndex, endIndex + 1).map((block) => block.id)
  }

  function beginBlockSelection(blockId, event) {
    if (event.button !== 0) return
    if (event.target.closest('textarea, select, input')) return
    event.preventDefault()
    selectionDragActive = true
    selectionAnchorBlockId = event.shiftKey && selectedBlockIds.length > 0 ? selectedBlockIds[0] : blockId
    dispatch('selectblocks', {
      blockIds: getBlockRangeIds(selectionAnchorBlockId, blockId),
      primaryBlockId: blockId,
    })
  }

  function extendBlockSelection(blockId) {
    if (!selectionDragActive) return
    dispatch('selectblocks', {
      blockIds: getBlockRangeIds(selectionAnchorBlockId, blockId),
      primaryBlockId: blockId,
    })
  }

  function endBlockSelection() {
    selectionDragActive = false
    selectionAnchorBlockId = ''
  }
</script>

<svelte:window on:mouseup={endBlockSelection} />

<section class="note-canvas-shell">
  <div class="note-canvas-topbar">
    <div class="note-mode-tabs">
      <button type="button" class="mode-tab active">Text mode</button>
      <button type="button" class="mode-tab">Ink mode</button>
      <span class="mode-helper">Ink will attach to the visible note layer.</span>
    </div>

    <div class="theme-inline-picker">
      {#each noteFontThemes as theme}
        <button
          type="button"
          class:active={theme.id === themeId}
          class="ghost-pill canvas-theme-btn"
          on:click={() => dispatch('applytheme', { themeId: theme.id })}
        >
          {theme.display_name}
        </button>
      {/each}
      <button type="button" class="btn-dark" on:click={() => dispatch('save')}>Save note</button>
    </div>
  </div>

  <div class="quick-action-row">
    {#each quickActions as action}
      <button type="button" class="ghost-pill">{action}</button>
    {/each}
    <button type="button" class="ghost-pill" on:click={() => dispatch('togglerawmarkdown')}>
      {showRawMarkdown ? '개발자 보기 닫기' : '개발자 보기'}
    </button>
  </div>

  <div class="recommended-font-row">
    <span class="editor-label">Recommended Fonts</span>
    {#each recommendedFonts as font}
      <button
        type="button"
        class:active={font.id === activeBlock?.fontToken}
        class="pill-btn font-pill light"
        style={`font-family:${font.css_font_family};`}
        on:click={() => activeBlock && updateBlock(activeBlock.id, { fontToken: font.id })}
      >
        {font.display_name}
      </button>
    {/each}
  </div>

  <div
    class="note-paper"
    role="button"
    tabindex="0"
    on:click={handlePaperClick}
    on:keydown={handlePaperKeydown}
  >
    <div class="note-paper-head">
      <div class="rail-kicker">Academic Note Canvas</div>
      <input
        class="note-title-input"
        style={`font-family:${getFont(theme.heading_font_token).css_font_family};`}
        bind:value={titleDraft}
        placeholder="Lecture title"
      />
      {#if isEmptyCanvas}
        <div class="slash-menu-row">
          {#each starterMenu as item}
            <button type="button" class="slash-chip" on:click={() => dispatch('addblock', { type: item.type })}>
              {item.label}
            </button>
          {/each}
        </div>
      {/if}
    </div>

    <div class="canvas-block-list">
        {#each blocks as block (block.id)}
        <div
          class:selected={selectedBlockIds.includes(block.id)}
          class={`canvas-edit-block canvas-edit-${block.type}`}
          on:mousedown={(event) => beginBlockSelection(block.id, event)}
          on:mouseenter={() => extendBlockSelection(block.id)}
        >
          <div class="canvas-block-toolbar">
            {#if editingBlockId === block.id || selectedBlockId === block.id}
              <span class="block-chip light">{block.type}</span>
              <select
                class="block-font-select light"
                value={block.fontToken}
                on:change={(event) => updateBlock(block.id, { fontToken: event.currentTarget.value })}
              >
                {#each fontCatalog as font}
                  <option value={font.id}>{font.display_name}</option>
                {/each}
              </select>
            {/if}
          </div>

          {#if editingBlockId === block.id}
            <textarea
              bind:this={textareaRefs[block.id]}
              class={`canvas-block-input type-${block.type}`}
              style={`font-family:${getFont(block.fontToken).css_font_family};`}
              rows="1"
              value={block.text}
              placeholder={
                block.type === 'ink'
                  ? 'Ink overlay note or pen chunk label'
                  : 'Write block content'
              }
              on:focus={(event) => {
                dispatch('selectblock', { blockId: block.id })
                autoResize(event.currentTarget)
              }}
              on:blur={() => handleBlockBlur(block.id)}
              on:click={(event) => updateSlashState(block.id, event.currentTarget.value, event.currentTarget.selectionStart ?? 0)}
              on:input={(event) => {
                autoResize(event.currentTarget)
                handleSlashInput(block, event.currentTarget.value, event.currentTarget.selectionStart ?? 0)
              }}
              on:keydown={(event) => onBlockKeydown(block, event)}
            ></textarea>
          {:else}
            <button
              type="button"
              class={`canvas-block-preview type-${block.type} ${!block.text ? 'is-placeholder' : ''}`}
              style={`font-family:${getFont(block.fontToken).css_font_family};`}
              on:click={() => startEditing(block.id)}
            >
              {#if block.text?.trim()}
                {@html renderMarkdownPreview(block.text)}
              {:else}
                Write block content
              {/if}
            </button>
          {/if}
          {#if slashState.blockId === block.id && slashCandidates.length > 0}
            <div class="inline-slash-menu">
              {#each slashCandidates as item, index}
                <button
                  type="button"
                  class:active={index === slashState.index}
                  class="slash-chip compact slash-menu-item"
                  on:click={() => applySlashCommand(item)}
                >
                  <span>{item.label}</span>
                  <small>{item.hint}</small>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {/each}
    </div>
  </div>

  {#if showRawMarkdown}
    <div class="raw-markdown-panel light">
      <div class="editor-label">Canonical Markdown</div>
      <pre>{rawMarkdown}</pre>
    </div>
  {/if}
</section>
