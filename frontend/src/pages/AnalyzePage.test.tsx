import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SAMPLE } from '../test/fixtures'
import { AnalyzePage } from './AnalyzePage'

function mockFetch(handler: (url: string, init?: RequestInit) => Response) {
  const fn = vi.fn((url: string, init?: RequestInit) => Promise.resolve(handler(url, init)))
  vi.stubGlobal('fetch', fn)
  return fn
}
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

function renderPage() {
  return render(<MemoryRouter><AnalyzePage /></MemoryRouter>)
}

afterEach(() => vi.unstubAllGlobals())

describe('AnalyzePage', () => {
  it('disables analysis for empty input and enables it after a demo is chosen', async () => {
    mockFetch(() => json({ history_enabled: true, store_text_by_default: false }))
    renderPage()
    const submit = screen.getByRole('button', { name: 'Проверить сообщение' })
    expect(submit).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: /Подозрительное сообщение/ }))
    expect((screen.getByLabelText('Текст сообщения') as HTMLTextAreaElement).value).toContain('Northwind')
    expect(submit).toBeEnabled()
  })

  it('sends the text and shows the result', async () => {
    const fetchMock = mockFetch((url) =>
      url.endsWith('/settings') ? json({ history_enabled: true, store_text_by_default: false }) : json(SAMPLE),
    )
    renderPage()
    fireEvent.change(screen.getByLabelText('Текст сообщения'), { target: { value: 'Verify now' } })
    fireEvent.click(screen.getByRole('button', { name: 'Проверить сообщение' }))
    expect(await screen.findByRole('heading', { name: 'Фишинг' })).toBeInTheDocument()
    const call = fetchMock.mock.calls.find(([url]) => url.endsWith('/analyze'))!
    expect(JSON.parse(String(call[1]?.body))).toEqual({ text: 'Verify now', save_to_history: true, store_text: false })
  })

  it('shows API errors', async () => {
    mockFetch((url) =>
      url.endsWith('/settings')
        ? json({ history_enabled: true, store_text_by_default: false })
        : json({ error: { code: 'model_unavailable', message: 'Модель не загружена' } }, 503),
    )
    renderPage()
    fireEvent.change(screen.getByLabelText('Текст сообщения'), { target: { value: 'hello' } })
    fireEvent.click(screen.getByRole('button', { name: 'Проверить сообщение' }))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Модель не загружена'))
  })

  it('warns when the text is too long', () => {
    mockFetch(() => json({ history_enabled: true, store_text_by_default: false }))
    renderPage()
    fireEvent.change(screen.getByLabelText('Текст сообщения'), { target: { value: 'x'.repeat(10_001) } })
    expect(screen.getByText(/сократите текст/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Проверить сообщение' })).toBeDisabled()
  })
})
