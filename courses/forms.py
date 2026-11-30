from django import forms
from django.forms import inlineformset_factory

from .models import Assessment, Course

AssessmentFormSet = inlineformset_factory(
    Course, Assessment, fields=("name", "weight"), extra=1, can_delete=True
)


class ClassListForm(forms.Form):
    file = forms.FileField(label="Öğrenci listesi (CSV)")

    def clean_file(self):
        file = self.cleaned_data["file"]
        if file.size > 1024 * 1024:
            raise forms.ValidationError("Dosya 1 MB'tan büyük olamaz.")
        return file