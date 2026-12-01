from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden

from .models import User


def role_required(role):
    """Require a signed-in user with the requested server-stored role."""
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.user.role != role:
                return HttpResponseForbidden("Your account does not have permission to use this page.")
            return view(request, *args, **kwargs)
        return wrapped
    return decorator


teacher_required = role_required(User.Role.TEACHER)
student_required = role_required(User.Role.STUDENT)
