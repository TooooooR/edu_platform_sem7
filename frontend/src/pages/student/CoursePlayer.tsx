import { useState, type FormEvent } from 'react'
import { Link, NavLink, Outlet, useNavigate, useOutletContext, useParams } from 'react-router-dom'
import {
  ArrowLeft, Award, CheckCircle2, ChevronRight, Circle, ClipboardCheck, Clock, Download, FileText, Hourglass,
  PartyPopper, RotateCcw, XCircle,
} from 'lucide-react'
import { api, errorMessage } from '../../api/client'
import { useFetch } from '../../api/useFetch'
import type { AttemptDetail, EnrollmentDetail, LessonDetail, StudentQuiz } from '../../api/types'
import { Empty, ErrorBox, Loader, ProgressBar } from '../../components/ui'
import { LESSON_TYPES, accentFor, formatDate } from '../../utils/format'
import { LESSON_ICONS } from '../public/CourseDetail'

interface PlayerContext {
  enrollment: EnrollmentDetail
  reload: () => Promise<void>
}

interface Step {
  kind: 'lessons' | 'quizzes'
  id: number
  title: string
  done: boolean
}

/** All lessons and quizzes of the course in order — for "next" buttons and "continue". */
function flatSteps(enrollment: EnrollmentDetail): Step[] {
  return enrollment.modules.flatMap((m) => [
    ...m.lessons.map((l) => ({ kind: 'lessons' as const, id: l.id, title: l.title, done: l.completed })),
    ...(m.quiz ? [{ kind: 'quizzes' as const, id: m.quiz.id, title: m.quiz.title, done: m.quiz.passed }] : []),
  ])
}

function nextStep(enrollment: EnrollmentDetail, kind: string, id: number) {
  const steps = flatSteps(enrollment)
  const index = steps.findIndex((s) => s.kind === kind && s.id === id)
  return steps[index + 1]
}

/**
 * Learning page: course tree with the student's progress on the left (built by the Composite
 * on the backend), the current lesson or quiz on the right.
 */
export default function CoursePlayer() {
  const { courseId } = useParams()
  const { data: enrollment, loading, error, reload } = useFetch<EnrollmentDetail>(`/me/enrollments/${courseId}/`)

  if (loading && !enrollment) return <Loader />
  if (error || !enrollment) {
    return (
      <div className="card">
        <Empty title="Курс не знайдено" text="Можливо, ви ще не записані на цей курс або посилання застаріло.">
          <Link to="/student" className="btn btn-primary">До моїх курсів</Link>
        </Empty>
      </div>
    )
  }

  const accent = accentFor(enrollment.course.id)
  const base = `/student/courses/${courseId}`

  return (
    <>
      <Link to="/student" className="btn btn-ghost btn-sm" style={{ marginBottom: 14 }}><ArrowLeft size={16} />Мої курси</Link>
      <div className="player">
        <aside className="card player-nav">
          <Link to={base}><h3>{enrollment.course.title}</h3></Link>
          <div className="row" style={{ marginTop: 12, fontSize: 13, fontWeight: 600 }}>
            <div style={{ flex: 1 }}><ProgressBar value={enrollment.progress} color={accent.main} /></div>
            {Math.round(enrollment.progress)}%
          </div>
          {enrollment.modules.map((m, i) => (
            <div key={m.id} className="player-module">
              <div className="player-module-title">
                <span>{i + 1}. {m.title}</span>
                <span>{Math.round(m.progress)}%</span>
              </div>
              {m.lessons.map((l) => {
                const Icon = LESSON_ICONS[l.lesson_type]
                return (
                  <NavLink key={l.id} to={`${base}/lessons/${l.id}`} className="player-item">
                    {l.completed ? <CheckCircle2 size={18} className="state done" /> : <Circle size={18} className="state" />}
                    <span style={{ flex: 1 }}>{l.title}</span>
                    <Icon size={15} color="var(--muted)" />
                  </NavLink>
                )
              })}
              {m.quiz && (
                <NavLink to={`${base}/quizzes/${m.quiz.id}`} className="player-item">
                  {m.quiz.passed ? <CheckCircle2 size={18} className="state done" /> : <Circle size={18} className="state" />}
                  <span style={{ flex: 1 }}>{m.quiz.title}</span>
                  <ClipboardCheck size={15} color="var(--primary)" />
                </NavLink>
              )}
            </div>
          ))}
        </aside>
        <section className="card player-content">
          <Outlet context={{ enrollment, reload } satisfies PlayerContext} />
        </section>
      </div>
    </>
  )
}

