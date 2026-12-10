import { Link } from 'react-router-dom'
import { EmptyState } from '../components/ui'

export function NotFoundPage() {
  return (
    <EmptyState title="Страница не найдена">
      Такого адреса нет. Вернитесь на <Link to="/" className="text-signal underline">обзор</Link>.
    </EmptyState>
  )
}
