export interface Annotation {
  key: string
  start: number
  end: number
  tone: 'high' | 'medium' | 'low' | 'model'
  title: string
}

export interface Segment {
  text: string
  annotations: Annotation[]
}

const PRIORITY: Record<Annotation['tone'], number> = { high: 3, medium: 2, low: 1, model: 0 }

/** Split text into segments, each carrying the annotations that cover it. */
export function segment(text: string, annotations: Annotation[]): Segment[] {
  const valid = annotations.filter((a) => a.start >= 0 && a.end <= text.length && a.start < a.end)
  const cuts = new Set<number>([0, text.length])
  for (const a of valid) {
    cuts.add(a.start)
    cuts.add(a.end)
  }
  const points = [...cuts].sort((a, b) => a - b)
  const segments: Segment[] = []
  for (let i = 0; i < points.length - 1; i++) {
    const [from, to] = [points[i], points[i + 1]]
    const covering = valid
      .filter((a) => a.start <= from && a.end >= to)
      .sort((a, b) => PRIORITY[b.tone] - PRIORITY[a.tone])
    segments.push({ text: text.slice(from, to), annotations: covering })
  }
  return segments
}
