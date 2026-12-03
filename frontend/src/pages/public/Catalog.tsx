import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ChevronLeft, ChevronRight, Search, SearchX } from 'lucide-react'
import { useFetch } from '../../api/useFetch'
import type { Category, CourseListItem, Paginated, Teacher } from '../../api/types'
import CourseCard from '../../components/CourseCard'
import { Empty, ErrorBox, Loader } from '../../components/ui'
import { LEVELS, plural } from '../../utils/format'

const ORDERINGS = [
  { value: '-published_at', label: 'Спочатку нові' },
  { value: '-students_count', label: 'Найпопулярніші' },
  { value: '-avg_rating', label: 'Найвищий рейтинг' },
  { value: 'price', label: 'Дешевші' },
  { value: '-price', label: 'Дорожчі' },
]

/**
 * Course catalog: categories, search (title / teacher), level, teacher, sorting.
 * Filters are kept in the URL (?category=design&level=beginner), so a filtered page can be shared.
 * `linkPrefix` lets the student cabinet reuse this page with its own course links.
 */
export default function Catalog({ linkPrefix = '/courses', embedded = false }: { linkPrefix?: string; embedded?: boolean }) {
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState(params.get('search') ?? '')
  const { data: categories } = useFetch<Category[]>('/categories/')
  const { data: teachers } = useFetch<Teacher[]>('/teachers/')

  const query = new URLSearchParams(params)
  if (!query.get('ordering')) query.set('ordering', '-published_at')
  const { data, loading, error } = useFetch<Paginated<CourseListItem>>(`/courses/?${query}`)

  function setFilter(name: string, value: string) {
    const next = new URLSearchParams(params)
    if (value) next.set(name, value)
    else next.delete(name)
    if (name !== 'page') next.delete('page')
    setParams(next)
  }

  // search after the user stops typing for 400 ms
  useEffect(() => {
    const timer = setTimeout(() => {
      if (search !== (params.get('search') ?? '')) setFilter('search', search)
    }, 400)
    return () => clearTimeout(timer)
  }, [search]) // eslint-disable-line react-hooks/exhaustive-deps

  const page = Number(params.get('page') ?? 1)
  const category = params.get('category') ?? ''

  return (
    <div className={embedded ? '' : 'container'} style={{ paddingBottom: embedded ? 0 : 80 }}>
      <div className="page-head" style={embedded ? { paddingTop: 0 } : undefined}>
        <h1>Каталог курсів</h1>
        <p>Оберіть напрям, рівень і викладача. Програму курсу можна переглянути до оплати.</p>
      </div>

      <div className="filters">
        <div className="chips">
          <button className={`chip ${!category ? 'active' : ''}`} onClick={() => setFilter('category', '')}>Усі напрями</button>
          {categories?.map((c) => (
            <button key={c.id} className={`chip ${category === c.slug ? 'active' : ''}`}
              onClick={() => setFilter('category', c.slug)}>{c.name}</button>
          ))}
        </div>
        <div className="filters-row">
          <div className="input-icon">
            <Search size={18} />
            <input className="input" placeholder="Пошук за назвою або викладачем"
              value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <select className="select" value={params.get('level') ?? ''} onChange={(e) => setFilter('level', e.target.value)}>
            <option value="">Будь-який рівень</option>
            {Object.entries(LEVELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <select className="select" value={params.get('teacher') ?? ''} onChange={(e) => setFilter('teacher', e.target.value)}>
            <option value="">Усі викладачі</option>
            {teachers?.map((t) => <option key={t.id} value={t.id}>{t.full_name}</option>)}
          </select>
          <select className="select" value={query.get('ordering') ?? ''} onChange={(e) => setFilter('ordering', e.target.value)}>
            {ORDERINGS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </div>
      </div>

      <ErrorBox message={error} />
      {loading && !data ? <Loader /> : data && (
        data.count === 0 ? (
          <Empty icon={SearchX} title="Нічого не знайдено" text="Спробуйте змінити фільтри або пошуковий запит." />
        ) : (
          <>
            <p className="muted small" style={{ marginBottom: 16 }}>
              Знайдено {data.count} {plural(data.count, ['курс', 'курси', 'курсів'])}
            </p>
            <div className="grid-3" style={{ opacity: loading ? 0.6 : 1 }}>
              {data.results.map((c) => <CourseCard key={c.id} course={c} to={`${linkPrefix}/${c.id}`} />)}
            </div>
            {(data.next || data.previous) && (
              <div className="pagination">
                <button className="icon-btn" disabled={!data.previous} onClick={() => setFilter('page', String(page - 1))}>
                  <ChevronLeft size={18} />
                </button>
                <span className="small">Сторінка {page} з {Math.ceil(data.count / 12)}</span>
                <button className="icon-btn" disabled={!data.next} onClick={() => setFilter('page', String(page + 1))}>
                  <ChevronRight size={18} />
                </button>
              </div>
            )}
          </>
        )
      )}
    </div>
  )
}
