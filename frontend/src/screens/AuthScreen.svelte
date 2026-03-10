<script>
  import { createEventDispatcher } from 'svelte'
  import QRCode from 'qrcode'

  const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
  const apiUrl = (path) => `${API_BASE}${path}`
  const dispatch = createEventDispatcher()

  let stage = 'login' // login | otp | setup | activate
  let loading = false
  let error = ''

  let email = ''
  let password = ''
  let otpCode = ''
  let setupCode = ''

  let pendingToken = ''
  let pendingUser = null
  let totpSecret = ''
  let provisioningUri = ''
  let qrDataUrl = ''
  let hasExistingSecret = false

  function parseError(payload) {
    if (!payload) return 'Request failed'
    if (typeof payload.detail === 'string') return payload.detail
    return 'Request failed'
  }

  async function submitLogin(withOtp = false) {
    error = ''
    if (!email.trim() || !password) {
      error = 'Enter email and password.'
      return
    }
    loading = true
    try {
      const res = await fetch(apiUrl('/auth/login'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: email.trim(),
          password,
          totp_code: withOtp ? otpCode.trim() || null : null,
        }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        const message = parseError(data)
        if (message.includes('TOTP code required')) {
          stage = 'otp'
          error = ''
        } else {
          error = message
        }
        return
      }
      pendingToken = data.access_token
      pendingUser = data.user
      if (pendingUser?.role !== 'admin') {
        dispatch('authenticated', { token: pendingToken, user: pendingUser })
        return
      }
      await handleAdminPostLogin()
    } finally {
      loading = false
    }
  }

  async function handleAdminPostLogin() {
    const res = await fetch(apiUrl('/auth/admin/totp/status'), {
      headers: { Authorization: `Bearer ${pendingToken}` },
    })
    if (!res.ok) {
      dispatch('authenticated', { token: pendingToken, user: pendingUser })
      return
    }
    const status = await res.json()
    if (status.is_enabled) {
      dispatch('authenticated', { token: pendingToken, user: pendingUser })
      return
    }
    if (status.has_secret) {
      hasExistingSecret = true
      stage = 'activate'
      return
    }
    hasExistingSecret = false
    stage = 'setup'
    await generateTotpSecret()
  }

  async function generateTotpSecret(rotate = false) {
    error = ''
    const res = await fetch(apiUrl(`/auth/admin/totp/setup${rotate ? '?rotate=true' : ''}`), {
      method: 'POST',
      headers: { Authorization: `Bearer ${pendingToken}` },
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      error = parseError(data)
      return
    }
    totpSecret = data.otpauth_secret
    provisioningUri = data.provisioning_uri
    await generateQrImage()
  }

  async function generateQrImage() {
    if (!provisioningUri) {
      qrDataUrl = ''
      return
    }
    try {
      qrDataUrl = await QRCode.toDataURL(provisioningUri, {
        margin: 1,
        width: 220,
        color: {
          dark: '#072129',
          light: '#f2fffe',
        },
      })
    } catch {
      qrDataUrl = ''
    }
  }

  async function enableTotp() {
    error = ''
    if (!setupCode.trim()) {
      error = 'Enter OTP code from your authenticator app.'
      return
    }
    loading = true
    try {
      const res = await fetch(apiUrl('/auth/admin/totp/enable'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${pendingToken}`,
        },
        body: JSON.stringify({ code: setupCode.trim() }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        error = parseError(data)
        return
      }
      const statusRes = await fetch(apiUrl('/auth/admin/totp/status'), {
        headers: { Authorization: `Bearer ${pendingToken}` },
      })
      const status = await statusRes.json().catch(() => ({}))
      if (!statusRes.ok || !status?.is_enabled) {
        error = 'OTP enable verification failed. Try again.'
        return
      }
      dispatch('authenticated', { token: pendingToken, user: pendingUser })
    } finally {
      loading = false
    }
  }
</script>

<div class="auth-page">
  <div class="auth-window">
    <div class="auth-card">
      <div class="auth-title">Secure Portal</div>
      <div class="auth-subtitle">Potion Notes sign in</div>

      {#if stage === 'login'}
        <div class="auth-section-title">Log in</div>
        <div class="auth-fields">
          <input class="field" type="email" placeholder="admin@company.com" bind:value={email} />
          <input class="field" type="password" placeholder="Enter password" bind:value={password} />
          <button class="btn-dark focusable" type="button" on:click={() => submitLogin(false)} disabled={loading}>
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
        </div>
      {/if}

      {#if stage === 'otp'}
        <div class="auth-section-title">Admin OTP Required</div>
        <div class="auth-fields auth-card-highlight">
          <input class="field" type="text" inputmode="numeric" placeholder="6-digit OTP" bind:value={otpCode} />
          <button class="btn-dark focusable" type="button" on:click={() => submitLogin(true)} disabled={loading}>
            {loading ? 'Verifying...' : 'Verify OTP'}
          </button>
          <button class="ghost-btn focusable" type="button" on:click={() => (stage = 'login')}>Back</button>
        </div>
      {/if}

      {#if stage === 'setup'}
        <div class="auth-section-title">Admin OTP Setup</div>
        <div class="auth-fields auth-card-highlight">
          <div class="auth-muted">Register this secret in Google Authenticator / 1Password / Authy.</div>
          <div class="auth-qr-wrap">
            {#if qrDataUrl}
              <img class="auth-qr-image" src={qrDataUrl} alt="TOTP QR code for authenticator app" />
            {:else}
              <div class="auth-qr-placeholder">Generating QR...</div>
            {/if}
          </div>
          <div class="secret-box">{totpSecret || 'Generating secret...'}</div>
          <textarea class="field" rows="2" readonly value={provisioningUri}></textarea>
          <input class="field" type="text" inputmode="numeric" placeholder="Enter generated OTP to enable" bind:value={setupCode} />
          <div class="auth-actions">
            <button class="ghost-btn focusable" type="button" on:click={() => generateTotpSecret(true)}>Re-generate</button>
            <button class="btn-dark focusable" type="button" on:click={enableTotp} disabled={loading}>
              {loading ? 'Enabling...' : 'Enable OTP'}
            </button>
          </div>
        </div>
      {/if}

      {#if stage === 'activate'}
        <div class="auth-section-title">Admin OTP Activate</div>
        <div class="auth-fields auth-card-highlight">
          <div class="auth-muted">OTP secret already exists for this account. Enter current authenticator code to activate.</div>
          <input class="field" type="text" inputmode="numeric" placeholder="6-digit OTP" bind:value={setupCode} />
          <div class="auth-actions">
            <button class="ghost-btn focusable" type="button" on:click={() => { stage = 'setup'; generateTotpSecret(true) }}>
              Re-issue secret
            </button>
            <button class="btn-dark focusable" type="button" on:click={enableTotp} disabled={loading}>
              {loading ? 'Enabling...' : 'Activate OTP'}
            </button>
          </div>
        </div>
      {/if}

      {#if error}
        <div class="auth-error">{error}</div>
      {/if}
    </div>
  </div>
</div>
