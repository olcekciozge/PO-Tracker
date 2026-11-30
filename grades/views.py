import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils.text import slugify

from courses.access import own_course_or_404
from courses.csv_files import read_csv_rows
from courses.matrix import MatrixForm, cell_values, save_cells

from .forms import GradeFileForm, grade_field
from .models import Grade
from .services import course_students, import_grades, template_rows


@login_required
def grade_entry(request, course_id):
    course = own_course_or_404(request.user, course_id)
    students = course_students(course)
    assessments = list(course.assessments.all())
    grades = Grade.objects.filter(assessment__course=course, student__in=students)

    grid = MatrixForm(
        students, assessments, cell_values(grades, "student", "assessment", "score"), grade_field,
        row_label=lambda student: f"{student.student_number or '-'} · {student.display_name}",
        column_label=lambda assessment: assessment.name,
        data=request.POST if "save_grades" in request.POST else None, prefix="grades",
    )
    file_form = GradeFileForm()
    if "upload_grades" in request.POST:
        file_form = GradeFileForm(request.POST, request.FILES)

    if grid.is_bound and grid.is_valid():
        save_cells(grades, "student", "assessment", "score", grid.cleaned_values())
        messages.success(request, "Notlar kaydedildi.")
        return redirect("grades:entry", course_id=course.id)

    if file_form.is_bound and file_form.is_valid():
        saved, errors, ignored = import_grades(course, read_csv_rows(file_form.cleaned_data["file"]))
        if errors:
            messages.error(request, "Hiçbir not kaydedilmedi. " + "; ".join(errors[:10]))
        else:
            messages.success(request, f"{saved} not kaydedildi.")
        if ignored:
            messages.warning(request, "Tanınmayan sütunlar yok sayıldı: " + ", ".join(ignored))
        return redirect("grades:entry", course_id=course.id)

    return render(request, "grades/grade_entry.html", {
        "course": course,
        "grid": grid,
        "file_form": file_form,
    })


@login_required
def grade_template(request, course_id):
    course = own_course_or_404(request.user, course_id)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{slugify(course.code)}-notlar.csv"'
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";")
    writer.writerows(template_rows(course))
    return response