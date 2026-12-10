import {
  BarChart3,
  BrainCircuit,
  History,
  Info,
  LayoutDashboard,
  Menu,
  Moon,
  ScanSearch,
  ShieldCheck,
  Sun,
  X,
} from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { api } from '../api/client'
import { useAsync } from '../lib/useAsync'
import { useTheme } from '../lib/theme'

const NAV = [
  { to: '/', label: 'Обзор', icon: LayoutDashboard, end: true },
  { to: '/analyze', label: 'Анализ сообщения', icon: ScanSearch },
  { to: '/history', label: 'История проверок', icon: History },
  { to: '/statistics', label: 'Статистика', icon: BarChart3 },
  { to: '/model', label: 'Модель ИИ', icon: BrainCircuit },
  { to: '/about', label: 'О проекте', icon: Info },
]

function SystemStatus() {
  const { data, error } = useAsync(() => api.health(), [])
  const ok = data?.status === 'ok'
  const label = error ? 'API недоступен' : !data ? 'Проверка…' : ok ? 'Система работает' : 'Модель не загружена'
  return (
    <p className="flex items-center gap-2 text-xs text-muted" role="status">
      <span
        className={`size-2 rounded-full ${error || (data && !ok) ? 'bg-high' : ok ? 'bg-low' : 'bg-muted'}`}
        aria-hidden
      />
      {label}
      {data?.model_version && <span className="ml-auto">модель v{data.model_version}</span>}
    </p>
  )
}

export function Layout() {
  const [theme, toggleTheme] = useTheme()
  const [open, setOpen] = useState(false)
  const ThemeIcon = theme === 'dark' ? Sun : Moon

  const nav = (
    <nav aria-label="Основная навигация" className="flex flex-col gap-0.5">
      {NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={() => setOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-md px-3 py-2 text-sm transition ${isActive ? 'bg-signal-soft font-medium text-signal' : 'text-muted hover:bg-sunken hover:text-ink'}`
          }
        >
          <Icon className="size-4" aria-hidden />
          {label}
        </NavLink>
      ))}
    </nav>
  )

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[16rem_minmax(0,1fr)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2">
        Перейти к содержимому
      </a>
      <aside className="border-line bg-surface lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-r">
        <div className="flex items-center justify-between gap-2 border-b border-line px-5 py-4 lg:border-b-0">
          <span className="flex items-center gap-2 font-semibold">
            <ShieldCheck className="size-5 text-signal" aria-hidden />
            PhishGuard AI
          </span>
          <button
            type="button"
            className="rounded-md p-2 text-muted hover:bg-sunken lg:hidden"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-label={open ? 'Закрыть меню' : 'Открыть меню'}
          >
            {open ? <X className="size-5" /> : <Menu className="size-5" />}
          </button>
        </div>
        <div className={`${open ? 'block' : 'hidden'} border-b border-line px-3 py-3 lg:block lg:flex-1 lg:border-b-0`}>
          {nav}
        </div>
        <div className={`${open ? 'flex' : 'hidden'} flex-col gap-3 border-t border-line px-5 py-4 lg:flex`}>
          <SystemStatus />
          <button
            type="button"
            onClick={toggleTheme}
            className="flex items-center gap-2 rounded-md text-sm text-muted hover:text-ink"
          >
            <ThemeIcon className="size-4" aria-hidden />
            {theme === 'dark' ? 'Светлая тема' : 'Тёмная тема'}
          </button>
        </div>
      </aside>
      <main id="main" className="mx-auto w-full max-w-[90rem] px-4 py-6 sm:px-6 lg:px-10 lg:py-8">
        <Outlet />
      </main>
    </div>
  )
}
