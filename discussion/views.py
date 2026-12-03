import logging
from datetime import datetime, time
import csv

import msal
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Count, Exists, OuterRef, Prefetch, Q
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .decorators import student_required, teacher_required
from .forms import ClassroomCreateForm, DiscussionCreateForm, DiscussionEditForm, InitialResponseForm, JoinClassForm, PostContentForm
from .models import Classroom, Discussion, DiscussionAssignment, DiscussionVersion, Membership, Post, PostVersion, User, generate_join_code

logger = logging.getLogger(__name__)
AUTH_FLOW_SESSION_KEY = "microsoft_auth_flow"


def _microsoft_is_configured():
    return all((settings.MICROSOFT_CLIENT_ID, settings.MICROSOFT_CLIENT_SECRET,
                settings.MICROSOFT_TENANT_ID))


def _msal_app():
    return msal.ConfidentialClientApplication(
        client_id=settings.MICROSOFT_CLIENT_ID,
        client_credential=settings.MICROSOFT_CLIENT_SECRET,
        authority=f"https://login.microsoftonline.com/{settings.MICROSOFT_TENANT_ID}",
    )


@require_GET
def home(request):
    context = {}
    if request.user.is_authenticated:
        if request.user.role == User.Role.TEACHER:
            context["classrooms"] = Classroom.objects.filter(owner=request.user)
            today = timezone.localdate()
            assignment_base = DiscussionAssignment.objects.filter(
                discussion__created_by=request.user
            ).select_related("discussion", "classroom").annotate(
                responded_count=Count(
                    "posts", filter=Q(posts__parent_post__isnull=True), distinct=True
                ),
                total_post_count=Count("posts", distinct=True),
                student_count=Count(
                    "classroom__memberships",
                    filter=Q(classroom__memberships__is_active=True),
                    distinct=True,
                ),
            )
            current_past = assignment_base.filter(
                discussion_date__lte=today,
                discussion__status__in=[Discussion.Status.SCHEDULED, Discussion.Status.ACTIVE, Discussion.Status.CLOSED],
            ).order_by("-discussion_date", "-pk")
            upcoming = assignment_base.filter(
                discussion_date__gt=today,
                discussion__status__in=[Discussion.Status.SCHEDULED, Discussion.Status.ACTIVE],
            ).order_by("discussion_date", "pk")
            drafts = Discussion.objects.filter(
                created_by=request.user, status=Discussion.Status.DRAFT
            ).order_by("-updated_at")
            context["current_past_page"] = Paginator(current_past, 10).get_page(
                request.GET.get("current_page")
            )
            context["upcoming_page"] = Paginator(upcoming, 10).get_page(
                request.GET.get("upcoming_page")
            )
            context["drafts_page"] = Paginator(drafts, 10).get_page(
                request.GET.get("drafts_page")
            )
        elif request.user.role == User.Role.STUDENT:
            context["memberships"] = Membership.objects.filter(
                student=request.user, is_active=True, classroom__is_active=True
            ).select_related("classroom", "classroom__owner")
            own_initial_posts = Post.objects.filter(
                assignment_id=OuterRef("pk"), author=request.user, parent_post__isnull=True
            )
            now = timezone.now()
            context["student_assignments"] = DiscussionAssignment.objects.filter(
                classroom__memberships__student=request.user,
                classroom__memberships__is_active=True,
                classroom__is_active=True,
                discussion__status__in=[Discussion.Status.SCHEDULED, Discussion.Status.ACTIVE, Discussion.Status.CLOSED],
            ).filter(Q(visible_at__isnull=True) | Q(visible_at__lte=now)).annotate(
                has_responded=Exists(own_initial_posts)
            ).select_related("discussion", "classroom").order_by("-discussion_date", "classroom__name")
    return render(request, "discussion/home.html", context)


@teacher_required
@require_http_methods(["GET", "POST"])
def create_class(request):
    if request.method == "POST":
        form = ClassroomCreateForm(request.POST)
        if form.is_valid():
            classroom = form.save(commit=False)
            classroom.owner = request.user
            classroom.save()
            messages.success(request, f"Class created. Share join code {classroom.join_code} with your students.")
            return redirect("home")
    else:
        form = ClassroomCreateForm()
    return render(request, "discussion/create_class.html", {"form": form})


