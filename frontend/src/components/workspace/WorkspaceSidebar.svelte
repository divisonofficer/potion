<script>
  import IconButton from '../ui/IconButton.svelte'
</script>

<aside class="sidebar-rail">
  <div class="sidebar-logo">AI</div>
  <IconButton label="Home" name="home" />
  <IconButton label="Documents" name="doc" active={true} />
  <IconButton label="Agents" name="spark" />
  <IconButton label="Boards" name="board" />
  <IconButton label="Notes" name="note" />
  <div class="mt-auto" style="margin-top:auto"></div>
  <IconButton label="Help" name="help" />
  <IconButton label="Logout" name="logout" />
</aside>
