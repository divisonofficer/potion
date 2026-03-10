<script>
  import { onMount } from 'svelte'

  const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
  const apiUrl = (path) => `${API_BASE}${path}`

  export let token = ''
  export let me = null
  export let onLogout = async () => {}
  let authError = ''
  let totpStatus = null

  let users = []
  let whitelist = []
  let providerKeys = []
  let models = []
  let featureRoutes = []
  let geminiCatalog = []
  let geminiMessage = ''
  let geminiError = ''
  let validatingGemini = false
  let selectedSavedAlias = ''
  let loadedCatalogAlias = ''

  let newUser = { email: '', display_name: '', role: 'guest', status: 'invited', password: '', whitelisted: true }
  let whitelistInput = { email: '', role_hint: 'user', enabled: true, notes: '' }
  let keyInput = {
    provider: 'gemini',
    key_alias: '',
    auth_mode: 'vertex_service_account',
    api_key: '',
    service_account_json: '',
    project_id: '',
    location: 'us-central1',
    default_model_code: '',
    enabled: true,
    is_primary: false,
  }
  let modelInput = { provider: 'gemini', model_code: '', enabled: true, is_primary: false }
  let featureInput = {
    feature_code: '',
    display_name: '',
    provider: 'gemini',
    model_code: '',
    key_alias: '',
    fallback_provider: '',
    fallback_model_code: '',
    temperature: '',
    max_output_tokens: '',
    cost_budget_daily_usd: '',
    enabled: true,
    notes: '',
  }
  let loadedForToken = ''

  function authHeaders() {
    return token ? { Authorization: `Bearer ${token}` } : {}
  }

  async function loadAdminData() {
    if (!token || !me || me.role !== 'admin') {
      authError = 'Admin role required.'
      return
    }
    const [u, w, k, m, fr, t] = await Promise.all([
      fetch(apiUrl('/admin/users'), { headers: authHeaders() }),
      fetch(apiUrl('/admin/whitelist'), { headers: authHeaders() }),
      fetch(apiUrl('/admin/llm/provider-keys'), { headers: authHeaders() }),
      fetch(apiUrl('/admin/llm/models'), { headers: authHeaders() }),
      fetch(apiUrl('/admin/llm/feature-routes'), { headers: authHeaders() }),
      fetch(apiUrl('/auth/admin/totp/status'), { headers: authHeaders() }),
    ])
    users = u.ok ? await u.json() : []
    whitelist = w.ok ? await w.json() : []
    providerKeys = k.ok ? await k.json() : []
    models = m.ok ? await m.json() : []
    featureRoutes = fr.ok ? await fr.json() : []
    totpStatus = t.ok ? await t.json() : null
  }

  async function validateGeminiKey() {
    geminiError = ''
    geminiMessage = ''
    geminiCatalog = []
    if (keyInput.provider !== 'gemini') {
      geminiError = 'Provider must be gemini.'
      return
    }
    const payload = {
      auth_mode: keyInput.auth_mode,
      api_key: keyInput.api_key || null,
      service_account_json: keyInput.service_account_json || null,
      project_id: keyInput.project_id || null,
      location: keyInput.location || 'us-central1',
    }
    if (keyInput.auth_mode === 'vertex_service_account') {
      if (!keyInput.project_id.trim()) {
        geminiError = 'Enter GCP project id.'
        return
      }
      if (!keyInput.service_account_json.trim()) {
        geminiError = 'Paste Vertex service account JSON.'
        return
      }
    } else if (!keyInput.api_key.trim()) {
      geminiError = 'Enter Gemini API key first.'
      return
    }
    validatingGemini = true
    try {
      const res = await fetch(apiUrl('/admin/llm/gemini/validate-key'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify(payload),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        geminiError = typeof data?.detail === 'string' ? data.detail : 'Gemini key validation failed.'
        return
      }
      geminiCatalog = data.models ?? []
      geminiMessage = data.message ?? `Loaded ${geminiCatalog.length} models.`
      if (!keyInput.default_model_code && geminiCatalog.length > 0) {
        keyInput.default_model_code = geminiCatalog[0].model_code
      }
      modelInput.provider = 'gemini'
      if (!modelInput.model_code && geminiCatalog.length > 0) {
        modelInput.model_code = geminiCatalog[0].model_code
      }
    } finally {
      validatingGemini = false
    }
  }

  async function loadGeminiFromSavedKey(silent = false) {
    if (!silent) {
      geminiError = ''
      geminiMessage = ''
    }
    if (!silent) {
      geminiCatalog = []
    }
    if (!selectedSavedAlias) {
      if (!silent) geminiError = 'Choose saved gemini key alias first.'
      return
    }
    validatingGemini = true
    try {
      const res = await fetch(apiUrl('/admin/llm/gemini/models-from-saved-key'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify({ provider: 'gemini', key_alias: selectedSavedAlias }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        if (!silent) {
          geminiError = typeof data?.detail === 'string' ? data.detail : 'Failed to load models from saved key.'
        }
        return
      }
      geminiCatalog = data.models ?? []
      if (!silent) {
        geminiMessage = data.message ?? `Loaded ${geminiCatalog.length} models.`
      }
      if (!keyInput.default_model_code && geminiCatalog.length > 0) {
        keyInput.default_model_code = geminiCatalog[0].model_code
      }
      modelInput.provider = 'gemini'
      if (!modelInput.model_code && geminiCatalog.length > 0) {
        modelInput.model_code = geminiCatalog[0].model_code
      }
    } finally {
      validatingGemini = false
    }
  }

  async function createUser() {
    const res = await fetch(apiUrl('/admin/users'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(newUser),
    })
    if (!res.ok) return
    newUser = { email: '', display_name: '', role: 'guest', status: 'invited', password: '', whitelisted: true }
    await loadAdminData()
  }

  async function patchUser(user) {
    const res = await fetch(apiUrl(`/admin/users/${user.id}`), {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify({
        display_name: user.display_name,
        role: user.role,
        status: user.status,
        whitelisted: user.is_email_whitelisted,
      }),
    })
    if (!res.ok) return
    await loadAdminData()
  }

  async function upsertWhitelist() {
    const res = await fetch(apiUrl('/admin/whitelist'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(whitelistInput),
    })
    if (!res.ok) return
    whitelistInput = { email: '', role_hint: 'user', enabled: true, notes: '' }
    await loadAdminData()
  }

  async function removeWhitelist(email) {
    const res = await fetch(apiUrl(`/admin/whitelist/${encodeURIComponent(email)}`), {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (!res.ok) return
    await loadAdminData()
  }

  async function saveProviderKey() {
    geminiError = ''
    const res = await fetch(apiUrl('/admin/llm/provider-keys'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(keyInput),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      geminiError = typeof data?.detail === 'string' ? data.detail : 'Failed to save provider key.'
      return
    }
    keyInput = {
      provider: 'gemini',
      key_alias: '',
      auth_mode: 'vertex_service_account',
      api_key: '',
      service_account_json: '',
      project_id: '',
      location: 'us-central1',
      default_model_code: '',
      enabled: true,
      is_primary: false,
    }
    await loadAdminData()
  }

  async function saveModel() {
    const res = await fetch(apiUrl('/admin/llm/models'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(modelInput),
    })
    if (!res.ok) return
    modelInput = { provider: 'gemini', model_code: '', enabled: true, is_primary: false }
    await loadAdminData()
  }

  async function deleteModel(provider, modelCode) {
    const res = await fetch(apiUrl(`/admin/llm/models/${encodeURIComponent(provider)}/${encodeURIComponent(modelCode)}`), {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (!res.ok) return
    await loadAdminData()
  }

  async function saveFeatureRoute() {
    if (!featureInput.feature_code.trim() || !featureInput.model_code.trim()) {
      geminiError = 'feature_code and model_code are required.'
      return
    }
    const payload = {
      feature_code: featureInput.feature_code.trim(),
      display_name: featureInput.display_name || null,
      provider: featureInput.provider,
      model_code: featureInput.model_code.trim(),
      key_alias: featureInput.key_alias || null,
      fallback_provider: featureInput.fallback_provider || null,
      fallback_model_code: featureInput.fallback_model_code || null,
      temperature: featureInput.temperature === '' ? null : Number(featureInput.temperature),
      max_output_tokens: featureInput.max_output_tokens === '' ? null : Number(featureInput.max_output_tokens),
      cost_budget_daily_usd: featureInput.cost_budget_daily_usd === '' ? null : Number(featureInput.cost_budget_daily_usd),
      enabled: featureInput.enabled,
      notes: featureInput.notes || null,
    }
    const res = await fetch(apiUrl('/admin/llm/feature-routes'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(payload),
    })
    if (!res.ok) return
    await loadAdminData()
  }

  async function deleteFeatureRoute(featureCode) {
    const res = await fetch(apiUrl(`/admin/llm/feature-routes/${encodeURIComponent(featureCode)}`), {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (!res.ok) return
    await loadAdminData()
  }

  async function resetFeatureRoutes() {
    const res = await fetch(apiUrl('/admin/llm/feature-routes/reset-defaults'), {
      method: 'POST',
      headers: authHeaders(),
    })
    if (!res.ok) return
    await loadAdminData()
  }

  function pickGeminiModel(modelCode) {
    keyInput.default_model_code = modelCode
    modelInput.provider = 'gemini'
    modelInput.model_code = modelCode
    featureInput.model_code = modelCode
  }

  function formatPrice(value, source) {
    if (value === null || value === undefined) {
      return source === 'unknown' ? 'N/A' : '-'
    }
    return String(value)
  }

  onMount(async () => {
    if (token && me?.role === 'admin') {
      loadedForToken = token
      await loadAdminData()
    }
  })

  $: if (token && me?.role === 'admin' && loadedForToken !== token) {
    loadedForToken = token
    loadAdminData()
  }

  $: {
    const geminiAliases = providerKeys.filter((x) => x.provider === 'gemini').map((x) => x.key_alias)
    if (!selectedSavedAlias && geminiAliases.length > 0) {
      selectedSavedAlias = geminiAliases[0]
    }
    if (selectedSavedAlias && !geminiAliases.includes(selectedSavedAlias)) {
      selectedSavedAlias = geminiAliases[0] ?? ''
    }
  }

  $: if (
    token &&
    me?.role === 'admin' &&
    selectedSavedAlias &&
    loadedCatalogAlias !== selectedSavedAlias &&
    !validatingGemini
  ) {
    loadedCatalogAlias = selectedSavedAlias
    loadGeminiFromSavedKey(true)
  }
</script>

<div class="workspace-page">
  <div class="workspace-window" style="grid-template-columns:1fr;">
    <main class="workspace-main">
      <header class="workspace-header" style="grid-template-columns:1fr auto;">
        <div class="header-title">Admin Console</div>
        <div style="display:flex;gap:8px;align-items:center;">
          <span class="user-chip">{me?.email}</span>
          <span class={`totp-badge ${totpStatus?.is_enabled ? 'ok' : 'warn'}`}>
            TOTP {totpStatus?.is_enabled ? 'Enabled' : 'Not Enabled'}
          </span>
          <a href="/" class="icon-btn focusable" aria-label="Go workspace">↩</a>
          <button class="btn-dark focusable" type="button" on:click={onLogout}>Logout</button>
        </div>
      </header>

      {#if authError}
        <section class="pane" style="padding:16px;max-width:540px;">
          <div class="auth-error">{authError}</div>
        </section>
      {:else}
        <section class="workspace-content" style="grid-template-columns:1fr 1fr;min-height:auto;">
          <section class="pane" style="padding:14px;">
            <h3 style="margin:0 0 10px;">Users</h3>
            <div style="display:grid;grid-template-columns:1.2fr 1fr 0.7fr 0.9fr auto;gap:8px;margin-bottom:10px;">
              <input class="field" placeholder="email" bind:value={newUser.email} />
              <input class="field" placeholder="display name" bind:value={newUser.display_name} />
              <select class="field" bind:value={newUser.role}><option>guest</option><option>user</option><option>manager</option><option>admin</option></select>
              <select class="field" bind:value={newUser.status}><option>invited</option><option>active</option><option>suspended</option><option>deleted</option></select>
              <button class="btn-dark focusable" type="button" on:click={createUser}>Add</button>
            </div>
            <div class="queue-list" style="max-height:430px;">
              {#each users as user}
                <div class="queue-item" style="grid-template-columns:1.2fr 0.7fr 0.8fr auto;">
                  <div style="overflow:hidden;">
                    <div style="font-weight:600;">{user.email}</div>
                    <div style="font-size:11px;color:var(--text-muted);">{user.display_name || '-'}</div>
                  </div>
                  <select class="field" bind:value={user.role}><option>guest</option><option>user</option><option>manager</option><option>admin</option></select>
                  <select class="field" bind:value={user.status}><option>invited</option><option>active</option><option>suspended</option><option>deleted</option></select>
                  <button class="btn-dark focusable" type="button" on:click={() => patchUser(user)}>Save</button>
                </div>
              {/each}
            </div>

            <h4 style="margin:14px 0 8px;">Whitelist</h4>
            <div style="display:grid;grid-template-columns:1fr 0.7fr auto;gap:8px;margin-bottom:10px;">
              <input class="field" placeholder="whitelist email" bind:value={whitelistInput.email} />
              <select class="field" bind:value={whitelistInput.role_hint}><option>guest</option><option>user</option><option>manager</option><option>admin</option></select>
              <button class="btn-dark focusable" type="button" on:click={upsertWhitelist}>Upsert</button>
            </div>
            <div class="queue-list" style="max-height:128px;margin-bottom:12px;">
              {#each whitelist as w}
                <div class="queue-item" style="grid-template-columns:1fr auto;">
                  <div>{w.email} ({w.role_hint})</div>
                  <button class="icon-btn focusable" on:click={() => removeWhitelist(w.email)} aria-label="remove">×</button>
                </div>
              {/each}
            </div>
          </section>

          <section class="pane" style="padding:14px;">
            <h3 style="margin:0 0 10px;">LLM Provider + Models</h3>
            <div style="display:grid;grid-template-columns:0.7fr 0.9fr 1fr auto auto;gap:8px;margin-bottom:8px;">
              <select class="field" bind:value={keyInput.provider}><option>gemini</option><option>gpt</option><option>claude</option><option>llama</option><option>lamma</option></select>
              <input class="field" placeholder="key alias" bind:value={keyInput.key_alias} />
              <input class="field" placeholder="default model" bind:value={keyInput.default_model_code} />
              <button class="ghost-btn focusable" type="button" on:click={validateGeminiKey} disabled={validatingGemini}>
                {validatingGemini ? 'Checking...' : 'Validate Key'}
              </button>
              <button class="btn-dark focusable" type="button" on:click={saveProviderKey}>Save Key</button>
            </div>
            <div style="display:grid;grid-template-columns:0.9fr 1fr 0.9fr;gap:8px;margin-bottom:6px;">
              <select class="field" bind:value={keyInput.auth_mode}>
                <option value="vertex_service_account">vertex_service_account</option>
                <option value="api_key">api_key</option>
              </select>
              <input class="field" placeholder="project id (for Vertex)" bind:value={keyInput.project_id} />
              <input class="field" placeholder="location (us-central1)" bind:value={keyInput.location} />
            </div>
            <div style="display:grid;grid-template-columns:1fr auto;gap:8px;margin-bottom:8px;">
              <select class="field" bind:value={selectedSavedAlias}>
                {#if providerKeys.filter((x) => x.provider === 'gemini').length === 0}
                  <option value="">No saved gemini key</option>
                {:else}
                  {#each providerKeys.filter((x) => x.provider === 'gemini') as k}
                    <option value={k.key_alias}>{k.key_alias} ({k.auth_mode})</option>
                  {/each}
                {/if}
              </select>
              <button class="ghost-btn focusable" type="button" on:click={loadGeminiFromSavedKey} disabled={validatingGemini}>
                {validatingGemini ? 'Loading...' : 'Load Models (Saved Key)'}
              </button>
            </div>
            <div class="admin-msg" style="margin-bottom:8px;">
              Vertex 권장: <code>vertex_service_account</code> + service account JSON + project/location
            </div>
            {#if keyInput.auth_mode === 'vertex_service_account'}
              <textarea class="field" rows="4" placeholder="Paste Vertex service account JSON" bind:value={keyInput.service_account_json}></textarea>
            {:else}
              <input class="field" placeholder="api key" bind:value={keyInput.api_key} />
            {/if}
            {#if geminiMessage}
              <div class="admin-msg">{geminiMessage}</div>
            {/if}
            <div class="admin-msg" style="margin-top:-4px;">
              Price `N/A` means not provided by API and not mapped yet. It does not mean free tier.
            </div>
            {#if geminiError}
              <div class="auth-error" style="margin-bottom:8px;">{geminiError}</div>
            {/if}
            {#if geminiCatalog.length > 0}
              <div class="gemini-model-table-wrap">
                <table class="gemini-model-table">
                  <thead>
                    <tr>
                      <th>Model</th>
                      <th>Input cap</th>
                      <th>Output cap</th>
                      <th>Input $/1M</th>
                      <th>Output $/1M</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {#each geminiCatalog as item}
                      <tr>
                        <td>
                          <div style="font-weight:600;">{item.model_code}</div>
                          {#if item.display_name}
                            <div style="font-size:11px;color:var(--text-muted);">{item.display_name}</div>
                          {/if}
                        </td>
                        <td>{item.input_token_limit ?? '-'}</td>
                        <td>{item.output_token_limit ?? '-'}</td>
                        <td>{formatPrice(item.input_price_per_1m_usd, item.price_source)}</td>
                        <td>{formatPrice(item.output_price_per_1m_usd, item.price_source)}</td>
                        <td>
                          <button class="icon-btn focusable" type="button" on:click={() => pickGeminiModel(item.model_code)} aria-label="select model">✓</button>
                        </td>
                      </tr>
                    {/each}
                  </tbody>
                </table>
              </div>
            {/if}
            <div class="queue-list" style="max-height:110px;margin-bottom:12px;">
              {#each providerKeys as k}
                <div class="queue-item">
                  {k.provider} / {k.key_alias} / {k.auth_mode} / {k.project_id || '-'}@{k.location || '-'} / {k.default_model_code || '-'} / {k.is_primary ? 'PRIMARY' : 'secondary'}
                </div>
              {/each}
            </div>

            <div style="display:grid;grid-template-columns:0.8fr 1fr auto;gap:8px;margin-bottom:10px;">
              <select class="field" bind:value={modelInput.provider}><option>gemini</option><option>gpt</option><option>claude</option><option>llama</option><option>lamma</option></select>
              {#if geminiCatalog.length > 0}
                <select class="field" bind:value={modelInput.model_code}>
                  <option value="" disabled>Select model from loaded catalog</option>
                  {#each geminiCatalog as item}
                    <option value={item.model_code}>{item.model_code}</option>
                  {/each}
                </select>
              {:else}
                <input class="field" placeholder="Load models first (Saved Key)" bind:value={modelInput.model_code} />
              {/if}
              <button class="btn-dark focusable" type="button" on:click={saveModel}>Save Model</button>
            </div>
            <div class="queue-list" style="max-height:110px;">
              {#each models as m}
                <div class="queue-item" style="grid-template-columns:1fr auto;">
                  <div>{m.provider} / {m.model_code} / {m.is_primary ? 'PRIMARY' : 'secondary'}</div>
                  <button class="icon-btn focusable" type="button" on:click={() => deleteModel(m.provider, m.model_code)} aria-label="delete model">×</button>
                </div>
              {/each}
            </div>

            <h4 style="margin:14px 0 8px;">Feature Model Routing</h4>
            <div style="display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:8px;margin-bottom:8px;">
              <input class="field" placeholder="feature_code (e.g. note_summarize)" bind:value={featureInput.feature_code} />
              <input class="field" placeholder="display name" bind:value={featureInput.display_name} />
              <select class="field" bind:value={featureInput.provider}><option>gemini</option><option>gpt</option><option>claude</option><option>llama</option><option>lamma</option></select>
              <button class="btn-dark focusable" type="button" on:click={saveFeatureRoute}>Save Route</button>
            </div>
            <div style="display:grid;grid-template-columns:1.2fr 1fr 1fr 1fr;gap:8px;margin-bottom:8px;">
              <input class="field" placeholder="model code" bind:value={featureInput.model_code} />
              <input class="field" placeholder="key alias (optional)" bind:value={featureInput.key_alias} />
              <input class="field" placeholder="fallback provider (optional)" bind:value={featureInput.fallback_provider} />
              <input class="field" placeholder="fallback model code (optional)" bind:value={featureInput.fallback_model_code} />
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:8px;margin-bottom:8px;">
              <input class="field" placeholder="temperature" bind:value={featureInput.temperature} />
              <input class="field" placeholder="max output tokens" bind:value={featureInput.max_output_tokens} />
              <input class="field" placeholder="daily budget usd" bind:value={featureInput.cost_budget_daily_usd} />
              <button class="ghost-btn focusable" type="button" on:click={resetFeatureRoutes}>Reset Defaults</button>
            </div>
            <div style="display:grid;grid-template-columns:1fr auto;gap:8px;margin-bottom:8px;">
              <input class="field" placeholder="notes" bind:value={featureInput.notes} />
              <label class="user-chip" style="height:40px;justify-content:center;gap:8px;">
                <input type="checkbox" bind:checked={featureInput.enabled} />
                enabled
              </label>
            </div>
            <div class="queue-list" style="max-height:180px;">
              {#each featureRoutes as r}
                <div class="queue-item" style="grid-template-columns:1fr auto;">
                  <div>{r.feature_code} -> {r.provider}/{r.model_code} ({r.enabled ? 'on' : 'off'})</div>
                  <button class="icon-btn focusable" type="button" on:click={() => deleteFeatureRoute(r.feature_code)} aria-label="delete route">×</button>
                </div>
              {/each}
            </div>
          </section>
        </section>
      {/if}
    </main>
  </div>
</div>
