from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import ProtectedError, Sum
from django.shortcuts import redirect, render

from .access import own_course_or_404
from .csv_files import read_csv_rows
from .forms import AssessmentFormSet, ClassListForm
from .services import enroll_students


@login_required
def course_setup(request, course_id):
    course = own_course_or_404(request.user, course_id)
    formset = AssessmentFormSet(instance=course)
    class_list_form = ClassListForm()

    if request.method == "POST" and "save_assessments" in request.POST:
        formset = AssessmentFormSet(request.POST, instance=course)
        if formset.is_valid():
            try:
                with transaction.atomic():
                    formset.save()
            except ProtectedError:
                messages.error(request, "Notu girilmiş bir değerlendirme silinemez.")
            else:
                messages.success(request, "Değerlendirmeler kaydedildi.")
                return redirect("courses:setup", course_id=course.id)

    elif request.method == "POST" and "upload_class_list" in request.POST:
        class_list_form = ClassListForm(request.POST, request.FILES)
        if class_list_form.is_valid():
            rows = read_csv_rows(class_list_form.cleaned_data["file"])
            added, already, missing = enroll_students(course, [row[0] for row in rows])
            messages.success(request, f"{added} öğrenci eklendi, {already} öğrenci zaten kayıtlıydı.")
            if missing:
                messages.warning(request, "Sistemde bulunamayan numaralar: " + ", ".join(missing))
            return redirect("courses:setup", course_id=course.id)

    return render(request, "courses/course_setup.html", {
        "course": course,
        "formset": formset,
        "class_list_form": class_list_form,
        "weight_total": course.assessments.aggregate(total=Sum("weight"))["total"] or 0,
        "enrollments": course.enrollments.select_related("student"),
    })