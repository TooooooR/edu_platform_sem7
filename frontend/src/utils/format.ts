import type { Level, LessonType, Role } from '../api/types'

export const LEVELS: Record<Level, string> = {
  beginner: 'Початковий',
  intermediate: 'Середній',
  advanced: 'Просунутий',
}

export const ROLES: Record<Role, string> = {
  student: 'Студент',
  teacher: 'Викладач',
  admin: 'Адміністратор',
}

export const LESSON_TYPES: Record<LessonType, string> = {
  video: 'Відеолекція',
  text: 'Текстовий матеріал',
  file: 'Файл',
}

const money = new Intl.NumberFormat('uk-UA', { maximumFractionDigits: 0 })

export function formatPrice(price: string | number) {
  const value = Number(price)
  return value === 0 ? 'Безкоштовно' : `${money.format(value)} грн`
}

export function formatDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString('uk-UA', { day: 'numeric', month: 'long', year: 'numeric' }) : '—'
}

export function formatDuration(minutes: number) {
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  if (!h) return `${m} хв`
  return m ? `${h} год ${m} хв` : `${h} год`
}

/** "Андрій Мельник" -> "АМ" */
export function initials(fullName: string) {
  return fullName.split(' ').filter(Boolean).slice(0, 2).map((part) => part[0]).join('').toUpperCase()
}

/** "Андрій Мельник" -> "Андрій М." */
export function shortName(fullName: string) {
  const [first, last] = fullName.split(' ')
  return last ? `${first} ${last[0]}.` : first
}

/** Ukrainian plural: plural(5, ['курс', 'курси', 'курсів']) -> 'курсів' */
export function plural(n: number, forms: [string, string, string]) {
  const mod10 = n % 10
  const mod100 = n % 100
  if (mod10 === 1 && mod100 !== 11) return forms[0]
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 10 || mod100 >= 20)) return forms[1]
  return forms[2]
}

// Every course / teacher gets its own accent colour (like the coloured rows in the design)
export interface Accent {
  main: string
  soft: string
  text: string
}

const ACCENTS: Accent[] = [
  { main: '#2b6cff', soft: '#dcebff', text: '#1d4fc4' },
  { main: '#f4c20d', soft: '#fdf5d3', text: '#8a6b00' },
  { main: '#f0574a', soft: '#fde1de', text: '#c23b30' },
  { main: '#a43ee0', soft: '#f1e0fb', text: '#7f24b5' },
  { main: '#18b26b', soft: '#d9f5e7', text: '#0e8450' },
  { main: '#ff8a1f', soft: '#ffead6', text: '#c2620a' },
]

export function accentFor(id: number): Accent {
  return ACCENTS[Math.abs(id) % ACCENTS.length]
}