@teacher_required
@require_http_methods(["GET", "POST"])
def manage_class(request, classroom_id):
    # Always scope the lookup to the signed-in teacher to prevent ID guessing.
    classroom = get_object_or_404(Classroom, pk=classroom_id, owner=request.user)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "deactivate":
            classroom.is_active = False
            classroom.save(update_fields=["is_active"])
            messages.success(request, f"{classroom.name} was deactivated. Its history and roster are preserved.")
        elif action == "rotate_code":
            new_code = generate_join_code()
            while Classroom.objects.filter(join_code=new_code).exclude(pk=classroom.pk).exists():
                new_code = generate_join_code()
            classroom.join_code = new_code
            classroom.save(update_fields=["join_code"])
            messages.success(request, f"A new join code was generated for {classroom.name}.")
        elif action == "remove_student":
            membership = get_object_or_404(
                Membership,
                pk=request.POST.get("membership_id"),
                classroom=classroom,
                is_active=True,
            )
            membership.is_active = False
            membership.save(update_fields=["is_active"])
            messages.success(request, f"{membership.student} was removed from {classroom.name}.")
        else:
            messages.error(request, "Choose a valid class management action.")
        return redirect("manage_class", classroom_id=classroom.pk)

    memberships = classroom.memberships.filter(is_active=True).select_related("student")
    return render(request, "discussion/manage_class.html", {
        "classroom": classroom,
        "memberships": memberships,
        "can_delete": not classroom.memberships.exists() and not classroom.discussion_assignments.exists(),
    })


@teacher_required
@require_http_methods(["GET", "POST"])
def delete_class(request, classroom_id):
    classroom = get_object_or_404(Classroom, pk=classroom_id, owner=request.user)
    if request.method == "GET":
        if classroom.memberships.exists() or classroom.discussion_assignments.exists():
            messages.error(request, "Only empty classes can be permanently deleted. This class has roster or discussion history; deactivate it instead.")
            return redirect("manage_class", classroom_id=classroom.pk)
        return render(request, "discussion/delete_class_confirm.html", {"classroom": classroom})

    try:
        with transaction.atomic():
            classroom = get_object_or_404(
                Classroom.objects.select_for_update(), pk=classroom_id, owner=request.user
            )
            if classroom.memberships.exists() or classroom.discussion_assignments.exists():
                messages.error(request, "This class now has roster or discussion history, so it was not deleted. You can deactivate it instead.")
                return redirect("manage_class", classroom_id=classroom.pk)
            classroom_name = classroom.name
            classroom.delete()
    except ProtectedError:
        messages.error(request, "This class has linked history and could not be deleted. Deactivate it instead.")
        return redirect("manage_class", classroom_id=classroom_id)

    messages.success(request, f"{classroom_name} was deleted.")
    return redirect("home")


@student_required
@require_http_methods(["GET", "POST"])
def join_class(request):
    if request.method == "POST":
        form = JoinClassForm(request.POST)
        if form.is_valid():
            classroom = Classroom.objects.filter(
                join_code=form.cleaned_data["join_code"], is_active=True
            ).first()
            if classroom is None:
                form.add_error("join_code", "No active class matches that code.")
            else:
                with transaction.atomic():
                    membership, created = Membership.objects.get_or_create(
                        classroom=classroom,
                        student=request.user,
                        defaults={"is_active": True},
                    )
                    if not created and not membership.is_active:
                        membership.is_active = True
                        membership.joined_at = timezone.now()
                        membership.save(update_fields=["is_active", "joined_at"])
                messages.success(request, f"You joined {classroom.name}.")
                return redirect("home")
    else:
        form = JoinClassForm()
    return render(request, "discussion/join_class.html", {"form": form})


def _submission_status(assignment, now):
    """Return whether a first response is allowed and whether it is marked late."""
    if assignment.discussion.status == Discussion.Status.CLOSED:
        return False, False, "This discussion is closed."
    if assignment.submissions_open_at and now < assignment.submissions_open_at:
        return False, False, "Submissions have not opened yet."
    close_time = assignment.submissions_close_at
    if close_time and now > close_time:
        if assignment.late_policy == DiscussionAssignment.LatePolicy.PREVENT:
            return False, False, "The submission deadline has passed."
        return True, assignment.late_policy == DiscussionAssignment.LatePolicy.MARK, ""
    return True, False, ""


