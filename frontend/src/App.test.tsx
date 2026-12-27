import '@testing-library/jest-dom/vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('RegulaMind dashboard', () => {
  it('renders navigation and overview', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return new Response(JSON.stringify({ status: 'ok' }), { status: 200 })
      }
      if (url.endsWith('/api/documents')) {
        return new Response(JSON.stringify([]), { status: 200 })
      }
      return new Response('{}', { status: 200 })
    }))

    render(<App />)
    expect(await screen.findByText('Document library')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ask' })).toBeInTheDocument()
  })

  it('opens ask view', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      if (url.endsWith('/api/health')) {
        return new Response(JSON.stringify({ status: 'ok' }), { status: 200 })
      }
      if (url.endsWith('/api/documents')) {
        return new Response(JSON.stringify([]), { status: 200 })
      }
      return new Response('{}', { status: 200 })
    }))

    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }))
    await waitFor(() => expect(screen.getByText('Source-based answers')).toBeInTheDocument())
  })

  it('loads and counts documents from the backend response', async () => {
    const documents = [
      { id: '1', filename: 'one.pdf', document_type: 'EPAR', upload_timestamp: '2026-01-01', page_count: 2, processing_status: 'processed', chunk_count: 3, file_size: 100 },
      { id: '2', filename: 'two.pdf', document_type: 'SmPC', upload_timestamp: '2026-01-02', page_count: 4, processing_status: 'processed', chunk_count: 5, file_size: 200 },
    ]
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      expect(String(input)).toMatch(/^http:\/\/127\.0\.0\.1:8000/)
      const url = String(input)
      if (url.endsWith('/api/health')) return new Response(JSON.stringify({ status: 'ok', auth_enabled: false }), { status: 200 })
      if (url.endsWith('/api/documents')) return new Response(JSON.stringify(documents), { status: 200 })
      return new Response('{}', { status: 200 })
    }))

    render(<App />)
    expect(await screen.findByText('one.pdf')).toBeInTheDocument()
    expect(screen.getByText('two.pdf')).toBeInTheDocument()
  })

  it('shows an API error instead of zero document counts', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => {
      throw new Error('Failed to fetch')
    }))

    render(<App />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Failed to fetch')
    expect(screen.queryByText('No documents uploaded yet.')).not.toBeInTheDocument()
  })

  it('uploads a PDF with FormData and refreshes the document library', async () => {
    let uploaded = false
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url.endsWith('/api/health')) return new Response(JSON.stringify({ status: 'ok', auth_enabled: false }), { status: 200 })
      if (url.endsWith('/api/documents/upload')) {
        expect(init?.body).toBeInstanceOf(FormData)
        const headers = new Headers(init?.headers)
        expect(headers.has('Content-Type')).toBe(false)
        uploaded = true
        return new Response(JSON.stringify({ id: '3' }), { status: 200 })
      }
      if (url.endsWith('/api/documents')) {
        const documents = uploaded
          ? [{ id: '3', filename: 'uploaded.pdf', document_type: 'EPAR', upload_timestamp: '2026-01-03', page_count: 1, processing_status: 'uploaded', chunk_count: 0, file_size: 100 }]
          : []
        return new Response(JSON.stringify(documents), { status: 200 })
      }
      return new Response('{}', { status: 200 })
    }))

    const { container } = render(<App />)
    await screen.findByText('Document library')
    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['pdf'], 'uploaded.pdf', { type: 'application/pdf' })
    fireEvent.change(fileInput, { target: { files: [file] } })
    fireEvent.click(screen.getByRole('button', { name: 'Upload PDF' }))

    expect(await screen.findByText('uploaded.pdf')).toBeInTheDocument()
  })

  it('renders formatted answers and expandable filename/page citations', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url.endsWith('/api/health')) return new Response(JSON.stringify({ status: 'ok', auth_enabled: false }), { status: 200 })
      if (url.endsWith('/api/documents')) return new Response(JSON.stringify([{ id: 'ich', filename: 'ICH_Q9.pdf', document_type: 'EPAR', upload_timestamp: '2026-01-01', page_count: 29, processing_status: 'processed', chunk_count: 122, file_size: 100 }]), { status: 200 })
      if (url.endsWith('/api/chat') && init?.method === 'POST') {
        return new Response(JSON.stringify({
          answer: '## Summary\n\n1. QRM is formalized [Source 1].\n\n## Interpretation\n\nThis supports lifecycle use.',
          citations: [{ source: 1, chunk_id: 'c1', document_id: 'ich', document_name: 'ICH_Q9.pdf', page_number: 12, passage: 'Quality risk management supports lifecycle activities.' }],
          evidence: ['Quality risk management supports lifecycle activities.'],
          evidence_insufficient: false,
          verification: { summary: { status: 'verified', supported: 2, unsupported: 0, contradictory: 0 }, claims: [] },
        }), { status: 200 })
      }
      return new Response('{}', { status: 200 })
    }))

    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Ask' }))
    fireEvent.change(screen.getByPlaceholderText('Ask about regulatory evidence...'), { target: { value: 'What is QRM?' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ask RegulaMind' }))

    expect(await screen.findByRole('heading', { name: 'Summary' })).toBeInTheDocument()
    expect(screen.getByText(/QRM is formalized/)).toBeInTheDocument()
    expect(screen.getAllByText(/ICH_Q9.pdf/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Page 12/).length).toBeGreaterThan(0)
    expect(screen.getByRole('heading', { name: 'Retrieved Evidence' })).toBeInTheDocument()
    expect(screen.getByText('Source 1')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Expand passage' })).toBeInTheDocument()
  })

  it('renders an explicit abstention when evidence is missing', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url.endsWith('/api/health')) return new Response(JSON.stringify({ status: 'ok', auth_enabled: false }), { status: 200 })
      if (url.endsWith('/api/documents')) return new Response(JSON.stringify([]), { status: 200 })
      if (url.endsWith('/api/chat') && init?.method === 'POST') {
        return new Response(JSON.stringify({
          answer: '## Insufficient evidence\n\nI cannot answer reliably.',
          citations: [],
          evidence: [],
          evidence_insufficient: true,
          verification: { summary: { status: 'needs_review', supported: 0, unsupported: 1, contradictory: 0 }, claims: [{ claim: 'I cannot answer reliably.', status: 'unsupported' }] },
        }), { status: 200 })
      }
      return new Response('{}', { status: 200 })
    }))

    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Ask' }))
    fireEvent.change(screen.getByPlaceholderText('Ask about regulatory evidence...'), { target: { value: 'Unknown question' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ask RegulaMind' }))

    expect(await screen.findByText(/Insufficient evidence — the answer abstains rather than guessing/)).toBeInTheDocument()
    expect(screen.getByText('No passages were retrieved.')).toBeInTheDocument()
  })

  it('separates unsupported and contradicted factual claims in verification', async () => {
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url.endsWith('/api/health')) return new Response(JSON.stringify({ status: 'ok', auth_enabled: false }), { status: 200 })
      if (url.endsWith('/api/documents')) return new Response(JSON.stringify([]), { status: 200 })
      if (url.endsWith('/api/chat') && init?.method === 'POST') {
        return new Response(JSON.stringify({
          answer: 'Risk identification identifies hazards. Quarterly approval is required.',
          citations: [{ source: 1, document_id: 'ich', document_name: 'ICH_Q9.pdf', page_number: 8, passage: 'Risk identification identifies hazards.' }],
          evidence: ['Risk identification identifies hazards.'],
          verification: {
            summary: { status: 'needs_review', supported: 1, partially_supported: 0, unsupported: 1, contradictory: 1 },
            claims: [
              { claim: 'Quarterly approval is required.', status: 'unsupported', reason: 'No retrieved passage substantially supports this claim.' },
              { claim: 'Human approval is required.', status: 'contradicted', reason: 'A retrieved passage expresses a conflicting negation.' },
            ],
          },
        }), { status: 200 })
      }
      return new Response('{}', { status: 200 })
    }))

    render(<App />)
    fireEvent.click(await screen.findByRole('button', { name: 'Ask' }))
    fireEvent.change(screen.getByPlaceholderText('Ask about regulatory evidence...'), { target: { value: 'ICH Q9 verification' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ask RegulaMind' }))

    expect(await screen.findByText('Unsupported factual claims')).toBeInTheDocument()
    expect(screen.getByText('Contradicted factual claims')).toBeInTheDocument()
    expect(screen.getByText(/No retrieved passage substantially supports/)).toBeInTheDocument()
  })
})
