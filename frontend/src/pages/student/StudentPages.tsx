// Smaller pages of the student cabinet: progress / history, certificates, recommendations.
import { Link } from 'react-router-dom'
import { Award, BookOpen, CheckCircle2, Sparkles, TrendingUp } from 'lucide-react'
import { useFetch } from '../../api/useFetch'
import type { Certificate, CourseListItem, Enrollment } from '../../api/types'
import CourseCard from '../../components/CourseCard'
import { Empty, ErrorBox, Loader, ProgressBar } from '../../components/ui'
import { accentFor, formatDate } from '../../utils/format'

export function Progress() {
  const { data, loading, error } = useFetch<Enrollment[]>('/me/enrollments/')
  if (loading) return <Loader />

  const list = data ?? []
  const completed = list.filter((e) => e.status === 'completed').length
  const avg = list.length ? Math.round(list.reduce((s, e) => s + e.progress, 0) / list.length) : 0
  const cards = [
    { label: 'курсів у навчанні', value: list.length, Icon: BookOpen, color: '#2b6cff' },
    { label: 'середній прогрес', value: `${avg}%`, Icon: TrendingUp, color: '#a43ee0' },
    { label: 'курсів завершено', value: completed, Icon: CheckCircle2, color: '#18b26b' },
    { label: 'сертифікатів', value: list.filter((e) => e.certificate_number).length, Icon: Award, color: '#e09a00' },
  ]

  return (
    <>
      <div className="cabinet-head"><h1>Прогрес та історія навчання</h1></div>
      <ErrorBox message={error} />
      <div className="stat-cards">
        {cards.map(({ label, value, Icon, color }) => (
          <div key={label} className="stat-card">
            <span className="icon" style={{ background: `${color}1a`, color }}><Icon size={20} /></span>
            <div className="value">{value}</div>
            <div className="label">{label}</div>
          </div>
        ))}
      </div>

      <h2 className="section-title">Історія навчання</h2>
      {list.length === 0 ? (
        <div className="card"><Empty title="Історія порожня" text="Тут з'являться курси, на які ви запишетеся." /></div>
      ) : (
        <div className="card" style={{ padding: 8, overflowX: 'auto' }}>
          <table className="table">
            <thead>
              <tr><th>Курс</th><th>Статус</th><th style={{ width: 220 }}>Прогрес</th><th>Записані</th><th>Завершено</th></tr>
            </thead>
            <tbody>
              {list.map((e) => (
                <tr key={e.id}>
                  <td>
                    <Link to={`/student/courses/${e.course.id}`} style={{ fontWeight: 600 }}>{e.course.title}</Link>
                    <div className="muted small">{e.course.teacher.full_name}</div>
                  </td>
                  <td><span className={`badge ${e.status === 'completed' ? 'badge-success' : 'badge-primary'}`}>{e.status_display}</span></td>
                  <td>
                    <div className="row" style={{ gap: 8, fontSize: 13, fontWeight: 600 }}>
                      <div style={{ flex: 1 }}><ProgressBar value={e.progress} color={accentFor(e.course.id).main} /></div>
                      {Math.round(e.progress)}%
                    </div>
                  </td>
                  <td className="small">{formatDate(e.enrolled_at)}</td>
                  <td className="small">{formatDate(e.completed_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

export function Certificates() {
  const { data, loading, error } = useFetch<Certificate[]>('/me/certificates/')
  return (
    <>
      <div className="cabinet-head"><h1>Сертифікати</h1></div>
      <ErrorBox message={error} />
      {loading ? <Loader /> : data?.length === 0 ? (
        <div className="card">
          <Empty icon={Award} title="Сертифікатів поки немає"
            text="Сертифікат видається автоматично, щойно ви пройдете всі уроки та тести курсу." />
        </div>
      ) : (
        <div className="grid-3">
          {data?.map((c) => (
            <div key={c.number} className="certificate">
              <span className="seal"><Award size={28} /></span>
              <span className="muted small">Сертифікат про завершення курсу</span>
              <h3>{c.course}</h3>
              <p className="small">Видано: <b>{c.student}</b></p>
              <p className="small muted">Викладач: {c.teacher}</p>
              <div className="row-between" style={{ marginTop: 18 }}>
                <span className="number">№ {c.number}</span>
                <span className="small muted">{formatDate(c.issued_at)}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  )
}

export function Recommendations() {
  const { data, loading, error } = useFetch<CourseListItem[]>('/me/recommendations/')
  return (
    <>
      <div className="cabinet-head">
        <div>
          <h1>Рекомендовані курси</h1>
          <p className="muted" style={{ marginTop: 6 }}>Підібрано за напрямами ваших курсів і популярністю серед студентів.</p>
        </div>
      </div>
      <ErrorBox message={error} />
      {loading ? <Loader /> : data?.length === 0 ? (
        <div className="card"><Empty icon={Sparkles} title="Поки нічого порадити" text="Ви вже записані на всі доступні курси." /></div>
      ) : (
        <div className="grid-3">{data?.map((c) => <CourseCard key={c.id} course={c} to={`/student/catalog/${c.id}`} />)}</div>
      )}
    </>
  )
}
