from django.contrib import admin

from .models import Grade


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ("student", "assessment", "score")
    list_filter = ("assessment__course", "assessment")
    search_fields = ("student__username", "student__student_number", "assessment__name")
    list_select_related = ("student", "assessment__course")