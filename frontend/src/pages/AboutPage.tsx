import { PageHeader, Panel } from '../components/ui'

const STEPS = [
  ['Предобработка', 'Текст очищается от HTML, нормализуется Unicode; ссылки, адреса и числа заменяются служебными метками.'],
  ['Признаки', 'TF-IDF слов, биграмм и символьных n-грамм: насколько слово характерно для данного сообщения.'],
  ['Классификация', 'Обученная модель вычисляет оценку; калибровка превращает её в вероятность фишинга.'],
  ['Индикаторы', 'Отдельно правила ищут ссылки, срочность, запрос паролей, угрозы — для объяснения, не для решения.'],
  ['Результат', 'Уровень риска по порогам, подобранным на валидационной выборке, пометки в тексте и рекомендации.'],
]

export function AboutPage() {
  return (
    <>
      <PageHeader title="О проекте">
        PhishGuard AI — курсовая работа на тему «Разработка системы выявления фишинговых
        сообщений с использованием методов искусственного интеллекта».
      </PageHeader>
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Panel title="Как работает анализ">
          <ol className="space-y-3 text-sm">
            {STEPS.map(([title, text], index) => (
              <li key={title} className="grid grid-cols-[1.75rem_1fr] gap-2">
                <span className="flex size-6 items-center justify-center rounded-full bg-signal-soft text-xs font-semibold text-signal">{index + 1}</span>
                <span><strong className="font-medium">{title}.</strong> {text}</span>
              </li>
            ))}
          </ol>
        </Panel>
        <Panel title="Конфиденциальность и безопасность">
          <ul className="list-disc space-y-2 pl-5 text-sm">
            <li>Сообщения обрабатываются локально и не передаются сторонним сервисам.</li>
            <li>По умолчанию сохраняется только результат, текст — только с вашего согласия.</li>
            <li>Ссылки анализируются статически: система никогда не открывает их.</li>
            <li>Историю можно удалить полностью или по одной записи.</li>
            <li>Проект носит образовательный и защитный характер.</li>
          </ul>
        </Panel>
        <Panel title="Технологии">
          <ul className="list-disc space-y-1 pl-5 text-sm">
            <li>Машинное обучение: Python, scikit-learn, pandas, NumPy.</li>
            <li>Backend: FastAPI, Pydantic, SQLAlchemy, SQLite.</li>
            <li>Frontend: React, TypeScript, Vite, Tailwind CSS, Recharts.</li>
            <li>Инфраструктура: Docker Compose, GitHub Actions, pytest, Vitest.</li>
          </ul>
        </Panel>
        <Panel title="Документация">
          <ul className="space-y-1 text-sm">
            <li><a className="text-signal underline" href="https://github.com/shinx719/phishguard-ai" target="_blank" rel="noreferrer">Репозиторий проекта на GitHub</a></li>
            <li><a className="text-signal underline" href="/docs" target="_blank" rel="noreferrer">Документация REST API (Swagger UI)</a></li>
          </ul>
        </Panel>
      </div>
    </>
  )
}
