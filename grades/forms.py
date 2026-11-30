from django import forms

from courses.forms import ClassListForm


class GradeFileForm(ClassListForm):
    file = forms.FileField(label="Not dosyası (CSV)")


def grade_field():
    return forms.DecimalField(
        min_value=0, max_value=100, max_digits=5, decimal_places=2,
        widget=forms.NumberInput(attrs={"style": "width: 5.5rem"}),
    )