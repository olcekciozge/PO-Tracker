from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import redirect, render

from accounts.permissions import has_role
from courses.access import own_course_or_404
from courses.matrix import MatrixForm, cell_values, save_cells

from .forms import LearningOutcomeFormSet, ProgramOutcomeFormSet, assessment_lo_field, lo_po_field
from .models import LOPO, AssessmentLO, ProgramOutcome

User = get_user_model()


@login_required
def course_outcomes(request, course_id):
    course = own_course_or_404(request.user, course_id)
    assessments = list(course.assessments.all())
    los = list(course.learning_outcomes.all())
    pos = list(ProgramOutcome.objects.all())
    assessment_links = AssessmentLO.objects.filter(lo__course=course)
    po_links = LOPO.objects.filter(lo__course=course)

    def submitted(button):
        return request.POST if button in request.POST else None

    lo_formset = LearningOutcomeFormSet(submitted("save_los"), instance=course)
    assessment_lo_form = MatrixForm(
        assessments, los, cell_values(assessment_links, "assessment", "lo", "weight"), assessment_lo_field,
        row_label=lambda assessment: assessment.name, column_label=lambda lo: lo.code,
        data=submitted("save_assessment_lo"), prefix="alo",
    )
    lo_po_form = MatrixForm(
        los, pos, cell_values(po_links, "lo", "po", "weight"), lo_po_field,
        row_label=lambda lo: lo.code, column_label=lambda po: po.code,
        data=submitted("save_lo_po"), prefix="lopo",
    )

    if lo_formset.is_bound and lo_formset.is_valid():
        with transaction.atomic():
            lo_formset.save()
        messages.success(request, "Öğrenme çıktıları kaydedildi.")
        return redirect("outcomes:setup", course_id=course.id)

    if assessment_lo_form.is_bound and assessment_lo_form.is_valid():
        save_cells(assessment_links, "assessment", "lo", "weight", assessment_lo_form.cleaned_values())
        messages.success(request, "Değerlendirme–LO ağırlıkları kaydedildi.")
        return redirect("outcomes:setup", course_id=course.id)

    if lo_po_form.is_bound and lo_po_form.is_valid():
        save_cells(po_links, "lo", "po", "weight", lo_po_form.cleaned_values())
        messages.success(request, "LO–PO ağırlıkları kaydedildi.")
        return redirect("outcomes:setup", course_id=course.id)

    return render(request, "outcomes/course_outcomes.html", {
        "course": course,
        "lo_formset": lo_formset,
        "assessment_lo_form": assessment_lo_form,
        "lo_po_form": lo_po_form,
    })


@login_required
def program_outcomes(request):
    if not has_role(request.user, User.Role.HEAD):
        raise PermissionDenied

    formset = ProgramOutcomeFormSet(request.POST or None, queryset=ProgramOutcome.objects.all())
    if formset.is_bound and formset.is_valid():
        try:
            with transaction.atomic():
                formset.save()
        except ProtectedError:
            messages.error(request, "Bir derste kullanılan program çıktısı silinemez.")
        else:
            messages.success(request, "Program çıktıları kaydedildi.")
            return redirect("outcomes:po_list")

    return render(request, "outcomes/program_outcomes.html", {"formset": formset})