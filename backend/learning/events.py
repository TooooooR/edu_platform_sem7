"""
GoF Observer — Subject side.

LearningService publishes events ("lesson completed", "quiz passed", ...) and
does not know who reacts to them. Observers subscribe to the publisher at
start-up (see LearningConfig.ready) and are notified in subscription order.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class EventType:
    LESSON_COMPLETED = 'lesson_completed'
    QUIZ_PASSED = 'quiz_passed'
    QUIZ_FAILED = 'quiz_failed'
    QUIZ_PENDING_REVIEW = 'quiz_pending_review'
    CERTIFICATE_ISSUED = 'certificate_issued'


@dataclass
class LearningEvent:
    type: str
    enrollment: 'Enrollment'  # noqa: F821  (learning.models.Enrollment)
    payload: dict = field(default_factory=dict)


class LearningObserver(ABC):
    """Observer interface."""

    @abstractmethod
    def update(self, event: LearningEvent) -> None:
        ...


class LearningEventPublisher:
    """Subject."""

    def __init__(self):
        self._observers: list[LearningObserver] = []

    def subscribe(self, observer: LearningObserver) -> None:
        if observer not in self._observers:
            self._observers.append(observer)

    def unsubscribe(self, observer: LearningObserver) -> None:
        if observer in self._observers:
            self._observers.remove(observer)

    def notify(self, event: LearningEvent) -> None:
        for observer in list(self._observers):
            observer.update(event)

    @property
    def observers(self) -> list[LearningObserver]:
        return list(self._observers)


# The publisher used by the application; observers are attached in LearningConfig.ready().
learning_publisher = LearningEventPublisher()