/** Course start page: overall progress, "continue" button, certificate when completed. */
export function CourseOverview() {
  const { enrollment } = useOutletContext<PlayerContext>()
  const steps = flatSteps(enrollment)
  const next = steps.find((s) => !s.done)
  const done = steps.filter((s) => s.done).length
  const base = `/student/courses/${enrollment.course.id}`

  if (enrollment.status === 'completed') {
    return (
      <Empty icon={PartyPopper} title="Курс завершено!"
        text={`Сертифікат № ${enrollment.certificate_number} уже у вашому кабінеті.`}>
        <div className="row" style={{ justifyContent: 'center' }}>
          <Link to="/student/certificates" className="btn btn-primary"><Award size={18} />Мої сертифікати</Link>
          <Link to={`/student/catalog/${enrollment.course.id}`} className="btn btn-outline">Залишити відгук</Link>
        </div>
      </Empty>
    )
  }

  return (
    <div className="stack" style={{ gap: 20 }}>
      <span className="badge badge-primary" style={{ alignSelf: 'flex-start' }}>{enrollment.course.category}</span>
      <h1 style={{ margin: 0 }}>{enrollment.course.title}</h1>
      <p className="muted">Викладач: {enrollment.course.teacher.full_name} · записані з {formatDate(enrollment.enrolled_at)}</p>
      <div className="stat-cards">
        <div className="stat-card"><div className="value">{Math.round(enrollment.progress)}%</div><div className="label">прогрес курсу</div></div>
        <div className="stat-card"><div className="value">{done} / {steps.length}</div><div className="label">кроків пройдено</div></div>
        <div className="stat-card"><div className="value">{enrollment.modules.length}</div><div className="label">модулів</div></div>
      </div>
      <p className="muted">Після кожного модуля — тест. Коли всі уроки й тести пройдено, сертифікат видається автоматично.</p>
      {next && (
        <div>
          <Link to={`${base}/${next.kind}/${next.id}`} className="btn btn-primary btn-lg">
            {done === 0 ? 'Почати навчання' : 'Продовжити'}: {next.title} <ChevronRight size={18} />
          </Link>
        </div>
      )}
    </div>
  )
}

function VideoPlayer({ url }: { url: string }) {
  const youtube = url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/)([\w-]{11})/)
  return (
    <div className="video-frame">
      {youtube
        ? <iframe src={`https://www.youtube.com/embed/${youtube[1]}`} title="video" allowFullScreen />
        : <video src={url} controls />}
    </div>
  )
}

// key = id: a fresh component (and state) for every lesson / quiz
export function LessonPage() {
  const { lessonId } = useParams()
  return <LessonView key={lessonId} />
}

export function QuizPage() {
  const { quizId } = useParams()
  return <QuizView key={quizId} />
}

