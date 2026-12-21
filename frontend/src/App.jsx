import { useRef, useCallback, useEffect, useState } from 'react'
import {
  Activity,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  BookOpenCheck,
  Check,
  ChevronDown,
  CircleHelp,
  History,
  Home,
  Sun,
  Moon,
  Database,
  FileCheck2,
  Gauge,
  Layers3,
  LoaderCircle,
  Menu,
  Network,
  Orbit,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  WandSparkles,
  X,
  Zap,
} from 'lucide-react'
import './App.css'
import './Workspace.css'

const navigation = [
  { id: 'dashboard', label: 'Dashboard', icon: Layers3 },
  { id: 'generator', label: 'Question Generator', icon: WandSparkles },
  { id: 'reliability', label: 'Reliability Verification', icon: ShieldCheck },
  { id: 'history', label: 'Generation history', icon: History },
  { id: 'health', label: 'System Health', icon: Activity },
]

const serviceLabels = {
  checking: 'Checking',
  available: 'Available',
  unavailable: 'Unavailable',
  unknown: 'Not verified',
}

async function fetchJson(url, options) {
  let response
  try {
    response = await fetch(url, options)
  } catch {
    throw new Error('Could not reach the API. Check that the backend is running.')
  }

  const body = await response.text()
  if (!body.trim()) {
    throw new Error('The server returned an empty response.')
  }

  let payload
  try {
    payload = JSON.parse(body)
  } catch {
    throw new Error(response.ok ? 'The server returned an invalid response.' : `The API returned HTTP ${response.status}. Check the server logs.`)
  }

  if (!response.ok) {
    const detail = payload?.detail
    const message = Array.isArray(detail)
      ? detail.map(item => item.msg).join(' ')
      : typeof detail === 'string'
      ? detail
      : `The API returned HTTP ${response.status}.`
    const error = new Error(message)
    error.status = response.status
    error.payload = payload
    throw error
  }

  if (response.headers.has('X-Reviewer')) {
    payload.reviewModel = response.headers.get('X-Reviewer')
    payload.secondModel = response.headers.get('X-Review-Mode') === 'second'
  }
  return payload
}

function serviceState(value) {
  if (value === 'ready' || value === 'available' || value === 'healthy') {
    return 'available'
  }
  if (value === 'unavailable') {
    return 'unavailable'
  }
  return 'unknown'
}

async function fetchSystemHealth() {
  const [healthResult, readinessResult] = await Promise.all([
    fetchJson('/api/v1/health', { signal: AbortSignal.timeout(12000) })
      .then((data) => ({ ok: true, data }))
      .catch((error) => ({ ok: false, error })),
    fetchJson('/api/v1/ready', { signal: AbortSignal.timeout(12000) })
      .then((data) => ({ ok: true, data }))
      .catch((error) => ({ ok: false, error })),
  ])

  const readiness = readinessResult.ok
    ? readinessResult.data
    : readinessResult.error.payload?.detail
  const dependencies = readiness?.dependencies
  const states = {
    api: healthResult.ok && healthResult.data?.status === 'healthy'
      ? 'available'
      : 'unavailable',
    postgres: serviceState(dependencies?.postgres),
    ollama: serviceState(dependencies?.ollama),
    model: serviceState(dependencies?.model),
  }

  const failures = []
  if (!healthResult.ok) failures.push(healthResult.error.message)
  if (!readinessResult.ok && !dependencies) {
    failures.push(readinessResult.error.message)
  }

  return { services: states, message: failures.join(' ') }
}

function StatusIndicator({ state = 'unknown', compact = false }) {
  return (
    <span className={`status-indicator ${state}${compact ? ' compact' : ''}`}>
      <span className="status-dot" />
      {serviceLabels[state] ?? serviceLabels.unknown}
    </span>
  )
}

function ServiceCard({ icon: Icon, label, detail, state }) {
  return (
    <article className="service-card">
      <div className="service-card-top">
        <span className="service-icon"><Icon size={18} /></span>
        <StatusIndicator state={state} compact />
      </div>
      <div>
        <p className="eyebrow">{label}</p>
        <p className="service-detail">{detail}</p>
      </div>
    </article>
  )
}

function EmptyState({ icon: Icon, title, description }) {
  return (
    <div className="empty-state">
      <span className="empty-icon"><Icon size={20} /></span>
      <strong>{title}</strong>
      <p>{description}</p>
    </div>
  )
}