def _get_student_assignment(request, assignment_id, now):
    assignment = get_object_or_404(
        DiscussionAssignment.objects.select_related("discussion", "classroom", "classroom__owner"),
        pk=assignment_id,
        classroom__memberships__student=request.user,
        classroom__memberships__is_active=True,
        classroom__is_active=True,
        discussion__status__in=[Discussion.Status.SCHEDULED, Discussion.Status.ACTIVE, Discussion.Status.CLOSED],
    )
    if assignment.visible_at and now < assignment.visible_at:
        raise Http404
    return assignment


def _send_reply_notification(recipient, discussion_title, discussion_url):
    """Send a short notification without including the reply text."""
    try:
        send_mail(
            subject=f"New reply in {discussion_title}",
            message=(
                f"A student replied to your response in {discussion_title}.\n\n"
                f"View the discussion: {discussion_url}"
            ),
            from_email=None,
            recipient_list=[recipient],
            fail_silently=False,
        )
    except Exception:
        # A mail outage should not undo the student's saved reply.
        logger.exception("Could not send a reply notification to %s", recipient)


@student_required
@require_http_methods(["GET", "POST"])
def student_discussion(request, assignment_id):
    now = timezone.now()
    assignment = _get_student_assignment(request, assignment_id, now)

    own_post = Post.objects.filter(
        assignment=assignment, author=request.user, parent_post__isnull=True
    ).first()
    can_submit, is_late, blocked_reason = _submission_status(assignment, now)

    if request.method == "POST":
        if own_post:
            messages.error(request, "Your initial response is already saved.")
            return redirect("student_discussion", assignment_id=assignment.pk)
        if not can_submit:
            messages.error(request, blocked_reason)
            return redirect("student_discussion", assignment_id=assignment.pk)
        form = InitialResponseForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    post = Post.objects.create(
                        assignment=assignment,
                        author=request.user,
                        content=form.cleaned_data["content"],
                        submission_was_late=is_late,
                    )
                    PostVersion.objects.create(
                        post=post,
                        version_number=1,
                        content=post.content,
                        is_initial_submission=True,
                    )
            except IntegrityError:
                # The unique database constraint also protects against two rapid submissions.
                messages.info(request, "Your response was already saved.")
            else:
                messages.success(request, "Your response was submitted.")
            return redirect("student_discussion", assignment_id=assignment.pk)
    else:
        form = InitialResponseForm()

    # Classmate responses are withheld until this student's own initial post exists.
    classmate_posts = None
    if own_post:
        classmate_posts = Post.objects.filter(
            assignment=assignment,
            parent_post__isnull=True,
            removed_at__isnull=True,
        ).exclude(author=request.user).select_related("author").prefetch_related(
            Prefetch("replies", queryset=Post.objects.filter(removed_at__isnull=True).select_related("author"))
        )

    can_edit, _, edit_reason = _submission_status(assignment, now)
    can_reply = bool(own_post and assignment.replies_enabled and can_edit)

    return render(request, "discussion/student_discussion.html", {
        "assignment": assignment,
        "own_post": own_post,
        "classmate_posts": classmate_posts,
        "can_submit": can_submit,
        "can_edit": can_edit,
        "edit_reason": edit_reason,
        "can_reply": can_reply,
        "is_late": is_late,
        "blocked_reason": blocked_reason,
        "form": form,
        "prompt_was_edited": assignment.discussion.versions.count() > 1,
    })


