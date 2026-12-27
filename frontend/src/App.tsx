import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import type { ReactNode } from 'react'
import './App.css'

type DocumentRecord = {
  id: string
  filename: string
  document_type: string
  upload_timestamp: string
  page_count: number
  processing_status: string
  chunk_count: number
  file_size: number
}

type Citation = {
  source: number
  document_id: string
  chunk_id?: string
  document_name?: string
  page_number?: number
  passage?: string
}

type ChatResponse = {
  answer: string
  citations: Citation[]
  evidence: string[]
  evidence_insufficient?: boolean
  verification: {
    supported?: boolean
    claims?: Array<{ claim: string; status: string; reason?: string; [key: string]: unknown }>
    summary?: { status?: string; supported?: number; partially_supported?: number; unsupported?: number; contradictory?: number }
    [key: string]: unknown
  }
}

type AuditRecord = {
  id: string
  activity_type: string
  document_ids: string[]
  query: string | null
  result: unknown
  citations: unknown
  verification: unknown
  created_at: string
}

const API_URL = 'http://127.0.0.1:8000'
const NAV = ['Overview', 'Ask', 'Compare', 'Gap analysis', 'Requirements', 'Versions', 'Evaluation', 'Audit']

const apiFetch = (input: string, init?: RequestInit) => {
  const headers = new Headers(init?.headers)
  const accessKey = sessionStorage.getItem('regulamind-access-key')
  if (accessKey) headers.set('X-RegulaMind-Key', accessKey)
  return fetch(input, { ...init, headers })
}

const QUERY_STOP_WORDS = new Set([
  'the', 'and', 'for', 'with', 'from', 'this', 'that', 'what', 'when', 'where',
  'according', 'explain', 'describe', 'retrieved', 'evidence', 'answer',
])