function ResultList({ title, icon: Icon, items, tone }) {
  return (
    <section className={`result-list ${tone}`}>
      <div className="result-list-heading">
        <span className="result-list-icon"><Icon size={17} /></span>
        <h3>{title}</h3>
        <span className="count-pill">{items.length}</span>
      </div>
      {items.length > 0 ? (
        <ul>
          {items.map((item, index) => (
            <li key={`${item.text}-${index}`}>
              <p>{item.text}</p>
              <span>{item.reason}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="list-empty">No entries returned by the analysis.</p>
      )}
    </section>
  )
}

function route() {
  return navigation.find(item => '#' + item.id === window.location.hash)?.id ?? 'dashboard'
}

function inputIssue(value, minimum, maximum, label) {
  const trimmed = value.trim()
  if (value.includes('\0')) return 'Remove null characters from the pasted text.'
  const size = [...trimmed].length
  if (minimum === 1 && !size) return 'Enter an answer to verify.'
  if (size < minimum) return label + ' needs at least ' + minimum + ' characters.'
  if (size > maximum) return label + ' exceeds ' + maximum + ' characters.'
  if (size && !/[\p{L}\p{N}]/u.test(trimmed)) return label + ' needs a letter or number.'
  return ''
}

function useAnalysis(url, setTask) {
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [seconds, setSeconds] = useState(0)
  const [progress, setProgress] = useState(null)
  const pending = useRef(null)
  const [cancelling, setCancelling] = useState(false)
  const [notice, setNotice] = useState('')

  useEffect(() => {
    function leave() {
      const job = pending.current
      if (job) {
        fetch('/api/v1/cancel', { method: 'POST', headers: job.headers, keepalive: true }).catch(() => {})
        job.controller.abort()
      }
    }
    window.addEventListener('pagehide', leave)
    return () => {
      window.removeEventListener('pagehide', leave)
      leave()
    }
  }, [])

  async function stop() {
    const job = pending.current
    if (!job || job.stopping) return
    job.stopping = true
    setCancelling(true)
    setNotice('')
    try {
      for (let attempt = 0; attempt < 3 && pending.current === job; attempt++) {
        const response = await fetch('/api/v1/cancel', {
          method: 'POST', headers: job.headers, signal: AbortSignal.timeout(4000),
        })
        if (response.ok) return // The original request confirms termination.
        if (response.status !== 404) break
        await new Promise(resolve => setTimeout(resolve, 250))
      }
    } catch {
      // Keep listening to the original request if cancellation could not be delivered.
    }
    if (pending.current === job) {
      job.stopping = false
      setCancelling(false)
      setNotice('Cancellation was not confirmed. Still waiting for the result.')
    }
  }

  function clear() {
    setResult(null)
    setNotice('')
    setError('')
  }

  async function run(body) {
    if (pending.current) return
    const controller = new AbortController()
    const id = Array.from(crypto.getRandomValues(new Uint8Array(16)),
      byte => byte.toString(16).padStart(2, '0')).join('')
    const headers = { 'X-Job-ID': id }
    pending.current = { controller, headers, stopping: false }
    setProgress(null)
    let polling = false
    const poll = url === '/generate' && setInterval(async () => {
      if (polling) return
      polling = true
      try {
        const state = await fetchJson('/api/v1/progress', { headers, signal: AbortSignal.timeout(5000) })
        if (pending.current?.headers === headers && state.total) setProgress(state)
      } catch { /* Progress is optional when the connection is slow. */ }
      finally { polling = false }
    }, 1500)
    const start = Date.now()
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - start) / 1000)), 1000)
    setTask(url === '/generate' ? 'generator' : 'reliability')
    const minutes = Math.max(10, Math.ceil((body.num_variations || 1) / 5) * 10)
    const deadline = setTimeout(stop, minutes * 60000)
    const hardLimit = setTimeout(() => controller.abort(), minutes * 60000 + 15000)
    clear()
    setSeconds(0)
    setIsLoading(true)
    try {
      const data = await fetchJson(url, {
        method: 'POST',
        signal: controller.signal,
        headers: { ...headers, 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!data || (url === '/generate' ? (
        !Array.isArray(data.variations) || data.variations.length !== body.num_variations ||
        data.accepted_variation_count !== body.num_variations || data.saved_variations !== body.num_variations
      ) : !Number.isFinite(data.reliability_score))) {
        throw new Error('The response was incomplete. Please try again.')
      }
      setNotice('')
      setResult(url === '/generate' ? { ...data, sourceNotes: body.reference_text } : data)
    } catch (err) {
      if (err.status === 409 && err.message === 'Request cancelled.') {
        setNotice('Cancelled. Your draft is still here.')
      } else if (controller.signal.aborted) {
        setNotice('')
        setError('Connection closed before completion. Check the result before retrying.')
      } else {
        setNotice('')
        setError(err.status === 429 ? 'The model is busy. Wait for the current task to finish, then retry.' : err.message)
      }
    } finally {
      if (poll) clearInterval(poll)
      clearInterval(timer)
      clearTimeout(deadline)
      clearTimeout(hardLimit)
      setCancelling(false)
      setTask(null)
      pending.current = null
      setIsLoading(false)
    }
  }

  const panel = useRef(null)
  useEffect(() => {
    const target = panel.current
    if (!result || !target?.getClientRects().length) return
    const top = target.getBoundingClientRect().top
    if (top < 75 || top > window.innerHeight * 0.55) {
      target.scrollIntoView({ block: 'start', behavior: 'instant' })
    }
  }, [result])

  return { progress, panel, run, clear, isLoading, error, result, seconds, stop, cancelling, notice }
}

function WaitControls({ seconds, stop, cancelling, progress }) {
  return <div className="wait-controls">
    {progress && <strong role="status">{progress.stage} · {progress.passed} of {progress.total} passed</strong>}
    <span>{Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')} elapsed · You can switch sections.</span>
    <button type="button" disabled={cancelling} onClick={stop}>{cancelling ? 'Cancelling…' : 'Cancel request'}</button>
  </div>
}

function App() {
  const [theme, setTheme] = useState(() => { try { return window.localStorage.getItem('ui-theme') === 'dark' ? 'dark' : 'light' } catch { return 'light' } })
  useEffect(() => { try { window.localStorage.setItem('ui-theme', theme) } catch { /* storage may be unavailable */ } }, [theme])
  const [task, setTask] = useState(null)
  const [selected, setSelected] = useState(null)
  const review = useAnalysis('/api/v1/verify?blind=true', setTask)
  function check(item, source) {
    if (task) return
    setSelected({ item, source })
    review.run({ question: item.question, generated_answer: item.answer_key, reference_text: source })
  }
  const [activePage, setActivePage] = useState(route)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [healthMessage, setHealthMessage] = useState('')
  const [services, setServices] = useState({
    api: 'checking',
    postgres: 'checking',
    ollama: 'checking',
    model: 'checking',
  })

  const checking = useRef(false)
  const refreshHealth = useCallback(async () => {
    if (checking.current) return
    checking.current = true
    setIsRefreshing(true)
    setHealthMessage('')
    try {
      const health = await fetchSystemHealth()
      setServices(health.services)
      setHealthMessage(health.message)
    } finally {
      checking.current = false
      setIsRefreshing(false)
    }
  }, [])

  useEffect(() => { refreshHealth() }, [refreshHealth])

  useEffect(() => {
    function sync() {
      setActivePage(route())
      setMobileMenuOpen(false)
    }
    window.addEventListener('hashchange', sync)
    return () => window.removeEventListener('hashchange', sync)
  }, [])

  useEffect(() => {
    const previous = window.history.scrollRestoration
    window.history.scrollRestoration = 'manual'
    return () => { window.history.scrollRestoration = previous }
  }, [])

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
    document.querySelector('main')?.focus({ preventScroll: true })
  }, [activePage])

  useEffect(() => {
    if (!mobileMenuOpen) return
    const trigger = document.querySelector('.mobile-menu-button')
    const screen = window.matchMedia('(max-width: 900px)')
    function close() { setMobileMenuOpen(false) }
    function escape(event) { if (event.key === 'Escape') close() }
    document.querySelector('.sidebar .active')?.focus()
    window.addEventListener('keydown', escape)
    screen.addEventListener('change', close)
    return () => {
      window.removeEventListener('keydown', escape)
      screen.removeEventListener('change', close)
      trigger?.focus({ preventScroll: true })
    }
  }, [mobileMenuOpen])

  const navigate = (page) => {
    window.location.hash = page
    setActivePage(page)
    setMobileMenuOpen(false)
  }

  const activeNavigation = navigation.find((item) => item.id === activePage)
  const pageTitle = activeNavigation?.label ?? 'Dashboard'

  return (
    <div className="app-shell min-h-screen bg-[#070b14] text-slate-100" data-theme={theme}>
      <aside className={`sidebar${mobileMenuOpen ? ' open' : ''}`}>
        <a
          className="brand-lockup"
          aria-label="VOID WALKER · AI Assessment Intelligence" href="#dashboard"
          onClick={(event) => {
            event.preventDefault()
            navigate('dashboard')
          }}
        >
          <span className="brand-mark"><Orbit size={23} strokeWidth={1.8} /></span>
          <span aria-hidden="true" className="rail-brand">Void<span>Walker</span></span>
          <span className="brand-copy">
            <strong>VOID WALKER</strong>
            <small>AI Assessment Intelligence</small>
          </span>
        </a>

        {mobileMenuOpen && <button type="button" className="drawer-close" onClick={() => setMobileMenuOpen(false)}>Close menu <X size={16} /></button>}
        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="Primary navigation">
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              className={`nav-link${activePage === id ? ' active' : ''}`}
              aria-label={label} key={id}
              type="button"
              onClick={() => navigate(id)}
              aria-current={activePage === id ? 'page' : undefined}
            >
              <span className="rail-icon"><Icon size={21} strokeWidth={2} /></span>
              <span className="nav-full">{label}</span>
              <span className="nav-short">{{dashboard: 'Dashboard', generator: 'Generator', reliability: 'Verification', history: 'History', health: 'System Health'}[id]}</span>
              {activePage === id && <span className="nav-active-mark" />}
            </button>
          ))}
        </nav>

        <div className="sidebar-spacer" />
        <div className="sidebar-status">
          <div className="sidebar-status-heading">
            <span className="live-mark" />
            <span>BACKEND CONNECTION</span>
          </div>
          <strong>{serviceLabels[services.api] ?? serviceLabels.unknown}</strong>
          <p>Last connection check</p>
          <button type="button" onClick={refreshHealth} disabled={isRefreshing}>
            <RefreshCw size={13} className={isRefreshing ? 'spin' : ''} />
            Refresh status
          </button>
        </div>
        <div className="sidebar-footer">
          <span className="team-symbol" title="VOID WALKER · HACKWITHAMYPO 2026">VW</span>
          <span>VOID WALKER <small>HACKWITHAMYPO 2026</small></span>
        </div>
      </aside>

      {mobileMenuOpen && (
        <button
          className="mobile-backdrop"
          type="button"
          aria-label="Close navigation menu"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      <main className="main-panel" tabIndex={-1} inert={mobileMenuOpen}>
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="mobile-menu-button" aria-expanded={mobileMenuOpen}
              type="button"
              aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'}
              onClick={() => setMobileMenuOpen((open) => !open)}
            >
              {mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
            <div className="breadcrumb">
              <a href="#dashboard" aria-label="Go to dashboard"><Home size={18} /></a>
              <span className="breadcrumb-slash">›</span>
              <strong>{pageTitle}</strong>
            </div>
          </div>
          <div className="topbar-right">
            <button type="button" className="health-link" onClick={() => navigate('health')}>
              <Activity size={16} />
              {isRefreshing ? 'Checking services…' : Object.values(services).every(s => s === 'available') ? 'All services ready' : 'Check system health'}
            </button>
            <button className="theme-toggle" type="button" aria-label={theme === 'dark' ? 'Light mode' : 'Dark mode'} title={theme === 'dark' ? 'Light mode' : 'Dark mode'} onClick={() => setTheme(current => current === 'dark' ? 'light' : 'dark')}>
              {theme === 'dark' ? <Moon size={19} /> : <Sun size={19} />}
            </button>
          </div>
        </header>

        <div className="content-wrap">
          {task && activePage !== task && (
            <button className="task-link" type="button" onClick={() => navigate(task)}>
              <LoaderCircle className="spin" size={16} />
              {task === 'generator' ? 'Generating questions' : 'Verifying answer'} · View progress
              <ArrowRight size={16} />
            </button>
          )}
          {activePage === 'dashboard' && (
            <Dashboard
              navigate={navigate}
              services={services}
              healthMessage={healthMessage}
              refreshHealth={refreshHealth}
              isRefreshing={isRefreshing}
            />
          )}
          {selected && <AnswerDialog selected={selected} review={review} close={() => setSelected(null)} />}
          {activePage === 'history' && <SavedSets busy={!!task} revision={task === 'generator'} check={check} />}
          <div hidden={activePage !== 'generator'}><QuestionGenerator check={check} setTask={setTask} busy={Boolean(task && task !== 'generator')} /></div>
          <div hidden={activePage !== 'reliability'}><ReliabilityVerification setTask={setTask} busy={Boolean(task && task !== 'reliability')} /></div>
          {activePage === 'health' && (
            <SystemHealth
              services={services}
              message={healthMessage}
              refreshHealth={refreshHealth}
              isRefreshing={isRefreshing}
            />
          )}
        </div>
        <footer className="page-footer">
          <span>VOID WALKER <span className="footer-separator">/</span> AI ASSESSMENT INTELLIGENCE</span>
          <span>Generated answers require review before assessment use.</span>
        </footer>
      </main>
    </div>
  )
}

function Dashboard({
  navigate,
  services,
  healthMessage,
  refreshHealth,
  isRefreshing,
}) {
  return (
    <div className="page-content dashboard-page">
      <div className="dashboard-overview">
        <section className="workspace-identity">
          <svg aria-hidden="true" viewBox="0 0 120 120" className="workspace-emblem">
            <circle cx="60" cy="60" r="58" fill="#d9fff1" stroke="white" strokeWidth="4" />
            <path fill="#02a673" d="M20 67q19-6 40 6 21-12 40-6v24q-21-5-40 7-19-12-40-7z"/>
            <path fill="white" d="M24 62q19-4 36 7 17-11 36-7v24q-19-4-36 7-17-11-36-7z"/>
            <path d="M60 71v22M32 72l18 4m-18 3 18 4m20-7 18-4m-18 11 18-4" stroke="#85cabe" strokeWidth="2.5" strokeLinecap="round"/>
            <path d="M34 39v16q26 16 52 0V39z" fill="#303f7d"/>
            <path d="M13 36 60 18l47 18-47 18z" fill="#15204b"/>
            <path d="M60 36l34 6v14" fill="none" stroke="#f7b528" strokeWidth="3"/>
            <circle cx="60" cy="36" r="3.5" fill="#ffd467"/><path d="M94 51l-4 10h8z" fill="#f7b528"/>
          </svg>
          <h1>VOID WALKER</h1>
          <strong>AI Assessment Intelligence</strong>
          <small>HACKWITHAMYPO 2026</small>
        </section>
      <section className="service-overview">
        <div className="section-heading">
          <div>

            <h2>System overview</h2>
          </div>
          <button
            className="text-button"
            type="button"
            onClick={refreshHealth}
            disabled={isRefreshing}
          >
            <RefreshCw size={14} className={isRefreshing ? 'spin' : ''} />
            Refresh
          </button>
        </div>
        {healthMessage && <div className="inline-notice"><CircleHelp size={15} />{healthMessage}</div>}
        <div className="service-grid">
          <ServiceCard
            icon={Network}
            label="FastAPI backend"
            detail="Health endpoint"
            state={services.api}
          />
          <ServiceCard
            icon={Database}
            label="PostgreSQL"
            detail="Database readiness"
            state={services.postgres}
          />
          <ServiceCard icon={Sparkles} label="Ollama" detail="Inference service" state={services.ollama} />
          <ServiceCard
            icon={Zap}
            label="AI model"
            detail="Local inference"
            state={services.ollama === 'available' ? services.model : services.ollama}
          />
        </div>
      </section>

      </div>
      <section className="tool-section">
        <div className="section-heading">
          <div>

            <h2>Choose your workflow</h2>
          </div>
          <span className="toolkit-label">Assessment workspace</span>
        </div>
        <div className="tool-card-grid">
          <article className="tool-card generator-card">
            <div className="tool-card-top">
              <span className="tool-icon"><WandSparkles size={20} /></span>
              <span className="tool-id">GENERATION</span>
            </div>
            <h3>Question Generator</h3>
            <p>Create meaningful variations with an answer key generated alongside each question.</p>
            <div className="tool-detail-row">
              <span><Check size={14} /> Learning objective aware</span>
              <span><Check size={14} /> Similarity screened</span>
            </div>
            <button className="primary-button" type="button" onClick={() => navigate('generator')}>
              Generate questions <ArrowRight size={16} />
            </button>

          </article>

          <article className="tool-card reliability-card">
            <div className="tool-card-top">
              <span className="tool-icon violet"><ShieldCheck size={20} /></span>
              <span className="tool-id">VERIFICATION</span>
            </div>
            <h3>Reliability Verification</h3>
            <p>Evaluate generated answers for consistency, unsupported claims, and contradictions.</p>
            <div className="tool-detail-row">
              <span><Check size={14} /> Explainable findings</span>
              <span><Check size={14} /> Reference-aware</span>
            </div>
            <button className="secondary-button" type="button" onClick={() => navigate('reliability')}>
              Verify an answer <ArrowRight size={16} />
            </button>

          </article>
        </div>
      </section>

      <section className="workflow-note">
        <span className="workflow-icon"><BookOpenCheck size={18} /></span>
        <div>
          <strong>Human review stays in the loop</strong>
          <p>Use Verify answer for a blind check. The report identifies the reviewer. Check important facts against trusted sources.</p>
        </div>
        <button className="workflow-link" type="button" onClick={() => navigate('health')}>
          System health <ArrowUpRight size={15} />
        </button>
      </section>
    </div>
  )
}

function QuestionGenerator({ busy, setTask, check }) {
  const [question, setQuestion] = useState('')
  const [source, setSource] = useState('')
  const [count, setCount] = useState('3')
  const { progress, panel, run, clear, isLoading, error, result, seconds, stop, cancelling, notice } = useAnalysis('/generate', setTask)
  const issue = inputIssue(question, 10, 4000, 'Question')
    || inputIssue(source, 0, 2000, 'Source')

  function handleSubmit(event) {
    event.preventDefault()
    if (busy || issue || isLoading) return
    run({ question: question.trim(), num_variations: Number(count), reference_text: source.trim() })
  }

  const metadata = result?.analysis
  const variations = Array.isArray(result?.variations) ? result.variations : []

  return (
    <div className="page-content feature-page">
      <PageIntro
        kicker="QUESTION GENERATION"
        title={<>Generate <span>question variations</span></>}
        description="Generate distinct assessment variations while keeping the learning objective in focus."
        icon={WandSparkles}
      />

      <div className="feature-layout">
        <section className="form-panel">
          <div className="panel-heading">
            <span className="step-number">01</span>
            <div><h2>Source question</h2><p>Choose how many versions to create.</p></div>
          </div>
          <form onSubmit={handleSubmit}>
            <label htmlFor="seed-question">Original question</label>
            <textarea
              id="seed-question"
              value={question}
              disabled={isLoading}
              onChange={(event) => { clear(); setQuestion(event.target.value) }}
              placeholder="e.g. Explain how CPU cache memory improves processor performance..."
              minLength={10}
              required
              rows={4}
            />
            <div className="field-hint">
              <span>10–4,000 characters</span>
              <span>{[...question.trim()].length} characters</span>
            </div>

            <details className="source-notes">
              <summary>Trusted source <span>Optional</span></summary>
              <label htmlFor="generation-source">Source material</label>
              <textarea
                id="generation-source"
                placeholder="Paste a short excerpt from a textbook or your notes."
                rows={4}
                disabled={isLoading}
                value={source}
                onChange={event => { clear(); setSource(event.target.value) }}
              />
              <div className="field-hint">
                <span>Used for generation and review</span>
                <span>{[...source.trim()].length} / 2,000</span>
              </div>
            </details>
            <label htmlFor="variation-count">Number of variations</label>
            <div className="select-wrap">
              <select
                id="variation-count"
                value={count}
                disabled={isLoading}
                onChange={(event) => { clear(); setCount(event.target.value) }}
              >
                {[1, 2, 3, 5, 10, 20].map((number) => (
                  <option value={number} key={number}>{number} variation{number > 1 ? 's' : ''}</option>
                ))}
              </select>
              <ChevronDown size={16} />
            </div>

            {issue && question && <p className="validation" role="status">{issue}</p>}
            {busy && <p className="validation" role="status">The other workflow is using the model. Your draft will stay here.</p>}
            {error && <ErrorBanner message={error} />}
            <button className="primary-button form-submit" type="submit" disabled={busy || isLoading || Boolean(issue)}>
              {error ? "Try again" : isLoading ? <><LoaderCircle size={17} className="spin" /> Generating variations…</> : <><Sparkles size={16} /> Generate questions</>}
            </button>
            {isLoading && <WaitControls progress={progress} seconds={seconds} stop={stop} cancelling={cancelling} />}
            {notice && <p role="status" className="request-notice">{notice}</p>}
            <p className="form-footnote"><ShieldAlert size={14} /> AI review can miss errors. Check each answer before use.</p>
          </form>
        </section>

        <section ref={panel} aria-live="polite" className="results-panel">
          {!result && !isLoading && (
            <div className="sample">
              <div className="sample-top"><FileCheck2 size={19} /> Example variation</div>
              <h3>Why can a larger cache reduce the time a processor spends waiting for data?</h3>
              <div className="sample-key">
                <strong>Answer key</strong>
                <p>A larger cache can keep more frequently used data close to the CPU, reducing slower trips to main memory.</p>
              </div>
              <button type="button" onClick={() => {
                setQuestion('Explain how CPU cache memory improves processor performance.')
                clear()
                document.getElementById('seed-question').focus()
              }} disabled={Boolean(question.trim())}>Use sample question <ArrowRight size={16} /></button>
            </div>
          )}
          {isLoading && (
            <div className="loading-state">
              <span className="loading-orbit"><Orbit size={28} /></span>
              <strong>Building your variations</strong>
              <p>Checking each answer and replacing rejected questions.</p>
              <div className="loading-track"><span /></div>
              <small>Only a complete set of {count} will be saved.</small>
            </div>
          )}
          {result && (
            <div className="generation-results">
              <div className="result-header">
                <div>
                  <p className="eyebrow">GENERATION RESULT</p>
                  <h2>Generation complete</h2>
                </div>
                <span className="generation-status complete">
                  <span />SAVED
                </span>
              </div>
              <div className="count-summary">
                <div><strong>{result.accepted_variation_count ?? variations.length}</strong><span>accepted</span></div>
                <span className="count-divider" />
                <div><strong>{result.saved_variations ?? 0}</strong><span>saved</span></div>
                <span className="count-requested">of {result.requested_variations ?? count} requested</span>
              </div>

              <div className="seed-preview">
                <span className="seed-label"><Layers3 size={13} /> SOURCE QUESTION</span>
                <p>{result.seed_question || question}</p>
              </div>

              <Downloads id={result.question_id} />
              {metadata && (
                <div className="metadata-grid">
                  <MetadataItem label="Topic" value={metadata.topic} />
                  <MetadataItem label="Operation" value={metadata.question_type} />
                  <MetadataItem label="Difficulty" value={metadata.difficulty} />
                  <MetadataItem label="Key concepts" value={Array.isArray(metadata.key_concepts) ? metadata.key_concepts.join(', ') : metadata.key_concepts} />
                </div>
              )}

              {variations.length > 0 ? (
                <div className="variation-list">
                  {variations.map((variation, index) => (
                    <article className="variation-card" key={`${variation.variation_id}-${index}`}>
                      <div className="variation-card-heading">
                        <span className="variation-number">VARIATION {String(variation.variation_id ?? index + 1).padStart(2, '0')}</span>
                        {typeof variation.similarity_score === 'number' && (
                          <span className="similarity-tag"><Gauge size={13} /> Similarity {variation.similarity_score.toFixed(2)}</span>
                        )}
                      </div>
                      <h3>{variation.question || 'Question text was not returned.'}</h3>
                      <div className="answer-key-block">
                        <span><Check size={13} /> ANSWER KEY</span>
                        <p>{variation.answer_key || 'No answer key was returned.'}</p>
                        <CheckAnswer item={variation} source={result.sourceNotes} busy={busy || isLoading} check={check} />
                      </div>
                      <div className="variation-meta">
                        <span><small>CHANGED</small>{variation.changed_aspect || '—'}</span>
                        <span><small>OBJECTIVE</small>{variation.learning_objective || '—'}</span>
                        <span><small>OPERATION</small>{variation.cognitive_operation || '—'}</span>
                        <span><small>DIFFICULTY</small>{variation.difficulty || '—'}</span>
                      </div>
                    </article>
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={CircleHelp}
                  title="No variations were accepted"
                  description="The backend returned no valid variations. Try again with a clearer source question."
                />
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}

function MetadataItem({ label, value }) {
  return (
    <div className="metadata-item">
      <span>{label}</span>
      <strong>{value || 'Not detected'}</strong>
    </div>
  )
}

function ReliabilityVerification({ busy, setTask }) {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [reference, setReference] = useState('')
  const { panel, run, clear, isLoading, error, result, seconds, stop, cancelling, notice } = useAnalysis('/api/v1/verify?blind=true', setTask)
  const issue = inputIssue(question, 10, 4000, 'Question')
    || inputIssue(answer, 1, 16000, 'Answer')
    || inputIssue(reference, 0, 16000, 'Reference')

  function handleSubmit(event) {
    event.preventDefault()
    if (busy || issue || isLoading) return
    run({ question: question.trim(), generated_answer: answer.trim(), reference_text: reference.trim() })
  }

  return (
    <div className="page-content feature-page">
      <PageIntro
        kicker="RELIABILITY VERIFICATION"
        title={<>Check <span>answer reliability</span></>}
        description="Inspect generated content for factual consistency, unsupported claims, and contradictions."
        icon={ShieldCheck}
      />

      <div className="feature-layout verification-layout">
        <section className="form-panel">
          <div className="panel-heading">
            <span className="step-number violet-step">01</span>
            <div><h2>Review an answer</h2><p>Supply the question, answer, and optional source.</p></div>
          </div>
          <form onSubmit={handleSubmit}>
            <label htmlFor="verify-question">Original question</label>
            <textarea
              id="verify-question"
              value={question}
              disabled={isLoading}
              onChange={(event) => { clear(); setQuestion(event.target.value) }}
              placeholder="Enter the question (10–4,000 characters)"
              minLength={10}
              required
              rows={3}
            />
            <label htmlFor="generated-answer">AI-generated answer</label>
            <textarea
              id="generated-answer"
              value={answer}
              disabled={isLoading}
              onChange={(event) => { clear(); setAnswer(event.target.value) }}
              placeholder="Paste the answer you want to assess..."
              minLength={1}
              required
              rows={3}
            />
            <label htmlFor="reference-text">
              Reference text <span className="optional-label">OPTIONAL</span>
            </label>
            <textarea
              id="reference-text"
              value={reference}
              disabled={isLoading}
              onChange={(event) => { clear(); setReference(event.target.value) }}
              placeholder="Add trusted source material for comparison..."
              rows={4}
            />
            <p hidden={Boolean(reference.trim())} className="reference-note"><CircleHelp size={14} /> Without a reference, factual claims may be unverifiable.</p>

            <div className="field-hint"><span>Answer · {[...answer.trim()].length} / 16,000</span><span>Reference · {[...reference.trim()].length} / 16,000</span></div>
            {issue && (question || answer || reference) && <p className="validation" role="status">{issue}</p>}
            {busy && <p className="validation" role="status">The other workflow is using the model. Your draft will stay here.</p>}
            {error && <ErrorBanner message={error} />}
            <button className="primary-button violet-button form-submit" type="submit" disabled={busy || isLoading || Boolean(issue)}>
              {error ? "Try again" : isLoading ? <><LoaderCircle size={17} className="spin" /> Analyzing answer…</> : <><ShieldCheck size={16} /> Verify answer</>}
            </button>
            {isLoading && <WaitControls seconds={seconds} stop={stop} cancelling={cancelling} />}
            {notice && <p role="status" className="request-notice">{notice}</p>}
          </form>
        </section>

        <section ref={panel} aria-live="polite" className="results-panel verification-results">
          {!result && !isLoading && (
            <EmptyState
              icon={ShieldCheck}
              title="What the review covers"
              description="See flagged passages, contradictions and unsupported claims. Add a reference for a stronger comparison."
            />
          )}
          {isLoading && (
            <div className="loading-state">
              <span className="loading-orbit violet"><ShieldCheck size={25} /></span>
              <strong>Examining the response</strong>
              <p>Checking consistency, meaning, and unsupported claims.</p>
              <div className="loading-track violet-track"><span /></div>
              <small>Analysis runs through the configured backend model.</small>
            </div>
          )}
          {result && <ReliabilityResult result={result} />}
        </section>
      </div>
    </div>
  )
}

function ReliabilityResult({ result }) {
  const metrics = [
    { label: 'Reliability score', value: result.reliability_score, format: (value) => `${Number(value).toFixed(0)}`, icon: Gauge },
    { label: 'Hallucination probability', value: result.hallucination_probability, format: (value) => `${(Number(value) * 100).toFixed(1)}%`, icon: ShieldAlert },
    { label: 'Factual consistency', value: result.factual_consistency, format: (value) => `${(Number(value) * 100).toFixed(1)}%`, icon: FileCheck2 },
    { label: 'Semantic correctness', value: result.semantic_correctness, format: (value) => `${(Number(value) * 100).toFixed(1)}%`, icon: Layers3 },
  ]

  return (
    <div className="reliability-result">
      <div className="result-header">
        <div>
          <p className="eyebrow">ANALYSIS RESULT</p>
          <h2>Reliability report</h2>
        </div>
        <span className={`verdict-pill ${String(result.verdict || 'unverifiable').toLowerCase().replaceAll(' ', '-')}`}>
          <span />{result.verdict || 'Unverifiable'}
        </span>
      </div>
      <div className="metric-grid">
        {metrics.map(({ label, value, format, icon: Icon }) => (
          <article className="metric-card" key={label}>
            <span className="metric-icon"><Icon size={16} /></span>
            <span className="metric-label">{label}</span>
            <strong>{Number.isFinite(Number(value)) ? format(value) : '—'}</strong>
            <div className="metric-track"><span style={{ width: `${Math.min(100, Math.max(0, label === 'Reliability score' ? Number(value) : Number(value) * 100))}%` }} /></div>
          </article>
        ))}
      </div>
      <div className="summary-card">
        <span className="summary-icon"><Sparkles size={16} /></span>
        <div><span className="eyebrow">SUMMARY</span><p>{result.summary || 'The backend did not return a summary.'}</p></div>
      </div>
      <div className="findings-grid">
        <ResultList title="Flagged spans" icon={ShieldAlert} items={result.flagged_spans || []} tone="warning" />
        <ResultList title="Contradictions" icon={ArrowDownRight} items={result.contradictions || []} tone="danger" />
        <ResultList title="Unsupported claims" icon={CircleHelp} items={result.unsupported_claims || []} tone="neutral" />
      </div>
      {result.reviewModel && <p className="verification-disclaimer">
        {result.secondModel ? 'Second model' : 'Same model'} · {result.reviewModel}
      </p>}
      <p className="verification-disclaimer">
        Review these findings against trusted sources before using the answer.
      </p>
    </div>
  )
}

function SystemHealth({ services, message, refreshHealth, isRefreshing }) {
  return (
    <div className="page-content feature-page health-page">
      <PageIntro
        kicker="INFRASTRUCTURE · LIVE CHECKS"
        title={<>System <span>health</span></>}
        description="Health indicators are based on responses from the configured FastAPI health and readiness endpoints."
        icon={Activity}
      />

      <section className="health-panel">
        <div className="health-panel-header">
          <div>
            <p className="eyebrow">DEPENDENCY STATUS</p>
            <h2>Service connectivity</h2>
          </div>
          <button
            className="secondary-button refresh-button"
            type="button"
            onClick={refreshHealth}
            disabled={isRefreshing}
          >
            <RefreshCw size={15} className={isRefreshing ? 'spin' : ''} />
            {isRefreshing ? 'Checking…' : 'Run checks'}
          </button>
        </div>
        {message && <div className="inline-notice"><CircleHelp size={15} />{message}</div>}
        <div className="health-list">
          <HealthRow
            icon={Network}
            title="FastAPI backend"
            detail="GET /api/v1/health"
            state={services.api}
          />
          <HealthRow
            icon={Database}
            title="PostgreSQL"
            detail="Readiness query from GET /api/v1/ready"
            state={services.postgres}
          />
          <HealthRow
            icon={Zap}
            title="Ollama service"
            detail="Ollama API availability from readiness check"
            state={services.ollama}
          />
          <HealthRow
            icon={Sparkles}
            title="Configured model"
            detail="Configured Ollama model availability"
            state={services.model}
          />
        </div>
        <div className="health-legend">
          <span><i className="legend-dot green" />Available</span>
          <span><i className="legend-dot red" />Unavailable</span>
          <span><i className="legend-dot gray" />Not verified</span>
        </div>
      </section>
      <div className="health-disclaimer">
        <ShieldAlert size={16} />
        <p>“Available” means the endpoint reported that dependency as ready during the last check. Status may change between checks.</p>
      </div>
    </div>
  )
}

function HealthRow({ icon: Icon, title, detail, state }) {
  return (
    <div className="health-row">
      <span className="health-row-icon"><Icon size={18} /></span>
      <div className="health-row-copy"><strong>{title}</strong><span>{detail}</span></div>
      <StatusIndicator state={state} />
    </div>
  )
}

function PageIntro({ kicker, title, description, icon: Icon }) {
  return (
    <section className="page-intro">
      <div>
        <div className="section-kicker"><span className="kicker-line" /> {kicker}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      <span className="page-intro-icon"><Icon size={25} strokeWidth={1.7} /></span>
    </section>
  )
}

function ErrorBanner({ message }) {
  return (
    <div className="error-banner" role="alert">
      <ShieldAlert size={16} />
      <span>{message}</span>
    </div>
  )
}

export default App

function Downloads({ id }) {
  return <div className="set-tools">
    <a href={'/api/v1/history/' + id + '/questions.pdf'} download>Question paper · PDF</a>
    <a href={'/api/v1/history/' + id + '/answers.pdf'} download>Answer key · PDF</a>
  </div>
}

function CheckAnswer({ item, source = '', busy, check }) {
  if (!item.answer_key) return null
  return <div className="set-tools">
    <button type="button" disabled={busy} onClick={() => check(item, source)}>
      <ShieldCheck size={16} /> Verify answer
    </button>
  </div>
}

function AnswerDialog({ selected, close, review }) {
  const dialog = useRef(null)
  const [models, setModels] = useState(null)
  useEffect(() => {
    const node = dialog.current
    node.showModal()
    fetchJson('/api/v1/reviewer').then(setModels).catch(() => {})
    return () => node.close()
  }, [])
  return <dialog className="answer-dialog" ref={dialog} aria-labelledby="review-heading"
    onCancel={event => { event.preventDefault(); if (!review.isLoading) close() }}>
    <div className="set-tools">
      <h2 id="review-heading">Answer verification</h2>
      <button type="button" disabled={review.isLoading} onClick={close}>Close</button>
    </div>
    {models && review.isLoading && <p>{models.reviewer === models.generator ? 'Blind check · same model' : 'Blind check · second model'} · {models.reviewer}</p>}
    <p>{selected.source ? 'Checking against your source.' : 'No source notes supplied for this check.'}</p>
    <h3>{selected.item.question}</h3>
    <p>{selected.item.answer_key}</p>
    {review.isLoading && <WaitControls {...review} />}
    <div aria-live="polite">
      {review.notice || review.error}
      {review.result && <ReliabilityResult result={review.result} />}
    </div>
  </dialog>
}

function SavedSets({ busy, check, revision }) {
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const [retry, setRetry] = useState(0)
  const [data, setData] = useState(null)
  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const result = await fetchJson('/api/v1/history?' + new URLSearchParams({ q: query, page }),
          { signal: controller.signal })
        if (!controller.signal.aborted) setData(result)
      } catch {
        if (!controller.signal.aborted) setData({ failed: true })
      }
    }, 220)
    return () => { clearTimeout(timer); controller.abort() }
  }, [query, page, retry, revision])
  function turn(next) {
    setData(null)
    setPage(next)
  }
  return <section className="saved-sets">
    <h1>Generation history</h1>
    <p>Saved on this laptop. Source notes are not stored with questions.</p>
    <input type="search" value={query} maxLength={200} placeholder="Search original questions"
      aria-label="Search original questions" onChange={e => { setQuery(e.target.value); turn(1) }} />
    <div aria-live="polite">
      {!data && 'Loading saved sets…'}
      {data?.failed && <div className="set-tools">History unavailable.
        <button onClick={() => { setData(null); setRetry(n => n + 1) }}>Retry</button></div>}
      {data?.items?.length === 0 && (query ? 'No matching sets.' : 'No saved sets yet.')}
    </div>
    {data?.items?.map(row => <details key={row.question_id}>
      <summary>
        <span>Set {row.question_id} · {row.variations.length} of {row.requested} saved
          {row.created && ' · ' + new Date(row.created).toLocaleString()}</span>
        <strong>{row.seed_question}</strong>
      </summary>
      {row.variations.length > 0 && <Downloads id={row.question_id} />}
      {row.variations.map((item, index) => <article key={index}>
        <h3>{index + 1}. {item.question}</h3>
        <p>{item.answer_key || 'No answer saved'}</p>
        <CheckAnswer item={item} busy={busy} check={check} />
      </article>)}
    </details>)}
    {(page > 1 || data?.more) && <div className="set-tools">
      <button disabled={page === 1} onClick={() => turn(page - 1)}>Previous</button>
      Page {page}
      <button disabled={!data?.more} onClick={() => turn(page + 1)}>Next</button>
    </div>}
  </section>
}
