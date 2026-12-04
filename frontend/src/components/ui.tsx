// Small reusable UI pieces.
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { BookOpen, Code2, Cpu, GraduationCap, Languages, Megaphone, Palette, Star, X, type LucideIcon } from 'lucide-react'
import { accentFor, initials } from '../utils/format'

export function Logo({ to = '/' }: { to?: string }) {
  return (
    <Link to={to} className="logo">
      <span className="logo-mark"><GraduationCap size={20} /></span>
      <span>EduHub<span className="logo-dot">.</span></span>
    </Link>
  )
}

/** Initials on a glowing gradient — used instead of photos. */
export function Avatar({ name, id, size = 40 }: { name: string; id: number; size?: number }) {
  return (
    <span className="avatar"
      style={{ width: size, height: size, fontSize: size * 0.36, ['--c' as string]: accentFor(id).main }}>
      {initials(name)}
    </span>
  )
}

export function Loader() {
  return <div className="loader"><div className="spinner" /></div>
}

export function ErrorBox({ message }: { message: string }) {
  return message ? <div className="alert alert-error">{message}</div> : null
}

export function Empty({ icon: Icon = BookOpen, title, text, children }:
  { icon?: LucideIcon; title: string; text?: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <Icon size={48} />
      <h3>{title}</h3>
      {text && <p>{text}</p>}
      {children && <div style={{ marginTop: 18 }}>{children}</div>}
    </div>
  )
}

export function Rating({ value }: { value: number | null }) {
  if (value === null) return <span className="muted small">Ще без оцінок</span>
  return <span className="rating"><Star size={16} />{value.toFixed(1)}</span>
}

export function Stars({ value, onChange, size = 26 }: { value: number; onChange?: (v: number) => void; size?: number }) {
  return (
    <span className="row" style={{ gap: 4 }}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Star key={n} size={size}
          style={{ cursor: onChange ? 'pointer' : 'default', color: '#f4b400' }}
          fill={n <= value ? '#f4b400' : 'none'}
          onClick={() => onChange?.(n)} />
      ))}
    </span>
  )
}

export function ProgressBar({ value, color }: { value: number; color?: string }) {
  return <div className="progress"><div style={{ width: `${Math.min(100, value)}%`, background: color }} /></div>
}

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  return (
    <div className="modal-backdrop">
      <div className={`modal ${wide ? 'modal-wide' : ''}`}>
        <div className="row-between" style={{ marginBottom: 20 }}>
          <h2 style={{ fontSize: 24 }}>{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Закрити"><X size={18} /></button>
        </div>
        {children}
      </div>
    </div>
  )
}

const CATEGORY_ICONS: Record<string, LucideIcon> = {
  programming: Code2,
  marketing: Megaphone,
  design: Palette,
  languages: Languages,
  microcontrollers: Cpu,
}

export function categoryIcon(slug: string): LucideIcon {
  return CATEGORY_ICONS[slug] ?? BookOpen
}
