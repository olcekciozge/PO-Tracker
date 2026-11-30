from django.urls import path

from . import views

app_name = "grades"

urlpatterns = [
    path("ogretim/ders/<int:course_id>/notlar/", views.grade_entry, name="entry"),
    path("ogretim/ders/<int:course_id>/notlar/sablon.csv", views.grade_template, name="template"),
]