function LessonView() {
  const { lessonId } = useParams()
  const navigate = useNavigate()
  const { enrollment, reload } = useOutletContext<PlayerContext>()
  const { data: lesson, loading, error, setData } = useFetch<LessonDetail>(`/lessons/${lessonId}/`)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')

  if (loading) return <Loader />
  if (error || !lesson) return <ErrorBox message={error} />

  const next = nextStep(enrollment, 'lessons', lesson.id)
  const base = `/student/courses/${enrollment.course.id}`

  async function complete() {
    if (!lesson) return
    setBusy(true)
    setActionError('')
    try {
      await api.post(`/lessons/${lesson.id}/complete/`)
      setData({ ...lesson, completed: true })
      await reload()
      if (next) navigate(`${base}/${next.kind}/${next.id}`)
    } catch (err) {
      setActionError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="row muted small">
        <span className="badge badge-primary">{LESSON_TYPES[lesson.lesson_type]}</span>
        {lesson.module}
        <span className="row" style={{ gap: 4 }}><Clock size={14} />{lesson.duration_min} хв</span>
      </div>
      <h1>{lesson.title}</h1>

      {lesson.content.type === 'video' && lesson.content.video_url && <VideoPlayer url={lesson.content.video_url} />}
      {lesson.content.type === 'text' && <div className="lesson-body">{lesson.content.body}</div>}
      {lesson.content.type === 'file' && (
        <div className="file-box">
          <span className="ic"><FileText size={26} /></span>
          <div style={{ flex: 1 }}>
            <div style={{ fontWeight: 600 }}>{lesson.content.file_name}</div>
            <div className="muted small">Матеріал до уроку</div>
          </div>
          <a href={lesson.content.file_url} target="_blank" rel="noreferrer" className="btn btn-primary"><Download size={18} />Завантажити</a>
        </div>
      )}

      <ErrorBox message={actionError} />
      <div className="player-footer">
        {lesson.completed
          ? <span className="badge badge-success"><CheckCircle2 size={16} />Урок пройдено</span>
          : <button className="btn btn-primary" onClick={complete} disabled={busy}><CheckCircle2 size={18} />Позначити як пройдений</button>}
        {next && (
          <Link to={`${base}/${next.kind}/${next.id}`} className="btn btn-outline">Далі: {next.title}<ChevronRight size={18} /></Link>
        )}
      </div>
    </>
  )
}

function AttemptResult({ attempt, passScore, onRetry }: { attempt: AttemptDetail; passScore: number; onRetry?: () => void }) {
  const styles = {
    passed: { bg: 'var(--success-soft)', color: 'var(--success)', Icon: CheckCircle2, text: 'Тест складено!' },
    failed: { bg: 'var(--danger-soft)', color: 'var(--danger)', Icon: XCircle, text: 'Тест не складено' },
    pending_review: { bg: 'var(--warning-soft)', color: 'var(--warning)', Icon: Hourglass, text: 'Очікує перевірки викладачем' },
  }[attempt.status]

  return (
    <>
      <div className="result-hero" style={{ background: styles.bg }}>
        <styles.Icon size={40} color={styles.color} />
        <div className="score" style={{ color: styles.color }}>{Math.round(attempt.percent)}%</div>
        <div style={{ fontWeight: 700, fontSize: 18 }}>{styles.text}</div>
        <p className="muted small" style={{ marginTop: 6 }}>
          {attempt.score} з {attempt.max_score} балів · прохідний бал {passScore}%
          {attempt.status === 'pending_review' && ' · відкриті питання оцінить викладач'}
        </p>
        {onRetry && attempt.status === 'failed' && (
          <button className="btn btn-primary" style={{ marginTop: 16 }} onClick={onRetry}><RotateCcw size={18} />Спробувати ще раз</button>
        )}
      </div>
      {attempt.answers.map((a) => {
        const right = a.awarded_points === a.max_points
        return (
          <div key={a.question_id} className="answer-review">
            <div className="row-between">
              <b>{a.question}</b>
              <span className={`badge ${a.awarded_points === null ? 'badge-warning' : right ? 'badge-success' : 'badge-danger'}`}>
                {a.awarded_points === null ? 'на перевірці' : `${a.awarded_points} / ${a.max_points}`}
              </span>
            </div>
            {a.question_type === 'open' ? (
              <p style={{ marginTop: 8 }}>Ваша відповідь: {a.text_answer || '—'}</p>
            ) : (
              <p style={{ marginTop: 8 }} className="small">
                Ваша відповідь: {a.selected_options.join(', ') || '—'}
                {!right && <><br /><span style={{ color: 'var(--success)' }}>Правильно: {a.correct_options.join(', ')}</span></>}
              </p>
            )}
          </div>
        )
      })}
    </>
  )
}

function QuizView() {
  const { quizId } = useParams()
  const { enrollment, reload } = useOutletContext<PlayerContext>()
  const { data: quiz, loading, error, reload: reloadQuiz } = useFetch<StudentQuiz>(`/quizzes/${quizId}/`)
  const [answers, setAnswers] = useState<Record<number, { options: number[]; text: string }>>({})
  const [result, setResult] = useState<AttemptDetail | null>(null)
  const [busy, setBusy] = useState(false)
  const [submitError, setSubmitError] = useState('')

  if (loading) return <Loader />
  if (error || !quiz) return <ErrorBox message={error} />

  const lastAttempt = quiz.attempts[0]
  const passed = quiz.attempts.some((a) => a.status === 'passed')
  const next = nextStep(enrollment, 'quizzes', quiz.id)
  const base = `/student/courses/${enrollment.course.id}`

  function choose(questionId: number, optionId: number, multiple: boolean) {
    const current = answers[questionId]?.options ?? []
    const options = multiple
      ? (current.includes(optionId) ? current.filter((x) => x !== optionId) : [...current, optionId])
      : [optionId]
    setAnswers({ ...answers, [questionId]: { options, text: '' } })
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!quiz) return
    setBusy(true)
    setSubmitError('')
    try {
      const payload = quiz.questions.map((q) => ({
        question: q.id, options: answers[q.id]?.options ?? [], text: answers[q.id]?.text ?? '',
      }))
      const res = await api.post<AttemptDetail>(`/quizzes/${quiz.id}/submit/`, { answers: payload })
      setResult(res.data)
      setAnswers({})
      await Promise.all([reload(), reloadQuiz()])
    } catch (err) {
      setSubmitError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const header = (
    <>
      <div className="row muted small">
        <span className="badge badge-primary">Тест</span>{quiz.module}
        <span>· {quiz.questions.length} питань · прохідний бал {quiz.pass_score}%</span>
      </div>
      <h1>{quiz.title}</h1>
    </>
  )

  // result of the attempt just submitted
  if (result) {
    return (
      <>
        {header}
        <AttemptResult attempt={result} passScore={quiz.pass_score} onRetry={() => setResult(null)} />
        {next && result.status === 'passed' && (
          <div className="player-footer">
            <span />
            <Link to={`${base}/${next.kind}/${next.id}`} className="btn btn-primary">Далі: {next.title}<ChevronRight size={18} /></Link>
          </div>
        )}
      </>
    )
  }

  // the quiz was already passed or waits for review
  if (lastAttempt && (passed || lastAttempt.status === 'pending_review')) {
    const pending = lastAttempt.status === 'pending_review'
    return (
      <>
        {header}
        <Empty icon={pending ? Hourglass : CheckCircle2}
          title={pending ? 'Спроба очікує перевірки викладачем' : 'Тест складено'}
          text={pending
            ? `Автоматично нараховано ${lastAttempt.score} з ${lastAttempt.max_score} балів. Результат з'явиться після перевірки відкритих питань.`
            : `Найкращий результат: ${Math.round(Math.max(...quiz.attempts.map((a) => a.percent)))}%. Спроб: ${quiz.attempts.length}.`}>
          {!pending && next && (
            <Link to={`${base}/${next.kind}/${next.id}`} className="btn btn-primary">Далі: {next.title}<ChevronRight size={18} /></Link>
          )}
        </Empty>
      </>
    )
  }

  return (
    <form onSubmit={submit}>
      {header}
      {lastAttempt?.status === 'failed' && (
        <div className="alert alert-error" style={{ marginBottom: 16 }}>
          Попередня спроба: {Math.round(lastAttempt.percent)}% — недостатньо. Спробуйте ще раз.
        </div>
      )}
      {quiz.questions.map((q, i) => (
        <div key={q.id} className="question">
          <div className="question-head">
            <h3>{i + 1}. {q.text}</h3>
            <span className="badge">{q.points} б.</span>
          </div>
          {q.type === 'open' ? (
            <textarea className="textarea" placeholder="Ваша відповідь" required
              value={answers[q.id]?.text ?? ''}
              onChange={(e) => setAnswers({ ...answers, [q.id]: { options: [], text: e.target.value } })} />
          ) : (
            <>
              {q.type === 'multiple' && <p className="muted small" style={{ marginBottom: 8 }}>Кілька правильних відповідей</p>}
              {q.options.map((o) => {
                const selected = answers[q.id]?.options.includes(o.id) ?? false
                return (
                  <label key={o.id} className={`option ${selected ? 'selected' : ''}`}>
                    <input type={q.type === 'multiple' ? 'checkbox' : 'radio'} name={`q${q.id}`}
                      checked={selected} onChange={() => choose(q.id, o.id, q.type === 'multiple')} />
                    {o.text}
                  </label>
                )
              })}
            </>
          )}
        </div>
      ))}
      <ErrorBox message={submitError} />
      <div className="player-footer">
        <span className="muted small">
          Дано відповідей: {quiz.questions.filter((q) => answers[q.id]?.options.length || answers[q.id]?.text).length} з {quiz.questions.length}
        </span>
        <button className="btn btn-primary btn-lg" disabled={busy}>{busy ? 'Перевірка…' : 'Надіслати відповіді'}</button>
      </div>
    </form>
  )
}
