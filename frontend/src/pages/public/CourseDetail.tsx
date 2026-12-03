import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  Award, BarChart3, BookOpen, CheckCircle2, ChevronDown, ClipboardCheck, Clock, CreditCard, FileText,
  Layers, Lock, Paperclip, PlayCircle, ShieldCheck, Users,
} from 'lucide-react'
import { api, errorMessage } from '../../api/client'
import { useFetch } from '../../api/useFetch'
import type { CourseDetail as Course, LessonType, Review } from '../../api/types'
import { useAuth } from '../../auth/AuthContext'
import { Avatar, ErrorBox, Loader, Modal, Rating, Stars, categoryIcon } from '../../components/ui'
import { accentFor, formatDate, formatDuration, formatPrice, plural } from '../../utils/format'

export const LESSON_ICONS: Record<LessonType, typeof PlayCircle> = {
  video: PlayCircle,
  text: FileText,
  file: Paperclip,
}

function Programme({ course }: { course: Course }) {
  const [open, setOpen] = useState<number[]>(course.modules.slice(0, 1).map((m) => m.id))
  const toggle = (id: number) => setOpen(open.includes(id) ? open.filter((x) => x !== id) : [...open, id])

  return (
    <div className="stack" style={{ gap: 12 }}>
      {course.modules.map((m, index) => (
        <div key={m.id} className="module-item">
          <button className="module-head" onClick={() => toggle(m.id)}>
            <span className="module-num">{index + 1}</span>
            <span className="title">
              {m.title}
              <span className="muted small" style={{ display: 'block', fontWeight: 400 }}>
                {m.lessons.length} {plural(m.lessons.length, ['урок', 'уроки', 'уроків'])}
                {m.quiz && ' · тест'}
              </span>
            </span>
            <ChevronDown size={20} style={{ transform: open.includes(m.id) ? 'rotate(180deg)' : 'none', transition: '.2s' }} />
          </button>
          {open.includes(m.id) && (
            <ul className="module-lessons">
              {m.description && <li className="muted" style={{ borderTop: 'none' }}>{m.description}</li>}
              {m.lessons.map((l) => {
                const Icon = LESSON_ICONS[l.lesson_type]
                return (
                  <li key={l.id}><Icon size={18} />{l.title}<span className="dur">{l.duration_min} хв</span></li>
                )
              })}
              {m.quiz && (
                <li><ClipboardCheck size={18} style={{ color: 'var(--primary)' }} />
                  {m.quiz.title}
                  <span className="dur">{m.quiz.questions_count} {plural(m.quiz.questions_count, ['питання', 'питання', 'питань'])}</span>
                </li>
              )}
            </ul>
          )}
        </div>
      ))}
    </div>
  )
}

