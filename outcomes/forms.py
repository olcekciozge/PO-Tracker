from django import forms
from django.forms import inlineformset_factory, modelformset_factory
from courses.models import Course

from .models import LearningOutcome, ProgramOutcome


LearningOutcomeFormSet = inlineformset_factory(
    Course,
    LearningOutcome,
    fields=("code", "description"),
    widgets={"description": forms.TextInput()},
    extra=1,
    can_delete=True,
)

ProgramOutcomeFormSet = modelformset_factory(
    ProgramOutcome,
    fields=("code", "description"),
    widgets={"description": forms.TextInput()},
    extra=1,
    can_delete=True,
)

CELL_WIDGET = {"style": "width: 5.5rem"}


def assessment_lo_field():
    return forms.DecimalField(
        min_value=0, max_value=100, max_digits=5, decimal_places=2,
        widget=forms.NumberInput(attrs=CELL_WIDGET),
    )


def lo_po_field():
    return forms.IntegerField(min_value=1, max_value=5, widget=forms.NumberInput(attrs=CELL_WIDGET))