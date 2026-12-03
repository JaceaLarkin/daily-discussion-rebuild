from django.contrib import admin

from .models import (
    Classroom,
    Discussion,
    DiscussionAssignment,
    DiscussionVersion,
    Membership,
    Post,
    PostVersion,
    User,
)


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "first_name", "last_name", "role", "is_active", "is_staff")
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("email", "first_name", "last_name", "microsoft_user_id")
    ordering = ("email",)
    fields = (
        "email",
        "microsoft_user_id",
        "first_name",
        "last_name",
        "role",
        "is_active",
        "is_staff",
        "is_superuser",
        "last_login",
        "date_joined",
    )
    readonly_fields = ("email", "microsoft_user_id", "last_login", "date_joined")

    def has_add_permission(self, request):
        # Normal users must be created from a verified Microsoft sign-in.
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "join_code", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "owner__email", "join_code")
    readonly_fields = ("join_code", "created_at")


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("classroom", "student", "is_active", "joined_at")
    list_filter = ("is_active", "classroom")
    search_fields = ("classroom__name", "student__email")
    readonly_fields = ("joined_at",)


@admin.register(Discussion)
class DiscussionAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "created_by", "created_at", "updated_at")
    list_filter = ("status", "created_at")
    search_fields = ("title", "created_by__email")
    readonly_fields = ("created_at", "updated_at")

    def has_delete_permission(self, request, obj=None):
        # Discussion deletion is restricted to unassigned drafts in the app workflow.
        return False


@admin.register(DiscussionAssignment)
class DiscussionAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "discussion",
        "classroom",
        "discussion_date",
        "visible_at",
        "submissions_open_at",
        "submissions_close_at",
        "late_policy",
        "replies_enabled",
    )
    list_filter = ("discussion_date", "late_policy", "replies_enabled")
    search_fields = ("discussion__title", "classroom__name")
    date_hierarchy = "discussion_date"


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("assignment", "author", "parent_post", "created_at", "edited_at", "removed_at")
    list_filter = ("removed_at", "submission_was_late", "created_at")
    search_fields = ("author__email", "assignment__discussion__title", "content")
    readonly_fields = tuple(field.name for field in Post._meta.fields)

    def has_add_permission(self, request):
        # Responses must be created with their first immutable version by app logic.
        return False

    def has_change_permission(self, request, obj=None):
        # Keep response content/history changes inside the validated application workflow.
        return request.method in ("GET", "HEAD", "OPTIONS")


class ImmutableVersionAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.method in ("GET", "HEAD", "OPTIONS")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DiscussionVersion)
class DiscussionVersionAdmin(ImmutableVersionAdmin):
    list_display = ("discussion", "version_number", "title", "recorded_at")
    search_fields = ("discussion__title", "title", "content")
    readonly_fields = tuple(field.name for field in DiscussionVersion._meta.fields)


@admin.register(PostVersion)
class PostVersionAdmin(ImmutableVersionAdmin):
    list_display = ("post", "version_number", "is_initial_submission", "recorded_at")
    list_filter = ("is_initial_submission", "recorded_at")
    search_fields = ("post__author__email", "post__assignment__discussion__title", "content")
    readonly_fields = tuple(field.name for field in PostVersion._meta.fields)
