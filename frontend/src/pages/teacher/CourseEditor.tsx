import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft, CheckCircle2, ClipboardCheck, Eye, Lock, Pencil, Plus, Save, Send, Trash2, Upload, X,
} from 'lucide-react'
import { api, errorMessage } from '../../api/client'
import { useFetch } from '../../api/useFetch'
import type { Category, LessonOutline, LessonType, ModuleOutline, QuestionDraft, TeacherCourse, TeacherLesson, TeacherQuiz } from '../../api/types'
import { ErrorBox, Loader, Modal } from '../../components/ui'
import { LESSON_TYPES, formatDuration } from '../../utils/format'
import { LESSON_ICONS } from '../public/CourseDetail'
import { CourseFields, STATUS_BADGES, isEditable, type CourseFormValue } from './TeacherCourses'

// ---------------------------------------------------------------------------
// Lesson form: one form for all lesson types (the backend creates the right
// subclass with a LessonFactory — Factory Method)
// ---------------------------------------------------------------------------
function LessonModal({ moduleId, lessonId, onClose, onSaved }:
  { moduleId: number; lessonId?: number; onClose: () => void; onSaved: () => void }) {
  const [type, setType] = useState<LessonType>('video')
  const [title, setTitle] = useState('')
  const [duration, setDuration] = useState(10)
  const [videoUrl, setVideoUrl] = useState('')
  const [body, setBody] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [currentFile, setCurrentFile] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  // editing: load the lesson with its content
  useEffect(() => {
    if (!lessonId) return
    api.get<TeacherLesson>(`/teacher/lessons/${lessonId}/`).then(({ data }) => {
      setType(data.lesson_type)
      setTitle(data.title)
      setDuration(data.duration_min)
      setVideoUrl(data.content.video_url ?? '')
      setBody(data.content.body ?? '')
      setCurrentFile(data.content.file_name ?? '')
    }).catch((err) => setError(errorMessage(err)))
  }, [lessonId])

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    // multipart only when a file is uploaded, otherwise plain JSON
    const data = new FormData()
    data.append('module', String(moduleId))
    data.append('lesson_type', type)
    data.append('title', title)
    data.append('duration_min', String(duration))
    if (type === 'video') data.append('video_url', videoUrl)
    if (type === 'text') data.append('body', body)
    if (type === 'file' && file) data.append('file', file)
    try {
      if (lessonId) await api.patch(`/teacher/lessons/${lessonId}/`, data)
      else await api.post('/teacher/lessons/', data)
      onSaved()
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <Modal title={lessonId ? 'Редагувати урок' : 'Новий урок'} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <div className="field">
          <label>Тип уроку</label>
          <div className="chips">
            {(Object.keys(LESSON_TYPES) as LessonType[]).map((t) => {
              const Icon = LESSON_ICONS[t]
              return (
                <button key={t} type="button" disabled={!!lessonId && t !== type}
                  className={`chip ${type === t ? 'active' : ''}`} onClick={() => setType(t)}>
                  <Icon size={16} />{LESSON_TYPES[t]}
                </button>
              )
            })}
          </div>
        </div>
        <div className="field">
          <label>Назва</label>
          <input className="input" required value={title} onChange={(e) => setTitle(e.target.value)} />
        </div>
        <div className="field">
          <label>Тривалість, хв</label>
          <input className="input" type="number" min={1} required value={duration} onChange={(e) => setDuration(Number(e.target.value))} />
        </div>
        {type === 'video' && (
          <div className="field">
            <label>Посилання на відео</label>
            <input className="input" type="url" required placeholder="https://www.youtube.com/watch?v=… або .mp4"
              value={videoUrl} onChange={(e) => setVideoUrl(e.target.value)} />
          </div>
        )}
        {type === 'text' && (
          <div className="field">
            <label>Текст уроку</label>
            <textarea className="textarea" style={{ minHeight: 180 }} required value={body} onChange={(e) => setBody(e.target.value)} />
          </div>
        )}
        {type === 'file' && (
          <div className="field">
            <label>Файл</label>
            <label className="btn btn-outline" style={{ justifyContent: 'flex-start', cursor: 'pointer' }}>
              <Upload size={18} />{file?.name || currentFile || 'Оберіть файл'}
              <input type="file" hidden required={!lessonId} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            </label>
            {lessonId && <span className="muted small">Залиште порожнім, щоб не змінювати файл</span>}
          </div>
        )}
        <ErrorBox message={error} />
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Збереження…' : 'Зберегти урок'}</button>
      </form>
    </Modal>
  )
}

