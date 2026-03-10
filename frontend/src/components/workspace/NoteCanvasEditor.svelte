<script>
  import { createEventDispatcher } from 'svelte'
  import { fontCatalog, getFont, getRecommendedFonts, getTheme, noteFontThemes } from '../../lib/fontCatalog'

  export let titleDraft = ''
  export let blocks = []
  export let noteMeta = { themeId: 'default-study' }
  export let selectedBlockId = ''
  export let focusRequest = { key: 0, blockId: '', caret: 'end' }
  export let showRawMarkdown = false
  export let rawMarkdown = ''

  const dispatch = createEventDispatcher()

  const blockMenu = [
    { type: 'heading', label: '/heading' },
    { type: 'paragraph', label: '/text' },
    { type: 'callout', label: '/callout' },
    { type: 'toggle', label: '/toggle' },
    { type: 'image', label: '/photo' },
    { type: 'audio', label: '/audio segment' },
    { type: 'ink', label: '/ink overlay' },
    { type: 'math', label: '/equation' },
    { type: 'ai_summary', label: '/ai summary' },
  ]

  const quickActions = ['요약', '퀴즈 생성', '시험 포인트', '표로 정리', '연결 노트']
  let textareaRefs = {}
  let slashState = { blockId: '', query: '', index: 0 }
  let appliedFocusKey = 0

  $: activeBlock = blocks.find((block) => block.id === selectedBlockId) ?? blocks[0] ?? null
  $: recommendedFonts = getRecommendedFonts(activeBlock?.type ?? 'paragraph')
  $: themeId = noteMeta?.themeId ?? 'default-study'
  $: theme = getTheme(themeId)
  $: isEmptyCanvas = blocks.every((block) => !(block.text ?? '').trim())
  $: slashCandidates = blockMenu.filter((item) => item.label.toLowerCase().includes(`/${slashState.query}`.toLowerCase()))
  $: if (focusRequest?.blockId && focusRequest?.key && focusRequest.key !== appliedFocusKey) {
    const node = textareaRefs[focusRequest.blockId]
    if (node) {
      appliedFocusKey = focusRequest.key
      requestAnimationFrame(() => {
        node.focus()
        const pos = focusRequest.caret === 'start' ? 0 : node.value.length
        node.setSelectionRange(pos, pos)
        autoResize(node)
      })
    }
  }

  function autoResize(node) {
    if (!node) return
    node.style.height = '0px'
    node.style.height = `${Math.max(node.scrollHeight, 34)}px`
  }

  function updateSlashState(blockId, value, selectionStart) {
    const beforeCaret = value.slice(0, selectionStart)
    const match = beforeCaret.match(/(?:^|\s)\/([^\s/]*)$/)
    if (!match) {
      slashState = { blockId: '', query: '', index: 0 }
      return
    }
    slashState = {
      blockId,
      query: match[1] ?? '',
      index: 0,
    }
  }

  function handleSlashInput(block, value, selectionStart) {
    updateBlock(block.id, { text: value })
    updateSlashState(block.id, value, selectionStart)
  }

  function applySlashCommand(type) {
    if (!slashState.blockId) return
    const target = blocks.find((block) => block.id === slashState.blockId)
    if (!target) return
    const trimmed = (target.text ?? '').trim()
    if (!trimmed || trimmed.startsWith('/')) {
      dispatch('changeblocktype', { blockId: target.id, type, text: '' })
    } else {
      dispatch('insertblockafter', { blockId: target.id, type })
    }
    slashState = { blockId: '', query: '', index: 0 }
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

  function onBlockKeydown(block, event) {
    const node = event.currentTarget
    const value = node.value ?? ''
    const start = node.selectionStart ?? 0
    const end = node.selectionEnd ?? 0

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
        if (activeCandidate) applySlashCommand(activeCandidate.type)
        return
      }
      if (event.key === 'Escape') {
        slashState = { blockId: '', query: '', index: 0 }
        return
      }
    }

    if (event.key === 'Enter' && !event.shiftKey) {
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
      dispatch('movefocus', { blockId: block.id, direction: 'up' })
      return
    }

    if (event.key === 'ArrowDown' && start === value.length && end === value.length) {
      dispatch('movefocus', { blockId: block.id, direction: 'down' })
    }
  }
</script>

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
          {#each blockMenu as item}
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
          class:selected={block.id === activeBlock?.id}
          class={`canvas-edit-block canvas-edit-${block.type}`}
        >
          <div class="canvas-block-toolbar">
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
          </div>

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
            on:click={(event) => updateSlashState(block.id, event.currentTarget.value, event.currentTarget.selectionStart ?? 0)}
            on:input={(event) => {
              autoResize(event.currentTarget)
              handleSlashInput(block, event.currentTarget.value, event.currentTarget.selectionStart ?? 0)
            }}
            on:keydown={(event) => onBlockKeydown(block, event)}
          ></textarea>
          {#if slashState.blockId === block.id && slashCandidates.length > 0}
            <div class="inline-slash-menu">
              {#each slashCandidates as item, index}
                <button
                  type="button"
                  class:active={index === slashState.index}
                  class="slash-chip compact slash-menu-item"
                  on:click={() => applySlashCommand(item.type)}
                >
                  {item.label}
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
