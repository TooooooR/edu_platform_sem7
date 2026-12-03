import { useState, type ChangeEvent, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { errorMessage } from '../../api/client'
import { cabinetPath, useAuth } from '../../auth/AuthContext'
import { ErrorBox } from '../../components/ui'

// Accounts created by `python manage.py seed_demo` (password demo12345)
const DEMO_ACCOUNTS = [
  { label: 'Студент', email: 'sofiia.tkachenko@edu.local' },
  { label: 'Викладач', email: 'andrii.melnyk@edu.local' },
  { label: 'Адмін', email: 'admin@edu.local' },
]

export function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const user = await login(email, password)
      navigate(params.get('next') ?? cabinetPath(user.role))
    } catch (err) {
      const message = errorMessage(err)
      setError(message.includes('active account') ? 'Невірний email або пароль' : message)
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1>Вхід</h1>
        <p className="muted" style={{ marginTop: 8 }}>Раді бачити вас знову!</p>
        <form onSubmit={submit}>
          <div className="field">
            <label>Email</label>
            <input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="field">
            <label>Пароль</label>
            <input className="input" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <ErrorBox message={error} />
          <button className="btn btn-primary btn-lg btn-block" disabled={busy}>{busy ? 'Вхід…' : 'Увійти'}</button>
        </form>
        <p className="center small muted" style={{ marginTop: 20 }}>
          Немає акаунта? <Link to="/register" className="accent-text">Зареєструватися</Link>
        </p>
        <div className="demo-logins">
          Демо-акаунти (пароль <b>demo12345</b>):{' '}
          {DEMO_ACCOUNTS.map((a, i) => (
            <span key={a.email}>
              {i > 0 && ' · '}
              <button type="button" onClick={() => { setEmail(a.email); setPassword('demo12345') }}>{a.label}</button>
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

export function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [role, setRole] = useState<'student' | 'teacher'>(params.get('role') === 'teacher' ? 'teacher' : 'student')
  const [form, setForm] = useState({ first_name: '', last_name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const update = (field: keyof typeof form) => (e: ChangeEvent<HTMLInputElement>) =>
    setForm({ ...form, [field]: e.target.value })

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const user = await register({ ...form, role })
      navigate(cabinetPath(user.role))
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <h1>Реєстрація</h1>
        <p className="muted" style={{ marginTop: 8 }}>Створіть акаунт, щоб навчатися або викладати.</p>
        <form onSubmit={submit}>
          <div className="role-switch">
            <button type="button" className={role === 'student' ? 'active' : ''} onClick={() => setRole('student')}>Я студент</button>
            <button type="button" className={role === 'teacher' ? 'active' : ''} onClick={() => setRole('teacher')}>Я викладач</button>
          </div>
          <div className="row">
            <div className="field" style={{ flex: 1 }}>
              <label>Ім'я</label>
              <input className="input" required value={form.first_name} onChange={update('first_name')} />
            </div>
            <div className="field" style={{ flex: 1 }}>
              <label>Прізвище</label>
              <input className="input" required value={form.last_name} onChange={update('last_name')} />
            </div>
          </div>
          <div className="field">
            <label>Email</label>
            <input className="input" type="email" required value={form.email} onChange={update('email')} />
          </div>
          <div className="field">
            <label>Пароль</label>
            <input className="input" type="password" required minLength={8} value={form.password} onChange={update('password')} />
            <span className="muted small">Щонайменше 8 символів, не лише цифри</span>
          </div>
          <ErrorBox message={error} />
          <button className="btn btn-primary btn-lg btn-block" disabled={busy}>{busy ? 'Створення…' : 'Створити акаунт'}</button>
        </form>
        <p className="center small muted" style={{ marginTop: 20 }}>
          Вже маєте акаунт? <Link to="/login" className="accent-text">Увійти</Link>
        </p>
      </div>
    </div>
  )
}