// ---------------------------------------------------------------------------
// Quiz builder: questions single / multiple / open. Grading mode picks the
// Strategy on the backend (auto or manual check).
// ---------------------------------------------------------------------------
const emptyQuestion = (): QuestionDraft => ({
  text: '', type: 'single', points: 1,
  options: [{ text: '', is_correct: true }, { text: '', is_correct: false }],
})

function QuizModal({ module, onClose, onSaved }: { module: ModuleOutline; onClose: () => void; onSaved: () => void }) {
  const [title, setTitle] = useState(`Тест: ${module.title}`)
  const [passScore, setPassScore] = useState(60)
  const [questions, setQuestions] = useState<QuestionDraft[]>([emptyQuestion()])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const hasOpen = questions.some((q) => q.type === 'open')

  function updateQuestion(index: number, patch: Partial<QuestionDraft>) {
    setQuestions(questions.map((q, i) => (i === index ? { ...q, ...patch } : q)))
  }

  function setCorrect(qIndex: number, oIndex: number) {
    const q = questions[qIndex]
    const options = q.options.map((o, i) => ({
      ...o,
      is_correct: q.type === 'single' ? i === oIndex : (i === oIndex ? !o.is_correct : o.is_correct),
    }))
    updateQuestion(qIndex, { options })
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.post('/teacher/quizzes/', {
        module: module.id, title, pass_score: passScore,
        grading_mode: hasOpen ? 'manual' : 'auto',
        questions: questions.map((q) => ({ ...q, options: q.type === 'open' ? [] : q.options })),
      })
      onSaved()
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <Modal title="Новий тест" onClose={onClose} wide>
      <form className="stack" onSubmit={submit}>
        <div className="row" style={{ alignItems: 'flex-start' }}>
          <div className="field" style={{ flex: 3 }}>
            <label>Назва тесту</label>
            <input className="input" required value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div className="field" style={{ flex: 1 }}>
            <label>Прохідний бал, %</label>
            <input className="input" type="number" min={1} max={100} value={passScore} onChange={(e) => setPassScore(Number(e.target.value))} />
          </div>
        </div>
        <div className={`alert ${hasOpen ? 'alert-info' : 'alert-success'}`}>
          {hasOpen
            ? 'Є відкриті питання — тест перевіряється вручну: закриті питання оцінюються автоматично, відкриті оцінюєте ви.'
            : 'Усі питання закриті — тест перевіряється автоматично.'}
        </div>

        {questions.map((q, qi) => (
          <div key={qi} className="question">
            <div className="row" style={{ marginBottom: 12, alignItems: 'flex-start' }}>
              <span className="module-num" style={{ width: 32, height: 32 }}>{qi + 1}</span>
              <textarea className="textarea" style={{ minHeight: 60 }} placeholder="Текст питання" required
                value={q.text} onChange={(e) => updateQuestion(qi, { text: e.target.value })} />
              {questions.length > 1 && (
                <button type="button" className="icon-btn" onClick={() => setQuestions(questions.filter((_, i) => i !== qi))}><Trash2 size={16} /></button>
              )}
            </div>
            <div className="row" style={{ marginBottom: 12, flexWrap: 'wrap' }}>
              <select className="select" style={{ width: 240, height: 40 }} value={q.type}
                onChange={(e) => {
                  const type = e.target.value as QuestionDraft['type']
                  // switching to single choice: keep only the first correct option
                  const firstCorrect = q.options.findIndex((o) => o.is_correct)
                  const options = type === 'single'
                    ? q.options.map((o, i) => ({ ...o, is_correct: i === Math.max(0, firstCorrect) }))
                    : q.options
                  updateQuestion(qi, { type, options })
                }}>
                <option value="single">Одна правильна відповідь</option>
                <option value="multiple">Кілька правильних</option>
                <option value="open">Відкрита відповідь</option>
              </select>
              <span className="muted small">Бали:</span>
              <input className="input" type="number" min={1} style={{ width: 80, height: 40 }} value={q.points}
                onChange={(e) => updateQuestion(qi, { points: Number(e.target.value) })} />
            </div>
            {q.type === 'open' ? (
              <p className="muted small">Студент напише відповідь текстом, ви оціните її у «Перевірці тестів».</p>
            ) : (
              <>
                {q.options.map((o, oi) => (
                  <div key={oi} className="row" style={{ marginTop: 8 }}>
                    <input type={q.type === 'single' ? 'radio' : 'checkbox'} name={`correct-${qi}`} checked={o.is_correct}
                      onChange={() => setCorrect(qi, oi)} style={{ width: 18, height: 18, accentColor: 'var(--success)' }}
                      title="Правильна відповідь" />
                    <input className="input" style={{ height: 40 }} placeholder={`Варіант ${oi + 1}`} required value={o.text}
                      onChange={(e) => updateQuestion(qi, { options: q.options.map((x, i) => (i === oi ? { ...x, text: e.target.value } : x)) })} />
                    {q.options.length > 2 && (
                      <button type="button" className="icon-btn" onClick={() => updateQuestion(qi, { options: q.options.filter((_, i) => i !== oi) })}><X size={16} /></button>
                    )}
                  </div>
                ))}
                <button type="button" className="btn btn-ghost btn-sm" style={{ marginTop: 8 }}
                  onClick={() => updateQuestion(qi, { options: [...q.options, { text: '', is_correct: false }] })}>
                  <Plus size={16} />Варіант
                </button>
                <span className="muted small"> Позначте правильні варіанти зліва.</span>
              </>
            )}
          </div>
        ))}
        <button type="button" className="btn btn-soft" onClick={() => setQuestions([...questions, emptyQuestion()])}><Plus size={18} />Додати питання</button>
        <ErrorBox message={error} />
        <button className="btn btn-primary btn-lg btn-block" disabled={busy}>{busy ? 'Збереження…' : 'Зберегти тест'}</button>
      </form>
    </Modal>
  )
}

