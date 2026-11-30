from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404

from .models import Course


def own_course_or_404(user, course_id):
    """Return the course only if the signed-in instructor teaches it."""
    if not user.is_instructor:
        raise PermissionDenied
    return get_object_or_404(Course, pk=course_id, instructor=user)