<script>
  import { onMount } from 'svelte'
  import WorkspaceScreen from './screens/WorkspaceScreen.svelte'
  import AdminScreen from './screens/AdminScreen.svelte'
  import AuthScreen from './screens/AuthScreen.svelte'

  const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
  const apiUrl = (path) => `${API_BASE}${path}`
  const TOKEN_KEY = 'potion_access_token'
  const pathname = window.location.pathname
  const isAdmin = pathname.startsWith('/admin')
  let token = localStorage.getItem(TOKEN_KEY) ?? ''
  let me = null
  let loading = true

  async function refreshMe() {
    if (!token) {
      me = null
      loading = false
      return
    }
    const res = await fetch(apiUrl('/me'), {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!res.ok) {
      token = ''
      me = null
      localStorage.removeItem(TOKEN_KEY)
      loading = false
      return
    }
    me = await res.json()
    loading = false
  }

  async function handleAuthenticated(event) {
    token = event.detail.token
    me = event.detail.user
    localStorage.setItem(TOKEN_KEY, token)
  }

  async function logout() {
    if (token) {
      await fetch(apiUrl('/auth/logout'), {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
    }
    token = ''
    me = null
    localStorage.removeItem(TOKEN_KEY)
  }

  onMount(refreshMe)
</script>

{#if loading}
  <div class="workspace-page">
    <div class="workspace-window" style="grid-template-columns:1fr;min-height:420px;">
      <main class="workspace-main" style="display:grid;place-items:center;">
        <div class="auth-muted">Checking session...</div>
      </main>
    </div>
  </div>
{:else if !token || !me}
  <AuthScreen on:authenticated={handleAuthenticated} />
{:else if isAdmin && me.role !== 'admin'}
  <div class="workspace-page">
    <div class="workspace-window" style="grid-template-columns:1fr;min-height:420px;">
      <main class="workspace-main" style="display:grid;gap:12px;place-items:center;padding:20px;">
        <div class="header-title">Admin access required</div>
        <div class="auth-muted">This account role is `{me.role}`. Use an admin account to open `/admin`.</div>
        <a href="/" class="btn-dark focusable">Go Workspace</a>
      </main>
    </div>
  </div>
{:else if isAdmin}
  <AdminScreen {token} {me} onLogout={logout} />
{:else}
  <WorkspaceScreen {me} onLogout={logout} />
{/if}
