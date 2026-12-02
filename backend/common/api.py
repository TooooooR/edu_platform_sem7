"""API-layer helpers shared by all apps: role permissions and the exception handler."""

from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.permissions import BasePermission
from rest_framework.views import exception_handler as drf_exception_handler

from .exceptions import AccessDenied, DomainError


class BusinessRuleViolation(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = 'business_rule'


def exception_handler(exc, context):
    """Translate service-layer exceptions into HTTP responses: AccessDenied -> 403, DomainError -> 400."""
    if isinstance(exc, AccessDenied):
        exc = PermissionDenied(str(exc))
    elif isinstance(exc, DomainError):
        exc = BusinessRuleViolation(str(exc))
    return drf_exception_handler(exc, context)


class IsStudent(BasePermission):
    message = 'Доступно лише студентам'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_student)


class IsTeacher(BasePermission):
    message = 'Доступно лише викладачам'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_teacher)


class IsPlatformAdmin(BasePermission):
    message = 'Доступно лише адміністраторам'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_admin or user.is_staff))
