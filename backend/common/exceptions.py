"""Domain exceptions raised by the service layer.

Services do not depend on DRF; the API layer translates these exceptions
into HTTP responses (400 / 403).
"""


class DomainError(Exception):
    """A business rule was violated (e.g. enrolling twice in the same course)."""


class AccessDenied(DomainError):
    """The user is not allowed to perform the action."""
