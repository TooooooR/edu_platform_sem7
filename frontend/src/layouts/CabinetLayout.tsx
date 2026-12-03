import { useEffect } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Award, BarChart3, BookOpen, ChevronRight, ClipboardCheck, Compass, ExternalLink, FileBarChart, Home,
  LogOut, Sparkles, type LucideIcon,
} from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { useFetch } from '../api/useFetch'
import type { AttemptDetail, Enrollment, Paginated, Role } from '../api/types'
import { Avatar, Loader, Logo } from '../components/ui'
import { ROLES, plural, shortName } from '../utils/format'

interface MenuItem {
  to: string
  label: string
  icon: LucideIcon
  end?: boolean
}

const MENUS: Record<Role, MenuItem[]> = {
  student: [
    { to: '/student', label: 'Мої курси', icon: BookOpen, end: true },
    { to: '/student/catalog', label: 'Каталог курсів', icon: Compass },
    { to: '/student/progress', label: 'Прогрес', icon: BarChart3 },
    { to: '/student/certificates', label: 'Сертифікати', icon: Award },
    { to: '/student/recommendations', label: 'Рекомендації', icon: Sparkles },
  ],
  teacher: [
    { to: '/teacher', label: 'Мої курси', icon: BookOpen, end: true },
    { to: '/teacher/attempts', label: 'Перевірка тестів', icon: ClipboardCheck },
    { to: '/teacher/stats', label: 'Статистика', icon: BarChart3 },
  ],
  admin: [
    { to: '/admin', label: 'Звіти', icon: FileBarChart, end: true },
  ],
}

/** Second card in the sidebar: overall progress (student) or attempts to check (teacher). */
function SummaryCard({ role }: { role: Role }) {
  const { pathname } = useLocation()
  const enrollments = useFetch<Enrollment[]>(role === 'student' ? '/me/enrollments/' : null)
  const pending = useFetch<Paginated<AttemptDetail>>(role === 'teacher' ? '/teacher/attempts/?status=pending_review' : null)
  const { reload: reloadEnrollments } = enrollments
  const { reload: reloadPending } = pending

  // refresh after every page change (e.g. a lesson was completed)
  useEffect(() => {
    reloadEnrollments()
    reloadPending()
  }, [pathname, reloadEnrollments, reloadPending])

  if (role === 'student' && enrollments.data) {
    const list = enrollments.data
    const avg = list.length ? Math.round(list.reduce((s, e) => s + e.progress, 0) / list.length) : 0
    const done = list.filter((e) => e.status === 'completed').length
    return (
      <Link to="/student/progress" className="side-card">
        <span className="ring" style={{ ['--p' as string]: avg }}><span>{avg}%</span></span>
        <span style={{ minWidth: 0 }}>
          <div style={{ fontWeight: 700 }}>{list.length} {plural(list.length, ['курс', 'курси', 'курсів'])}</div>
          <div className="sub">{done} з {list.length} завершено</div>
        </span>
      </Link>
    )
  }
  if (role === 'teacher' && pending.data) {
    const count = pending.data.count
    return (
      <Link to="/teacher/attempts" className="side-card">
        <span className="ring" style={{ ['--p' as string]: count ? 100 : 0 }}><span>{count}</span></span>
        <span>
          <div style={{ fontWeight: 700 }}>{count ? 'Чекають перевірки' : 'Усе перевірено'}</div>
          <div className="sub">{count} {plural(count, ['спроба', 'спроби', 'спроб'])} тестів</div>
        </span>
      </Link>
    )
  }
  return null
}

export default function CabinetLayout({ role }: { role: Role }) {
  const { user, loading, logout } = useAuth()
  const navigate = useNavigate()
  const { pathname } = useLocation()

  if (loading) return <Loader />
  if (!user) return <Navigate to={`/login?next=${pathname}`} replace />
  if (user.role !== role) return <Navigate to={`/${user.role}`} replace />

  const name = user.full_name || user.email

  return (
    <div className="cabinet">
      <aside className="sidebar">
        <Logo to={`/${role}`} />
        <Link to={`/${role}/profile`} className="side-card">
          <Avatar name={name} id={user.id} size={40} />
          <span style={{ minWidth: 0, flex: 1 }}>
            <div className="name">{shortName(name)}</div>
            <div className="sub">{ROLES[user.role]}</div>
          </span>
          <ChevronRight size={18} color="var(--muted)" />
        </Link>
        <SummaryCard role={role} />

        <nav className="side-nav">
          {MENUS[role].map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className="side-link"><Icon size={20} />{label}</NavLink>
          ))}
          {role === 'admin' && (
            <a href="http://127.0.0.1:8000/admin/" target="_blank" rel="noreferrer" className="side-link">
              <ExternalLink size={20} />Django Admin
            </a>
          )}
        </nav>

        <div className="sidebar-bottom">
          <Link to="/" className="side-link"><Home size={20} />На головну</Link>
          <button className="side-link" onClick={() => { logout(); navigate('/') }}><LogOut size={20} />Вихід</button>
        </div>
      </aside>
      <main className="cabinet-main"><Outlet /></main>
    </div>
  )
}
