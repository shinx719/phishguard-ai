import { ArrowLeft, Trash2 } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { AnalysisResultView } from '../components/AnalysisResultView'
import { Button, ErrorState, Loading, Panel } from '../components/ui'
import { dateTime } from '../lib/format'
import { useAsync } from '../lib/useAsync'

export function HistoryDetailPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const { data, error, loading, reload } = useAsync(() => api.historyItem(id), [id])
  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <Link to="/history" className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-ink">
          <ArrowLeft className="size-4" aria-hidden />
          К истории проверок
        </Link>
        {data && (
          <Button variant="danger" onClick={async () => {
            await api.deleteHistoryItem(id)
            navigate('/history')
          }}>
            <Trash2 className="size-4" aria-hidden />
            Удалить запись
          </Button>
        )}
      </div>
      <h1 className="mb-1 text-2xl font-semibold tracking-tight">Проверка №{id}</h1>
      {data && <p className="mb-6 text-sm text-muted">{dateTime(data.created_at)}</p>}
      {error && <ErrorState error={error} onRetry={reload} />}
      {loading && !data && <Loading />}
      {data && <Panel><AnalysisResultView result={data} /></Panel>}
    </>
  )
}
