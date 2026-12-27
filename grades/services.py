from decimal import Decimal, InvalidOperation

from django.db import transaction

from .models import Grade

KNOWN_COLUMNS = {"student_number", "name"}


def course_students(course):
    """Students enrolled in the course, ordered by student number."""
    enrollments = course.enrollments.select_related("student").order_by("student__student_number")
    return [enrollment.student for enrollment in enrollments]


def format_score(score):
    """85.50 -> "85,5" so Turkish Excel reads it as a number."""
    if score is None:
        return ""
    return format(score.normalize(), "f").replace(".", ",")


def safe_cell(value):
    """Stop Excel from treating text that starts like a formula as a formula."""
    text = str(value or "")
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def template_rows(course):
    """Rows for the downloadable grade sheet, filled with the current grades."""
    assessments = list(course.assessments.all())
    grades = {
        (grade.student_id, grade.assessment_id): grade.score
        for grade in Grade.objects.filter(assessment__course=course)
    }
    rows = [["student_number", "name"] + [safe_cell(assessment.name) for assessment in assessments]]
    for student in course_students(course):
        rows.append(
            [safe_cell(student.student_number), safe_cell(student.display_name)]
            + [format_score(grades.get((student.id, assessment.id))) for assessment in assessments]
        )
    return rows


def parse_score(text):
    """Return the score as a Decimal, or None if it is not a number between 0 and 100."""
    try:
        score = Decimal(text.replace(",", "."))
    except InvalidOperation:
        return None
    if not score.is_finite() or score < 0 or score > 100:
        return None
    return score.quantize(Decimal("0.01"))


def import_grades(course, rows):
    """Save grades from CSV rows, all or nothing.

    Returns (saved_count, errors, ignored_columns). Empty cells leave grades unchanged.
    """
    if not rows:
        return 0, ["Dosya boş."], []

    assessments = {assessment.name.strip().casefold(): assessment for assessment in course.assessments.all()}
    columns = {}
    ignored = []
    for index, title in enumerate(rows[0][1:], start=1):
        key = title.strip().casefold()
        if key in assessments:
            columns[index] = assessments[key]
        elif title and key not in KNOWN_COLUMNS:
            ignored.append(title)
    if not columns:
        return 0, ["Başlık satırında bu dersin değerlendirme adları bulunamadı."], ignored

    students = {student.student_number: student for student in course_students(course) if student.student_number}
    errors = []
    to_save = {}
    for line, row in enumerate(rows[1:], start=2):
        student = students.get(row[0])
        if student is None:
            errors.append(f"{line}. satır: {row[0]} bu derse kayıtlı değil")
            continue
        for index, assessment in columns.items():
            text = row[index] if index < len(row) else ""
            if not text:
                continue
            score = parse_score(text)
            if score is None:
                errors.append(f"{line}. satır, {assessment.name}: {text} 0–100 arası bir sayı değil")
            else:
                # A later row for the same student and assessment replaces an earlier one.
                to_save[(student.id, assessment.id)] = Grade(student=student, assessment=assessment, score=score)

    if errors:
        return 0, errors, ignored
    with transaction.atomic():
        # One INSERT ... ON CONFLICT DO UPDATE for the whole file instead of one query per cell.
        Grade.objects.bulk_create(
            to_save.values(),
            update_conflicts=True,
            unique_fields=["student", "assessment"],
            update_fields=["score"],
        )
    return len(to_save), [], ignored