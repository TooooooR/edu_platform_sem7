"""
GoF Composite — Component.

A course is a tree:  Course -> Module -> Lesson / Quiz.
Every node implements the same interface, so client code can ask any node for
its duration or a student's progress without knowing how deep the tree is:

    course.get_progress(enrollment)   # recursively asks modules, which ask lessons and the quiz

Course and Module are composites (they have children), Lesson and Quiz are leaves.
"""


class CourseComponent:
    """Common interface of every node of the course tree."""

    def get_title(self) -> str:
        raise NotImplementedError

    def get_duration(self) -> int:
        """Duration in minutes."""
        raise NotImplementedError

    def get_progress(self, enrollment) -> float:
        """Share of the node completed by the student: from 0.0 to 1.0."""
        raise NotImplementedError

    def get_children(self) -> list['CourseComponent']:
        return []


class CompositeComponent(CourseComponent):
    """Default behaviour of a composite node: aggregate over the children."""

    def get_duration(self) -> int:
        return sum(child.get_duration() for child in self.get_children())

    def get_progress(self, enrollment) -> float:
        children = self.get_children()
        if not children:
            return 0.0
        return sum(child.get_progress(enrollment) for child in children) / len(children)
