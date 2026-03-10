<script>
  import { onMount } from 'svelte'

  const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
  const apiUrl = (path) => `${API_BASE}${path}`
  const CODEX_OAUTH_LOGIN_URL = import.meta.env.VITE_CODEX_OAUTH_LOGIN_URL ?? 'https://chatgpt.com/auth/login'
  const STRATEGY_PROVIDER_OPTIONS = [
    { value: 'google', label: 'Google' },
    { value: 'openai', label: 'OpenAI' },
    { value: 'anthropic', label: 'Anthropic' },
    { value: 'meta', label: 'Meta' },
  ]
  const STRATEGY_MODE_OPTIONS = {
    google: [
      { value: 'vertex', label: 'Vertex AI' },
      { value: 'gemini', label: 'Gemini API' },
    ],
    openai: [
      { value: 'codex', label: 'Codex' },
      { value: 'api', label: 'OpenAI API' },
    ],
    anthropic: [{ value: 'claude', label: 'Claude' }],
    meta: [{ value: 'llama', label: 'Llama' }],
  }
  const STRATEGY_AUTH_OPTIONS = {
    vertex: [{ value: 'vertex_service_account', label: 'Service Account JSON' }],
    gemini: [{ value: 'api_key', label: 'API Key' }],
    codex: [{ value: 'oauth_token', label: 'ChatGPT OAuth' }],
    api: [{ value: 'api_key', label: 'API Key' }],
    claude: [{ value: 'api_key', label: 'API Key' }],
    llama: [{ value: 'api_key', label: 'API Key' }],
  }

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
  let modelCatalogCodes = []
  let geminiMessage = ''
  let geminiError = ''
  let validatingGemini = false
  let selectedSavedAlias = ''
  let loadedCatalogAlias = ''
  let codexFlowId = ''
  let codexPolling = null
  let codexManualInput = ''
  const CODEX_FLOW_STORAGE_KEY = 'potion_codex_oauth_flow_id'
  let codexDebug = {
    click_count: 0,
    last_clicked_at: '',
    last_url: '',
    last_result: '',
    last_error: '',
    popup_blocked: false,
  }

  function setCodexDebug(patch) {
    codexDebug = { ...codexDebug, ...patch }
  }

  function stopCodexPolling() {
    if (codexPolling) {
      clearInterval(codexPolling)
      codexPolling = null
    }
  }

  function persistCodexFlowId(flowId) {
    try {
      if (flowId) localStorage.setItem(CODEX_FLOW_STORAGE_KEY, flowId)
      else localStorage.removeItem(CODEX_FLOW_STORAGE_KEY)
    } catch {
      // ignore storage errors
    }
  }

  function startCodexFlowPolling(flowId) {
    if (!flowId) return
    stopCodexPolling()
    codexPolling = setInterval(async () => {
      try {
        const statusRes = await fetch(apiUrl(`/admin/llm/openai-codex/oauth/flows/${encodeURIComponent(flowId)}`), {
          headers: authHeaders(),
        })
        const statusData = await statusRes.json().catch(() => ({}))
        if (!statusRes.ok) {
          if (statusRes.status === 404) {
            stopCodexPolling()
            codexFlowId = ''
            persistCodexFlowId('')
            setCodexDebug({ last_result: 'flow_not_found_reset' })
            geminiError = 'OAuth flow expired. Start OAuth again.'
          }
          return
        }
        if (statusData.status === 'completed') {
          stopCodexPolling()
          setCodexDebug({ last_result: 'completed' })
          geminiMessage = 'Codex OAuth connected and saved.'
          codexFlowId = ''
          persistCodexFlowId('')
          await loadAdminData()
        } else if (statusData.status === 'failed') {
          stopCodexPolling()
          const errMsg = statusData.error_message || 'OAuth flow failed.'
          setCodexDebug({ last_result: 'failed', last_error: errMsg })
          geminiError = `Codex OAuth failed: ${errMsg}`
          codexFlowId = ''
          persistCodexFlowId('')
        }
      } catch {
        // keep polling silently
      }
    }, 1500)
  }

  async function submitCodexManualInput() {
    geminiError = ''
    geminiMessage = ''
    if (!keyInput.key_alias.trim()) {
      geminiError = 'Set profile alias before submitting redirect/code.'
      return
    }
    const value = codexManualInput.trim()
    if (!value) {
      geminiError = 'Paste redirect URL or authorization code first.'
      return
    }
    if (!codexFlowId) {
      setCodexDebug({ last_result: 'submit_autostart_flow' })
      const flowId = await startCodexOAuthFlow(false)
      if (!flowId) return
    }
    const activeFlowId = codexFlowId
    let res = await fetch(apiUrl(`/admin/llm/openai-codex/oauth/flows/${encodeURIComponent(activeFlowId)}/submit`), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify({ manual_code_or_redirect_url: value }),
    })
    let data = await res.json().catch(() => ({}))
    if (res.status === 404) {
      setCodexDebug({ last_result: 'submit_flow_not_found_retry' })
      codexFlowId = ''
      persistCodexFlowId('')
      const retryFlowId = await startCodexOAuthFlow(false)
      if (!retryFlowId) return
      res = await fetch(apiUrl(`/admin/llm/openai-codex/oauth/flows/${encodeURIComponent(retryFlowId)}/submit`), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify({ manual_code_or_redirect_url: value }),
      })
      data = await res.json().catch(() => ({}))
    }
    if (!res.ok) {
      geminiError = typeof data?.detail === 'string' ? data.detail : 'Failed to submit OAuth redirect/code.'
      return
    }
    codexManualInput = ''
    geminiMessage = 'Manual redirect/code submitted. Waiting for completion...'
    setCodexDebug({ last_result: 'manual_submitted' })
  }
  let authStrategy = {
    provider_family: 'google',
    mode: 'vertex',
    auth_method: 'vertex_service_account',
  }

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
    account_email: '',
    scopes_csv: '',
    transport: 'chatgpt_codex',
    base_url: 'https://chatgpt.com/backend-api',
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
  let lastProvider = 'gemini'
  let routeSearch = ''
  let routeNodeInput = ''
  let selectedFeatureCode = ''
  let routeParentCode = ''
  let adminTab = 'users'
  const ADMIN_TABS = ['users', 'llm-auth', 'routing']
  let routeValues = {
    display_name: '',
    provider: 'gemini',
    model_code: '',
    key_alias: '',
    temperature: '',
    max_output_tokens: '',
    cost_budget_daily_usd: '',
    enabled: true,
    notes: '',
  }
  let routeOverrides = {
    display_name: false,
    provider: false,
    model_code: false,
    key_alias: false,
    temperature: false,
    max_output_tokens: false,
    cost_budget_daily_usd: false,
    enabled: false,
    notes: false,
    fallback_chain: false,
  }
  let routeFallbackChain = []
  let routeCustomJson = '{}'

  const ROUTE_FIELDS = [
    'display_name',
    'provider',
    'model_code',
    'key_alias',
    'temperature',
    'max_output_tokens',
    'cost_budget_daily_usd',
    'enabled',
    'notes',
  ]
  const ROUTE_DEFAULTS = {
    display_name: '',
    provider: 'gemini',
    model_code: '',
    key_alias: '',
    temperature: '',
    max_output_tokens: '',
    cost_budget_daily_usd: '',
    enabled: true,
    notes: '',
    fallback_chain: [],
  }

  function toStr(v) {
    if (v === null || v === undefined) return ''
    return String(v)
  }

  function parseRouteMeta(notes) {
    const base = { text: '', inherits_from: '', overrides: {}, fallback_chain: [], custom: {} }
    if (!notes || typeof notes !== 'string') return base
    try {
      const parsed = JSON.parse(notes)
      if (parsed && typeof parsed === 'object') {
        return {
          text: toStr(parsed.text),
          inherits_from: toStr(parsed.inherits_from),
          overrides: parsed.overrides && typeof parsed.overrides === 'object' ? parsed.overrides : {},
          fallback_chain: Array.isArray(parsed.fallback_chain) ? parsed.fallback_chain : [],
          custom: parsed.custom && typeof parsed.custom === 'object' ? parsed.custom : {},
        }
      }
    } catch {
      // plain text notes
    }
    return { ...base, text: notes }
  }

  function getRouteByCode(code) {
    return featureRoutes.find((x) => x.feature_code === code) ?? null
  }

  function inferParentCode(code) {
    if (!code || !code.includes('.')) return ''
    const parts = code.split('.')
    while (parts.length > 1) {
      parts.pop()
      const candidate = parts.join('.')
      if (getRouteByCode(candidate)) return candidate
    }
    return ''
  }

  function getParentCode(code, route, meta) {
    const explicit = toStr(meta?.inherits_from).trim()
    if (explicit && explicit !== code) return explicit
    return inferParentCode(code)
  }

  function normalizeFallbackChain(route, meta) {
    if (Array.isArray(meta.fallback_chain) && meta.fallback_chain.length > 0) {
      return meta.fallback_chain
        .map((x) => ({
          provider: toStr(x?.provider).trim(),
          model_code: toStr(x?.model_code).trim(),
          on: Array.isArray(x?.on) ? x.on.map((v) => toStr(v)).filter(Boolean) : [],
          enabled: x?.enabled === false ? false : true,
        }))
        .filter((x) => x.provider && x.model_code)
    }
    if (route?.fallback_provider && route?.fallback_model_code) {
      return [{ provider: route.fallback_provider, model_code: route.fallback_model_code, on: ['any_error'], enabled: true }]
    }
    return []
  }

  function buildInheritanceChain(code) {
    const seen = new Set()
    const out = []
    let cur = code
    while (cur && !seen.has(cur)) {
      seen.add(cur)
      out.unshift(cur)
      const route = getRouteByCode(cur)
      const meta = parseRouteMeta(route?.notes)
      cur = getParentCode(cur, route, meta)
    }
    return out
  }

  function computeEffectiveConfig(code) {
    const values = { ...ROUTE_DEFAULTS }
    const sources = {}
    const chain = buildInheritanceChain(code)
    for (const nodeCode of chain) {
      const route = getRouteByCode(nodeCode)
      if (!route) continue
      const meta = parseRouteMeta(route.notes)
      for (const field of ROUTE_FIELDS) {
        const isEnabled = meta.overrides?.[field] === undefined ? true : Boolean(meta.overrides?.[field])
        if (!isEnabled) continue
        if (field === 'enabled') {
          values.enabled = Boolean(route.enabled)
        } else if (field === 'notes') {
          values.notes = toStr(meta.text || route.notes)
        } else if (route[field] !== null && route[field] !== undefined && toStr(route[field]) !== '') {
          values[field] = toStr(route[field])
        }
        sources[field] = nodeCode
      }
      const fallbackOverride = meta.overrides?.fallback_chain === undefined ? true : Boolean(meta.overrides?.fallback_chain)
      if (fallbackOverride) {
        values.fallback_chain = normalizeFallbackChain(route, meta)
        sources.fallback_chain = nodeCode
      }
    }
    return { values, sources, chain }
  }

  function listRouteTreeNodes() {
    const all = new Set()
    for (const r of featureRoutes) {
      const parts = r.feature_code.split('.')
      let cur = ''
      for (const p of parts) {
        cur = cur ? `${cur}.${p}` : p
        all.add(cur)
      }
    }
    const q = routeSearch.trim().toLowerCase()
    return Array.from(all)
      .sort()
      .filter((code) => (q ? code.toLowerCase().includes(q) : true))
      .map((code) => {
        const route = getRouteByCode(code)
        const meta = parseRouteMeta(route?.notes)
        const hasOverride = route ? Object.values(meta.overrides || {}).some(Boolean) || !route.feature_code.includes('.') : false
        return {
          code,
          label: code.split('.').pop() || code,
          depth: code.split('.').length - 1,
          has_route: Boolean(route),
          has_override: hasOverride,
          disabled: route ? !route.enabled : false,
        }
      })
  }

  function sanitizeFeatureCode(code) {
    return toStr(code).trim().replace(/\s+/g, '')
  }

  function selectOrCreateFeatureNode(code) {
    const clean = sanitizeFeatureCode(code)
    if (!clean) return
    routeNodeInput = clean
    selectFeatureNode(clean)
  }

  function selectFeatureNode(code) {
    selectedFeatureCode = code
    routeNodeInput = code
    const route = getRouteByCode(code)
    const meta = parseRouteMeta(route?.notes)
    const effective = computeEffectiveConfig(code)
    routeParentCode = getParentCode(code, route, meta)
    for (const field of ROUTE_FIELDS) {
      const ov = route ? (meta.overrides?.[field] === undefined ? true : Boolean(meta.overrides?.[field])) : false
      routeOverrides[field] = ov
      if (field === 'enabled') {
        routeValues.enabled = ov ? Boolean(route?.enabled) : Boolean(effective.values.enabled)
      } else if (field === 'notes') {
        routeValues.notes = ov ? toStr(meta.text) : toStr(effective.values.notes)
      } else {
        routeValues[field] = ov ? toStr(route?.[field]) : toStr(effective.values[field])
      }
    }
    const fallbackOv = route ? (meta.overrides?.fallback_chain === undefined ? true : Boolean(meta.overrides?.fallback_chain)) : false
    routeOverrides.fallback_chain = fallbackOv
    routeFallbackChain = fallbackOv
      ? normalizeFallbackChain(route, meta)
      : (Array.isArray(effective.values.fallback_chain) ? effective.values.fallback_chain : [])
    routeCustomJson = JSON.stringify(meta.custom || {}, null, 2)
  }

  function toggleRouteOverride(field, checked) {
    routeOverrides[field] = checked
    if (!selectedFeatureCode) return
    const effective = computeEffectiveConfig(selectedFeatureCode)
    if (!checked) {
      if (field === 'enabled') routeValues.enabled = Boolean(effective.values.enabled)
      else if (field === 'notes') routeValues.notes = toStr(effective.values.notes)
      else routeValues[field] = toStr(effective.values[field])
    }
  }

  function addFallbackItem() {
    routeFallbackChain = [...routeFallbackChain, { provider: '', model_code: '', on: ['any_error'], enabled: true }]
    routeOverrides.fallback_chain = true
  }

  function removeFallbackItem(idx) {
    routeFallbackChain = routeFallbackChain.filter((_, i) => i !== idx)
  }

  async function saveSelectedRouteConfig() {
    if (!selectedFeatureCode) {
      geminiError = 'Select a feature node first.'
      return
    }
    const effective = computeEffectiveConfig(selectedFeatureCode)
    let custom = {}
    try {
      custom = JSON.parse(routeCustomJson || '{}')
    } catch {
      geminiError = 'Custom JSON is invalid.'
      return
    }
    const fallbackChain = (routeFallbackChain || [])
      .map((x) => ({
        provider: toStr(x.provider).trim(),
        model_code: toStr(x.model_code).trim(),
        on: Array.isArray(x.on) ? x.on : [toStr(x.on || 'any_error')],
        enabled: x.enabled === false ? false : true,
      }))
      .filter((x) => x.provider && x.model_code)
    const firstFallback = routeOverrides.fallback_chain && fallbackChain.length > 0 ? fallbackChain[0] : null
    const payload = {
      feature_code: selectedFeatureCode,
      display_name: routeOverrides.display_name ? (routeValues.display_name || null) : (effective.values.display_name || null),
      provider: (routeOverrides.provider ? routeValues.provider : effective.values.provider) || 'gemini',
      model_code: (routeOverrides.model_code ? routeValues.model_code : effective.values.model_code) || '',
      key_alias: routeOverrides.key_alias ? (routeValues.key_alias || null) : (effective.values.key_alias || null),
      fallback_provider: firstFallback?.provider || null,
      fallback_model_code: firstFallback?.model_code || null,
      temperature: routeOverrides.temperature ? (routeValues.temperature === '' ? null : Number(routeValues.temperature)) : (effective.values.temperature === '' ? null : Number(effective.values.temperature)),
      max_output_tokens: routeOverrides.max_output_tokens ? (routeValues.max_output_tokens === '' ? null : Number(routeValues.max_output_tokens)) : (effective.values.max_output_tokens === '' ? null : Number(effective.values.max_output_tokens)),
      cost_budget_daily_usd: routeOverrides.cost_budget_daily_usd ? (routeValues.cost_budget_daily_usd === '' ? null : Number(routeValues.cost_budget_daily_usd)) : (effective.values.cost_budget_daily_usd === '' ? null : Number(effective.values.cost_budget_daily_usd)),
      enabled: routeOverrides.enabled ? Boolean(routeValues.enabled) : Boolean(effective.values.enabled),
      notes: JSON.stringify({
        text: routeOverrides.notes ? routeValues.notes : effective.values.notes,
        inherits_from: routeParentCode || null,
        overrides: routeOverrides,
        fallback_chain: routeOverrides.fallback_chain ? fallbackChain : [],
        custom,
      }),
    }
    if (!payload.model_code) {
      geminiError = 'Effective model_code is required.'
      return
    }
    const res = await fetch(apiUrl('/admin/llm/feature-routes'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(payload),
    })
    if (!res.ok) return
    await loadAdminData()
    selectFeatureNode(selectedFeatureCode)
  }

  async function clearSelectedRouteOverrides() {
    for (const key of Object.keys(routeOverrides)) routeOverrides[key] = false
    await saveSelectedRouteConfig()
  }

  function inferStrategy(provider, authMode) {
    if (provider === 'openai-codex') {
      return { provider_family: 'openai', mode: 'codex', auth_method: 'oauth_token' }
    }
    if (provider === 'gemini' && authMode === 'vertex_service_account') {
      return { provider_family: 'google', mode: 'vertex', auth_method: 'vertex_service_account' }
    }
    if (provider === 'gemini') {
      return { provider_family: 'google', mode: 'gemini', auth_method: 'api_key' }
    }
    if (provider === 'claude') {
      return { provider_family: 'anthropic', mode: 'claude', auth_method: 'api_key' }
    }
    if (provider === 'llama' || provider === 'lamma') {
      return { provider_family: 'meta', mode: 'llama', auth_method: 'api_key' }
    }
    return { provider_family: 'openai', mode: 'api', auth_method: 'api_key' }
  }

  function providerFromStrategy(strategy) {
    if (strategy.provider_family === 'openai' && strategy.mode === 'codex') {
      return strategy.auth_method === 'oauth_token' ? 'openai-codex' : 'gpt'
    }
    if (strategy.provider_family === 'openai' && strategy.mode === 'api') return 'gpt'
    if (strategy.provider_family === 'google') return 'gemini'
    if (strategy.provider_family === 'anthropic') return 'claude'
    if (strategy.provider_family === 'meta') return 'llama'
    return 'gemini'
  }

  function getModeOptions(family) {
    return STRATEGY_MODE_OPTIONS[family] ?? []
  }

  function getAuthOptions(mode) {
    return STRATEGY_AUTH_OPTIONS[mode] ?? [{ value: 'api_key', label: 'API Key' }]
  }

  function applyStrategyToKeyInput() {
    const nextProvider = providerFromStrategy(authStrategy)
    keyInput.provider = nextProvider
    keyInput.auth_mode = authStrategy.auth_method
    modelInput.provider = nextProvider
    featureInput.provider = nextProvider
    if (nextProvider === 'openai-codex') {
      if (!keyInput.transport || keyInput.transport === 'openai_responses') {
        keyInput.transport = 'chatgpt_codex'
      }
      if (!keyInput.base_url || keyInput.base_url === 'https://api.openai.com/v1') {
        keyInput.base_url = 'https://chatgpt.com/backend-api'
      }
    }
  }

  function onProviderFamilyChange() {
    const modes = getModeOptions(authStrategy.provider_family)
    authStrategy.mode = modes[0]?.value ?? 'api'
    const methods = getAuthOptions(authStrategy.mode)
    authStrategy.auth_method = methods[0]?.value ?? 'api_key'
    applyStrategyToKeyInput()
  }

  function onProviderModeChange() {
    const methods = getAuthOptions(authStrategy.mode)
    authStrategy.auth_method = methods[0]?.value ?? 'api_key'
    applyStrategyToKeyInput()
  }

  function onAuthMethodChange() {
    applyStrategyToKeyInput()
  }

  function listProfilesByCurrentProvider() {
    return providerKeys.filter((x) => x.provider === keyInput.provider)
  }

  function currentSavedProfile() {
    return providerKeys.find((x) => x.provider === keyInput.provider && x.key_alias === selectedSavedAlias) ?? null
  }

  function getConnectionBadge(profile) {
    if (!profile) return { label: 'Not connected', cls: 'warn' }
    if (!profile.enabled) return { label: 'Disabled', cls: 'warn' }
    if (!selectedSavedAlias) return { label: 'Saved', cls: 'warn' }
    if (geminiError) return { label: 'Validation failed', cls: 'warn' }
    if (geminiMessage) return { label: 'Connected', cls: 'ok' }
    return { label: 'Saved, unverified', cls: 'warn' }
  }

  function getPolicySummary() {
    const isCodexOAuth =
      (authStrategy.provider_family === 'openai' && authStrategy.mode === 'codex' && authStrategy.auth_method === 'oauth_token') ||
      (keyInput.provider === 'openai-codex' && keyInput.auth_mode === 'oauth_token')
    if (isCodexOAuth) {
      return {
        title: 'Policy source: ChatGPT Workspace',
        lines: ['RBAC: Workspace policy applies', 'Retention: Workspace retention applies', 'Billing: ChatGPT plan / workspace access'],
      }
    }
    return {
      title: 'Policy source: API Organization',
      lines: ['RBAC: App role policy applies', 'Retention: API data policy applies', 'Billing: Usage-based API billing'],
    }
  }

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
    if (keyInput.provider !== 'gemini') return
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
      modelCatalogCodes = geminiCatalog.map((x) => x.model_code)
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
    if (!['gemini', 'openai-codex'].includes(keyInput.provider)) {
      if (!silent) {
        geminiMessage = ''
        geminiError = `Model loading from saved key is not implemented for provider \`${keyInput.provider}\` yet.`
      }
      return
    }
    const aliases = listProfilesByCurrentProvider().map((x) => x.key_alias)
    const activeAlias = selectedSavedAlias || keyInput.key_alias?.trim() || aliases[0] || ''
    if (!activeAlias) {
      if (!silent) geminiError = `Choose saved ${keyInput.provider} key alias first.`
      return
    }
    selectedSavedAlias = activeAlias
    validatingGemini = true
    try {
      const path =
        keyInput.provider === 'openai-codex'
          ? '/admin/llm/openai-codex/models-from-saved-key'
          : '/admin/llm/gemini/models-from-saved-key'
      const res = await fetch(apiUrl(path), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify({ provider: keyInput.provider, key_alias: activeAlias }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        if (!silent) {
          geminiError = typeof data?.detail === 'string' ? data.detail : 'Failed to load models from saved key.'
        }
        return
      }
      if (keyInput.provider === 'openai-codex') {
        geminiCatalog = []
        modelCatalogCodes = data.models ?? []
      } else {
        geminiCatalog = data.models ?? []
        modelCatalogCodes = geminiCatalog.map((x) => x.model_code)
      }
      if (!silent) geminiMessage = data.message ?? `Loaded ${modelCatalogCodes.length} models.`
      if (!keyInput.default_model_code && modelCatalogCodes.length > 0) keyInput.default_model_code = modelCatalogCodes[0]
      modelInput.provider = keyInput.provider
      if (!modelInput.model_code && modelCatalogCodes.length > 0) modelInput.model_code = modelCatalogCodes[0]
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

  async function saveProviderKey(setActive = false) {
    geminiError = ''
    const payload = {
      ...keyInput,
      default_model_code: typeof keyInput.default_model_code === 'string' ? keyInput.default_model_code : String(keyInput.default_model_code ?? ''),
      is_primary: setActive ? true : keyInput.is_primary,
    }
    const res = await fetch(apiUrl('/admin/llm/provider-keys'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(payload),
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      geminiError = typeof data?.detail === 'string' ? data.detail : 'Failed to save provider key.'
      return
    }
    keyInput = {
      provider: keyInput.provider,
      key_alias: '',
      auth_mode: keyInput.provider === 'openai-codex' ? 'oauth_token' : 'vertex_service_account',
      api_key: '',
      service_account_json: '',
      project_id: '',
      location: 'us-central1',
      account_email: '',
      scopes_csv: '',
      transport: 'openai_responses',
      base_url: 'https://api.openai.com/v1',
      default_model_code: '',
      enabled: true,
      is_primary: false,
    }
    await loadAdminData()
  }

  function loadProviderKeyForEdit(profile) {
    if (!profile) return
    keyInput.provider = profile.provider
    keyInput.key_alias = profile.key_alias
    keyInput.auth_mode = profile.auth_mode
    keyInput.project_id = profile.project_id || ''
    keyInput.location = profile.location || 'us-central1'
    keyInput.account_email = profile.account_email || ''
    keyInput.transport = profile.transport || keyInput.transport
    keyInput.default_model_code = profile.default_model_code || ''
    keyInput.enabled = profile.enabled
    keyInput.is_primary = profile.is_primary
    keyInput.api_key = ''
    keyInput.service_account_json = ''
    selectedSavedAlias = profile.key_alias
    authStrategy = inferStrategy(profile.provider, profile.auth_mode)
    geminiMessage = 'Profile loaded for edit. Secret values are hidden; enter a new key/token only if rotating.'
  }

  async function deleteProviderKey(profile) {
    if (!profile) return
    const res = await fetch(
      apiUrl(`/admin/llm/provider-keys/${encodeURIComponent(profile.provider)}/${encodeURIComponent(profile.key_alias)}`),
      {
        method: 'DELETE',
        headers: authHeaders(),
      },
    )
    if (!res.ok) return
    if (selectedSavedAlias === profile.key_alias && keyInput.provider === profile.provider) {
      selectedSavedAlias = ''
    }
    await loadAdminData()
  }

  async function patchProviderKeyMeta(profile) {
    if (!profile) return
    const payload = {
      new_key_alias: keyInput.key_alias || profile.key_alias,
      enabled: keyInput.enabled,
      is_primary: keyInput.is_primary,
      default_model_code: keyInput.default_model_code || null,
      project_id: keyInput.project_id || null,
      location: keyInput.location || null,
      account_email: keyInput.account_email || null,
      scopes_csv: keyInput.scopes_csv || null,
      transport: keyInput.transport || null,
      base_url: keyInput.base_url || null,
    }
    const res = await fetch(
      apiUrl(`/admin/llm/provider-keys/${encodeURIComponent(profile.provider)}/${encodeURIComponent(profile.key_alias)}`),
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify(payload),
      },
    )
    const data = await res.json().catch(() => ({}))
    if (!res.ok) {
      geminiError = typeof data?.detail === 'string' ? data.detail : 'Failed to update profile metadata.'
      return
    }
    selectedSavedAlias = payload.new_key_alias
    await loadAdminData()
  }

  async function testSavedProfile(profile) {
    if (!profile) return
    keyInput.provider = profile.provider
    selectedSavedAlias = profile.key_alias
    await loadGeminiFromSavedKey()
  }

  async function testProviderConnection() {
    if (keyInput.provider === 'gemini') {
      await validateGeminiKey()
      return
    }
    if (keyInput.provider === 'openai-codex') {
      await loadGeminiFromSavedKey()
      return
    }
    geminiMessage = ''
    geminiError = `Test endpoint is not implemented for provider \`${keyInput.provider}\` yet. Save first and validate during runtime request.`
  }

  function canLoadModelsFromSavedKey() {
    return ['gemini', 'openai-codex'].includes(keyInput.provider)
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
    modelInput.provider = keyInput.provider
    modelInput.model_code = modelCode
    featureInput.model_code = modelCode
    if (selectedFeatureCode) {
      routeOverrides.model_code = true
      routeValues.model_code = modelCode
      if (!routeOverrides.provider) {
        routeOverrides.provider = true
        routeValues.provider = keyInput.provider
      }
    }
  }

  function formatPrice(value, source) {
    if (value === null || value === undefined) {
      return source === 'unknown' ? 'N/A' : '-'
    }
    return String(value)
  }

  async function startCodexOAuthFlow(openPopup) {
    try {
      const startRes = await fetch(apiUrl('/admin/llm/openai-codex/oauth/start'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify({
          key_alias: keyInput.key_alias.trim(),
          account_email: keyInput.account_email || null,
          scopes_csv: keyInput.scopes_csv || null,
          transport: keyInput.transport || 'chatgpt_codex',
          base_url: keyInput.base_url || 'https://api.openai.com/v1',
          is_primary: keyInput.is_primary,
        }),
      })
      const startData = await startRes.json().catch(() => ({}))
      if (!startRes.ok) {
        const msg = typeof startData?.detail === 'string' ? startData.detail : 'OAuth start failed.'
        setCodexDebug({ last_result: 'start_failed', last_error: msg })
        geminiError = msg
        return ''
      }
      const loginUrl = startData.authorize_url
      codexFlowId = startData.flow_id
      persistCodexFlowId(codexFlowId)
      setCodexDebug({ last_result: 'start_ok', last_url: loginUrl })
      if (openPopup) {
        const popup = window.open(loginUrl, '_blank', 'noopener,noreferrer,width=640,height=800')
        if (!popup) {
          setCodexDebug({ popup_blocked: true, last_result: 'popup_blocked' })
          geminiError = 'Popup was blocked. Click "Open OAuth URL in new tab (debug)" and complete login there.'
        } else {
          popup.focus()
          setCodexDebug({ last_result: 'popup_opened' })
        }
      }
      startCodexFlowPolling(codexFlowId)
      return codexFlowId
    } catch (err) {
      const errMsg = err?.message || String(err)
      setCodexDebug({ last_result: 'exception', last_error: errMsg })
      geminiError = `Codex OAuth open failed: ${errMsg}`
      return ''
    }
  }

  async function openCodexLogin() {
    geminiError = ''
    geminiMessage = ''
    setCodexDebug({
      click_count: (codexDebug.click_count || 0) + 1,
      last_clicked_at: new Date().toISOString(),
      last_error: '',
      popup_blocked: false,
      last_result: 'click_received',
    })
    if (!keyInput.key_alias.trim()) {
      setCodexDebug({ last_result: 'alias_missing' })
      geminiError = 'Set profile alias before OAuth connect.'
      return
    }
    codexManualInput = ''
    setCodexDebug({ last_result: 'start_request' })
    await startCodexOAuthFlow(true)
  }

  onMount(async () => {
    if (typeof window !== 'undefined') {
      const tabParam = new URLSearchParams(window.location.search).get('tab')
      if (tabParam && ADMIN_TABS.includes(tabParam)) {
        adminTab = tabParam
      }
    }
    if (token && me?.role === 'admin') {
      loadedForToken = token
      await loadAdminData()
    }
    try {
      const savedFlowId = localStorage.getItem(CODEX_FLOW_STORAGE_KEY) || ''
      if (savedFlowId) {
        codexFlowId = savedFlowId
        setCodexDebug({ last_result: 'resumed_polling_after_reload' })
        startCodexFlowPolling(savedFlowId)
      }
    } catch {
      // ignore
    }
  })

  onMount(() => {
    const onPopState = () => {
      const tabParam = new URLSearchParams(window.location.search).get('tab')
      if (tabParam && ADMIN_TABS.includes(tabParam)) {
        adminTab = tabParam
      } else {
        adminTab = 'users'
      }
    }
    window.addEventListener('popstate', onPopState)
    return () => {
      stopCodexPolling()
      window.removeEventListener('popstate', onPopState)
    }
  })

  $: if (token && me?.role === 'admin' && loadedForToken !== token) {
    loadedForToken = token
    loadAdminData()
  }

  $: {
    const aliases = listProfilesByCurrentProvider().map((x) => x.key_alias)
    if (!selectedSavedAlias && aliases.length > 0) {
      selectedSavedAlias = aliases[0]
    }
    if (selectedSavedAlias && !aliases.includes(selectedSavedAlias)) {
      selectedSavedAlias = aliases[0] ?? ''
    }
  }

  $: if (lastProvider !== keyInput.provider) {
    lastProvider = keyInput.provider
    authStrategy = inferStrategy(keyInput.provider, keyInput.auth_mode)
    loadedCatalogAlias = ''
    modelCatalogCodes = []
    geminiCatalog = []
    modelInput.provider = keyInput.provider
    modelInput.model_code = ''
  }

  $: if (
    token &&
    me?.role === 'admin' &&
    selectedSavedAlias &&
    loadedCatalogAlias !== `${keyInput.provider}:${selectedSavedAlias}` &&
    !validatingGemini
  ) {
    loadedCatalogAlias = `${keyInput.provider}:${selectedSavedAlias}`
    loadGeminiFromSavedKey(true)
  }

  $: {
    if (typeof keyInput.default_model_code !== 'string') {
      keyInput.default_model_code = String(keyInput.default_model_code ?? '')
    }
  }

  $: if (typeof window !== 'undefined' && ADMIN_TABS.includes(adminTab)) {
    const params = new URLSearchParams(window.location.search)
    if (params.get('tab') !== adminTab) {
      params.set('tab', adminTab)
      const query = params.toString()
      const next = `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash || ''}`
      window.history.replaceState({}, '', next)
    }
  }

  $: {
    if (!featureRoutes || featureRoutes.length === 0) {
      selectedFeatureCode = ''
    } else {
      const exists = selectedFeatureCode && listRouteTreeNodes().some((n) => n.code === selectedFeatureCode)
      const editingUnsaved = selectedFeatureCode && sanitizeFeatureCode(selectedFeatureCode) === sanitizeFeatureCode(routeNodeInput) && !exists
      if (!editingUnsaved && !exists) {
        const firstRoute = [...featureRoutes].sort((a, b) => a.feature_code.localeCompare(b.feature_code))[0]
        if (firstRoute?.feature_code) {
          selectFeatureNode(firstRoute.feature_code)
          routeNodeInput = firstRoute.feature_code
        }
      }
    }
  }

</script>

<div class="workspace-page" style="overflow-y:auto;overflow-x:hidden;">
  <div class="workspace-window" style="grid-template-columns:1fr;overflow-x:hidden;">
    <main class="workspace-main" style="overflow:auto;overflow-x:hidden;">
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
        <div class="admin-tabbar">
          <button class={`admin-tab focusable ${adminTab === 'users' ? 'is-active' : ''}`} type="button" on:click={() => (adminTab = 'users')}>
            Users
          </button>
          <button class={`admin-tab focusable ${adminTab === 'llm-auth' ? 'is-active' : ''}`} type="button" on:click={() => (adminTab = 'llm-auth')}>
            LLM Auth
          </button>
          <button class={`admin-tab focusable ${adminTab === 'routing' ? 'is-active' : ''}`} type="button" on:click={() => (adminTab = 'routing')}>
            Feature Routing
          </button>
        </div>
        <section class="workspace-content" style="grid-template-columns:minmax(0,1fr);min-height:auto;overflow:auto;overflow-x:hidden;align-content:start;">
          <section class="pane" style={`padding:14px;min-width:0;display:${adminTab === 'users' ? 'block' : 'none'};`}>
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

          <section class="pane" style={`padding:14px;min-width:0;display:${adminTab === 'users' ? 'none' : 'block'};`}>
            {#if adminTab === 'llm-auth'}
            <h3 style="margin:0 0 10px;">LLM Authentication Strategy</h3>
            <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-bottom:8px;">
              <select class="field" bind:value={authStrategy.provider_family} on:change={onProviderFamilyChange}>
                {#each STRATEGY_PROVIDER_OPTIONS as item}
                  <option value={item.value}>{item.label}</option>
                {/each}
              </select>
              <select class="field" bind:value={authStrategy.mode} on:change={onProviderModeChange}>
                {#each getModeOptions(authStrategy.provider_family) as mode}
                  <option value={mode.value}>{mode.label}</option>
                {/each}
              </select>
              <select class="field" bind:value={authStrategy.auth_method} on:change={onAuthMethodChange}>
                {#each getAuthOptions(authStrategy.mode) as auth}
                  <option value={auth.value}>{auth.label}</option>
                {/each}
              </select>
            </div>

            {#if authStrategy.provider_family === 'openai' && authStrategy.mode === 'codex'}
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
                <button
                  class={`ghost-btn focusable ${authStrategy.auth_method === 'oauth_token' ? 'active-provider' : ''}`}
                  type="button"
                  on:click={() => {
                    const already = authStrategy.auth_method === 'oauth_token'
                    authStrategy.auth_method = 'oauth_token'
                    onAuthMethodChange()
                    if (already) openCodexLogin()
                  }}
                >
                  ChatGPT OAuth
                </button>
                <button class={`ghost-btn focusable ${authStrategy.auth_method === 'api_key' ? 'active-provider' : ''}`} type="button" on:click={() => { authStrategy.auth_method = 'api_key'; onAuthMethodChange() }}>
                  API Key
                </button>
              </div>
              {#if authStrategy.auth_method === 'oauth_token'}
                <div style="display:flex;justify-content:flex-end;margin-top:-4px;margin-bottom:8px;">
                  <button class="ghost-btn focusable" type="button" on:click={openCodexLogin}>Connect OAuth</button>
                </div>
              {/if}
            {/if}

            <div style="display:grid;grid-template-columns:1fr auto;gap:8px;margin-bottom:8px;">
              <select class="field" bind:value={selectedSavedAlias}>
                {#if listProfilesByCurrentProvider().length === 0}
                  <option value="">No saved profile for {keyInput.provider}</option>
                {:else}
                  {#each listProfilesByCurrentProvider() as k}
                    <option value={k.key_alias}>{k.key_alias} ({k.auth_mode})</option>
                  {/each}
                {/if}
              </select>
              <button class="ghost-btn focusable" type="button" on:click={loadGeminiFromSavedKey} disabled={validatingGemini || !selectedSavedAlias || !canLoadModelsFromSavedKey()}>
                {validatingGemini ? 'Loading...' : 'Load Models (Saved Profile)'}
              </button>
            </div>

            <div style="display:grid;grid-template-columns:1fr auto;gap:8px;align-items:center;margin-bottom:10px;">
              <div class="admin-msg" style="margin:0;">
                <strong>{getPolicySummary().title}</strong><br />
                {getPolicySummary().lines.join(' / ')}
              </div>
              <span class={`totp-badge ${getConnectionBadge(currentSavedProfile()).cls}`}>{getConnectionBadge(currentSavedProfile()).label}</span>
            </div>

            {#if authStrategy.auth_method === 'oauth_token'}
              <div style="border:1px solid var(--border-soft);border-radius:16px;padding:10px;margin-bottom:8px;background:rgba(255,255,255,0.36);">
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px;">
                  <input class="field" placeholder="profile alias" bind:value={keyInput.key_alias} />
                  <input class="field" value={currentSavedProfile()?.account_email || keyInput.account_email || 'Not connected'} readonly />
                </div>
                <div style="display:flex;gap:8px;justify-content:flex-end;margin-bottom:8px;">
                  <button class="ghost-btn focusable" type="button" on:click={openCodexLogin}>Login with Codex (OAuth)</button>
                  <button class="ghost-btn focusable" type="button" on:click={loadGeminiFromSavedKey} disabled={!selectedSavedAlias || validatingGemini || !canLoadModelsFromSavedKey()}>Revalidate</button>
                </div>
                <div class="admin-msg" style="margin-bottom:8px;">
                  OAuth debug: clicks={codexDebug.click_count}, result={codexDebug.last_result || '-'}, blocked={codexDebug.popup_blocked ? 'yes' : 'no'}, at={codexDebug.last_clicked_at || '-'}
                  <br />
                  URL: <code>{codexDebug.last_url || CODEX_OAUTH_LOGIN_URL}</code>
                  {#if codexFlowId}
                    <br />
                    flow: <code>{codexFlowId}</code>
                  {/if}
                  {#if codexDebug.last_error}
                    <br />
                    error: {codexDebug.last_error}
                  {/if}
                </div>
                <a class="ghost-btn focusable" href={codexDebug.last_url || CODEX_OAUTH_LOGIN_URL} target="_blank" rel="noreferrer noopener" style="display:inline-flex;margin-bottom:8px;">
                  Open OAuth URL in new tab (debug)
                </a>
                <div style="display:grid;grid-template-columns:1fr auto;gap:8px;margin-bottom:8px;">
                  <input class="field" placeholder="Paste redirect URL or code (manual fallback)" bind:value={codexManualInput} />
                  <button class="ghost-btn focusable" type="button" on:click={submitCodexManualInput}>Submit</button>
                </div>
                <textarea class="field" rows="3" placeholder="Paste OAuth access token" bind:value={keyInput.api_key}></textarea>
                <details style="margin-top:8px;">
                  <summary style="cursor:pointer;color:var(--text-muted);">Advanced OAuth Settings</summary>
                  <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-top:8px;">
                    <input class="field" placeholder="account email (optional)" bind:value={keyInput.account_email} />
                    <input class="field" placeholder="scopes csv (optional)" bind:value={keyInput.scopes_csv} />
                    <input class="field" placeholder="transport (chatgpt_codex/openai_responses)" bind:value={keyInput.transport} />
                  </div>
                  <input class="field" style="margin-top:8px;" placeholder="base url (default https://api.openai.com/v1)" bind:value={keyInput.base_url} />
                </details>
              </div>
            {:else if authStrategy.provider_family === 'google' && authStrategy.auth_method === 'vertex_service_account'}
              <div style="border:1px solid var(--border-soft);border-radius:16px;padding:10px;margin-bottom:8px;background:rgba(255,255,255,0.36);">
                <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-bottom:8px;">
                  <input class="field" placeholder="key alias" bind:value={keyInput.key_alias} />
                  <input class="field" placeholder="project id (for Vertex)" bind:value={keyInput.project_id} />
                  <input class="field" placeholder="location (us-central1)" bind:value={keyInput.location} />
                </div>
                <textarea class="field" rows="4" placeholder="Paste Vertex service account JSON" bind:value={keyInput.service_account_json}></textarea>
              </div>
            {:else}
              <div style="border:1px solid var(--border-soft);border-radius:16px;padding:10px;margin-bottom:8px;background:rgba(255,255,255,0.36);">
                <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-bottom:8px;">
                  <input class="field" placeholder="key alias" bind:value={keyInput.key_alias} />
                  <input class="field" placeholder="default model" bind:value={keyInput.default_model_code} />
                  <input class="field" placeholder="base url (optional)" bind:value={keyInput.base_url} />
                </div>
                <input class="field" placeholder="api key" bind:value={keyInput.api_key} />
              </div>
            {/if}

            <div style="display:flex;gap:8px;justify-content:flex-end;margin-bottom:8px;">
              <button class="ghost-btn focusable" type="button" on:click={testProviderConnection} disabled={validatingGemini}>
                {validatingGemini ? 'Testing...' : 'Test Connection'}
              </button>
              <button class="ghost-btn focusable" type="button" on:click={() => patchProviderKeyMeta(currentSavedProfile())} disabled={!currentSavedProfile()}>
                Update Saved Profile
              </button>
              <button class="ghost-btn focusable" type="button" on:click={() => saveProviderKey(false)}>Save Configuration</button>
              <button class="btn-dark focusable" type="button" on:click={() => saveProviderKey(true)}>Save & Set Active</button>
            </div>
            <div style="display:flex;justify-content:flex-end;gap:8px;margin-bottom:8px;">
              <label class="user-chip" style="height:34px;gap:8px;">
                <input type="checkbox" bind:checked={keyInput.enabled} />
                enabled
              </label>
              <label class="user-chip" style="height:34px;gap:8px;">
                <input type="checkbox" bind:checked={keyInput.is_primary} />
                set active
              </label>
            </div>

            {#if geminiMessage}
              <div class="admin-msg">{geminiMessage}</div>
            {/if}
            <div class="admin-msg" style="margin-top:-4px;">
              Price `N/A` means not provided by API and not mapped yet. It does not mean free tier.
            </div>
            {#if geminiError}
              <div class="auth-error" style="margin-bottom:8px;">{geminiError}</div>
            {/if}
            {#if keyInput.provider === 'gemini' && geminiCatalog.length > 0}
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
            <div class="gemini-model-table-wrap" style="max-height:160px;margin-bottom:12px;overflow-x:hidden;">
              <table class="gemini-model-table admin-provider-table" style="table-layout:fixed;">
                <thead>
                  <tr>
                    <th>Alias</th>
                    <th>Provider</th>
                    <th>Auth</th>
                    <th>Account</th>
                    <th>Status</th>
                    <th>Updated</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {#each providerKeys as k}
                    <tr>
                      <td>{k.key_alias}</td>
                      <td>{k.provider}</td>
                      <td>{k.auth_mode}</td>
                      <td>{k.account_email || '-'}</td>
                      <td>{k.enabled ? (k.is_primary ? 'Active' : 'Saved') : 'Disabled'}</td>
                      <td>{k.updated_at || '-'}</td>
                      <td>
                        <div style="display:flex;gap:6px;justify-content:flex-end;">
                          <button class="icon-btn focusable" type="button" on:click={() => loadProviderKeyForEdit(k)} aria-label="edit key">✎</button>
                          <button class="icon-btn focusable" type="button" on:click={() => testSavedProfile(k)} aria-label="test key">✓</button>
                          <button class="icon-btn focusable" type="button" on:click={() => deleteProviderKey(k)} aria-label="delete key">×</button>
                        </div>
                      </td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>

            <div style="display:grid;grid-template-columns:0.8fr 1fr auto;gap:8px;margin-bottom:10px;">
              <select class="field" bind:value={modelInput.provider}><option>gemini</option><option>openai-codex</option><option>gpt</option><option>claude</option><option>llama</option><option>lamma</option></select>
              {#if modelCatalogCodes.length > 0}
                <select class="field" bind:value={modelInput.model_code}>
                  <option value="" disabled>Select model from loaded catalog</option>
                  {#each modelCatalogCodes as code}
                    <option value={code}>{code}</option>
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
            {/if}

            {#if adminTab === 'routing'}
            <h4 style="margin:14px 0 8px;">Feature Model Routing</h4>
            <div style="display:grid;grid-template-columns:1fr auto auto;gap:8px;margin-bottom:8px;">
              <input
                class="field"
                placeholder="feature code (e.g. agent.search.rewrite)"
                bind:value={routeNodeInput}
              />
              <button class="ghost-btn focusable" type="button" on:click={() => selectOrCreateFeatureNode(routeNodeInput)}>Select/Create</button>
              <button class="ghost-btn focusable" type="button" on:click={resetFeatureRoutes}>Reset Defaults</button>
            </div>
            <div style="display:grid;grid-template-columns:minmax(0,0.42fr) minmax(0,0.58fr);gap:10px;">
              <section style="border:1px solid var(--border-soft);border-radius:16px;padding:10px;min-width:0;background:rgba(255,255,255,0.36);">
                <div style="font-weight:700;margin-bottom:8px;">Route Tree</div>
                <input class="field" placeholder="search route" bind:value={routeSearch} style="margin-bottom:8px;" />
                <div class="queue-list" style="max-height:360px;">
                  {#each listRouteTreeNodes() as node}
                    <button
                      class={`ghost-btn focusable ${selectedFeatureCode === node.code ? 'active-provider' : ''}`}
                      type="button"
                      style={`width:100%;justify-content:flex-start;padding-left:${10 + node.depth * 14}px;display:flex;gap:8px;align-items:center;`}
                      on:click={() => selectFeatureNode(node.code)}
                    >
                      <span style={`width:8px;height:8px;border-radius:999px;display:inline-block;background:${node.disabled ? '#b45309' : (node.has_override ? '#1f3b8f' : '#9ca3af')};`}></span>
                      <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%;">{node.code}</span>
                    </button>
                  {/each}
                </div>
              </section>

              <section style="border:1px solid var(--border-soft);border-radius:16px;padding:10px;min-width:0;background:rgba(255,255,255,0.36);">
                {#if selectedFeatureCode}
                  {@const effective = computeEffectiveConfig(selectedFeatureCode)}
                  <div style="display:grid;grid-template-columns:1fr auto auto;gap:8px;align-items:center;margin-bottom:8px;">
                    <input class="field" value={selectedFeatureCode} readonly />
                    <input class="field" placeholder="inherits from (optional)" bind:value={routeParentCode} />
                    <button class="icon-btn focusable" type="button" aria-label="delete route" on:click={() => deleteFeatureRoute(selectedFeatureCode)}>×</button>
                  </div>

                  <div class="admin-msg" style="margin-bottom:8px;">
                    Chain: {effective.chain.join(' -> ')}
                  </div>

                  <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
                    <label class="user-chip" style="justify-content:space-between;height:40px;">
                      display_name
                      <input type="checkbox" checked={routeOverrides.display_name} on:change={(e) => toggleRouteOverride('display_name', e.currentTarget.checked)} />
                    </label>
                    <input class="field" bind:value={routeValues.display_name} disabled={!routeOverrides.display_name} placeholder={`source: ${effective.sources.display_name || 'default'}`} />

                    <label class="user-chip" style="justify-content:space-between;height:40px;">
                      provider
                      <input type="checkbox" checked={routeOverrides.provider} on:change={(e) => toggleRouteOverride('provider', e.currentTarget.checked)} />
                    </label>
                    <select class="field" bind:value={routeValues.provider} disabled={!routeOverrides.provider}>
                      <option>gemini</option><option>openai-codex</option><option>gpt</option><option>claude</option><option>llama</option><option>lamma</option>
                    </select>

                    <label class="user-chip" style="justify-content:space-between;height:40px;">
                      model_code
                      <input type="checkbox" checked={routeOverrides.model_code} on:change={(e) => toggleRouteOverride('model_code', e.currentTarget.checked)} />
                    </label>
                    {#if modelCatalogCodes.length > 0}
                      <select class="field" bind:value={routeValues.model_code} disabled={!routeOverrides.model_code}>
                        <option value="" disabled>Select model from loaded catalog</option>
                        {#each modelCatalogCodes as code}
                          <option value={code}>{code}</option>
                        {/each}
                      </select>
                    {:else}
                      <input class="field" bind:value={routeValues.model_code} disabled={!routeOverrides.model_code} placeholder={`source: ${effective.sources.model_code || 'default'}`} />
                    {/if}

                    <label class="user-chip" style="justify-content:space-between;height:40px;">
                      key_alias
                      <input type="checkbox" checked={routeOverrides.key_alias} on:change={(e) => toggleRouteOverride('key_alias', e.currentTarget.checked)} />
                    </label>
                    <input class="field" bind:value={routeValues.key_alias} disabled={!routeOverrides.key_alias} placeholder={`source: ${effective.sources.key_alias || 'default'}`} />

                    <label class="user-chip" style="justify-content:space-between;height:40px;">
                      temperature
                      <input type="checkbox" checked={routeOverrides.temperature} on:change={(e) => toggleRouteOverride('temperature', e.currentTarget.checked)} />
                    </label>
                    <input class="field" type="number" step="0.1" bind:value={routeValues.temperature} disabled={!routeOverrides.temperature} />

                    <label class="user-chip" style="justify-content:space-between;height:40px;">
                      max_output_tokens
                      <input type="checkbox" checked={routeOverrides.max_output_tokens} on:change={(e) => toggleRouteOverride('max_output_tokens', e.currentTarget.checked)} />
                    </label>
                    <input class="field" type="number" step="1" bind:value={routeValues.max_output_tokens} disabled={!routeOverrides.max_output_tokens} />

                    <label class="user-chip" style="justify-content:space-between;height:40px;">
                      daily_budget_usd
                      <input type="checkbox" checked={routeOverrides.cost_budget_daily_usd} on:change={(e) => toggleRouteOverride('cost_budget_daily_usd', e.currentTarget.checked)} />
                    </label>
                    <input class="field" type="number" step="0.01" bind:value={routeValues.cost_budget_daily_usd} disabled={!routeOverrides.cost_budget_daily_usd} />

                    <label class="user-chip" style="justify-content:space-between;height:40px;">
                      enabled
                      <input type="checkbox" checked={routeOverrides.enabled} on:change={(e) => toggleRouteOverride('enabled', e.currentTarget.checked)} />
                    </label>
                    <label class="user-chip" style="justify-content:center;height:40px;gap:8px;">
                      <input type="checkbox" bind:checked={routeValues.enabled} disabled={!routeOverrides.enabled} />
                      enabled
                    </label>
                  </div>

                  <div style="margin-top:8px;display:grid;grid-template-columns:1fr auto;gap:8px;align-items:center;">
                    <label class="user-chip" style="justify-content:space-between;height:40px;">
                      notes
                      <input type="checkbox" checked={routeOverrides.notes} on:change={(e) => toggleRouteOverride('notes', e.currentTarget.checked)} />
                    </label>
                    <span class="admin-msg" style="margin:0;">source: {effective.sources.notes || 'default'}</span>
                  </div>
                  <textarea class="field" rows="2" bind:value={routeValues.notes} disabled={!routeOverrides.notes} style="margin-top:6px;"></textarea>

                  <div style="margin-top:8px;border:1px solid var(--border-soft);border-radius:12px;padding:8px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;">
                      <label class="user-chip" style="justify-content:space-between;height:36px;min-width:180px;">
                        fallback_chain
                        <input type="checkbox" checked={routeOverrides.fallback_chain} on:change={(e) => toggleRouteOverride('fallback_chain', e.currentTarget.checked)} />
                      </label>
                      <button class="ghost-btn focusable" type="button" on:click={addFallbackItem} disabled={!routeOverrides.fallback_chain}>Add Fallback</button>
                    </div>
                    <div class="queue-list" style="max-height:140px;">
                      {#each routeFallbackChain as item, idx}
                        <div class="queue-item" style="grid-template-columns:0.8fr 1fr 1fr auto;">
                          <input class="field" placeholder="provider" bind:value={item.provider} disabled={!routeOverrides.fallback_chain} />
                          <input class="field" placeholder="model_code" bind:value={item.model_code} disabled={!routeOverrides.fallback_chain} />
                          <input
                            class="field"
                            placeholder="on (csv, e.g. timeout,rate_limit)"
                            value={Array.isArray(item.on) ? item.on.join(',') : ''}
                            on:input={(e) => {
                              routeFallbackChain[idx].on = e.currentTarget.value.split(',').map((v) => v.trim()).filter(Boolean)
                              routeFallbackChain = [...routeFallbackChain]
                            }}
                            disabled={!routeOverrides.fallback_chain}
                          />
                          <button class="icon-btn focusable" type="button" on:click={() => removeFallbackItem(idx)} disabled={!routeOverrides.fallback_chain}>×</button>
                        </div>
                      {/each}
                    </div>
                  </div>

                  <details style="margin-top:8px;">
                    <summary style="cursor:pointer;color:var(--text-muted);">Custom JSON</summary>
                    <textarea class="field" rows="4" bind:value={routeCustomJson} style="margin-top:8px;"></textarea>
                  </details>

                  <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:10px;">
                    <button class="ghost-btn focusable" type="button" on:click={clearSelectedRouteOverrides}>Clear Overrides</button>
                    <button class="btn-dark focusable" type="button" on:click={saveSelectedRouteConfig}>Save Route Config</button>
                  </div>
                {:else}
                  <div class="admin-msg">No route found. Create/select a feature code first.</div>
                {/if}
              </section>
            </div>
            {/if}
          </section>
        </section>
      {/if}
    </main>
  </div>
</div>
