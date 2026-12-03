// Shapes of the backend responses (see the DRF serializers in backend/).

export type Role = 'student' | 'teacher' | 'admin'
export type Level = 'beginner' | 'intermediate' | 'advanced'
export type LessonType = 'video' | 'text' | 'file'

export interface User {
  id: number
  email: string
  first_name: string
  last_name: string
  full_name: string
  role: Role
  date_joined: string
}

export interface UserShort {
  id: number
  full_name: string
}

export interface Category {
  id: number
  name: string
  slug: string
}

export interface Teacher {
  id: number
  full_name: string
  courses_count: number
  students_count: number
  avg_rating: number | null
  categories: string[]
}

export interface CourseListItem {
  id: number
  title: string
  description: string
  level: Level
  level_display: string
  price: string
  category: Category
  teacher: UserShort
  students_count: number
  avg_rating: number | null
  published_at: string | null
}

export interface LessonOutline {
  id: number
  title: string
  lesson_type: LessonType
  duration_min: number
  order: number
}

export interface QuizOutline {
  id: number
  title: string
  pass_score: number
  grading_mode: 'auto' | 'manual'
  questions_count: number
}

export interface ModuleOutline {
  id: number
  title: string
  description: string
  order: number
  lessons: LessonOutline[]
  quiz: QuizOutline | null
}

export interface CourseDetail extends CourseListItem {
  modules: ModuleOutline[]
  duration_min: number
  reviews_count: number
  is_enrolled: boolean
}

export interface Review {
  id: number
  student: UserShort
  rating: number
  comment: string
  created_at: string
}

export interface PublicReview extends Review {
  course: string
  course_id: number
}

export interface PlatformStats {
  courses: number
  teachers: number
  students: number
  certificates: number
  avg_rating: number | null
}

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

// ---- student cabinet ----
export interface CourseShort {
  id: number
  title: string
  level: Level
  category: string
  teacher: UserShort
}

export interface Enrollment {
  id: number
  course: CourseShort
  status: 'active' | 'completed'
  status_display: string
  progress: number
  enrolled_at: string
  completed_at: string | null
  certificate_number: string | null
}

export interface EnrollmentModule {
  id: number
  title: string
  order: number
  progress: number
  lessons: { id: number; title: string; lesson_type: LessonType; duration_min: number; completed: boolean }[]
  quiz: { id: number; title: string; passed: boolean } | null
}

export interface EnrollmentDetail extends Enrollment {
  modules: EnrollmentModule[]
}

export interface Certificate {
  number: string
  course: string
  student: string
  teacher: string
  issued_at: string
}

export interface LessonDetail {
  id: number
  title: string
  lesson_type: LessonType
  duration_min: number
  order: number
  module: string
  course_id: number
  content: { type: LessonType; video_url?: string; body?: string; file_url?: string; file_name?: string }
  completed: boolean
}

export type AttemptStatus = 'pending_review' | 'passed' | 'failed'

export interface AttemptShort {
  id: number
  status: AttemptStatus
  status_display: string
  score: number
  max_score: number
  percent: number
  submitted_at: string
  reviewed_at: string | null
}

export interface StudentQuestion {
  id: number
  text: string
  type: 'single' | 'multiple' | 'open'
  points: number
  order: number
  options: { id: number; text: string }[]
}

export interface StudentQuiz {
  id: number
  title: string
  module: string
  course_id: number
  pass_score: number
  grading_mode: 'auto' | 'manual'
  questions: StudentQuestion[]
  attempts: AttemptShort[]
}

export interface AttemptAnswer {
  question_id: number
  question: string
  question_type: 'single' | 'multiple' | 'open'
  selected_options: string[]
  correct_options: string[]
  text_answer: string
  awarded_points: number | null
  max_points: number
}

export interface AttemptDetail extends AttemptShort {
  quiz: string
  quiz_id: number
  course: string
  student: UserShort
  answers: AttemptAnswer[]
}

// ---- reports (Template Method on the backend) ----
export interface Report {
  title: string
  columns: string[]
  rows: (string | number | null)[][]
  date_from: string | null
  date_to: string | null
  generated_at: string
}

// ---- teacher cabinet ----
export type CourseStatus = 'draft' | 'on_review' | 'published' | 'rejected' | 'archived'

export interface TeacherCourse {
  id: number
  title: string
  description: string
  level: Level
  price: string
  category: number
  category_name: string
  status: CourseStatus
  status_display: string
  rejection_reason: string
  students_count: number
  created_at: string
  published_at: string | null
  modules: ModuleOutline[]
}

export interface TeacherLesson {
  id: number
  module: number
  lesson_type: LessonType
  title: string
  duration_min: number
  order: number
  content: { type: LessonType; video_url?: string; body?: string; file_url?: string; file_name?: string }
}

export interface QuestionDraft {
  id?: number
  text: string
  type: 'single' | 'multiple' | 'open'
  points: number
  options: { id?: number; text: string; is_correct: boolean }[]
}

export interface TeacherQuiz {
  id: number
  module: number
  title: string
  pass_score: number
  grading_mode: 'auto' | 'manual'
  questions: QuestionDraft[]
}
