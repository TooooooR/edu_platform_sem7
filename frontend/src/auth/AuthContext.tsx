import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, tokens } from '../api/client'
import type { Role, User } from '../api/types'

export interface RegisterData {
  email: string
  password: string
  first_name: string
  last_name: string
  role: 'student' | 'teacher'
}

interface AuthState {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  register: (data: RegisterData) => Promise<User>
  logout: () => void
  setUser: (user: User) => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  // Restore the session from the saved token
  useEffect(() => {
    if (!tokens.access) {
      setLoading(false)
      return
    }
    api.get<User>('/auth/me/')
      .then((res) => setUser(res.data))
      .catch(() => tokens.clear())
      .finally(() => setLoading(false))
  }, [])

  // The API client fires this event when the refresh token is no longer valid
  useEffect(() => {
    const onLogout = () => setUser(null)
    window.addEventListener('auth:logout', onLogout)
    return () => window.removeEventListener('auth:logout', onLogout)
  }, [])

  async function login(email: string, password: string) {
    const res = await api.post('/auth/token/', { email, password })
    tokens.save(res.data.access, res.data.refresh)
    const me = await api.get<User>('/auth/me/')
    setUser(me.data)
    return me.data
  }

  async function register(data: RegisterData) {
    await api.post('/auth/register/', data)
    return login(data.email, data.password)
  }

  function logout() {
    tokens.clear()
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, setUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside <AuthProvider>')
  return context
}

/** Start page of the cabinet for each role. */
export function cabinetPath(role: Role) {
  return { student: '/student', teacher: '/teacher', admin: '/admin' }[role]
}
