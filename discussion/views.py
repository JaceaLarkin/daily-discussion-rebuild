import logging

import msal
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from .decorators import student_required, teacher_required
from .forms import ClassroomCreateForm, DiscussionCreateForm, JoinClassForm
from .models import Classroom, Discussion, DiscussionAssignment, DiscussionVersion, Membership, User, generate_join_code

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
            context["discussions"] = Discussion.objects.filter(created_by=request.user).prefetch_related(
                "assignments__classroom"
            )
        elif request.user.role == User.Role.STUDENT:
            context["memberships"] = Membership.objects.filter(
                student=request.user, is_active=True, classroom__is_active=True
            ).select_related("classroom", "classroom__owner")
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
    })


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


@teacher_required
@require_http_methods(["GET", "POST"])
def create_discussion(request):
    if request.method == "POST":
        form = DiscussionCreateForm(request.POST, teacher=request.user)
        if form.is_valid():
            with transaction.atomic():
                discussion = form.save(commit=False)
                discussion.created_by = request.user
                discussion.status = form.cleaned_data["class_mode"]
                discussion.save()
                DiscussionVersion.objects.create(
                    discussion=discussion,
                    version_number=1,
                    title=discussion.title,
                    content=discussion.content,
                )
                if discussion.status == Discussion.Status.SCHEDULED:
                    for classroom in form.cleaned_data["classrooms"]:
                        assignment = DiscussionAssignment(
                            discussion=discussion,
                            classroom=classroom,
                            discussion_date=form.cleaned_data["discussion_date"],
                            visible_at=form.cleaned_data["visible_at"],
                            submissions_open_at=form.cleaned_data["submissions_open_at"],
                            submissions_close_at=form.cleaned_data["submissions_close_at"],
                            late_policy=form.cleaned_data["late_policy"],
                            replies_enabled=form.cleaned_data["replies_enabled"],
                        )
                        assignment.full_clean()
                        assignment.save()
            messages.success(request, f"Discussion saved as {discussion.get_status_display().lower()}.")
            return redirect("home")
    else:
        form = DiscussionCreateForm(teacher=request.user)
    return render(request, "discussion/create_discussion.html", {"form": form})


@require_GET
def microsoft_login(request):
    if not _microsoft_is_configured():
        return render(request, "discussion/home.html", {
            "setup_message": "Microsoft sign-in is not configured yet. Add the Entra app settings to this computer first."
        }, status=503)

    flow = _msal_app().initiate_auth_code_flow(
        scopes=["openid", "profile", "email"],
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
