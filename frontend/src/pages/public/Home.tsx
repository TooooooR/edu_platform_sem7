import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Award, BookOpen, ChevronLeft, ChevronRight, Code2, Globe, GraduationCap, Megaphone, Palette, Quote, Star, Users,
} from 'lucide-react'
import { useFetch } from '../../api/useFetch'
import type { CourseListItem, Paginated, PlatformStats, PublicReview, Teacher } from '../../api/types'
import CourseCard from '../../components/CourseCard'
import { Avatar, Loader, Stars } from '../../components/ui'
import { accentFor, initials, plural } from '../../utils/format'

const FLOATING_ICONS = [
  { Icon: Code2, style: { left: '6%', top: 70 } },
  { Icon: Palette, style: { left: '17%', top: 160 } },
  { Icon: Megaphone, style: { left: '9%', top: 290 } },
  { Icon: BookOpen, style: { right: '7%', top: 60 } },
  { Icon: Globe, style: { right: '15%', top: 190 } },
  { Icon: Award, style: { right: '6%', top: 300 } },
]

function Hero() {
  return (
    <section className="hero">
      {FLOATING_ICONS.map(({ Icon, style }, i) => (
        <span key={i} className="hero-floating" style={style}><Icon size={28} /></span>
      ))}
      <div className="hero-content">
        <h1>Онлайн-курси, які доводять до <span className="accent-text">результату</span></h1>
        <p className="hero-sub">
          Програмування, дизайн, маркетинг, мови та мікроконтролери від викладачів-практиків. Відеолекції,
          тести після кожного модуля та сертифікат, коли курс завершено.
        </p>
        <Link to="/catalog" className="btn btn-primary btn-lg hero-cta">Обрати курс <ChevronRight size={18} /></Link>
      </div>
    </section>
  )
}

/** Teachers carousel: one row, arrows and swipe/scroll, best rated first. */
function TeachersSection({ teachers }: { teachers: Teacher[] }) {
  const track = useRef<HTMLDivElement>(null)
  const [canPrev, setCanPrev] = useState(false)
  const [canNext, setCanNext] = useState(false)
  const sorted = [...teachers].sort((a, b) => (b.avg_rating ?? 0) - (a.avg_rating ?? 0) || b.students_count - a.students_count)

  const updateArrows = useCallback(() => {
    const el = track.current
    if (!el) return
    setCanPrev(el.scrollLeft > 12)
    setCanNext(el.scrollLeft + el.clientWidth < el.scrollWidth - 12)
  }, [])

  useEffect(() => {
    updateArrows()
    window.addEventListener('resize', updateArrows)
    return () => window.removeEventListener('resize', updateArrows)
  }, [updateArrows, teachers])

  const scroll = (direction: 1 | -1) => track.current?.scrollBy({ left: direction * track.current.clientWidth, behavior: 'smooth' })

  return (
    <section className="section" id="teachers">
      <div className="container">
        <div className="section-head">
          <span className="eyebrow">Викладачі</span>
          <h2>Навчайтеся у практиків</h2>
          <p>Кожен викладач веде курси з тієї сфери, у якій працює щодня.</p>
        </div>
        <div className="carousel">
          {canPrev && (
            <button className="carousel-arrow prev" onClick={() => scroll(-1)} aria-label="Попередні викладачі">
              <ChevronLeft size={22} />
            </button>
          )}
          <div className="carousel-track" ref={track} onScroll={updateArrows}>
            {sorted.map((t) => (
              <Link key={t.id} to={`/catalog?teacher=${t.id}`} className="card teacher-card">
                <div className="teacher-photo card-photo" style={{ ['--c' as string]: accentFor(t.id).main }}>
                  {initials(t.full_name)}
                </div>
                <h3>{t.full_name}</h3>
                <div className="tags">{t.categories.map((c) => <span key={c} className="badge">{c}</span>)}</div>
                <div className="meta">
                  <span><BookOpen size={15} />{t.courses_count} {plural(t.courses_count, ['курс', 'курси', 'курсів'])}</span>
                  <span><Users size={15} />{t.students_count} {plural(t.students_count, ['студент', 'студенти', 'студентів'])}</span>
                  {t.avg_rating !== null && <span><Star size={15} />{t.avg_rating}</span>}
                </div>
              </Link>
            ))}
          </div>
          {canNext && (
            <button className="carousel-arrow next" onClick={() => scroll(1)} aria-label="Наступні викладачі">
              <ChevronRight size={22} />
            </button>
          )}
        </div>
      </div>
    </section>
  )
}

