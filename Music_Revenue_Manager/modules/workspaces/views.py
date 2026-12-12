from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .decorators import workspace_access
from .forms import ROLE_DESCRIPTIONS, InviteForm, WorkspaceForm
from .models import Invitation, WorkspaceMembership
from .services import (
    InvitationError,
    accept_invitation,
    create_workspace,
    decline_invitation,
    invitable_roles,
    invite_member,
    pending_invitations_for,
    revoke_invitation,
    send_invitation_email,
    rename_workspace,
)
from django.db.models import Sum


Role = WorkspaceMembership.Role

# Create your views here.

@login_required
@never_cache
def workspace_list(request):
    memberships = (
        request.user.workspace_memberships
        .select_related("workspace")
        .order_by("workspace__name")
    )
    return render(request, "workspaces/workspace_list.html", {
        "memberships": memberships,
        "invitations": pending_invitations_for(request.user),
    })


@login_required
def workspace_create(request):
    form = WorkspaceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        workspace = create_workspace(user=request.user, name=form.cleaned_data["name"])
        return redirect("workspace_dashboard", slug=workspace.slug)
    return render(request, "workspaces/workspace_form.html", {"form": form})


@workspace_access()
@never_cache
def workspace_dashboard(request):
    ws = request.workspace
    return render(request, "workspaces/dashboard.html", {
        "workspace": ws,
        "membership": request.membership,
        "artist_count": ws.artists.count(),
        "release_count": ws.releases.count(),
        "member_count": ws.memberships.count(),
        "pending_count": ws.invitations.filter(
            status=Invitation.Status.PENDING, expires_at__gt=timezone.now()
        ).count(),
        "recent_artists": ws.artists.order_by("-created_at")[:5],
        "total_expenses": ws.expenses.aggregate(t=Sum("amount"))["t"] or 0,
    })

@workspace_access(roles=[Role.OWNER])
def workspace_edit(request):
    form = WorkspaceForm(request.POST or None, initial={"name": request.workspace.name})
    if request.method == "POST" and form.is_valid():
        rename_workspace(workspace=request.workspace, name=form.cleaned_data["name"])
        messages.success(request, "Workspace updated.")
        return redirect("workspace_dashboard", slug=request.workspace.slug)
    return render(request, "workspaces/workspace_edit.html", {
        "workspace": request.workspace, "form": form,
    })

@workspace_access(roles=[Role.OWNER])
@never_cache
def members(request):
    allowed = invitable_roles(request.membership)

    if request.method == "POST":
        form = InviteForm(request.POST, allowed_roles=allowed)
        if form.is_valid():
            try:
                invitation = invite_member(
                    membership=request.membership,
                    email=form.cleaned_data["email"],
                    role=form.cleaned_data["role"],
                )
            except InvitationError as e:
                form.add_error(None, str(e))
            else:
                try:
                    send_invitation_email(invitation=invitation, request=request)
                    messages.success(request, f"Invitation sent to {invitation.email}.")
                except Exception:
                    messages.warning(
                        request,
                        "Invitation created, but the email could not be sent. "
                        "The user can still accept it after logging in.",
                    )
                return redirect("workspace_members", slug=request.workspace.slug)
    else:
        form = InviteForm(allowed_roles=allowed)

    role_help = [
    {"value": v, "label": l, **ROLE_DESCRIPTIONS[v]}
    for v, l in form.fields["role"].choices if v in ROLE_DESCRIPTIONS
]

    return render(request, "workspaces/members.html", {
        "workspace": request.workspace,
        "form": form,
        "allowed_roles": allowed,
        "member_list": request.workspace.memberships.select_related("user").order_by("joined_at"),
        "pending": request.workspace.invitations.filter(
            status=Invitation.Status.PENDING, expires_at__gt=timezone.now()
        ),
        "role_descriptions": ROLE_DESCRIPTIONS,
        "role_help": role_help,
        "role_desc_map": {r["value"]: r["summary"] for r in role_help},
    })

@require_POST
@workspace_access(roles=[Role.OWNER])
def invitation_revoke(request, pk):
    # Looked up inside THIS workspace only, so other workspaces' invitations are a 404
    invitation = get_object_or_404(Invitation, pk=pk, workspace=request.workspace)
    try:
        revoke_invitation(membership=request.membership, invitation=invitation)
        messages.success(request, "Invitation revoked.")
    except InvitationError as e:
        messages.error(request, str(e))
    return redirect("workspace_members", slug=request.workspace.slug)


@login_required
@require_POST
def invitation_accept(request, pk):
    # Only the user's own pending invitations are even visible here
    invitation = get_object_or_404(pending_invitations_for(request.user), pk=pk)
    try:
        membership = accept_invitation(invitation=invitation, user=request.user)
    except InvitationError as e:
        messages.error(request, str(e))
        return redirect("workspace_list")
    messages.success(request, f"You joined {membership.workspace.name}.")
    return redirect("workspace_dashboard", slug=membership.workspace.slug)


@login_required
@require_POST
def invitation_decline(request, pk):
    invitation = get_object_or_404(pending_invitations_for(request.user), pk=pk)
    try:
        decline_invitation(invitation=invitation, user=request.user)
        messages.info(request, "Invitation declined.")
    except InvitationError as e:
        messages.error(request, str(e))
    return redirect("workspace_list")