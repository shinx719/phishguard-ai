import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { SAMPLE } from '../test/fixtures'
import { AnalysisResultView } from './AnalysisResultView'
import { RiskBadge } from './RiskBadge'

describe('RiskBadge', () => {
  it('shows a text label, not only colour', () => {
    render(<RiskBadge level="medium" />)
    expect(screen.getByText('Средний риск')).toBeInTheDocument()
  })
})

describe('AnalysisResultView', () => {
  it('renders verdict, summary and recommendations', () => {
    render(<AnalysisResultView result={SAMPLE} />)
    expect(screen.getByRole('heading', { name: 'Фишинг' })).toBeInTheDocument()
    expect(screen.getByText(SAMPLE.explanation.summary)).toBeInTheDocument()
    expect(screen.getByText('Не переходите по ссылкам.')).toBeInTheDocument()
  })

  it('never renders message links or markup as HTML', () => {
    const { container } = render(<AnalysisResultView result={SAMPLE} />)
    expect(container.querySelector('a[href*="x.example"]')).toBeNull()
    expect(container.querySelector('b')).toBeNull()
    expect(container.textContent).toContain('<b>bold</b>')
  })

  it('shows indicator description when selected', () => {
    render(<AnalysisResultView result={SAMPLE} />)
    expect(screen.queryByText('В тексте есть ссылка.')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: /Сообщение содержит ссылку/ }))
    expect(screen.getByText('В тексте есть ссылка.')).toBeInTheDocument()
  })

  it('explains when text was not stored', () => {
    render(<AnalysisResultView result={{ ...SAMPLE, analyzed_text: null }} />)
    expect(screen.getByText(/Текст сообщения не сохранялся/)).toBeInTheDocument()
  })
})