@student_required
@require_POST
def reply_to_post(request, assignment_id, parent_post_id):
    now = timezone.now()
    assignment = _get_student_assignment(request, assignment_id, now)
    if not assignment.replies_enabled:
        messages.error(request, "Replies are disabled for this discussion.")
        return redirect("student_discussion", assignment_id=assignment.pk)

    has_initial = Post.objects.filter(
        assignment=assignment, author=request.user, parent_post__isnull=True
    ).exists()
    if not has_initial:
        messages.error(request, "Submit your own initial response before replying.")
        return redirect("student_discussion", assignment_id=assignment.pk)

    can_submit, is_late, blocked_reason = _submission_status(assignment, now)
    if not can_submit:
        messages.error(request, blocked_reason)
        return redirect("student_discussion", assignment_id=assignment.pk)

    parent = get_object_or_404(
        Post.objects.select_related("author"),
        pk=parent_post_id,
        assignment=assignment,
        parent_post__isnull=True,
        removed_at__isnull=True,
    )
    if parent.author_id == request.user.id:
        raise Http404

    form = PostContentForm(request.POST)
    if form.is_valid():
        with transaction.atomic():
            reply = Post.objects.create(
                assignment=assignment,
                author=request.user,
                parent_post=parent,
                content=form.cleaned_data["content"],
                submission_was_late=is_late,
            )
            PostVersion.objects.create(
                post=reply,
                version_number=1,
                content=reply.content,
                is_initial_submission=True,
            )
            discussion_url = request.build_absolute_uri(
                reverse("student_discussion", args=[assignment.pk])
            )
            transaction.on_commit(lambda: _send_reply_notification(
                parent.author.email,
                assignment.discussion.title,
                discussion_url,
            ))
        messages.success(request, "Your reply was posted.")
    else:
        messages.error(request, "Write a reply before submitting it.")
    return redirect("student_discussion", assignment_id=assignment.pk)


@student_required
@require_http_methods(["GET", "POST"])
def edit_post(request, assignment_id, post_id):
    now = timezone.now()
    assignment = _get_student_assignment(request, assignment_id, now)
    post = get_object_or_404(
        Post.objects.select_related("parent_post"),
        pk=post_id,
        assignment=assignment,
        author=request.user,
        removed_at__isnull=True,
    )
    can_edit, _, blocked_reason = _submission_status(assignment, now)
    if not can_edit:
        messages.error(request, blocked_reason)
        return redirect("student_discussion", assignment_id=assignment.pk)

    if request.method == "POST":
        form = PostContentForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                post = Post.objects.select_for_update().get(
                    pk=post.pk,
                    assignment=assignment,
                    author=request.user,
                    removed_at__isnull=True,
                )
                last_version = post.versions.order_by("-version_number").values_list(
                    "version_number", flat=True
                ).first()
                if last_version is None:
                    PostVersion.objects.create(
                        post=post,
                        version_number=1,
                        content=post.content,
                        is_initial_submission=True,
                    )
                    last_version = 1
                post.content = form.cleaned_data["content"]
                post.edited_at = now
                post.save(update_fields=["content", "edited_at"])
                PostVersion.objects.create(
                    post=post,
                    version_number=last_version + 1,
                    content=post.content,
                    is_initial_submission=False,
                )
            messages.success(request, "Your edit was saved. The previous version is preserved.")
            return redirect("student_discussion", assignment_id=assignment.pk)
    else:
        form = PostContentForm(initial={"content": post.content})

    return render(request, "discussion/edit_post.html", {
        "assignment": assignment,
        "post": post,
        "form": form,
    })


@student_required
@require_GET
def post_history(request, assignment_id, post_id):
    now = timezone.now()
    assignment = _get_student_assignment(request, assignment_id, now)
    post = get_object_or_404(
        Post,
        pk=post_id,
        assignment=assignment,
        author=request.user,
        removed_at__isnull=True,
    )
    versions = post.versions.all()
    return render(request, "discussion/post_history.html", {
        "assignment": assignment,
        "post": post,
        "versions": versions,
    })


def _get_teacher_assignment(request, assignment_id):
    return get_object_or_404(
        DiscussionAssignment.objects.select_related("discussion", "classroom"),
        pk=assignment_id,
        discussion__created_by=request.user,
        classroom__owner=request.user,
    )


@teacher_required
@require_GET
def teacher_discussion(request, assignment_id):
    assignment = _get_teacher_assignment(request, assignment_id)
    initial_posts = Post.objects.filter(
        assignment=assignment, parent_post__isnull=True
    ).select_related("author", "removed_by").prefetch_related(
        "versions", Prefetch("replies", queryset=Post.objects.filter(assignment=assignment).select_related("author", "removed_by").prefetch_related("versions"))
    )
    memberships = Membership.objects.filter(classroom=assignment.classroom).filter(
        Q(is_active=True) | Q(
            student__discussion_posts__assignment=assignment,
            student__discussion_posts__parent_post__isnull=True,
        )
    ).select_related("student").distinct()
    responded_ids = set(initial_posts.values_list("author_id", flat=True))
    return render(request, "discussion/teacher_discussion.html", {
        "assignment": assignment,
        "initial_posts": initial_posts,
        "memberships": memberships,
        "responded_ids": responded_ids,
        "responder_count": len(responded_ids),
        "prompt_versions": assignment.discussion.versions.all(),
    })


