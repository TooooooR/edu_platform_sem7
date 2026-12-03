import { Navigate, Route, Routes } from 'react-router-dom'
import { Construction } from 'lucide-react'
import CabinetLayout from './layouts/CabinetLayout'
import PublicLayout, { ScrollManager } from './layouts/PublicLayout'
import { Empty } from './components/ui'
import Home from './pages/public/Home'
import Catalog from './pages/public/Catalog'
import CourseDetail from './pages/public/CourseDetail'
import { Login, Register } from './pages/public/Auth'
import Profile from './pages/Profile'
import MyCourses from './pages/student/MyCourses'
import CoursePlayer, { CourseOverview, LessonPage, QuizPage } from './pages/student/CoursePlayer'
import { Certificates, Progress, Recommendations } from './pages/student/StudentPages'

function ComingSoon() {
  return <div className="card"><Empty icon={Construction} title="Розділ у розробці" /></div>
}

export default function App() {
  return (
    <>
      <ScrollManager />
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
          <Route index element={<ComingSoon />} />
          <Route path="*" element={<ComingSoon />} />
          <Route path="profile" element={<Profile />} />
        </Route>

        {/* Administrator: reports (moderation and data — in Django Admin) */}
        <Route path="admin" element={<CabinetLayout role="admin" />}>
          <Route index element={<ComingSoon />} />
          <Route path="profile" element={<Profile />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  )
}