const queryTerms = (query: string) =>
  Array.from(new Set(
    query.toLowerCase()
      .match(/[a-z0-9]+(?:'[a-z0-9]+)?/g)
      ?.filter((term) => term.length > 3 && !QUERY_STOP_WORDS.has(term)) ?? [],
  ))

const EvidenceCard = ({
  citation,
  query,
  onOpenPdf,
}: {
  citation: Citation
  query: string
  onOpenPdf: () => void
}) => {
  const [expanded, setExpanded] = useState(false)
  const terms = queryTerms(query)
  const passage = citation.passage ?? ''
  const matchedTerms = terms.filter((term) =>
    new RegExp(`(^|[^a-z0-9])${term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}([^a-z0-9]|$)`, 'i').test(passage)
  )
  const pattern = matchedTerms.length
    ? new RegExp(`(^|[^a-z0-9])(${matchedTerms.map((term) => term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})([^a-z0-9]|$)`, 'gi')
    : null
  const highlightedPassage = pattern
    ? passage.split(pattern).map((part, index) => {
        const normalized = part.toLowerCase()
        return matchedTerms.includes(normalized)
          ? <mark key={index}>{part}</mark>
          : part
      })
    : passage

  return (
    <article className={`evidence-card ${expanded ? 'expanded' : ''}`} id={`citation-source-${citation.source}`}>
      <div className="evidence-card-heading">
        <span className="source-badge">Source {citation.source}</span>
        <div>
          <strong>{citation.document_name ?? citation.document_id}</strong>
          <span>{citation.page_number ? `Page ${citation.page_number}` : 'Page not specified'}{citation.chunk_id ? ` · Chunk ${citation.chunk_id}` : ''}</span>
        </div>
      </div>
      <div className="evidence-meta">
        <span>Retrieved source</span>
        {terms.length > 0 && <span>{matchedTerms.length} of {terms.length} query terms matched</span>}
      </div>
      <div className={`evidence-passage ${expanded ? '' : 'clamped'}`}>{highlightedPassage}</div>
      <div className="evidence-actions">
        <button type="button" data-evidence-toggle onClick={() => setExpanded((value) => !value)}>
          {expanded ? 'Collapse passage' : 'Expand passage'}
        </button>
        {citation.page_number && <button type="button" onClick={onOpenPdf}>Open source PDF</button>}
      </div>
    </article>
  )
}

const renderInline = (text: string, citations: Citation[] = []): ReactNode[] => {
  const nodes: ReactNode[] = []
  const cleaned = text.replace(/\*{1,2}([^*]+)\*{1,2}/g, '$1')
  const pattern = /\[?Source\s+(\d+)\]?/gi
  let lastIndex = 0
  let match: RegExpExecArray | null
  while ((match = pattern.exec(cleaned)) !== null) {
    if (match.index > lastIndex) nodes.push(cleaned.slice(lastIndex, match.index))
    const source = match[1]
    const citation = citations.find((item) => item.source === Number(source))
    const citationLabel = citation
      ? `[Source ${source} — ${citation.document_name ?? citation.document_id}${citation.page_number ? ` · Page ${citation.page_number}` : ''}]`
      : `[Source ${source}]`
    nodes.push(
      <a
        href={`#citation-source-${source}`}
        className="source-link"
        key={`${source}-${match.index}`}
        onClick={(event) => {
          event.preventDefault()
          const card = document.getElementById(`citation-source-${source}`)
          card?.scrollIntoView({ behavior: 'smooth', block: 'center' })
          if (card && !card.classList.contains('expanded')) {
            card.querySelector<HTMLButtonElement>('button[data-evidence-toggle]')?.click()
          }
        }}
      >
        {citationLabel}
      </a>,
    )
    lastIndex = pattern.lastIndex
  }
  if (lastIndex < cleaned.length) nodes.push(cleaned.slice(lastIndex))
  return nodes
}

const renderAnswer = (answer: string, citations: Citation[] = []) => {
  const blocks: ReactNode[] = []
  const lines = answer.replace(/\r/g, '').split('\n')
  let paragraph: string[] = []
  let listKind: 'ordered' | 'unordered' | null = null
  let listItems: string[] = []

  const flushParagraph = () => {
    if (!paragraph.length) return
    blocks.push(<p key={`p-${blocks.length}`}>{renderInline(paragraph.join(' '), citations)}</p>)
    paragraph = []
  }
  const flushList = () => {
    if (!listKind || !listItems.length) return
    const items = listItems.map((item, index) => <li key={index}>{renderInline(item, citations)}</li>)
    blocks.push(listKind === 'ordered'
      ? <ol key={`ol-${blocks.length}`}>{items}</ol>
      : <ul key={`ul-${blocks.length}`}>{items}</ul>)
    listKind = null
    listItems = []
  }

  lines.forEach((line) => {
    const trimmed = line.trim()
    const heading = trimmed.match(/^#{1,3}\s+(.*)$/)
    const ordered = trimmed.match(/^(\d+)[.)]\s+(.*)$/)
    const unordered = trimmed.match(/^[-*]\s+(.*)$/)
    if (heading) {
      flushParagraph()
      flushList()
      blocks.push(<h3 key={`h-${blocks.length}`}>{renderInline(heading[1], citations)}</h3>)
    } else if (ordered) {
      flushParagraph()
      if (listKind !== 'ordered') flushList()
      listKind = 'ordered'
      listItems.push(ordered[2])
    } else if (unordered) {
      flushParagraph()
      if (listKind !== 'unordered') flushList()
      listKind = 'unordered'
      listItems.push(unordered[1])
    } else if (!trimmed) {
      flushParagraph()
      flushList()
    } else {
      flushList()
      paragraph.push(trimmed)
    }
  })
  flushParagraph()
  flushList()
  return blocks
}

function App() {
  const [active, setActive] = useState('Overview')
  const [documents, setDocuments] = useState<DocumentRecord[]>([])
  const [documentsLoading, setDocumentsLoading] = useState(true)
  const [documentsError, setDocumentsError] = useState('')
  const [apiStatus, setApiStatus] = useState('Checking')
  const [documentType, setDocumentType] = useState('EPAR')
  const [file, setFile] = useState<File | null>(null)
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [query, setQuery] = useState('')
  const [questionDocument, setQuestionDocument] = useState('')
  const [chat, setChat] = useState<ChatResponse | null>(null)
  const [compareA, setCompareA] = useState('')
  const [compareB, setCompareB] = useState('')
  const [comparison, setComparison] = useState<{ analysis?: unknown; evidence?: unknown[]; disclaimer?: string } | null>(null)
  const [gapDocument, setGapDocument] = useState('')
  const [gapReference, setGapReference] = useState('')
  const [gap, setGap] = useState<{ findings?: unknown[]; narrative?: string; evidence?: unknown[]; classification?: string } | null>(null)
  const [audit, setAudit] = useState<AuditRecord[]>([])
  const [viewerDocument, setViewerDocument] = useState<DocumentRecord | null>(null)
  const [viewerPage, setViewerPage] = useState(1)
  const [viewerPassage, setViewerPassage] = useState('')
  const [auditSearch, setAuditSearch] = useState('')
  const [auditActivity, setAuditActivity] = useState('')
  const [auditDocument, setAuditDocument] = useState('')
  const [auditFrom, setAuditFrom] = useState('')
  const [auditTo, setAuditTo] = useState('')
  const [authRequired, setAuthRequired] = useState(false)
  const [accessKey, setAccessKey] = useState('')
  const [authFeedback, setAuthFeedback] = useState('')
  const [requirementsDocument, setRequirementsDocument] = useState('')
  const [requirements, setRequirements] = useState<Array<{id:string; section:string; page_number:number|null; sentence:string; modal_verb:string}>>([])
  const [versionBase, setVersionBase] = useState('')
  const [versionCandidate, setVersionCandidate] = useState('')
  const [versionFindings, setVersionFindings] = useState<Array<{id:string; status:string; base_text?:string|null; candidate_text?:string|null; review_status?:string}>>([])
  const [evaluationResult, setEvaluationResult] = useState<Record<string, number | string> | null>(null)

  const loadDocuments = async () => {
    setDocumentsLoading(true)
    setDocumentsError('')
    try {
      const response = await apiFetch(`${API_URL}/api/documents`)
      if (!response.ok) throw new Error(`Unable to load documents (${response.status})`)
      const payload = await response.json()
      if (!Array.isArray(payload)) throw new Error('Unexpected documents response')
      setDocuments(payload)
    } catch (error) {
      setDocumentsError(error instanceof Error ? error.message : 'Unable to load documents')
      throw error
    } finally {
      setDocumentsLoading(false)
    }
  }

  const loadAudit = async () => {
    const params = new URLSearchParams()
    if (auditSearch) params.set('search', auditSearch)
    if (auditActivity) params.set('activity_type', auditActivity)
    if (auditDocument) params.set('document_id', auditDocument)
    if (auditFrom) params.set('date_from', auditFrom)
    if (auditTo) params.set('date_to', auditTo)
    const response = await apiFetch(`${API_URL}/api/audit?${params.toString()}`)
    if (response.ok) setAudit(await response.json())
  }

  useEffect(() => {
    let cancelled = false
    const initialize = async () => {
      setDocumentsLoading(true)
      setDocumentsError('')
      try {
        const [health, documentsResponse] = await Promise.all([
          apiFetch(`${API_URL}/api/health`),
          apiFetch(`${API_URL}/api/documents`),
        ])
        if (cancelled) return
        setApiStatus(health.ok ? 'Operational' : 'Unavailable')
        if (health.ok) {
          const healthPayload = await health.json()
          setAuthRequired(Boolean(healthPayload.auth_enabled))
        }
        if (documentsResponse.status === 401) {
          setAuthFeedback('Authentication required or key invalid/expired.')
          setDocumentsError('Authentication required')
          setDocumentsLoading(false)
          return
        }
        if (documentsResponse.status === 403) {
          setAuthFeedback('The current key is unauthorized for dashboard data.')
          setDocumentsError('Unauthorized for dashboard data')
          setDocumentsLoading(false)
          return
        }
        if (!documentsResponse.ok) throw new Error('Unable to load documents')
        const payload = await documentsResponse.json()
        if (!Array.isArray(payload)) throw new Error('Unexpected documents response')
        setDocuments(payload)
      } catch (error) {
        if (!cancelled) {
          const errorMessage = error instanceof Error ? error.message : 'Unable to load application'
          setDocumentsError(errorMessage)
          setMessage(errorMessage)
          setApiStatus('Unavailable')
        }
      } finally {
        if (!cancelled) setDocumentsLoading(false)
      }
    }
    void initialize()
    return () => { cancelled = true }
  }, [])

  const upload = async (event: FormEvent) => {
    event.preventDefault()
    if (!file) return setMessage('Choose a PDF to upload.')
    const form = new FormData()
    form.append('file', file)
    form.append('document_type', documentType)
    setLoading(true)
    setMessage('Uploading...')
    const response = await apiFetch(`${API_URL}/api/documents/upload`, { method: 'POST', body: form })
    setLoading(false)
    if (!response.ok) {
      const payload = await response.json()
      setMessage(typeof payload.detail === 'string' ? payload.detail : payload.detail?.message ?? 'Upload failed')
      return
    }
    setFile(null)
    setMessage('Document uploaded.')
    try {
      await loadDocuments()
    } catch {
      setMessage('Document uploaded, but the document library could not be refreshed.')
    }
  }

  const remove = async (id: string) => {
    const response = await apiFetch(`${API_URL}/api/documents/${id}`, { method: 'DELETE' })
    if (!response.ok) return setMessage('Unable to delete document.')
    await loadDocuments()
  }

  const processDocument = async (id: string) => {
    setLoading(true)
    setMessage('Processing document...')
    const response = await apiFetch(`${API_URL}/api/documents/${id}/process`, { method: 'POST' })
    setLoading(false)
    if (!response.ok) {
      setMessage('Unable to process document.')
      await loadDocuments()
      return
    }
    setMessage('Document processed and ready.')
    await loadDocuments()
  }

  const ask = async (event: FormEvent) => {
    event.preventDefault()
    if (!query.trim()) return
    setLoading(true)
    setMessage('')
    const response = await apiFetch(`${API_URL}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, top_k: 5, document_id: questionDocument || null }),
    })
    setLoading(false)
    if (!response.ok) {
      setMessage('Unable to generate answer.')
      return
    }
    setChat(await response.json())
  }

  const compare = async () => {
    if (!compareA || !compareB) return setMessage('Select two documents.')
    setLoading(true)
    const response = await apiFetch(`${API_URL}/api/documents/compare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ document_ids: [compareA, compareB] }),
    })
    setLoading(false)
    if (!response.ok) return setMessage('Unable to compare documents.')
    setComparison(await response.json())
  }

  const analyzeGap = async () => {
    if (!gapDocument) return setMessage('Select a document.')
    setLoading(true)
    const response = await apiFetch(`${API_URL}/api/documents/gap-analysis`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ document_id: gapDocument, reference_document_id: gapReference || null }),
    })
    setLoading(false)
    if (!response.ok) return setMessage('Unable to run gap analysis.')
    setGap(await response.json())
  }

  const extractRequirements = async () => {
    if (!requirementsDocument) return setMessage('Select a document.')
    setLoading(true)
    const response = await apiFetch(`${API_URL}/api/documents/${requirementsDocument}/requirements/extract`, { method: 'POST' })
    setLoading(false)
    if (!response.ok) return setMessage('Unable to extract requirements.')
    const payload = await response.json()
    setRequirements(payload.requirements ?? [])
  }

  const compareVersions = async () => {
    if (!versionBase || !versionCandidate) return setMessage('Select base and candidate documents.')
    setLoading(true)
    const response = await apiFetch(`${API_URL}/api/documents/compare-versions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ base_document_id: versionBase, candidate_document_id: versionCandidate }),
    })
    setLoading(false)
    if (!response.ok) return setMessage('Unable to compare document versions.')
    const payload = await response.json()
    setVersionFindings(payload.findings ?? [])
  }

  const reviewFinding = async (findingId: string, decision: 'accepted' | 'rejected') => {
    const response = await apiFetch(`${API_URL}/api/requirements/review`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ finding_id: findingId, document_ids: [versionBase, versionCandidate].filter(Boolean), decision }),
    })
    if (!response.ok) return setMessage('Unable to record review.')
    setVersionFindings((items) => items.map((item) => item.id === findingId ? { ...item, review_status: decision } : item))
  }

  const runEvaluation = async () => {
    setLoading(true)
    const response = await apiFetch(`${API_URL}/api/evaluation/run`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ expected_findings: [], predicted_findings: versionFindings }),
    })
    setLoading(false)
    if (!response.ok) return setMessage('Unable to run evaluation.')
    setEvaluationResult(await response.json())
  }

  const exportPdf = async (title: string, content: unknown) => {
    const response = await apiFetch(`${API_URL}/api/reports/pdf`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title,
        content,
        disclaimer: 'AI-generated analysis. Verify against authoritative source documents.',
      }),
    })
    if (!response.ok) return setMessage('Unable to export PDF report.')
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${title.replace(/[^a-z0-9]+/gi, '-').toLowerCase()}.pdf`
    link.click()
    URL.revokeObjectURL(url)
  }

  const openAudit = () => {
    setActive('Audit')
    loadAudit()
  }

  const saveAccessKey = async () => {
    if (!accessKey.trim()) {
      setAuthFeedback('Enter an access key.')
      return
    }
    const headers = new Headers({ 'X-RegulaMind-Key': accessKey })
    const response = await fetch(`${API_URL}/api/documents`, { headers })
    if (response.status === 401) {
      sessionStorage.removeItem('regulamind-access-key')
      setAuthFeedback('Invalid or expired key. Request a valid active key.')
      return
    }
    if (response.status === 403) {
      setAuthFeedback('This key is unauthorized for dashboard data.')
      return
    }
    if (!response.ok) {
      setAuthFeedback(`Authorization check failed (${response.status}).`)
      return
    }
    sessionStorage.setItem('regulamind-access-key', accessKey)
    setAccessKey('')
    setAuthFeedback('Key accepted. Protected dashboard data reloaded.')
    setDocuments(await response.json())
  }

  const openViewer = (document: DocumentRecord, page = 1, passage = '') => {
    setViewerDocument(document)
    setViewerPage(Math.max(1, Math.min(page, document.page_count)))
    setViewerPassage(passage)
  }

  const processed = documents.filter((document) => document.processing_status === 'processed').length

  return (
    <div className="app-shell">
      <aside>
        <div className="brand"><div className="brand-mark">RM</div><strong>RegulaMind</strong></div>
        <nav>{NAV.map((item) => <button className={active === item ? 'active' : ''} key={item} onClick={() => item === 'Audit' ? openAudit() : setActive(item)}>{item}</button>)}</nav>
        {authRequired && <div className="auth-panel"><label htmlFor="access-key">Session access key</label><input id="access-key" type="password" value={accessKey} onChange={(event) => setAccessKey(event.target.value)} /><button onClick={saveAccessKey}>Use key</button>{authFeedback && <small role="status">{authFeedback}</small>}</div>}
        <div className="api-status"><i /> API {apiStatus}</div>
      </aside>
      <main>
        <header>
          <div><p className="eyebrow">PHARMACEUTICAL INTELLIGENCE</p><h1>{active}</h1></div>
          <div className="header-actions"><form onSubmit={upload}><select value={documentType} onChange={(event) => setDocumentType(event.target.value)}><option>EPAR</option><option>SmPC</option><option>FDA Product-Specific Guidance</option><option>FDA Citizen Petition</option><option>Other Regulatory Document</option></select><input type="file" accept=".pdf" onChange={(event) => setFile(event.target.files?.[0] ?? null)} /><button disabled={loading}>{loading ? 'Working...' : 'Upload PDF'}</button></form></div>
        </header>
        {message && <p className="message" role="status">{message}</p>}

        {viewerDocument && (
          <section className="pdf-viewer" aria-label={`PDF viewer for ${viewerDocument.filename}`}>
            <div className="viewer-header">
              <strong>{viewerDocument.filename}</strong>
              <div>
                <button aria-label="Previous page" disabled={viewerPage <= 1} onClick={() => setViewerPage((page) => Math.max(1, page - 1))}>Previous</button>
                <span>Page {viewerPage} of {viewerDocument.page_count}</span>
                <button aria-label="Next page" disabled={viewerPage >= viewerDocument.page_count} onClick={() => setViewerPage((page) => Math.min(viewerDocument.page_count, page + 1))}>Next</button>
                <button onClick={() => { setViewerDocument(null); setViewerPassage('') }}>Close</button>
              </div>
            </div>
            {viewerPassage && <div className="viewer-passage" role="note"><strong>Source passage · Page {viewerPage}</strong><mark>{viewerPassage}</mark></div>}
            <iframe title={`${viewerDocument.filename} page ${viewerPage}`} src={`${API_URL}/api/documents/${viewerDocument.id}/file#page=${viewerPage}&view=FitH`} />
          </section>
        )}

        {active === 'Overview' && <>
          <section className="metrics">
            <div><span>Total documents</span><strong>{documentsLoading ? '—' : documentsError ? 'Unavailable' : documents.length}</strong></div>
            <div><span>Processed</span><strong>{documentsLoading ? '—' : documentsError ? 'Unavailable' : processed}</strong></div>
            <div><span>Document types</span><strong>{documentsLoading ? '—' : documentsError ? 'Unavailable' : new Set(documents.map((document) => document.document_type)).size}</strong></div>
          </section>
          <section className="panel"><div className="panel-title"><h2>Document library</h2><span>{documents.length} records</span></div>
            {documentsLoading ? <div className="empty">Loading documents...</div> : documentsError ? <div className="empty" role="alert">Unable to load documents: {documentsError}</div> : documents.length === 0 ? <div className="empty">No documents uploaded yet.</div> : <div className="document-table"><div className="table-head"><span>Document</span><span>Classification</span><span>Status</span><span>Pages</span><span /></div>{documents.map((document) => <div className="table-row" key={document.id}><span className="filename">{document.filename}</span><span>{document.document_type}</span><span><b className="status-dot" />{document.processing_status}</span><span>{document.page_count}</span><span className="actions"><button onClick={() => openViewer(document, 1)}>Preview</button>{document.processing_status !== 'processed' && document.processing_status !== 'processing' && <button onClick={() => processDocument(document.id)} disabled={loading}>Process</button>}<button onClick={() => remove(document.id)}>Delete</button></span></div>)}</div>}
          </section>
        </>}

        {active === 'Ask' && <section className="panel"><h2>Source-based answers</h2><form className="question" onSubmit={ask}><select value={questionDocument} onChange={(event) => setQuestionDocument(event.target.value)}><option value="">All documents</option>{documents.map((document) => <option value={document.id} key={document.id}>{document.filename}</option>)}</select><textarea value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Ask about regulatory evidence..." /><button disabled={loading}>{loading ? 'Analyzing...' : 'Ask RegulaMind'}</button></form>
          {chat && <div className="answer-grid">
            <article>
              <h3>Answer</h3>
              {chat.evidence_insufficient && <div className="verification">Insufficient evidence — the answer abstains rather than guessing.</div>}
              <div className="rag-answer">{renderAnswer(chat.answer, chat.citations)}</div>
              <div className="verification">
                <strong>Claim verification</strong>
                {chat.verification.summary ? (
                  <>
                    <p>Factual verification: {chat.verification.summary.status ?? 'needs_review'} — {chat.verification.summary.supported ?? 0} supported, {chat.verification.summary.partially_supported ?? 0} partially supported, {chat.verification.summary.unsupported ?? 0} unsupported, {chat.verification.summary.contradictory ?? 0} contradicted.</p>
                    {chat.verification.claims?.filter((claim) => claim.status === 'unsupported').length ? (
                      <div>
                        <b>Unsupported factual claims</b>
                        {chat.verification.claims.filter((claim) => claim.status === 'unsupported').map((claim) => (
                          <p key={claim.claim}>{claim.claim}<small>{claim.reason ? ` — ${claim.reason}` : ''}</small></p>
                        ))}
                      </div>
                    ) : null}
                    {chat.verification.claims?.filter((claim) => claim.status === 'contradicted').length ? (
                      <div>
                        <b>Contradicted factual claims</b>
                        {chat.verification.claims.filter((claim) => claim.status === 'contradicted').map((claim) => (
                          <p key={claim.claim}>{claim.claim}<small>{claim.reason ? ` — ${claim.reason}` : ''}</small></p>
                        ))}
                      </div>
                    ) : null}
                    {chat.verification.claims?.filter((claim) => claim.status === 'partially_supported').length ? (
                      <div>
                        <b>Partially supported factual claims</b>
                        {chat.verification.claims.filter((claim) => claim.status === 'partially_supported').map((claim) => (
                          <p key={claim.claim}>{claim.claim}<small>{claim.reason ? ` — ${claim.reason}` : ''}</small></p>
                        ))}
                      </div>
                    ) : null}
                  </>
                ) : <p>{String(chat.verification.supported ?? 'Evidence review required')}</p>}
              </div>
            </article>
            <aside className="evidence-section">
              <div className="evidence-section-heading">
                <h3>Retrieved Evidence</h3>
                <span>{chat.citations.length} passage{chat.citations.length === 1 ? '' : 's'}</span>
              </div>
              {chat.citations.length === 0 ? <p className="no-evidence">No passages were retrieved.</p> : chat.citations.map((citation) =>
                <EvidenceCard
                  key={citation.source}
                  citation={citation}
                  query={query}
                  onOpenPdf={() => {
                    const document = documents.find((item) => item.id === citation.document_id)
                    if (document && citation.page_number) openViewer(document, citation.page_number, citation.passage ?? '')
                  }}
                />
              )}
              <p className="interpretation-note">Retrieved source text is separate from AI-generated interpretations in the answer.</p>
            </aside>
          </div>}
        </section>}

        {active === 'Compare' && <section className="panel"><h2>Regulatory comparison</h2><div className="selectors"><select value={compareA} onChange={(event) => setCompareA(event.target.value)}><option value="">Select document A</option>{documents.map((document) => <option value={document.id} key={document.id}>{document.filename}</option>)}</select><select value={compareB} onChange={(event) => setCompareB(event.target.value)}><option value="">Select document B</option>{documents.map((document) => <option value={document.id} key={document.id}>{document.filename}</option>)}</select><button onClick={compare} disabled={loading}>Compare</button></div>{comparison && <><p className="disclaimer">{comparison.disclaimer}</p><button onClick={() => exportPdf('Regulatory comparison report', comparison)}>Export PDF</button><pre>{JSON.stringify(comparison.analysis, null, 2)}</pre><h3>Evidence</h3>{comparison.evidence?.map((item, index) => <details key={index}><summary>Evidence {index + 1}</summary><pre>{JSON.stringify(item, null, 2)}</pre></details>)}</>}</section>}

        {active === 'Gap analysis' && <section className="panel"><h2>Compliance gap analysis</h2><div className="selectors"><select value={gapDocument} onChange={(event) => setGapDocument(event.target.value)}><option value="">Select target document</option>{documents.map((document) => <option value={document.id} key={document.id}>{document.filename}</option>)}</select><select value={gapReference} onChange={(event) => setGapReference(event.target.value)}><option value="">Optional reference document</option>{documents.map((document) => <option value={document.id} key={document.id}>{document.filename}</option>)}</select><button onClick={analyzeGap} disabled={loading}>Analyze</button></div>{gap && <><p className="disclaimer">{gap.classification}</p><button onClick={() => exportPdf('Compliance gap analysis report', gap)}>Export PDF</button>{gap.narrative && <p>{gap.narrative}</p>}<pre>{JSON.stringify(gap.findings ?? [], null, 2)}</pre><h3>Supporting evidence</h3>{gap.evidence?.map((item, index) => <details key={index}><summary>Evidence {index + 1}</summary><pre>{JSON.stringify(item, null, 2)}</pre></details>)}</>}</section>}

        {active === 'Requirements' && <section className="panel">
          <h2>Extract regulatory requirements</h2>
          <div className="selectors">
            <select value={requirementsDocument} onChange={(event) => setRequirementsDocument(event.target.value)}>
              <option value="">Select document</option>{documents.map((document) => <option value={document.id} key={document.id}>{document.filename}</option>)}
            </select>
            <button onClick={extractRequirements} disabled={loading}>Extract requirements</button>
          </div>
          {requirements.map((item) => <details key={item.id}>
            <summary>{item.modal_verb.toUpperCase()} · {item.section} · Page {item.page_number ?? 'N/A'}</summary>
            <p>{item.sentence}</p>
          </details>)}
          {requirements.length === 0 && <div className="empty">No extracted requirements yet.</div>}
        </section>}

        {active === 'Versions' && <section className="panel">
          <h2>Document version comparison</h2>
          <div className="selectors">
            <select value={versionBase} onChange={(event) => setVersionBase(event.target.value)}>
              <option value="">Base version</option>{documents.map((document) => <option value={document.id} key={document.id}>{document.filename}</option>)}
            </select>
            <select value={versionCandidate} onChange={(event) => setVersionCandidate(event.target.value)}>
              <option value="">Candidate version</option>{documents.map((document) => <option value={document.id} key={document.id}>{document.filename}</option>)}
            </select>
            <button onClick={compareVersions} disabled={loading}>Compare versions</button>
          </div>
          {versionFindings.map((finding) => <article className="finding-card" key={finding.id}>
            <strong>{finding.status}</strong>
            {finding.base_text && <p><b>Base:</b> {finding.base_text}</p>}
            {finding.candidate_text && <p><b>Candidate:</b> {finding.candidate_text}</p>}
            <button onClick={() => reviewFinding(finding.id, 'accepted')}>Accept</button>
            <button onClick={() => reviewFinding(finding.id, 'rejected')}>Reject</button>
            {finding.review_status && <span> Review: {finding.review_status}</span>}
          </article>)}
        </section>}

        {active === 'Evaluation' && <section className="panel">
          <h2>Evaluation</h2>
          <p>Run version-finding evaluation against expert-marked gold findings supplied through the API.</p>
          <button onClick={runEvaluation} disabled={loading}>Evaluate current findings</button>
          {evaluationResult && <pre>{JSON.stringify(evaluationResult, null, 2)}</pre>}
        </section>}

        {active === 'Audit' && <section className="panel"><h2>Audit history</h2><div className="audit-filters"><input aria-label="Search audit" value={auditSearch} onChange={(event) => setAuditSearch(event.target.value)} placeholder="Search audit" /><select aria-label="Activity type" value={auditActivity} onChange={(event) => setAuditActivity(event.target.value)}><option value="">All activities</option><option>chat</option><option>comparison</option><option>gap_analysis</option></select><select aria-label="Document filter" value={auditDocument} onChange={(event) => setAuditDocument(event.target.value)}><option value="">All documents</option>{documents.map((document) => <option value={document.id} key={document.id}>{document.filename}</option>)}</select><input aria-label="From date" type="date" value={auditFrom} onChange={(event) => setAuditFrom(event.target.value)} /><input aria-label="To date" type="date" value={auditTo} onChange={(event) => setAuditTo(event.target.value)} /><button onClick={loadAudit}>Apply filters</button></div>{audit.length === 0 ? <div className="empty">No matching audit activity.</div> : audit.map((record) => <details className="audit-row" key={record.id}><summary>{record.activity_type} · {new Date(record.created_at).toLocaleString()}</summary><pre>{JSON.stringify({query: record.query, citations: record.citations, verification: record.verification, result: record.result}, null, 2)}</pre></details>)}</section>}
      </main>
    </div>
  )
}

export default App
