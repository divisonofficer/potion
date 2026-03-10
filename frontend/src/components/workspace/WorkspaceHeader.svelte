<script>
  import IconButton from '../ui/IconButton.svelte'
  import RecordingPill from './RecordingPill.svelte'

  export let me = null
  export let onLogout = async () => {}
</script>

<header class="workspace-header">
  <div class="header-left">
    <IconButton label="Back" name="back" />
    <div class="header-title">AI Note Workspace</div>
  </div>

  <RecordingPill timer="0:21" />

  <div class="header-right">
    <div class="header-actions">
      <span class="user-chip">{me?.email ?? 'user'}</span>
      <a class="icon-btn focusable" href="/admin" aria-label="Admin page" title="Admin">A</a>
      <IconButton label="Settings" name="settings" />
      <IconButton label="Duplicate" name="copy" />
      <IconButton label="Share" name="share" />
      <button class="btn-dark focusable" type="button">Actions</button>
      <button class="icon-btn focusable" type="button" aria-label="Logout" title="Logout" on:click={onLogout}>↪</button>
      <IconButton label="More" name="more" />
    </div>
  </div>
</header>