@teacher_required
@require_http_methods(["GET", "POST"])
def edit_discussion(request, discussion_id):
    discussion = get_object_or_404(Discussion, pk=discussion_id, created_by=request.user)
    is_draft = discussion.status == Discussion.Status.DRAFT
    if request.method == "POST":
        if is_draft:
            form = DiscussionCreateForm(request.POST, teacher=request.user, instance=discussion)
        else:
            form = DiscussionEditForm(request.POST, instance=discussion)
        if form.is_valid():
            with transaction.atomic():
                current = Discussion.objects.select_for_update().get(
                    pk=discussion.pk, created_by=request.user
                )
                changed = current.title != form.cleaned_data["title"] or current.content != form.cleaned_data["content"]
                if changed:
                    current.title = form.cleaned_data["title"]
                    current.content = form.cleaned_data["content"]
                update_fields = ["updated_at"]
                if changed:
                    update_fields.extend(["title", "content"])
                if is_draft:
                    current.status = form.cleaned_data["class_mode"]
                    update_fields.append("status")
                current.save(update_fields=update_fields)
                if changed:
                    last_version = current.versions.order_by("-version_number").values_list(
                        "version_number", flat=True
                    ).first() or 0
                    DiscussionVersion.objects.create(
                        discussion=current,
                        version_number=last_version + 1,
                        title=current.title,
                        content=current.content,
                    )
                if is_draft and current.status == Discussion.Status.SCHEDULED:
                    _create_assignments_from_form(current, form)
            messages.success(request, "Discussion saved. Its earlier prompt versions are preserved.")
            return redirect("home")
    else:
        if is_draft:
            form = DiscussionCreateForm(
                teacher=request.user,
                instance=discussion,
                initial={"class_mode": Discussion.Status.DRAFT},
            )
        else:
            form = DiscussionEditForm(instance=discussion)
    return render(request, "discussion/edit_discussion.html", {
        "discussion": discussion,
        "form": form,
        "is_draft": is_draft,
        "version_count": discussion.versions.count(),
    })


@teacher_required
@require_http_methods(["GET", "POST"])
def delete_draft_discussion(request, discussion_id):
    discussion = get_object_or_404(Discussion, pk=discussion_id, created_by=request.user)
    if request.method == "GET":
        if discussion.status != Discussion.Status.DRAFT or discussion.assignments.exists():
            messages.error(request, "Only unassigned draft discussions can be permanently deleted.")
            return redirect("home")
        return render(request, "discussion/delete_discussion_confirm.html", {"discussion": discussion})

    try:
        with transaction.atomic():
            discussion = get_object_or_404(
                Discussion.objects.select_for_update(), pk=discussion_id, created_by=request.user
            )
            if discussion.status != Discussion.Status.DRAFT or discussion.assignments.exists():
                messages.error(request, "This discussion is no longer an unassigned draft, so it was not deleted.")
                return redirect("home")
            discussion_title = discussion.title
            discussion.delete()
    except ProtectedError:
        messages.error(request, "This discussion has linked history and could not be deleted.")
        return redirect("home")

    messages.success(request, f"Draft discussion ‘{discussion_title}’ and its prompt versions were deleted.")
    return redirect("home")


@teacher_required
@require_POST
def set_discussion_status(request, discussion_id):
    discussion = get_object_or_404(Discussion, pk=discussion_id, created_by=request.user)
    new_status = request.POST.get("status")
    valid_statuses = {Discussion.Status.ACTIVE, Discussion.Status.CLOSED}
    if new_status not in valid_statuses:
        messages.error(request, "Choose a valid discussion status.")
    elif new_status == Discussion.Status.ACTIVE and not discussion.assignments.exists():
        messages.error(request, "Assign this discussion to a class before activating it.")
    elif discussion.status == new_status:
        messages.info(request, f"This discussion is already {discussion.get_status_display().lower()}.")
    else:
        discussion.status = new_status
        discussion.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Discussion is now {discussion.get_status_display().lower()}.")
    return redirect("home")


