import { segment, type Annotation } from '../lib/highlight'

/**
 * Renders message text as plain text with <mark> evidence. Content is never
 * interpreted as HTML and links are never rendered as clickable anchors.
 */
export function HighlightedText({
  text,
  annotations,
  activeKey,
  onSelect,
}: {
  text: string
  annotations: Annotation[]
  activeKey: string | null
  onSelect: (key: string) => void
}) {
  return (
    <div className="max-h-[28rem] overflow-auto whitespace-pre-wrap break-words rounded-lg border border-line bg-sunken/60 p-4 font-serif text-[0.95rem] leading-7">
      {segment(text, annotations).map((part, index) => {
        if (part.annotations.length === 0) return <span key={index}>{part.text}</span>
        const active = part.annotations.find((a) => a.key === activeKey)
        const top = active ?? part.annotations[0]
        return (
          <mark
            key={index}
            title={part.annotations.map((a) => a.title).join('\n')}
            onClick={() => onSelect(top.key)}
            className={`evidence evidence-${top.tone} cursor-pointer ${active ? 'evidence-active' : ''}`}
          >
            {part.text}
          </mark>
        )
      })}
    </div>
  )
}
