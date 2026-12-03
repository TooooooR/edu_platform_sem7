import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import CabinetLayout from './layouts/CabinetLayout'
import PublicLayout, { ScrollManager } from './layouts/PublicLayout'
import Home from './pages/public/Home'
import Catalog from './pages/public/Catalog'
import CourseDetail from './pages/public/CourseDetail'
import { Login, Register } from './pages/public/Auth'
import Profile from './pages/Profile'
import MyCourses from './pages/student/MyCourses'
import CoursePlayer, { CourseOverview, LessonPage, QuizPage } from './pages/student/CoursePlayer'
import { Certificates, Progress, Recommendations } from './pages/student/StudentPages'
import TeacherCourses, { NewCourse } from './pages/teacher/TeacherCourses'
import CourseEditor from './pages/teacher/CourseEditor'
import { Loader } from './components/ui'

// pages with charts (recharts) are loaded on demand to keep the main bundle small
const Attempts = lazy(() => import('./pages/teacher/TeacherPages').then((m) => ({ default: m.Attempts })))
const TeacherStats = lazy(() => import('./pages/teacher/TeacherPages').then((m) => ({ default: m.TeacherStats })))
const Reports = lazy(() => import('./pages/admin/Reports'))

export default function App() {
  return (
    <>
      <ScrollManager />
      <Suspense fallback={<Loader />}>
      <Routes>
        {/* Guest: landing, catalog, course programme, auth */}
        <Route element={<PublicLayout />}>
          <Route index element={<Home />} />
          <Route path="catalog" element={<Catalog />} />
          <Route path="courses/:id" element={<CourseDetail />} />
          <Route path="login" element={<Login />} />
          <Route path="register" element={<Register />} />
        </Route>

        {/* Student cabinet */}
        <Route path="student" element={<CabinetLayout role="student" />}>
          <Route index element={<MyCourses />} />
          <Route path="catalog" element={<Catalog linkPrefix="/student/catalog" embedded />} />
          <Route path="catalog/:id" element={<CourseDetail />} />
          <Route path="courses/:courseId" element={<CoursePlayer />}>
            <Route index element={<CourseOverview />} />
            <Route path="lessons/:lessonId" element={<LessonPage />} />
            <Route path="quizzes/:quizId" element={<QuizPage />} />
          </Route>
          <Route path="progress" element={<Progress />} />
          <Route path="certificates" element={<Certificates />} />
          <Route path="recommendations" element={<Recommendations />} />
          <Route path="profile" element={<Profile />} />
        </Route>

        {/* Teacher cabinet */}
        <Route path="teacher" element={<CabinetLayout role="teacher" />}>
          <Route index element={<TeacherCourses />} />
          <Route path="courses/new" element={<NewCourse />} />
          <Route path="courses/:id" element={<CourseEditor />} />
          <Route path="attempts" element={<Attempts />} />
          <Route path="stats" element={<TeacherStats />} />
          <Route path="profile" element={<Profile />} />
        </Route>

        {/* Administrator: reports (moderation and data — in Django Admin) */}
        <Route path="admin" element={<CabinetLayout role="admin" />}>
          <Route index element={<Reports />} />
          <Route path="profile" element={<Profile />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </>
  )
}
