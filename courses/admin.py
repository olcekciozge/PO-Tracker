from django.contrib import admin

from .models import Assessment, Course, Enrollment


class AssessmentInline(admin.TabularInline):
    model = Assessment
    extra = 1


class EnrollmentInline(admin.TabularInline):
    model = Enrollment
    extra = 1


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "term", "instructor")
    list_filter = ("term",)
    search_fields = ("code", "title")
    inlines = [AssessmentInline, EnrollmentInline]


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("name", "course", "weight")
    list_filter = ("course",)
    search_fields = ("name", "course__code")
    list_select_related = ("course",)


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course")
    list_filter = ("course",)
    search_fields = ("student__username", "student__student_number", "course__code")
    list_select_related = ("student", "course")