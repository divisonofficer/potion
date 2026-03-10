<script>
  import Panel from '../ui/Panel.svelte'
  import IconButton from '../ui/IconButton.svelte'
  import FloatingToolPalette from './FloatingToolPalette.svelte'

  export let markdown = ''

  $: handwritingText = (markdown || '')
    .replace(/```[\s\S]*?```/g, '')
    .replace(/^#+\s?/gm, '')
    .replace(/[*_`>-]/g, '')
    .trim()
</script>

<Panel className="canvas-pane">
  <div class="canvas-toolbar">
    <IconButton label="Annotate" name="edit" />
    <IconButton label="Expand" name="expand" />
    <IconButton label="More" name="more" />
  </div>

  <div class="canvas-content">
    <div class="handwriting">
      <h3>Handwriting</h3>
      {#if handwritingText}
        <div>{handwritingText}</div>
      {:else}
        <div>
          This is a render of handwriting-like notes.
          <br />
          Write markdown on the left pane and it appears here.
        </div>
      {/if}
    </div>
  </div>

  <FloatingToolPalette />
</Panel>
