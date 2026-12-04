import { useState } from 'react'
import { Award, BookOpen, ExternalLink, ShieldCheck, Star, Users } from 'lucide-react'
import { useFetch } from '../../api/useFetch'
import type { PlatformStats, Report } from '../../api/types'
import ReportView, { PeriodFilter, periodQuery } from '../../components/ReportView'
import { ErrorBox, Loader } from '../../components/ui'

// same origin: proxied to Django by Vite (development) or nginx (Docker)
const DJANGO_ADMIN = '/django-admin/'

/**
 * Administrator: reports built on the backend by the Template Method
 * (popularity, teacher rating, revenue, performance). Moderation and data
 * management live in Django Admin.
 */
export default function Reports() {
  const { data: types } = useFetch<{ type: string; title: string }[]>('/reports/')
  const { data: stats } = useFetch<PlatformStats>('/stats/')
  const [type, setType] = useState('popularity')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const { data: report, loading, error } = useFetch<Report>(`/reports/${type}/${periodQuery(from, to)}`)

  const cards = stats ? [
    { label: 'студентів', value: stats.students, Icon: Users, color: '#2b6cff' },
    { label: 'опублікованих курсів', value: stats.courses, Icon: BookOpen, color: '#a43ee0' },
    { label: 'сертифікатів', value: stats.certificates, Icon: Award, color: '#18b26b' },
    { label: 'середня оцінка', value: stats.avg_rating ?? '—', Icon: Star, color: '#e09a00' },
  ] : []

  return (
    <>
      <div className="cabinet-head">
        <h1>Звіти</h1>
        <div className="actions">
          <a href={`${DJANGO_ADMIN}courses/course/?status__exact=on_review`} target="_blank" rel="noreferrer" className="btn btn-soft">
            <ShieldCheck size={18} />Модерація курсів <ExternalLink size={14} />
          </a>
        </div>
      </div>

      <div className="stat-cards" style={{ marginBottom: 24 }}>
        {cards.map(({ label, value, Icon, color }) => (
          <div key={label} className="stat-card">
            <span className="icon" style={{ background: `${color}1a`, color }}><Icon size={20} /></span>
            <div className="value">{value}</div>
            <div className="label">{label}</div>
          </div>
        ))}
      </div>

      <div className="row-between" style={{ marginBottom: 18 }}>
        <div className="chips">
          {types?.map((t) => (
            <button key={t.type} className={`chip ${type === t.type ? 'active' : ''}`} onClick={() => setType(t.type)}>{t.title}</button>
          ))}
        </div>
        <PeriodFilter from={from} to={to} onChange={(f, t) => { setFrom(f); setTo(t) }} />
      </div>

      <ErrorBox message={error} />
      {loading && !report ? <Loader /> : report && <ReportView key={report.title} report={report} />}
    </>
  )
}
