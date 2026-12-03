"""Dashboard sayfaları için okuma sorguları. Hesaplama grades.scoring'den gelir."""
from django.db.models import Count, Sum

from courses.models import Assessment, Course, Enrollment
from grades.models import Grade
from grades.scoring import lo_score, po_score, weighted_average
from outcomes.models import LOPO, AssessmentLO, LearningOutcome, ProgramOutcome


def student_po_profile(student, term=None):
    enrollments = Enrollment.objects.filter(student=student).select_related("course")
    if term:
        enrollments = enrollments.filter(course__term=term)
    courses = [enrollment.course for enrollment in enrollments]

    grades = {
        grade.assessment_id: float(grade.score)
        for grade in Grade.objects.filter(student=student, assessment__course__in=courses)
    }

    # LO skoru = kendisini besleyen değerlendirmelerin ağırlıklı ortalaması
    contributions = {}
    for link in AssessmentLO.objects.filter(lo__course__in=courses):
        contributions.setdefault(link.lo_id, {})[link.assessment_id] = float(link.weight)
    lo_scores = {lo_id: lo_score(parts, grades) for lo_id, parts in contributions.items()}

    # PO skoru = bağlı LO'ların 1–5 ağırlıklı ortalaması
    po_links = {}
    breakdown = {}
    for link in LOPO.objects.filter(lo__course__in=courses).select_related("lo", "lo__course"):
        po_links.setdefault(link.po_id, {})[link.lo_id] = link.weight
        breakdown.setdefault(link.po_id, []).append({
            "course": link.lo.course,
            "lo": link.lo,
            "weight": link.weight,
            "score": lo_scores.get(link.lo_id),
        })

    pos = [
        {
            "po": po,
            "score": po_score(po_links.get(po.id, {}), lo_scores),
            "breakdown": breakdown.get(po.id, []),
        }
        for po in ProgramOutcome.objects.all()
    ]

    course_rows = []
    for course in courses:
        assessment_ids = list(course.assessments.values_list("id", flat=True))
        graded = sum(1 for assessment_id in assessment_ids if assessment_id in grades)
        total = len(assessment_ids)
        course_rows.append({
            "course": course,
            "graded": graded,
            "total": total,
            "percent": round(100 * graded / total) if total else 0,
        })

    terms = sorted(set(
        Enrollment.objects.filter(student=student).values_list("course__term", flat=True)
    ))
    return {"pos": pos, "courses": course_rows, "terms": terms}


def instructor_courses(instructor):
    """Öğretim üyesinin dersleri: sayılar, girilen notlar ve kurulum kontrol listesi."""
    courses = list(
        Course.objects.filter(instructor=instructor)
        .annotate(
            student_count=Count("enrollments", distinct=True),
            assessment_count=Count("assessments", distinct=True),
            lo_count=Count("learning_outcomes", distinct=True),
        )
        .order_by("code", "term")
    )

    def per_course(queryset, value):
        return {row["course"]: row["value"] for row in queryset.values("course").annotate(value=value)}

    weight_totals = per_course(Assessment.objects.filter(course__in=courses), Sum("weight"))
    unlinked_assessments = per_course(
        Assessment.objects.filter(course__in=courses, lo_links__isnull=True), Count("id")
    )
    unlinked_los = per_course(
        LearningOutcome.objects.filter(course__in=courses, po_links__isnull=True), Count("id")
    )
    grade_counts = {
        row["assessment__course"]: row["value"]
        for row in Grade.objects.filter(assessment__course__in=courses)
        .values("assessment__course")
        .annotate(value=Count("id"))
    }

    cards = []
    for course in courses:
        weight_total = float(weight_totals.get(course.id) or 0)
        checks = [
            {"label": "Değerlendirme ağırlıkları toplam %100",
             "ok": course.assessment_count > 0 and abs(weight_total - 100) < 0.01},
            {"label": "Öğrenme çıktıları (LO) tanımlı",
             "ok": course.lo_count > 0},
            {"label": "Her değerlendirme bir LO'ya bağlı",
             "ok": course.assessment_count > 0 and not unlinked_assessments.get(course.id)},
            {"label": "Her LO bir program çıktısına (PO) bağlı",
             "ok": course.lo_count > 0 and not unlinked_los.get(course.id)},
        ]
        graded = grade_counts.get(course.id, 0)
        expected = course.student_count * course.assessment_count
        cards.append({
            "course": course,
            "checks": checks,
            "setup_ok": all(check["ok"] for check in checks),
            "graded": graded,
            "expected": expected,
        })
    return cards