@teacher_required
@require_POST
def moderate_post(request, assignment_id, post_id):
    assignment = _get_teacher_assignment(request, assignment_id)
    post = get_object_or_404(Post, pk=post_id, assignment=assignment)
    action = request.POST.get("action")
    if action == "hide" and post.removed_at is None:
        post.removed_at = timezone.now()
        post.removed_by = request.user
        post.moderation_note = request.POST.get("moderation_note", "").strip()[:500]
        post.save(update_fields=["removed_at", "removed_by", "moderation_note"])
        messages.success(request, "The post was hidden. Its content and history are preserved for teachers.")
    elif action == "restore" and post.removed_at is not None:
        post.removed_at = None
        post.removed_by = None
        post.moderation_note = ""
        post.save(update_fields=["removed_at", "removed_by", "moderation_note"])
        messages.success(request, "The post is visible to students again.")
    else:
        messages.error(request, "That moderation action is not available.")
    return redirect("teacher_discussion", assignment_id=assignment.pk)


@teacher_required
@require_GET
def teacher_post_history(request, assignment_id, post_id):
    assignment = _get_teacher_assignment(request, assignment_id)
    post = get_object_or_404(Post, pk=post_id, assignment=assignment)
    return render(request, "discussion/teacher_post_history.html", {
        "assignment": assignment,
        "post": post,
        "versions": post.versions.all(),
    })


@teacher_required
@require_GET
def participation_csv(request, assignment_id):
    assignment = _get_teacher_assignment(request, assignment_id)
    memberships = Membership.objects.filter(classroom=assignment.classroom).filter(
        Q(is_active=True) | Q(
            student__discussion_posts__assignment=assignment,
            student__discussion_posts__parent_post__isnull=True,
        )
    ).select_related("student").distinct()
    initial_by_student = {
        post.author_id: post
        for post in Post.objects.filter(assignment=assignment, parent_post__isnull=True)
    }
    reply_counts = {
        row["author_id"]: row["count"]
        for row in Post.objects.filter(assignment=assignment, parent_post__isnull=False)
        .values("author_id").annotate(count=Count("id"))
    }
    version_counts = {
        row["post__author_id"]: row["count"]
        for row in PostVersion.objects.filter(
            post__assignment=assignment,
            post__parent_post__isnull=True,
        ).values("post__author_id").annotate(count=Count("id"))
    }

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="discussion-{assignment.pk}-participation.csv"'
    writer = csv.writer(response)
    writer.writerow(["Student", "Responded", "Response length", "Submitted", "Late", "Replies", "Response versions"])
    for membership in memberships:
        student = membership.student
        post = initial_by_student.get(student.pk)
        writer.writerow([
            student.get_full_name() or student.email,
            "Yes" if post else "No",
            len(post.content) if post else "",
            timezone.localtime(post.created_at).isoformat() if post else "",
            "Yes" if post and post.submission_was_late else ("No" if post else ""),
            reply_counts.get(student.pk, 0),
            version_counts.get(student.pk, 0),
        ])
    return response


@teacher_required
@require_http_methods(["GET", "POST"])
def create_discussion(request):
    if request.method == "POST":
        form = DiscussionCreateForm(request.POST, teacher=request.user)
        if form.is_valid():
            discussion = _create_discussion_from_form(form, request.user)
            messages.success(request, f"Discussion saved as {discussion.get_status_display().lower()}.")
            return redirect("home")
    else:
        form = DiscussionCreateForm(teacher=request.user)
    return render(request, "discussion/create_discussion.html", {"form": form})


def _create_discussion_from_form(form, teacher):
    with transaction.atomic():
        discussion = form.save(commit=False)
        discussion.created_by = teacher
        discussion.status = form.cleaned_data["class_mode"]
        discussion.save()
        DiscussionVersion.objects.create(
            discussion=discussion,
            version_number=1,
            title=discussion.title,
            content=discussion.content,
        )
        if discussion.status == Discussion.Status.SCHEDULED:
            _create_assignments_from_form(discussion, form)
    return discussion


