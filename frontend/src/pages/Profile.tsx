import { useState, type FormEvent } from 'react'
import { api, errorMessage } from '../api/client'
import type { User } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { Avatar, ErrorBox } from '../components/ui'
import { ROLES, formatDate } from '../utils/format'

/** Profile page for every role: name can be changed, email and role cannot. */
export default function Profile() {
  const { user, setUser } = useAuth()
  const [firstName, setFirstName] = useState(user?.first_name ?? '')
  const [lastName, setLastName] = useState(user?.last_name ?? '')
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  if (!user) return null

  async function save(e: FormEvent) {
    e.preventDefault()
    setError('')
    setSaved(false)
    try {
      const res = await api.patch<User>('/auth/me/', { first_name: firstName, last_name: lastName })
      setUser(res.data)
      setSaved(true)
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  return (
    <>
      <div className="cabinet-head"><h1>Профіль</h1></div>
      <div className="card" style={{ maxWidth: 620 }}>
        <div className="row" style={{ gap: 18, marginBottom: 26 }}>
          <Avatar name={user.full_name || user.email} id={user.id} size={72} />
          <div>
            <h2 style={{ fontSize: 22 }}>{user.full_name || user.email}</h2>
            <div className="muted">{ROLES[user.role]} · на платформі з {formatDate(user.date_joined)}</div>
          </div>
        </div>
        <form className="stack" onSubmit={save}>
          <div className="row">
            <div className="field" style={{ flex: 1 }}>
              <label>Ім'я</label>
              <input className="input" value={firstName} onChange={(e) => setFirstName(e.target.value)} />
            </div>
            <div className="field" style={{ flex: 1 }}>
              <label>Прізвище</label>
              <input className="input" value={lastName} onChange={(e) => setLastName(e.target.value)} />
            </div>
          </div>
          <div className="field">
            <label>Email</label>
            <input className="input" value={user.email} disabled />
          </div>
          <ErrorBox message={error} />
          {saved && <div className="alert alert-success">Зміни збережено</div>}
          <div><button className="btn btn-primary">Зберегти</button></div>
        </form>
      </div>
    </>
  )
}
