import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, BookOpen, ClipboardCheck, Eye, Layers, Pencil, Plus, Send, Users } from 'lucide-react'
import { api, errorMessage } from '../../api/client'
import { useFetch } from '../../api/useFetch'
import type { AttemptDetail, Category, CourseStatus, Level, Paginated, TeacherCourse } from '../../api/types'
import { Empty, ErrorBox, Loader, categoryIcon } from '../../components/ui'
import { LEVELS, accentFor, formatPrice, plural } from '../../utils/format'

export const STATUS_BADGES: Record<CourseStatus, string> = {
  draft: '',
  on_review: 'badge-warning',
  published: 'badge-success',
  rejected: 'badge-danger',
  archived: '',
}

export function isEditable(course: TeacherCourse) {
  return course.status === 'draft' || course.status === 'rejected'
}

export default function TeacherCourses() {
  const { data: courses, loading, error } = useFetch<TeacherCourse[]>('/teacher/courses/')
  const { data: categories } = useFetch<Category[]>('/categories/')
  const pending = useFetch<Paginated<AttemptDetail>>('/teacher/attempts/?status=pending_review')

  const list = courses ?? []
  const cards = [
    { label: 'курсів усього', value: list.length, Icon: BookOpen, color: '#2b6cff' },
    { label: 'опубліковано', value: list.filter((c) => c.status === 'published').length, Icon: Eye, color: '#18b26b' },
    { label: 'студентів', value: list.reduce((s, c) => s + c.students_count, 0), Icon: Users, color: '#a43ee0' },
    { label: 'тестів на перевірці', value: pending.data?.count ?? 0, Icon: ClipboardCheck, color: '#e09a00' },
  ]

  return (
    <>
      <div className="cabinet-head">
        <h1>Мої курси</h1>
        <div className="actions">
          <Link to="/teacher/attempts" className="btn btn-soft"><ClipboardCheck size={18} />Перевірка тестів</Link>
          <Link to="/teacher/courses/new" className="btn btn-primary"><Plus size={18} />Створити курс</Link>
        </div>
      </div>

      <div className="stat-cards" style={{ marginBottom: 22 }}>
        {cards.map(({ label, value, Icon, color }) => (
          <div key={label} className="stat-card">
            <span className="icon" style={{ background: `${color}1a`, color }}><Icon size={20} /></span>
            <div className="value">{value}</div>
            <div className="label">{label}</div>
          </div>
        ))}
      </div>

      <ErrorBox message={error} />
      {loading ? <Loader /> : list.length === 0 ? (
        <div className="card">
          <Empty title="У вас ще немає курсів" text="Створіть курс, додайте модулі з уроками й тестами та надішліть на модерацію.">
            <Link to="/teacher/courses/new" className="btn btn-primary"><Plus size={18} />Створити курс</Link>
          </Empty>
        </div>
      ) : list.map((course) => {
        const accent = accentFor(course.id)
        const slug = categories?.find((c) => c.id === course.category)?.slug ?? ''
        const Icon = categoryIcon(slug)
        const lessons = course.modules.reduce((s, m) => s + m.lessons.length, 0)
        return (
          <div key={course.id} className="course-row">
            <span className="avatar" style={{ width: 48, height: 48, ['--c' as string]: accent.main }}><Icon size={22} /></span>
            <div className="info">
              <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}>
                <span className="title">{course.title}</span>
                <span className={`badge ${STATUS_BADGES[course.status]}`}>{course.status_display}</span>
              </div>
              <div className="sub">
                {course.category_name} · {LEVELS[course.level]} · {formatPrice(course.price)} ·{' '}
                <Layers size={13} style={{ verticalAlign: -2 }} /> {course.modules.length} {plural(course.modules.length, ['модуль', 'модулі', 'модулів'])},{' '}
                {lessons} {plural(lessons, ['урок', 'уроки', 'уроків'])} ·{' '}
                <Users size={13} style={{ verticalAlign: -2 }} /> {course.students_count}
              </div>
              {course.status === 'rejected' && course.rejection_reason && (
                <div className="small" style={{ color: 'var(--danger)', marginTop: 6 }}>Причина відхилення: {course.rejection_reason}</div>
              )}
            </div>
            <div className="btns">
              {course.status === 'published' && (
                <Link to={`/courses/${course.id}`} className="btn" style={{ background: accent.soft, color: accent.text }}><Eye size={18} />На сайті</Link>
              )}
              <Link to={`/teacher/courses/${course.id}`} className="btn btn-accent" style={{ background: accent.main }}>
                {isEditable(course) ? <><Pencil size={17} />Редагувати</> : <>Відкрити</>}
              </Link>
            </div>
          </div>
        )
      })}
      {list.some((c) => c.status === 'draft') && (
        <p className="muted small" style={{ marginTop: 16 }}>
          <Send size={14} style={{ verticalAlign: -2 }} /> Чернетку бачите лише ви. Коли курс готовий — надішліть його на модерацію в редакторі.
        </p>
      )}
    </>
  )
}

