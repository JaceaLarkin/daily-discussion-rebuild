import secrets
import string

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class UserManager(BaseUserManager):
    """Create app users by email; Microsoft-created users get unusable passwords."""

    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("A school email address is required.")

        email = self.normalize_email(email).strip().lower()
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        if not password:
            raise ValueError("A password is required for the local Django admin superuser.")

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", User.Role.TEACHER)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("A superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("A superuser must have is_superuser=True.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        TEACHER = "teacher", "Teacher"
        STUDENT = "student", "Student"

    username = None
    email = models.EmailField(unique=True)
    microsoft_user_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STUDENT)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return self.get_full_name() or self.email


def generate_join_code():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(10))


class Classroom(models.Model):
    name = models.CharField(max_length=120)
    owner = models.ForeignKey(User, on_delete=models.PROTECT, related_name="owned_classes")
    join_code = models.CharField(max_length=10, unique=True, default=generate_join_code)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "class"
        verbose_name_plural = "classes"

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.owner_id and self.owner.role != User.Role.TEACHER:
            raise ValidationError({"owner": "A class owner must have the teacher role."})


class Membership(models.Model):
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, related_name="memberships")
    student = models.ForeignKey(User, on_delete=models.PROTECT, related_name="class_memberships")
    joined_at = models.DateTimeField(default=timezone.now, editable=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["classroom__name", "student__email"]
        constraints = [
            models.UniqueConstraint(
                fields=["classroom", "student"],
                name="unique_student_membership_per_class",
            ),
        ]

    def __str__(self):
        return f"{self.student} in {self.classroom}"

    def clean(self):
        super().clean()
        if self.student_id and self.student.role != User.Role.STUDENT:
            raise ValidationError({"student": "Only a student account can join a class."})


class Discussion(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SCHEDULED = "scheduled", "Scheduled"
        ACTIVE = "active", "Active"
        CLOSED = "closed", "Closed"

    title = models.CharField(max_length=200)
    content = models.TextField(blank=True, help_text="Rich-text prompt. Sanitize before displaying user-authored HTML.")
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="created_discussions")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        if self.created_by_id and self.created_by.role != User.Role.TEACHER:
            raise ValidationError({"created_by": "A discussion creator must have the teacher role."})


class DiscussionVersion(models.Model):
    discussion = models.ForeignKey(Discussion, on_delete=models.PROTECT, related_name="versions")
    version_number = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    content = models.TextField(blank=True)
    recorded_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["discussion_id", "version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["discussion", "version_number"],
                name="unique_discussion_version_number",
            ),
            models.CheckConstraint(
                condition=Q(version_number__gte=1),
                name="discussion_version_number_at_least_one",
            ),
        ]

    def __str__(self):
        return f"{self.discussion} — version {self.version_number}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Discussion versions are append-only and cannot be edited.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Discussion versions are preserved and cannot be deleted.")


class DiscussionAssignment(models.Model):
    class LatePolicy(models.TextChoices):
        PREVENT = "prevent", "Prevent late submissions"
        ALLOW = "allow", "Allow late submissions"
        MARK = "mark", "Allow and mark late submissions"

    discussion = models.ForeignKey(Discussion, on_delete=models.PROTECT, related_name="assignments")
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, related_name="discussion_assignments")
    discussion_date = models.DateField()
    visible_at = models.DateTimeField(null=True, blank=True)
    submissions_open_at = models.DateTimeField(null=True, blank=True)
    submissions_close_at = models.DateTimeField(null=True, blank=True)
    late_policy = models.CharField(max_length=10, choices=LatePolicy.choices, default=LatePolicy.PREVENT)
    replies_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["-discussion_date", "classroom__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["discussion", "classroom"],
                name="unique_discussion_assignment_per_class",
            ),
        ]

    def __str__(self):
        return f"{self.discussion} — {self.classroom} ({self.discussion_date})"

    def clean(self):
        super().clean()
        errors = {}
        if self.visible_at and self.submissions_open_at and self.submissions_open_at < self.visible_at:
            errors["submissions_open_at"] = "Submissions cannot open before the discussion is visible."
        if (
            self.submissions_open_at
            and self.submissions_close_at
            and self.submissions_close_at < self.submissions_open_at
        ):
            errors["submissions_close_at"] = "Submissions cannot close before they open."
        if errors:
            raise ValidationError(errors)


class Post(models.Model):
    assignment = models.ForeignKey(DiscussionAssignment, on_delete=models.PROTECT, related_name="posts")
    author = models.ForeignKey(User, on_delete=models.PROTECT, related_name="discussion_posts")
    parent_post = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="replies",
    )
    content = models.TextField()
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    edited_at = models.DateTimeField(null=True, blank=True)
    submission_was_late = models.BooleanField(default=False)
    removed_at = models.DateTimeField(null=True, blank=True)
    removed_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="moderated_posts",
    )
    moderation_note = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["assignment", "author"],
                condition=Q(parent_post__isnull=True),
                name="one_initial_post_per_student_assignment",
            ),
        ]

    def __str__(self):
        kind = "initial response" if self.parent_post_id is None else "reply"
        return f"{kind} by {self.author} for {self.assignment}"

    @property
    def is_removed(self):
        return self.removed_at is not None

    def clean(self):
        super().clean()
        errors = {}
        if self.author_id and self.author.role != User.Role.STUDENT:
            errors["author"] = "Only a student account can create a discussion post."
        if self.parent_post_id:
            if self.assignment_id and self.parent_post.assignment_id != self.assignment_id:
                errors["parent_post"] = "A reply must belong to the same discussion assignment as its parent."
            if self.parent_post.parent_post_id:
                errors["parent_post"] = "Replies can only be attached to an initial response."
        if not self.content.strip():
            errors["content"] = "A post cannot be empty or whitespace only."
        if errors:
            raise ValidationError(errors)


class PostVersion(models.Model):
    post = models.ForeignKey(Post, on_delete=models.PROTECT, related_name="versions")
    version_number = models.PositiveIntegerField()
    content = models.TextField()
    recorded_at = models.DateTimeField(default=timezone.now, editable=False)
    is_initial_submission = models.BooleanField(default=False)

    class Meta:
        ordering = ["post_id", "version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["post", "version_number"],
                name="unique_post_version_number",
            ),
            models.CheckConstraint(
                condition=Q(version_number__gte=1),
                name="post_version_number_at_least_one",
            ),
        ]

    def __str__(self):
        return f"{self.post} — version {self.version_number}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Post versions are append-only and cannot be edited.")
        if not self.content.strip():
            raise ValidationError({"content": "A post version cannot be empty or whitespace only."})
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Post versions are preserved and cannot be deleted.")

# Create your models here.
