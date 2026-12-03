import { Link } from 'react-router-dom'
import { Award, BookOpen, ChevronRight, Compass, ListTree, Plus } from 'lucide-react'
import { useFetch } from '../../api/useFetch'
import type { CourseListItem, Enrollment } from '../../api/types'
import CourseCard from '../../components/CourseCard'
import { Avatar, Empty, ErrorBox, Loader, ProgressBar } from '../../components/ui'
import { LEVELS, accentFor } from '../../utils/format'

/** One coloured row: teacher avatar, course, progress, "Програма" and "Продовжити" buttons. */
export function CourseRow({ enrollment }: { enrollment: Enrollment }) {
  const { course } = enrollment
  const accent = accentFor(course.id)
  const completed = enrollment.status === 'completed'

  return (
    <div className="course-row">
      <Avatar name={course.teacher.full_name} id={course.id} size={48} />
      <div className="info">
        <div className="title">{course.title}</div>
        <div className="sub">{course.teacher.full_name} · {course.category} · {LEVELS[course.level]}</div>
        <div className="progress-line">
          <ProgressBar value={enrollment.progress} color={accent.main} />
          <span style={{ color: accent.text }}>{Math.round(enrollment.progress)}%</span>
        </div>
      </div>
      <div className="btns">
        {completed ? (
          <Link to="/student/certificates" className="btn" style={{ background: accent.soft, color: accent.text }}>
            <Award size={18} />Сертифікат
          </Link>
        ) : (
          <Link to={`/student/catalog/${course.id}`} className="btn" style={{ background: accent.soft, color: accent.text }}>
            <ListTree size={18} />Програма
          </Link>
        )}
        <Link to={`/student/courses/${course.id}`} className="btn btn-accent" style={{ background: accent.main }}>
          {completed ? 'Переглянути' : 'Вчитися'} <ChevronRight size={18} />
        </Link>
      </div>
    </div>
  )
}

export default function MyCourses() {
  const { data, loading, error } = useFetch<Enrollment[]>('/me/enrollments/')
  const recommendations = useFetch<CourseListItem[]>('/me/recommendations/')

  const active = data?.filter((e) => e.status === 'active') ?? []
  const completed = data?.filter((e) => e.status === 'completed') ?? []

  return (
    <>
      <div className="cabinet-head">
        <h1>Курси</h1>
        <div className="actions">
          <Link to="/student/progress" className="btn btn-soft"><BookOpen size={18} />Історія навчання</Link>
          <Link to="/student/catalog" className="btn btn-primary"><Plus size={18} />Придбати курс</Link>
        </div>
      </div>

      <ErrorBox message={error} />
      {loading ? <Loader /> : data?.length === 0 ? (
        <div className="card">
          <Empty icon={Compass} title="Ви ще не записані на жоден курс" text="Оберіть курс у каталозі — програму можна переглянути до оплати.">
            <Link to="/student/catalog" className="btn btn-primary">Перейти до каталогу</Link>
          </Empty>
        </div>
      ) : (
        <>
          {active.map((e) => <CourseRow key={e.id} enrollment={e} />)}
          {completed.length > 0 && (
            <>
              <h2 className="section-title">Завершені курси</h2>
              {completed.map((e) => <CourseRow key={e.id} enrollment={e} />)}
            </>
          )}
        </>
      )}

      {recommendations.data && recommendations.data.length > 0 && (
        <>
          <div className="row-between" style={{ margin: '36px 0 14px' }}>
            <h2 className="section-title" style={{ margin: 0 }}>Рекомендовані курси</h2>
            <Link to="/student/recommendations" className="accent-text small" style={{ fontWeight: 600 }}>Усі рекомендації</Link>
          </div>
          <div className="grid-3">
            {recommendations.data.slice(0, 3).map((c) => <CourseCard key={c.id} course={c} to={`/student/catalog/${c.id}`} />)}
          </div>
        </>
      )}
    </>
  )
}
