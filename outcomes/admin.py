from django.contrib import admin

from .models import LOPO, AssessmentLO, LearningOutcome, ProgramOutcome


class AssessmentLOInline(admin.TabularInline):
    model = AssessmentLO
    extra = 1


class LOPOInline(admin.TabularInline):
    model = LOPO
    extra = 1


@admin.register(ProgramOutcome)
class ProgramOutcomeAdmin(admin.ModelAdmin):
    list_display = ("code", "description")
    search_fields = ("code", "description")


@admin.register(LearningOutcome)
class LearningOutcomeAdmin(admin.ModelAdmin):
    list_display = ("code", "course", "description")
    list_filter = ("course",)
    search_fields = ("code", "description", "course__code")
    list_select_related = ("course",)
    inlines = [AssessmentLOInline, LOPOInline]


@admin.register(AssessmentLO)
class AssessmentLOAdmin(admin.ModelAdmin):
    list_display = ("assessment", "lo", "weight")
    list_filter = ("lo__course",)
    list_select_related = ("assessment__course", "lo__course")


@admin.register(LOPO)
class LOPOAdmin(admin.ModelAdmin):
    list_display = ("lo", "po", "weight")
    list_filter = ("po", "lo__course")
    list_select_related = ("lo__course", "po")