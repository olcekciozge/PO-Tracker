from django.urls import path

from . import views

app_name = "courses"

urlpatterns = [
    path("ogretim/ders/<int:course_id>/kurulum/", views.course_setup, name="setup"),
]