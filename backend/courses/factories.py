"""
GoF Factory Method — creating lessons of different types.

LessonFactory (Creator) contains the common algorithm `add_lesson()`:
pick the order, fill the shared fields, validate and save. The only step that
differs between lesson types, creating the object itself, is delegated to the
factory method `create_lesson()`, which every ConcreteCreator implements.

Adding a new lesson type = one new model + one new factory; existing code stays
unchanged (Open/Closed principle).
"""

from abc import ABC, abstractmethod

from django.db.models import Max

from common.exceptions import DomainError

from .models import FileLesson, Lesson, Module, TextLesson, VideoLesson


class LessonFactory(ABC):
    """Creator."""

    def add_lesson(self, module: Module, data: dict) -> Lesson:
        lesson = self.create_lesson(module, data)  # <- factory method
        lesson.module = module
        lesson.title = data['title']
        lesson.duration_min = data.get('duration_min', 10)
        lesson.order = data.get('order') or self._next_order(module)
        lesson.full_clean()
        lesson.save()
        return lesson

    @abstractmethod
    def create_lesson(self, module: Module, data: dict) -> Lesson:
        """Create an unsaved lesson of a concrete type with its type-specific fields."""

    @staticmethod
    def _next_order(module: Module) -> int:
        current = module.lessons.aggregate(max_order=Max('order'))['max_order']
        return (current or 0) + 1


class VideoLessonFactory(LessonFactory):
    def create_lesson(self, module: Module, data: dict) -> VideoLesson:
        return VideoLesson(video_url=data['video_url'])


class TextLessonFactory(LessonFactory):
    def create_lesson(self, module: Module, data: dict) -> TextLesson:
        return TextLesson(body=data['body'])


class FileLessonFactory(LessonFactory):
    def create_lesson(self, module: Module, data: dict) -> FileLesson:
        return FileLesson(file=data['file'])


LESSON_FACTORIES: dict[str, type[LessonFactory]] = {
    Lesson.LessonType.VIDEO: VideoLessonFactory,
    Lesson.LessonType.TEXT: TextLessonFactory,
    Lesson.LessonType.FILE: FileLessonFactory,
}


def get_lesson_factory(lesson_type: str) -> LessonFactory:
    try:
        return LESSON_FACTORIES[lesson_type]()
    except KeyError:
        raise DomainError(f'Unknown lesson type: {lesson_type}') from None
