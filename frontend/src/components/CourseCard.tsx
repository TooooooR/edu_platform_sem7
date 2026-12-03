import { Link } from 'react-router-dom'
import { Users } from 'lucide-react'
import type { CourseListItem } from '../api/types'
import { accentFor, formatPrice, shortName } from '../utils/format'
import { Avatar, Rating, categoryIcon } from './ui'

export default function CourseCard({ course, to }: { course: CourseListItem; to?: string }) {
  const accent = accentFor(course.id)
  const Icon = categoryIcon(course.category.slug)

  return (
    <Link to={to ?? `/courses/${course.id}`} className="course-card">
      <div className="course-cover" style={{ background: accent.soft }}>
        <div className="badges">
          <span className="badge">{course.category.name}</span>
          <span className="badge">{course.level_display}</span>
        </div>
        <span className="cover-icon" style={{ background: accent.main }}><Icon size={26} /></span>
      </div>
      <div className="course-body">
        <h3>{course.title}</h3>
        <p className="desc">{course.description}</p>
        <div className="course-teacher">
          <Avatar name={course.teacher.full_name} id={course.teacher.id} size={30} />
          {shortName(course.teacher.full_name)}
        </div>
        <div className="course-footer">
          <span className="price">{formatPrice(course.price)}</span>
          <span className="row small" style={{ gap: 14 }}>
            <span className="row muted" style={{ gap: 4 }}><Users size={15} />{course.students_count}</span>
            <Rating value={course.avg_rating} />
          </span>
        </div>
      </div>
    </Link>
  )
}