function ResultsSection({ stats }: { stats: PlatformStats }) {
  const tiles = [
    { value: stats.students, label: 'студентів навчаються', Icon: Users, color: '#2b6cff' },
    { value: stats.courses, label: 'опублікованих курсів', Icon: BookOpen, color: '#a43ee0' },
    { value: stats.certificates, label: 'сертифікатів видано', Icon: Award, color: '#18b26b' },
  ]
  return (
    <section className="section section-alt" id="results">
      <div className="container">
        <div className="section-head">
          <span className="eyebrow">Результати</span>
          <h2>Цифри, які говорять самі за себе</h2>
          <p>Статистика платформи оновлюється в реальному часі.</p>
        </div>
        <div className="stats-grid">
          {tiles.map(({ value, label, Icon, color }) => (
            <div key={label} className="stat-tile">
              <span className="icon" style={{ background: `${color}1a`, color }}><Icon size={24} /></span>
              <div className="value">{value}</div>
              <div className="label">{label}</div>
            </div>
          ))}
          <div className="stat-tile highlight">
            <span className="icon" style={{ background: 'rgba(255,255,255,.18)' }}><Star size={24} /></span>
            <div className="value">{stats.avg_rating ?? '—'}</div>
            <div className="label">середня оцінка курсів</div>
          </div>
        </div>
      </div>
    </section>
  )
}

function PopularCourses({ courses }: { courses: CourseListItem[] }) {
  return (
    <section className="section">
      <div className="container">
        <div className="row-between" style={{ marginBottom: 32 }}>
          <div>
            <h2 style={{ fontSize: 36, fontWeight: 800, letterSpacing: -1 }}>Популярні курси</h2>
            <p className="muted" style={{ marginTop: 8 }}>Те, що зараз проходить найбільше студентів</p>
          </div>
          <Link to="/catalog" className="btn btn-soft">Весь каталог <ChevronRight size={18} /></Link>
        </div>
        <div className="grid-3">{courses.map((c) => <CourseCard key={c.id} course={c} />)}</div>
      </div>
    </section>
  )
}

function ReviewsSection({ reviews }: { reviews: PublicReview[] }) {
  return (
    <section className="section section-alt" id="reviews">
      <div className="container">
        <div className="section-head">
          <span className="eyebrow">Відгуки</span>
          <h2>Що кажуть студенти</h2>
        </div>
        <div className="grid-3">
          {reviews.map((r) => (
            <div key={r.id} className="card review-card">
              <div className="row-between">
                <Stars value={r.rating} size={18} />
                <Quote size={28} color="#d8d9e4" />
              </div>
              <p className="quote">{r.comment}</p>
              <div className="author">
                <Avatar name={r.student.full_name} id={r.student.id} size={42} />
                <div>
                  <div style={{ fontWeight: 600 }}>{r.student.full_name}</div>
                  <Link to={`/courses/${r.course_id}`} className="course-name">{r.course}</Link>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

export default function Home() {
  const teachers = useFetch<Teacher[]>('/teachers/')
  const stats = useFetch<PlatformStats>('/stats/')
  const courses = useFetch<Paginated<CourseListItem>>('/courses/?ordering=-students_count')
  const reviews = useFetch<PublicReview[]>('/reviews/latest/')

  return (
    <>
      <Hero />
      {teachers.loading ? <Loader /> : <TeachersSection teachers={teachers.data ?? []} />}
      {stats.data && <ResultsSection stats={stats.data} />}
      {courses.data && <PopularCourses courses={courses.data.results.slice(0, 6)} />}
      {reviews.data && reviews.data.length > 0 && <ReviewsSection reviews={reviews.data.slice(0, 6)} />}
      <section className="section">
        <div className="container">
          <div className="cta-banner">
            <div>
              <h2>Почніть навчання вже сьогодні</h2>
              <p>Зареєструйтеся, оберіть курс і отримайте перший сертифікат.</p>
            </div>
            <Link to="/register" className="btn btn-lg"><GraduationCap size={20} />Створити акаунт</Link>
          </div>
        </div>
      </section>
    </>
  )
}