export interface CourseFormValue {
  title: string
  description: string
  category: number | ''
  level: Level
  price: string
}

/** Main course fields: used both for a new course and in the editor. */
export function CourseFields({ value, onChange, categories, disabled }:
  { value: CourseFormValue; onChange: (v: CourseFormValue) => void; categories: Category[]; disabled?: boolean }) {
  return (
    <>
      <div className="field">
        <label>Назва курсу</label>
        <input className="input" required disabled={disabled} value={value.title} onChange={(e) => onChange({ ...value, title: e.target.value })} />
      </div>
      <div className="field">
        <label>Опис</label>
        <textarea className="textarea" required disabled={disabled} value={value.description} onChange={(e) => onChange({ ...value, description: e.target.value })} />
      </div>
      <div className="row" style={{ alignItems: 'flex-start', flexWrap: 'wrap' }}>
        <div className="field" style={{ flex: 1, minWidth: 180 }}>
          <label>Категорія</label>
          <select className="select" required disabled={disabled} value={value.category}
            onChange={(e) => onChange({ ...value, category: Number(e.target.value) })}>
            <option value="">Оберіть категорію</option>
            {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </div>
        <div className="field" style={{ flex: 1, minWidth: 160 }}>
          <label>Рівень</label>
          <select className="select" disabled={disabled} value={value.level} onChange={(e) => onChange({ ...value, level: e.target.value as Level })}>
            {Object.entries(LEVELS).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
          </select>
        </div>
        <div className="field" style={{ flex: 1, minWidth: 140 }}>
          <label>Ціна, грн</label>
          <input className="input" type="number" min={0} step={1} required disabled={disabled}
            value={value.price} onChange={(e) => onChange({ ...value, price: e.target.value })} />
        </div>
      </div>
    </>
  )
}

export function NewCourse() {
  const navigate = useNavigate()
  const { data: categories } = useFetch<Category[]>('/categories/')
  const [value, setValue] = useState<CourseFormValue>({ title: '', description: '', category: '', level: 'beginner', price: '0' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const res = await api.post<TeacherCourse>('/teacher/courses/', value)
      navigate(`/teacher/courses/${res.data.id}`)
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <>
      <Link to="/teacher" className="btn btn-ghost btn-sm" style={{ marginBottom: 14 }}><ArrowLeft size={16} />Мої курси</Link>
      <div className="cabinet-head"><h1>Новий курс</h1></div>
      <form className="card stack" style={{ maxWidth: 760 }} onSubmit={submit}>
        <CourseFields value={value} onChange={setValue} categories={categories ?? []} />
        <ErrorBox message={error} />
        <p className="muted small">Після створення ви перейдете в редактор, де можна додати модулі, уроки й тести.</p>
        <div><button className="btn btn-primary" disabled={busy}>{busy ? 'Створення…' : 'Створити і перейти до програми'}</button></div>
      </form>
    </>
  )
}
