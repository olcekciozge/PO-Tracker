from django.urls import path

from . import views

app_name = "outcomes"

urlpatterns = [
    path("ogretim/ders/<int:course_id>/ciktilar/", views.course_outcomes, name="setup"),
    path("bolum/program-ciktilari/", views.program_outcomes, name="po_list"),
]