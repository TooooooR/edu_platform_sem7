// Teacher cabinet: checking quiz attempts and student performance statistics.
import { useState, type FormEvent } from 'react'
import { CheckCircle2, ClipboardCheck, Hourglass, XCircle } from 'lucide-react'
import { api, errorMessage } from '../../api/client'
import { useFetch } from '../../api/useFetch'
import type { AttemptDetail, AttemptStatus, Paginated, Report } from '../../api/types'
import ReportView, { PeriodFilter, periodQuery } from '../../components/ReportView'
import { Avatar, Empty, ErrorBox, Loader, Modal } from '../../components/ui'
import { formatDate } from '../../utils/format'

const STATUS_TABS: { value: AttemptStatus | ''; label: string }[] = [
  { value: 'pending_review', label: 'Чекають перевірки' },
  { value: 'passed', label: 'Складені' },
  { value: 'failed', label: 'Не складені' },
  { value: '', label: 'Усі' },
]

const STATUS_STYLE: Record<AttemptStatus, { badge: string; Icon: typeof CheckCircle2 }> = {
  pending_review: { badge: 'badge-warning', Icon: Hourglass },
  passed: { badge: 'badge-success', Icon: CheckCircle2 },
  failed: { badge: 'badge-danger', Icon: XCircle },
}

/** Review dialog: closed questions are already scored automatically, the teacher scores open ones. */
function ReviewModal({ attempt, onClose, onDone }: { attempt: AttemptDetail; onClose: () => void; onDone: () => void }) {
  const open = attempt.answers.filter((a) => a.question_type === 'open')
  const [points, setPoints] = useState<Record<number, number>>(
    Object.fromEntries(open.map((a) => [a.question_id, a.awarded_points ?? 0])))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const canReview = attempt.status === 'pending_review'

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.post(`/teacher/attempts/${attempt.id}/review/`, { points })
      onDone()
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <Modal title={canReview ? 'Перевірка спроби' : 'Спроба'} onClose={onClose} wide>
      <form className="stack" onSubmit={submit}>
        <div className="row">
          <Avatar name={attempt.student.full_name} id={attempt.student.id} size={44} />
          <div>
            <div style={{ fontWeight: 700 }}>{attempt.student.full_name}</div>
            <div className="muted small">{attempt.course} · {attempt.quiz} · {formatDate(attempt.submitted_at)}</div>
          </div>
        </div>
        {attempt.answers.map((a, i) => (
          <div key={a.question_id} className="answer-review">
            <div className="row-between" style={{ alignItems: 'flex-start' }}>
              <b>{i + 1}. {a.question}</b>
              {a.question_type === 'open' && canReview ? (
                <span className="row" style={{ gap: 6, flexShrink: 0 }}>
                  <input className="input" type="number" min={0} max={a.max_points} required style={{ width: 72, height: 38 }}
                    value={points[a.question_id]} onChange={(e) => setPoints({ ...points, [a.question_id]: Number(e.target.value) })} />
                  <span className="muted small">/ {a.max_points}</span>
                </span>
              ) : (
                <span className={`badge ${a.awarded_points === a.max_points ? 'badge-success' : 'badge-danger'}`}>
                  {a.awarded_points ?? 0} / {a.max_points}
                </span>
              )}
            </div>
            {a.question_type === 'open' ? (
              <p style={{ marginTop: 8, padding: 12, background: 'var(--surface)', borderRadius: 10 }}>{a.text_answer || '— відповіді немає —'}</p>
            ) : (
              <p className="small" style={{ marginTop: 8 }}>
                Відповідь: {a.selected_options.join(', ') || '—'}
                <span className="muted"> · правильно: {a.correct_options.join(', ')}</span>
              </p>
            )}
          </div>
        ))}
        <ErrorBox message={error} />
        {canReview && (
          <button className="btn btn-primary btn-lg btn-block" disabled={busy}>
            <CheckCircle2 size={18} />{busy ? 'Збереження…' : 'Зберегти оцінку'}
          </button>
        )}
      </form>
    </Modal>
  )
}

export function Attempts() {
  const [status, setStatus] = useState<AttemptStatus | ''>('pending_review')
  const { data, loading, error, reload } = useFetch<Paginated<AttemptDetail>>(`/teacher/attempts/?status=${status}`)
  const [selected, setSelected] = useState<AttemptDetail | null>(null)

  return (
    <>
      <div className="cabinet-head">
        <div>
          <h1>Перевірка тестів</h1>
          <p className="muted" style={{ marginTop: 6 }}>Відкриті питання оцінює викладач, закриті вже перевірено автоматично.</p>
        </div>
      </div>
      <div className="chips" style={{ marginBottom: 18 }}>
        {STATUS_TABS.map((t) => (
          <button key={t.value} className={`chip ${status === t.value ? 'active' : ''}`} onClick={() => setStatus(t.value)}>{t.label}</button>
        ))}
      </div>
      <ErrorBox message={error} />
      {loading ? <Loader /> : data?.results.length === 0 ? (
        <div className="card">
          <Empty icon={ClipboardCheck} title={status === 'pending_review' ? 'Усе перевірено!' : 'Спроб немає'}
            text={status === 'pending_review' ? 'Нові спроби з відкритими питаннями з’являться тут.' : undefined} />
        </div>
      ) : data?.results.map((a) => {
        const { badge, Icon } = STATUS_STYLE[a.status]
        return (
          <div key={a.id} className="course-row">
            <Avatar name={a.student.full_name} id={a.student.id} size={46} />
            <div className="info">
              <div style={{ fontWeight: 700 }}>{a.student.full_name}</div>
              <div className="sub">{a.course} · {a.quiz}</div>
            </div>
            <span className="muted small">{formatDate(a.submitted_at)}</span>
            <span className={`badge ${badge}`}><Icon size={14} />{a.status_display}</span>
            <span style={{ fontWeight: 700, width: 70, textAlign: 'right' }}>{a.score} / {a.max_score}</span>
            <button className={`btn ${a.status === 'pending_review' ? 'btn-primary' : 'btn-outline'}`} onClick={() => setSelected(a)}>
              {a.status === 'pending_review' ? 'Перевірити' : 'Переглянути'}
            </button>
          </div>
        )
      })}
      {data && data.count > data.results.length && (
        <p className="muted small" style={{ marginTop: 12 }}>Показано {data.results.length} з {data.count}.</p>
      )}
      {selected && (
        <ReviewModal attempt={selected} onClose={() => setSelected(null)} onDone={() => { setSelected(null); reload() }} />
      )}
    </>
  )
}

export function TeacherStats() {
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const { data, loading, error } = useFetch<Report>(`/teacher/stats/${periodQuery(from, to)}`)

  return (
    <>
      <div className="cabinet-head">
        <div>
          <h1>Статистика успішності</h1>
          <p className="muted" style={{ marginTop: 6 }}>Студенти, прогрес і результати тестів на ваших курсах.</p>
        </div>
        <PeriodFilter from={from} to={to} onChange={(f, t) => { setFrom(f); setTo(t) }} />
      </div>
      <ErrorBox message={error} />
      {loading && !data ? <Loader /> : data && <ReportView report={data} />}
    </>
  )
}
