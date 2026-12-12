from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404

from .models import WorkspaceMembership


def workspace_access(roles=None):
    """
    Guard for any view under /w/<slug>/.
    - Not logged in      -> login page
    - Not a member       -> 404 (we don't reveal the workspace exists)
    - Member, wrong role -> 403 (only if `roles` is given)
    On success the view can use request.workspace and request.membership.
    """
    def decorator(view):
        @wraps(view)
        def wrapper(request, slug, *args, **kwargs):
            try:
                membership = WorkspaceMembership.objects.select_related(
                    "workspace"
                ).get(workspace__slug=slug, user=request.user)
            except WorkspaceMembership.DoesNotExist:
                raise Http404

            if roles and membership.role not in roles:
                raise PermissionDenied

            request.workspace = membership.workspace
            request.membership = membership
            return view(request, *args, **kwargs)

        return login_required(wrapper)

    return decorator