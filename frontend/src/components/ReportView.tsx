import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { CalendarRange, FileSpreadsheet } from 'lucide-react'
import type { Report } from '../api/types'
import { Empty } from './ui'
import { formatDate } from '../utils/format'

/** Period filter for reports: ?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD */
export function PeriodFilter({ from, to, onChange }:
  { from: string; to: string; onChange: (from: string, to: string) => void }) {
  return (
    <div className="row" style={{ flexWrap: 'wrap' }}>
      <CalendarRange size={18} color="var(--muted)" />
      <input type="date" className="input" style={{ width: 170, height: 40 }} value={from}
        onChange={(e) => onChange(e.target.value, to)} />
      <span className="muted">—</span>
      <input type="date" className="input" style={{ width: 170, height: 40 }} value={to}
        onChange={(e) => onChange(from, e.target.value)} />
      {(from || to) && <button className="btn btn-ghost btn-sm" onClick={() => onChange('', '')}>Увесь час</button>}
    </div>
  )
}

/** "?date_from=2026-01-01" — only the filled dates (the API rejects empty values). */
export function periodQuery(from: string, to: string) {
  const params = new URLSearchParams()
  if (from) params.set('date_from', from)
  if (to) params.set('date_to', to)
  const query = params.toString()
  return query ? `?${query}` : ''
}

const TOTAL_LABEL = 'Разом'

/**
 * Any report built by the backend Template Method (title, columns, rows) as a bar chart + table.
 * The user picks which numeric column to plot; the first column is the label.
 */
export default function ReportView({ report }: { report: Report }) {
  const rows = report.rows.filter((row) => row[0] !== TOTAL_LABEL)
  const totalRow = report.rows.find((row) => row[0] === TOTAL_LABEL)
  const numericColumns = report.columns
    .map((name, index) => ({ name, index }))
    .filter(({ index }) => index > 0 && rows.length > 0 && rows.every((row) => typeof row[index] === 'number' || row[index] === null))
  // the most meaningful column to show first: revenue, then progress (%), then enrollments / students
  const preferred = ['Дохід', '%', 'Записів', 'Студентів']
    .map((key) => numericColumns.find((c) => c.name.includes(key)))
    .find(Boolean)
  const [metric, setMetric] = useState(preferred?.index ?? numericColumns[0]?.index ?? 1)

  if (report.rows.length === 0) {
    return <div className="card"><Empty icon={FileSpreadsheet} title="Немає даних за обраний період" /></div>
  }

  const chartData = rows.map((row) => ({ label: String(row[0]), value: Number(row[metric] ?? 0) }))
  const metricName = report.columns[metric]

  return (
    <div className="stack" style={{ gap: 20 }}>
      {numericColumns.length > 0 && (
        <div className="card">
          <div className="row-between" style={{ marginBottom: 16 }}>
            <h3 style={{ fontSize: 17 }}>{metricName}</h3>
            <div className="chips">
              {numericColumns.map(({ name, index }) => (
                <button key={index} className={`chip ${metric === index ? 'active' : ''}`} onClick={() => setMetric(index)}>{name}</button>
              ))}
            </div>
          </div>
          <ResponsiveContainer width="100%" height={Math.max(160, chartData.length * 46 + 30)}>
            <BarChart data={chartData} layout="vertical" margin={{ left: 8, right: 24 }} barCategoryGap={10}>
              <CartesianGrid horizontal={false} stroke="#ececf2" />
              <XAxis type="number" tick={{ fontSize: 12, fill: '#6b6f80' }} axisLine={false} tickLine={false} />
              <YAxis type="category" dataKey="label" width={210} tick={{ fontSize: 13, fill: '#11131f' }} axisLine={false} tickLine={false} />
              <Tooltip cursor={{ fill: 'rgba(43,43,255,.06)' }}
                formatter={(value) => [value, metricName]}
                contentStyle={{ borderRadius: 12, border: '1px solid #e6e6ee', boxShadow: '0 6px 24px rgba(17,19,31,.08)' }} />
              <Bar dataKey="value" fill="#2b2bff" radius={[0, 4, 4, 0]} maxBarSize={26} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="card" style={{ padding: 8, overflowX: 'auto' }}>
        <table className="table">
          <thead><tr>{report.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>{row.map((cell, j) => <td key={j} style={j === 0 ? { fontWeight: 600 } : undefined}>{cell ?? '—'}</td>)}</tr>
            ))}
            {totalRow && (
              <tr style={{ background: 'var(--bg)' }}>{totalRow.map((cell, j) => <td key={j} style={{ fontWeight: 700 }}>{cell}</td>)}</tr>
            )}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        Період: {report.date_from ? formatDate(report.date_from) : 'від початку'} — {report.date_to ? formatDate(report.date_to) : 'сьогодні'}.
        Сформовано {new Date(report.generated_at).toLocaleString('uk-UA')}.
      </p>
    </div>
  )
}
