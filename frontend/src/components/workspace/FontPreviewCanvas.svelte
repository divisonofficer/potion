<script>
  import Panel from '../ui/Panel.svelte'
  import { getFont, getTheme } from '../../lib/fontCatalog'

  export let title = ''
  export let blocks = []
  export let noteMeta = { themeId: 'default-study' }

  $: theme = getTheme(noteMeta?.themeId)
</script>

<Panel className="canvas-pane">
  <div class="canvas-toolbar">
    <div class="canvas-badge">Theme {theme.display_name}</div>
  </div>

  <div class="canvas-content academic-canvas">
    <header class="canvas-note-head">
      <div class="canvas-note-kicker">Academic Note</div>
      <h2 style={`font-family:${getFont(theme.heading_font_token).css_font_family};`}>
        {title || 'Untitled lecture note'}
      </h2>
    </header>

    {#each blocks as block}
      <section class={`canvas-block canvas-${block.type}`}>
        {#if block.type === 'heading'}
          <h3 style={`font-family:${getFont(block.fontToken).css_font_family};`}>{block.text || 'Heading'}</h3>
        {:else if block.type === 'bullet'}
          <ul style={`font-family:${getFont(block.fontToken).css_font_family};`}>
            {#each (block.text || '').split('\n').filter(Boolean) as line}
              <li>{line}</li>
            {/each}
          </ul>
        {:else}
          <p style={`font-family:${getFont(block.fontToken).css_font_family};`}>{block.text || ' '}</p>
        {/if}
      </section>
    {/each}
  </div>
</Panel>