def student_grades(student):
    """Öğrencinin her dersi: değerlendirme notları, ders ortalaması ve LO skorları."""
    courses = [
        enrollment.course
        for enrollment in Enrollment.objects.filter(student=student)
        .select_related("course", "course__instructor")
        .order_by("course__code", "course__term")
    ]
    grades = {
        grade.assessment_id: float(grade.score)
        for grade in Grade.objects.filter(student=student, assessment__course__in=courses)
    }
    contributions = {}
    for link in AssessmentLO.objects.filter(lo__course__in=courses):
        contributions.setdefault(link.lo_id, {})[link.assessment_id] = float(link.weight)

    assessments = {}
    for assessment in Assessment.objects.filter(course__in=courses).order_by("id"):
        assessments.setdefault(assessment.course_id, []).append(assessment)
    los = {}
    for lo in LearningOutcome.objects.filter(course__in=courses).prefetch_related("po_links__po"):
        los.setdefault(lo.course_id, []).append(lo)

    rows = []
    for course in courses:
        items = []
        for assessment in assessments.get(course.id, []):
            score = grades.get(assessment.id)
            weight = float(assessment.weight)
            items.append({
                "assessment": assessment,
                "score": score,
                "points": None if score is None else weight * score / 100,
            })
        graded = [item for item in items if item["score"] is not None]
        lo_rows = []
        for lo in los.get(course.id, []):
            score = lo_score(contributions.get(lo.id, {}), grades)
            lo_rows.append({
                "lo": lo,
                "score": score,
                "height": round(score) if score is not None else 0,
                "pos": sorted((link.po for link in lo.po_links.all()), key=lambda po: (len(po.code), po.code)),
            })
        rows.append({
            "course": course,
            "assessments": items,
            "graded": len(graded),
            "total": len(items),
            "graded_weight": sum(float(item["assessment"].weight) for item in graded),
            "average": weighted_average([(float(item["assessment"].weight), item["score"]) for item in graded]),
            "los": lo_rows,
        })
    return rows



def instructor_po_coverage(instructor):
    """Her PO için: öğretim üyesinin hangi ders ve LO'larla katkı verdiği ve öğrencilerinin o PO'daki ortalaması.

    Ortalama yalnızca bu öğretim üyesinin derslerindeki notlardan hesaplanır.
    """
    courses = list(Course.objects.filter(instructor=instructor))
    links = list(LOPO.objects.filter(lo__course__in=courses).select_related("lo", "lo__course"))

    contributions = {}
    for link in AssessmentLO.objects.filter(lo__course__in=courses):
        contributions.setdefault(link.lo_id, {})[link.assessment_id] = float(link.weight)
    grades_by_student = {}
    for grade in Grade.objects.filter(assessment__course__in=courses):
        grades_by_student.setdefault(grade.student_id, {})[grade.assessment_id] = float(grade.score)
    lo_scores_by_student = [
        {lo_id: lo_score(parts, grades) for lo_id, parts in contributions.items()}
        for grades in grades_by_student.values()
    ]

    rows = []
    for po in ProgramOutcome.objects.all():
        po_links = sorted(
            (link for link in links if link.po_id == po.id),
            key=lambda link: (link.lo.course.code, len(link.lo.code), link.lo.code),
        )
        weights = {link.lo_id: link.weight for link in po_links}
        scores = [po_score(weights, lo_scores) for lo_scores in lo_scores_by_student] if weights else []
        scores = [score for score in scores if score is not None]
        rows.append({
            "po": po,
            "links": po_links,
            "average": sum(scores) / len(scores) if scores else None,
            "student_count": len(scores),
        })
    return rows