from collections import defaultdict

from courses.models import Course, Enrollment
from outcomes.models import LOPO, AssessmentLO, ProgramOutcome

from .models import Grade
from .scoring import lo_score, po_score


def average(values):
    """Mean of the values that are not None; None if there are none."""
    values = [value for value in values if value is not None]
    return sum(values) / len(values) if values else None


def department_po_report(term=None):
    """PO scores for the whole department, read with a fixed number of queries.

    Returns a dict with:
      pos          list of ProgramOutcome, in display order
      po_averages  [{"po", "average"}]: mean of the students' PO scores
      courses      [{"course", "scores"}]: mean PO score reached through that course alone
      students     [{"student", "scores"}]: each student's PO profile
      terms        every term that has a course, for the filter
    Every "scores" list follows the order of `pos`; None means no data.
    """
    courses = Course.objects.order_by("code", "term")
    if term:
        courses = courses.filter(term=term)
    courses = list(courses)
    pos = list(ProgramOutcome.objects.all())

    students = {}
    course_students = defaultdict(list)
    for enrollment in Enrollment.objects.filter(course__in=courses).select_related("student"):
        students[enrollment.student_id] = enrollment.student
        course_students[enrollment.course_id].append(enrollment.student_id)

    grades = defaultdict(dict)
    for grade in Grade.objects.filter(assessment__course__in=courses):
        grades[grade.student_id][grade.assessment_id] = float(grade.score)

    lo_course = {}
    contributions = defaultdict(dict)
    for link in AssessmentLO.objects.filter(lo__course__in=courses).select_related("lo"):
        contributions[link.lo_id][link.assessment_id] = float(link.weight)
        lo_course[link.lo_id] = link.lo.course_id

    po_links = defaultdict(dict)
    for link in LOPO.objects.filter(lo__course__in=courses).select_related("lo"):
        po_links[link.po_id][link.lo_id] = link.weight
        lo_course[link.lo_id] = link.lo.course_id

    def po_scores(student_id, course_ids):
        """One student's score for every PO, using only the given courses."""
        lo_scores = {
            lo_id: lo_score(parts, grades[student_id])
            for lo_id, parts in contributions.items()
            if lo_course[lo_id] in course_ids
        }
        return [
            po_score(
                {lo_id: weight for lo_id, weight in po_links[po.id].items() if lo_course[lo_id] in course_ids},
                lo_scores,
            )
            for po in pos
        ]

    student_courses = defaultdict(set)
    for course_id, student_ids in course_students.items():
        for student_id in student_ids:
            student_courses[student_id].add(course_id)

    student_rows = [
        {"student": students[student_id], "scores": po_scores(student_id, student_courses[student_id])}
        for student_id in sorted(students, key=lambda student_id: students[student_id].student_number or "")
    ]

    course_rows = []
    for course in courses:
        per_student = [po_scores(student_id, {course.id}) for student_id in course_students[course.id]]
        course_rows.append({
            "course": course,
            "scores": [average(scores[index] for scores in per_student) for index in range(len(pos))],
        })

    po_averages = [
        {"po": po, "average": average(row["scores"][index] for row in student_rows)}
        for index, po in enumerate(pos)
    ]
    terms = sorted(set(Course.objects.values_list("term", flat=True)))

    return {
        "pos": pos,
        "po_averages": po_averages,
        "courses": course_rows,
        "students": student_rows,
        "terms": terms,
    }