def _create_assignments_from_form(discussion, form):
    visible_at = form.cleaned_data["visible_at"] or timezone.make_aware(
        datetime.combine(form.cleaned_data["discussion_date"], time.min)
    )
    submissions_open_at = form.cleaned_data["submissions_open_at"] or visible_at
    for classroom in form.cleaned_data["classrooms"]:
        assignment = DiscussionAssignment(
            discussion=discussion,
            classroom=classroom,
            discussion_date=form.cleaned_data["discussion_date"],
            visible_at=visible_at,
            submissions_open_at=submissions_open_at,
            submissions_close_at=form.cleaned_data["submissions_close_at"],
            late_policy=form.cleaned_data["late_policy"],
            replies_enabled=form.cleaned_data["replies_enabled"],
        )
        assignment.full_clean()
        assignment.save()


@teacher_required
@require_http_methods(["GET", "POST"])
def duplicate_discussion(request, discussion_id):
    source = get_object_or_404(Discussion, pk=discussion_id, created_by=request.user)
    initial = {
        "title": f"{source.title[:193]} (copy)",
        "content": source.content,
        "class_mode": Discussion.Status.DRAFT,
    }
    if request.method == "POST":
        form = DiscussionCreateForm(request.POST, teacher=request.user)
        if form.is_valid():
            discussion = _create_discussion_from_form(form, request.user)
            messages.success(request, f"Copy created as {discussion.get_status_display().lower()}.")
            return redirect("home")
    else:
        form = DiscussionCreateForm(teacher=request.user, initial=initial)
    return render(request, "discussion/create_discussion.html", {
        "form": form,
        "page_title": "Duplicate discussion",
    })


@require_GET
def microsoft_login(request):
    if not _microsoft_is_configured():
        return render(request, "discussion/home.html", {
            "setup_message": "Microsoft sign-in is not configured yet. Add the Entra app settings to this computer first."
        }, status=503)

    flow = _msal_app().initiate_auth_code_flow(
        # MSAL adds the reserved OIDC scopes (openid, profile, offline_access)
        # itself; pass only the optional email scope here.
        scopes=["email"],
        redirect_uri=settings.MICROSOFT_REDIRECT_URI,
    )
    if "error" in flow:
        logger.error("Could not start Microsoft sign-in: %s", flow.get("error"))
        messages.error(request, "Microsoft sign-in could not start. Check the app registration settings.")
        return redirect("home")

    request.session[AUTH_FLOW_SESSION_KEY] = flow
    return redirect(flow["auth_uri"])


@require_GET
def microsoft_callback(request):
    flow = request.session.pop(AUTH_FLOW_SESSION_KEY, None)
    if not flow or not _microsoft_is_configured():
        return HttpResponseBadRequest("Sign-in session expired. Please try signing in again.")

    try:
        result = _msal_app().acquire_token_by_auth_code_flow(flow, request.GET.dict())
    except (ValueError, msal.exceptions.MsalError):
        logger.exception("Microsoft sign-in response could not be validated")
        messages.error(request, "Microsoft sign-in could not be verified. Please try again.")
        return redirect("home")

    claims = result.get("id_token_claims", {})
    microsoft_id = claims.get("oid")
    email = (claims.get("preferred_username") or claims.get("email") or "").strip().lower()
    if result.get("error") or not microsoft_id or not email:
        logger.warning("Microsoft sign-in did not include the required account claims")
        messages.error(request, "Microsoft did not return the school account details this app needs.")
        return redirect("home")

    user = User.objects.filter(microsoft_user_id=microsoft_id).first()
    if user is None:
        user = User.objects.filter(email__iexact=email).first()
        if user is not None and user.microsoft_user_id:
            messages.error(request, "That email is already connected to a different Microsoft account.")
            return redirect("home")

    name = (claims.get("name") or "").strip()
    first_name, _, last_name = name.partition(" ")
    if user is None:
        user = User.objects.create_user(
            email=email,
            microsoft_user_id=microsoft_id,
            first_name=first_name,
            last_name=last_name,
        )
    else:
        user.microsoft_user_id = microsoft_id
        if name:
            user.first_name = first_name
            user.last_name = last_name
        user.save(update_fields=["microsoft_user_id", "first_name", "last_name"])

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return redirect("home")


@require_GET
def user_logout(request):
    logout(request)
    return redirect("home")
