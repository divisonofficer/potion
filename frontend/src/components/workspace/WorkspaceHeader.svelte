<script>
  import IconButton from '../ui/IconButton.svelte'
  import RecordingPill from './RecordingPill.svelte'
</script>

<header class="workspace-header">
  <div class="header-left">
    <IconButton label="Back" name="back" />
    <div class="header-title">AI Note Workspace</div>
  </div>

  <RecordingPill timer="0:21" />

  <div class="header-right">
    <div class="header-actions">
      <IconButton label="Settings" name="settings" />
      <IconButton label="Duplicate" name="copy" />
      <IconButton label="Share" name="share" />
      <button class="btn-dark focusable" type="button">Actions</button>
      <IconButton label="More" name="more" />
    </div>
  </div>
</header>