function QuizPreview({ quizId, onClose }: { quizId: number; onClose: () => void }) {
  const { data: quiz, loading } = useFetch<TeacherQuiz>(`/teacher/quizzes/${quizId}/`)
  return (
    <Modal title={quiz?.title ?? 'Тест'} onClose={onClose} wide>
      {loading || !quiz ? <Loader /> : (
        <div className="stack" style={{ gap: 12 }}>
          <p className="muted small">
            Прохідний бал {quiz.pass_score}% · {quiz.grading_mode === 'auto' ? 'автоматична перевірка' : 'ручна перевірка викладачем'}
          </p>
          {quiz.questions.map((q, i) => (
            <div key={q.id} className="answer-review">
              <div className="row-between"><b>{i + 1}. {q.text}</b><span className="badge">{q.points} б.</span></div>
              {q.type === 'open' ? <p className="muted small" style={{ marginTop: 6 }}>Відкрита відповідь</p> : (
                <ul style={{ margin: '8px 0 0', paddingLeft: 18 }}>
                  {q.options.map((o) => (
                    <li key={o.id} style={{ color: o.is_correct ? 'var(--success)' : undefined, fontWeight: o.is_correct ? 600 : 400 }}>
                      {o.text}{o.is_correct && ' ✓'}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      )}
    </Modal>
  )
}

// ---------------------------------------------------------------------------
// Module card: title, lessons, quiz
// ---------------------------------------------------------------------------
type Dialog =
  | { kind: 'lesson'; moduleId: number; lessonId?: number }
  | { kind: 'quiz'; module: ModuleOutline }
  | { kind: 'quiz-preview'; quizId: number }
  | null

function ModuleCard({ module, index, editable, onChanged, openDialog }:
  { module: ModuleOutline; index: number; editable: boolean; onChanged: () => void; openDialog: (d: Dialog) => void }) {
  const [editing, setEditing] = useState(false)
  const [title, setTitle] = useState(module.title)
  const [description, setDescription] = useState(module.description)
  const [error, setError] = useState('')

  async function run(action: () => Promise<unknown>) {
    setError('')
    try {
      await action()
      onChanged()
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  const saveModule = (e: FormEvent) => {
    e.preventDefault()
    run(async () => {
      await api.patch(`/teacher/modules/${module.id}/`, { title, description })
      setEditing(false)
    })
  }
  const confirmDelete = (text: string, url: string) => {
    if (window.confirm(text)) run(() => api.delete(url))
  }

  return (
    <div className="module-item">
      <div className="module-head" style={{ cursor: 'default' }}>
        <span className="module-num">{index + 1}</span>
        {editing ? (
          <form className="stack" style={{ flex: 1, gap: 8 }} onSubmit={saveModule}>
            <input className="input" required value={title} onChange={(e) => setTitle(e.target.value)} />
            <input className="input" placeholder="Короткий опис" value={description} onChange={(e) => setDescription(e.target.value)} />
            <div className="row">
              <button className="btn btn-primary btn-sm"><Save size={15} />Зберегти</button>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setEditing(false)}>Скасувати</button>
            </div>
          </form>
        ) : (
          <span className="title">
            {module.title}
            {module.description && <span className="muted small" style={{ display: 'block', fontWeight: 400 }}>{module.description}</span>}
          </span>
        )}
        {editable && !editing && (
          <span className="row" style={{ gap: 6 }}>
            <button className="icon-btn" title="Редагувати модуль" onClick={() => setEditing(true)}><Pencil size={16} /></button>
            <button className="icon-btn" title="Видалити модуль"
              onClick={() => confirmDelete(`Видалити модуль «${module.title}» разом з уроками й тестом?`, `/teacher/modules/${module.id}/`)}>
              <Trash2 size={16} />
            </button>
          </span>
        )}
      </div>

      <ul className="module-lessons">
        {module.lessons.map((l: LessonOutline) => {
          const Icon = LESSON_ICONS[l.lesson_type]
          return (
            <li key={l.id}>
              <Icon size={18} />{l.title}
              <span className="dur">{l.duration_min} хв</span>
              {editable && (
                <>
                  <button className="btn btn-ghost btn-sm" style={{ height: 30, padding: '0 8px' }} title="Редагувати"
                    onClick={() => openDialog({ kind: 'lesson', moduleId: module.id, lessonId: l.id })}><Pencil size={15} /></button>
                  <button className="btn btn-ghost btn-sm" style={{ height: 30, padding: '0 8px' }} title="Видалити"
                    onClick={() => confirmDelete(`Видалити урок «${l.title}»?`, `/teacher/lessons/${l.id}/`)}><Trash2 size={15} /></button>
                </>
              )}
            </li>
          )
        })}
        {module.quiz ? (
          <li>
            <ClipboardCheck size={18} style={{ color: 'var(--primary)' }} />
            <button className="nav-link" style={{ padding: 0 }} onClick={() => openDialog({ kind: 'quiz-preview', quizId: module.quiz!.id })}>
              {module.quiz.title}
            </button>
            <span className="badge">{module.quiz.grading_mode === 'auto' ? 'авто' : 'ручна перевірка'}</span>
            <span className="dur">{module.quiz.questions_count} пит. · {module.quiz.pass_score}%</span>
            {editable && (
              <button className="btn btn-ghost btn-sm" style={{ height: 30, padding: '0 8px' }} title="Видалити тест"
                onClick={() => confirmDelete(`Видалити тест «${module.quiz!.title}»?`, `/teacher/quizzes/${module.quiz!.id}/`)}><Trash2 size={15} /></button>
            )}
          </li>
        ) : module.lessons.length === 0 && !editable ? (
          <li className="muted">Модуль порожній</li>
        ) : null}
        {editable && (
          <li style={{ gap: 8 }}>
            <button className="btn btn-soft btn-sm" onClick={() => openDialog({ kind: 'lesson', moduleId: module.id })}><Plus size={16} />Урок</button>
            {!module.quiz && (
              <button className="btn btn-outline btn-sm" onClick={() => openDialog({ kind: 'quiz', module })}><ClipboardCheck size={16} />Тест після модуля</button>
            )}
          </li>
        )}
      </ul>
      {error && <div style={{ padding: '0 20px 16px' }}><ErrorBox message={error} /></div>}
    </div>
  )
}

function AddModule({ courseId, onAdded }: { courseId: number; onAdded: () => void }) {
  const [title, setTitle] = useState('')
  const [error, setError] = useState('')

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    try {
      await api.post('/teacher/modules/', { course: courseId, title, description: '' })
      setTitle('')
      onAdded()
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  return (
    <form className="module-item" style={{ padding: 16, borderStyle: 'dashed' }} onSubmit={submit}>
      <div className="row">
        <input className="input" required placeholder="Назва нового модуля" value={title} onChange={(e) => setTitle(e.target.value)} />
        <button className="btn btn-primary"><Plus size={18} />Додати модуль</button>
      </div>
      {error && <div style={{ marginTop: 10 }}><ErrorBox message={error} /></div>}
    </form>
  )
}

// ---------------------------------------------------------------------------
// Editor page
// ---------------------------------------------------------------------------
export default function CourseEditor() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { data: course, loading, error, reload } = useFetch<TeacherCourse>(`/teacher/courses/${id}/`)
  const { data: categories } = useFetch<Category[]>('/categories/')
  const [form, setForm] = useState<CourseFormValue | null>(null)
  const [dialog, setDialog] = useState<Dialog>(null)
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')

  useEffect(() => {
    if (course) setForm({ title: course.title, description: course.description, category: course.category, level: course.level, price: course.price })
  }, [course])

  if (loading && !course) return <Loader />
  if (error || !course || !form) return <ErrorBox message={error || 'Курс не знайдено'} />

  const editable = isEditable(course)
  const duration = course.modules.reduce((s, m) => s + m.lessons.reduce((x, l) => x + l.duration_min, 0), 0)

  async function action(run: () => Promise<unknown>, success: string) {
    setActionError('')
    setMessage('')
    try {
      await run()
      setMessage(success)
      await reload()
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  const saveInfo = (e: FormEvent) => {
    e.preventDefault()
    action(() => api.patch(`/teacher/courses/${course.id}/`, form), 'Зміни збережено')
  }

  async function deleteCourse() {
    if (!course || !window.confirm(`Видалити чернетку «${course.title}»?`)) return
    try {
      await api.delete(`/teacher/courses/${course.id}/`)
      navigate('/teacher')
    } catch (err) {
      setActionError(errorMessage(err))
    }
  }

  const closeAndReload = () => { setDialog(null); reload() }

  return (
    <>
      <Link to="/teacher" className="btn btn-ghost btn-sm" style={{ marginBottom: 14 }}><ArrowLeft size={16} />Мої курси</Link>
      <div className="cabinet-head">
        <div>
          <div className="row" style={{ gap: 10, marginBottom: 6 }}>
            <span className={`badge ${STATUS_BADGES[course.status]}`}>{course.status_display}</span>
            <span className="muted small">{course.modules.length} модулів · {formatDuration(duration)} · {course.students_count} студентів</span>
          </div>
          <h1>{course.title}</h1>
        </div>
        <div className="actions">
          {course.status === 'published' && <Link to={`/courses/${course.id}`} className="btn btn-soft"><Eye size={18} />На сайті</Link>}
          {course.status === 'draft' && <button className="btn btn-danger" onClick={deleteCourse}><Trash2 size={18} />Видалити</button>}
          {editable && (
            <button className="btn btn-primary" onClick={() => action(() => api.post(`/teacher/courses/${course.id}/submit-review/`),
              'Курс надіслано на модерацію. Адміністратор перевірить його найближчим часом.')}>
              <Send size={18} />На модерацію
            </button>
          )}
        </div>
      </div>

      {!editable && (
        <div className="alert alert-info row" style={{ marginBottom: 16 }}>
          <Lock size={18} />
          {course.status === 'on_review'
            ? 'Курс на модерації — редагування недоступне, доки адміністратор його не перевірить.'
            : 'Курс опубліковано — структура зафіксована, щоб не зламати прогрес студентів.'}
        </div>
      )}
      {course.status === 'rejected' && (
        <div className="alert alert-error" style={{ marginBottom: 16 }}>Курс відхилено: {course.rejection_reason || 'без коментаря'}. Виправте й надішліть повторно.</div>
      )}
      {message && <div className="alert alert-success row" style={{ marginBottom: 16 }}><CheckCircle2 size={18} />{message}</div>}
      <ErrorBox message={actionError} />

      <div className="course-layout" style={{ marginTop: 8, gridTemplateColumns: '1fr 380px' }}>
        <section className="stack" style={{ gap: 12 }}>
          <h2 style={{ fontSize: 22 }}>Програма курсу</h2>
          {course.modules.length === 0 && <p className="muted">Додайте перший модуль, а в ньому — уроки і тест.</p>}
          {course.modules.map((m, i) => (
            <ModuleCard key={`${m.id}-${m.title}-${m.description}`} module={m} index={i} editable={editable} onChanged={reload} openDialog={setDialog} />
          ))}
          {editable && <AddModule courseId={course.id} onAdded={reload} />}
        </section>

        <form className="card stack" style={{ alignSelf: 'start' }} onSubmit={saveInfo}>
          <h2 style={{ fontSize: 20 }}>Основна інформація</h2>
          <CourseFields value={form} onChange={setForm} categories={categories ?? []} disabled={!editable} />
          {editable && <div><button className="btn btn-primary"><Save size={18} />Зберегти</button></div>}
        </form>
      </div>

      {dialog?.kind === 'lesson' && (
        <LessonModal moduleId={dialog.moduleId} lessonId={dialog.lessonId} onClose={() => setDialog(null)} onSaved={closeAndReload} />
      )}
      {dialog?.kind === 'quiz' && <QuizModal module={dialog.module} onClose={() => setDialog(null)} onSaved={closeAndReload} />}
      {dialog?.kind === 'quiz-preview' && <QuizPreview quizId={dialog.quizId} onClose={() => setDialog(null)} />}
    </>
  )
}
