<script>
  import { createEventDispatcher } from 'svelte'
  import { fontCatalog, getFont, getRecommendedFonts, noteFontThemes } from '../../lib/fontCatalog'

  export let blocks = []
  export let selectedBlockId = ''
  export let noteMeta = { themeId: 'default-study' }
  export let rawMarkdown = ''
  export let showRawMarkdown = false

  const dispatch = createEventDispatcher()

  $: activeBlock = blocks.find((block) => block.id === selectedBlockId) ?? blocks[0] ?? null
  $: recommendedFonts = getRecommendedFonts(activeBlock?.type ?? 'paragraph')
  $: themeId = noteMeta?.themeId ?? 'default-study'

  function updateBlock(blockId, patch) {
    dispatch('updateblock', { blockId, patch })
  }

  function addBlock(type) {
    dispatch('addblock', { type })
  }

  function applyTheme(themeId) {
    dispatch('applytheme', { themeId })
  }

  function toggleRawMarkdown() {
    dispatch('togglerawmarkdown')
  }
</script>

<div class="block-editor-shell">
  <div class="block-editor-topbar">
    <div class="block-theme-row">
      <span class="editor-label">Theme</span>
      {#each noteFontThemes as theme}
        <button
          type="button"
          class:active={theme.id === themeId}
          class="pill-btn"
          on:click={() => applyTheme(theme.id)}
        >
          {theme.display_name}
        </button>
      {/each}
    </div>

    <div class="block-theme-row">
      <span class="editor-label">Recommended</span>
      {#each recommendedFonts as font}
        <button
          type="button"
          class:active={font.id === activeBlock?.fontToken}
          class="pill-btn font-pill"
          style={`font-family:${font.css_font_family};`}
          on:click={() => activeBlock && updateBlock(activeBlock.id, { fontToken: font.id })}
        >
          {font.display_name}
        </button>
      {/each}
      <button type="button" class="ghost-pill" on:click={toggleRawMarkdown}>
        {showRawMarkdown ? 'Hide Markdown' : 'Show Markdown'}
      </button>
    </div>
  </div>

  <div class="block-editor-body">
    {#each blocks as block}
      <div
        class:selected={block.id === activeBlock?.id}
        class={`block-card block-${block.type}`}
        role="button"
        tabindex="0"
        on:click={() => dispatch('selectblock', { blockId: block.id })}
        on:keydown={(event) => {
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault()
            dispatch('selectblock', { blockId: block.id })
          }
        }}
      >
        <div class="block-card-head">
          <div class="block-chip">{block.type}</div>
          <select
            class="block-font-select"
            value={block.fontToken}
            on:change={(event) => updateBlock(block.id, { fontToken: event.currentTarget.value })}
          >
            {#each fontCatalog.filter((font) => ['body', 'title', 'memo', 'handwriting'].includes(font.category)) as font}
              <option value={font.id}>{font.display_name}</option>
            {/each}
          </select>
        </div>

        <textarea
          class="block-input"
          style={`font-family:${getFont(block.fontToken).css_font_family};`}
          rows={block.type === 'heading' ? 2 : 4}
          value={block.text}
          placeholder={block.type === 'heading' ? 'Lecture title or section heading' : 'Write content'}
          on:focus={() => dispatch('selectblock', { blockId: block.id })}
          on:input={(event) => updateBlock(block.id, { text: event.currentTarget.value })}
        ></textarea>
      </div>
    {/each}
  </div>

  <div class="block-insert-row">
    <button type="button" class="ghost-pill" on:click={() => addBlock('paragraph')}>+ Paragraph</button>
    <button type="button" class="ghost-pill" on:click={() => addBlock('heading')}>+ Heading</button>
    <button type="button" class="ghost-pill" on:click={() => addBlock('bullet')}>+ Bullet</button>
    <button type="button" class="ghost-pill" on:click={() => addBlock('callout')}>+ Callout</button>
    <button type="button" class="ghost-pill" on:click={() => addBlock('memo')}>+ Memo</button>
  </div>

  {#if showRawMarkdown}
    <div class="raw-markdown-panel">
      <div class="editor-label">Canonical Markdown Preview</div>
      <pre>{rawMarkdown}</pre>
    </div>
  {/if}
</div>