function PaymentModal({ course, onClose, onPaid }: { course: Course; onClose: () => void; onPaid: () => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const free = Number(course.price) === 0

  async function pay(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.post(`/courses/${course.id}/enroll/`)
      onPaid()
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <Modal title={free ? 'Запис на курс' : 'Оплата курсу'} onClose={onClose}>
      <form className="stack" onSubmit={pay}>
        <div className="card" style={{ background: 'var(--bg)', boxShadow: 'none', padding: 18 }}>
          <div style={{ fontWeight: 600 }}>{course.title}</div>
          <div className="row-between" style={{ marginTop: 8 }}>
            <span className="muted small">До сплати</span>
            <span style={{ fontSize: 22, fontWeight: 800 }}>{formatPrice(course.price)}</span>
          </div>
        </div>
        {!free && (
          <>
            <div className="field">
              <label>Номер картки</label>
              <div className="input-icon">
                <CreditCard size={18} />
                <input className="input" defaultValue="4242 4242 4242 4242" readOnly />
              </div>
            </div>
            <div className="row">
              <div className="field" style={{ flex: 1 }}><label>Термін дії</label><input className="input" defaultValue="12/29" readOnly /></div>
              <div className="field" style={{ flex: 1 }}><label>CVV</label><input className="input" defaultValue="•••" readOnly /></div>
            </div>
            <div className="alert alert-info row" style={{ gap: 8 }}>
              <ShieldCheck size={18} /> Демонстраційна оплата: кошти не списуються.
            </div>
          </>
        )}
        <ErrorBox message={error} />
        <button className="btn btn-primary btn-lg btn-block" disabled={busy}>
          {busy ? 'Обробка…' : free ? 'Записатися' : `Оплатити ${formatPrice(course.price)}`}
        </button>
      </form>
    </Modal>
  )
}

function ReviewForm({ courseId, onSaved }: { courseId: number; onSaved: () => void }) {
  const [rating, setRating] = useState(5)
  const [comment, setComment] = useState('')
  const [error, setError] = useState('')

  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await api.post(`/courses/${courseId}/reviews/`, { rating, comment })
      setComment('')
      onSaved()
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  return (
    <form className="card stack" onSubmit={submit}>
      <h3 style={{ fontSize: 18 }}>Оцініть курс</h3>
      <Stars value={rating} onChange={setRating} />
      <textarea className="textarea" placeholder="Що сподобалось, що можна покращити?"
        value={comment} onChange={(e) => setComment(e.target.value)} />
      <ErrorBox message={error} />
      <div><button className="btn btn-primary">Надіслати відгук</button></div>
    </form>
  )
}

/**
 * Course page with the programme preview (available to guests), enrollment with a simulated
 * payment and reviews. `learnPath` is where "continue learning" leads for an enrolled student.
 */
export default function CourseDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const { data: course, loading, error, reload } = useFetch<Course>(`/courses/${id}/`)
  const reviews = useFetch<Review[]>(`/courses/${id}/reviews/`)
  const [paying, setPaying] = useState(false)

  if (loading) return <Loader />
  if (error || !course) return <div className="container" style={{ padding: '40px 0' }}><ErrorBox message={error || 'Курс не знайдено'} /></div>

  const accent = accentFor(course.id)
  const Icon = categoryIcon(course.category.slug)
  const lessonsCount = course.modules.reduce((sum, m) => sum + m.lessons.length, 0)
  const quizzesCount = course.modules.filter((m) => m.quiz).length
  const learnPath = `/student/courses/${course.id}`
  const alreadyReviewed = reviews.data?.some((r) => r.student.id === user?.id)

  function buyButton() {
    if (!course) return null
    if (course.is_enrolled) {
      return <button className="btn btn-primary btn-lg btn-block" onClick={() => navigate(learnPath)}>Продовжити навчання</button>
    }
    if (!user) {
      return (
        <Link to={`/login?next=/courses/${course.id}`} className="btn btn-primary btn-lg btn-block">
          <Lock size={18} />Увійдіть, щоб записатися
        </Link>
      )
    }
    if (user.role !== 'student') {
      return <div className="alert alert-info">Записатися на курс може лише студент.</div>
    }
    return (
      <button className="btn btn-primary btn-lg btn-block" onClick={() => setPaying(true)}>
        {Number(course.price) === 0 ? 'Записатися безкоштовно' : 'Купити курс'}
      </button>
    )
  }

  return (
    <div className="container" style={{ padding: '32px 0 80px' }}>
      <div className="course-hero" style={{ background: accent.soft }}>
        <div>
          <div className="row" style={{ gap: 8 }}>
            <span className="badge" style={{ background: accent.main, color: '#fff' }}><Icon size={14} />{course.category.name}</span>
            <span className="badge" style={{ background: 'rgba(255,255,255,.75)' }}><BarChart3 size={14} />{course.level_display}</span>
          </div>
          <h1>{course.title}</h1>
          <p className="desc">{course.description}</p>
          <div className="row" style={{ marginTop: 24 }}>
            <Avatar name={course.teacher.full_name} id={course.teacher.id} size={48} />
            <div>
              <div className="muted small">Викладач</div>
              <Link to={`/catalog?teacher=${course.teacher.id}`} style={{ fontWeight: 600 }}>{course.teacher.full_name}</Link>
            </div>
          </div>
          <div className="course-facts">
            <span><Layers size={18} />{course.modules.length} {plural(course.modules.length, ['модуль', 'модулі', 'модулів'])}</span>
            <span><BookOpen size={18} />{lessonsCount} {plural(lessonsCount, ['урок', 'уроки', 'уроків'])}</span>
            <span><Clock size={18} />{formatDuration(course.duration_min)}</span>
            <span><Users size={18} />{course.students_count} {plural(course.students_count, ['студент', 'студенти', 'студентів'])}</span>
            <Rating value={course.avg_rating} />
          </div>
        </div>

        <div className="card buy-card">
          <div className="price">{formatPrice(course.price)}</div>
          {buyButton()}
          <ul>
            <li><CheckCircle2 size={16} color="var(--success)" />Доступ до всіх {lessonsCount} уроків</li>
            <li><CheckCircle2 size={16} color="var(--success)" />{quizzesCount} {plural(quizzesCount, ['тест', 'тести', 'тестів'])} після модулів</li>
            <li><Award size={16} color="var(--success)" />Сертифікат після завершення</li>
          </ul>
        </div>
      </div>

      <div className="course-layout">
        <div className="stack" style={{ gap: 40 }}>
          <section>
            <h2 style={{ fontSize: 28, marginBottom: 20 }}>Програма курсу</h2>
            <Programme course={course} />
          </section>

          <section className="stack">
            <h2 style={{ fontSize: 28 }}>Відгуки <span className="muted">{reviews.data?.length ?? 0}</span></h2>
            {course.is_enrolled && user?.role === 'student' && !alreadyReviewed && (
              <ReviewForm courseId={course.id} onSaved={() => { reviews.reload(); reload() }} />
            )}
            {reviews.data?.length === 0 && <p className="muted">Відгуків ще немає.</p>}
            {reviews.data?.map((r) => (
              <div key={r.id} className="card" style={{ padding: 20 }}>
                <div className="row-between">
                  <div className="row">
                    <Avatar name={r.student.full_name} id={r.student.id} size={38} />
                    <div>
                      <div style={{ fontWeight: 600 }}>{r.student.full_name}</div>
                      <div className="muted small">{formatDate(r.created_at)}</div>
                    </div>
                  </div>
                  <Stars value={r.rating} size={16} />
                </div>
                {r.comment && <p style={{ marginTop: 12 }}>{r.comment}</p>}
              </div>
            ))}
          </section>
        </div>
      </div>

      {paying && (
        <PaymentModal course={course} onClose={() => setPaying(false)} onPaid={() => navigate(learnPath)} />
      )}
    </div>
  )
}
