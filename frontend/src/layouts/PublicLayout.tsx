import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { ChevronDown, LayoutDashboard, Mail, MapPin, Phone } from 'lucide-react'
import { useAuth, cabinetPath } from '../auth/AuthContext'
import { useFetch } from '../api/useFetch'
import type { Category } from '../api/types'
import { Avatar, Logo, categoryIcon } from '../components/ui'

function CategoriesMenu() {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const { data: categories } = useFetch<Category[]>('/categories/')

  // close the menu on click outside
  useEffect(() => {
    const close = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('click', close)
    return () => document.removeEventListener('click', close)
  }, [])

  return (
    <div className="dropdown" ref={ref}>
      <button className="nav-link" onClick={() => setOpen(!open)}>Напрями <ChevronDown size={16} /></button>
      {open && (
        <div className="dropdown-menu" onClick={() => setOpen(false)}>
          {categories?.map((c) => {
            const Icon = categoryIcon(c.slug)
            return <Link key={c.id} to={`/catalog?category=${c.slug}`}><Icon size={18} />{c.name}</Link>
          })}
          <Link to="/catalog" className="accent-text">Усі курси</Link>
        </div>
      )}
    </div>
  )
}

function Header() {
  const { user } = useAuth()
  return (
    <header className="header">
      <div className="container header-inner">
        <Logo />
        <nav className="nav">
          <CategoriesMenu />
          <NavLink to="/catalog" className="nav-link">Каталог</NavLink>
          <Link to="/#teachers" className="nav-link">Викладачі</Link>
          <Link to="/#results" className="nav-link">Результати</Link>
          <Link to="/#reviews" className="nav-link">Відгуки</Link>
        </nav>
        <div className="header-actions">
          {user ? (
            <Link to={cabinetPath(user.role)} className="btn btn-outline">
              <Avatar name={user.full_name || user.email} id={user.id} size={28} />
              Мій кабінет <LayoutDashboard size={16} />
            </Link>
          ) : (
            <>
              <Link to="/login" className="btn btn-outline">Вхід</Link>
              <Link to="/register" className="btn btn-primary">Реєстрація</Link>
            </>
          )}
        </div>
      </div>
    </header>
  )
}

function Footer() {
  return (
    <footer className="footer">
      <div className="container">
        <div className="footer-grid">
          <div className="stack">
            <Logo />
            <p style={{ maxWidth: 320 }}>
              Платформа онлайн-освіти: курси з програмування, дизайну та маркетингу від викладачів-практиків.
              Тести після кожного модуля та сертифікат після завершення.
            </p>
          </div>
          <div>
            <h4>Навчання</h4>
            <ul>
              <li><Link to="/catalog">Каталог курсів</Link></li>
              <li><Link to="/catalog?category=programming">Програмування</Link></li>
              <li><Link to="/catalog?category=design">Дизайн</Link></li>
              <li><Link to="/catalog?category=marketing">Маркетинг</Link></li>
            </ul>
          </div>
          <div>
            <h4>Платформа</h4>
            <ul>
              <li><Link to="/#teachers">Викладачі</Link></li>
              <li><Link to="/#results">Результати</Link></li>
              <li><Link to="/#reviews">Відгуки</Link></li>
              <li><Link to="/register?role=teacher">Стати викладачем</Link></li>
            </ul>
          </div>
          <div>
            <h4>Контакти</h4>
            <ul>
              <li><Mail size={16} />support@eduhub.local</li>
              <li><Phone size={16} />+38 (032) 000-00-00</li>
              <li><MapPin size={16} />Львів, Україна</li>
            </ul>
          </div>
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} EduHub. Курсовий проєкт, НУ «Львівська політехніка».</span>
          <span>Оплата на платформі імітується.</span>
        </div>
      </div>
    </footer>
  )
}

/** Scroll to the top on page change, or to #anchor when the URL has one. */
export function ScrollManager() {
  const { pathname, hash } = useLocation()
  useEffect(() => {
    if (hash) {
      // wait until the page renders the section
      const timer = setTimeout(() => document.querySelector(hash)?.scrollIntoView({ behavior: 'smooth' }), 100)
      return () => clearTimeout(timer)
    }
    window.scrollTo(0, 0)
  }, [pathname, hash])
  return null
}

export default function PublicLayout() {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
      <Header />
      <main style={{ flex: 1 }}><Outlet /></main>
      <Footer />
    </div>
  )
}
