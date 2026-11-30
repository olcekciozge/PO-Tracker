from django.contrib.auth import get_user_model

from .models import Enrollment

User = get_user_model()


def enroll_students(course, values):
    """Enroll existing students by student number.

    Returns (added, already_enrolled, missing_numbers).
    """
    numbers = []
    for value in values:
        value = value.strip()
        has_digit = any(char.isdigit() for char in value)
        if has_digit and value not in numbers:
            numbers.append(value)

    students = list(User.objects.filter(role=User.Role.STUDENT, student_number__in=numbers))
    found = {student.student_number for student in students}
    missing = [number for number in numbers if number not in found]

    enrolled_ids = set(Enrollment.objects.filter(course=course).values_list("student_id", flat=True))
    new = [Enrollment(course=course, student=student) for student in students if student.id not in enrolled_ids]
    Enrollment.objects.bulk_create(new)
    return len(new), len(students) - len(new), missing