from django.db import transaction
from django.utils.text import slugify

from .models import Workspace, WorkspaceMembership
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from .models import Invitation, Workspace, WorkspaceMembership

from django.core.mail import send_mail
from django.urls import reverse

from django.utils.text import slugify


def _unique_slug(name, exclude_pk=None):
    base = slugify(name) or "workspace"
    slug, n = base, 2
    qs = Workspace.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=slug).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug

@transaction.atomic
def create_workspace(*, user, name: str) -> Workspace:
    """Create a workspace; its creator automatically becomes the Owner."""
    workspace = Workspace.objects.create(
        name=name.strip(),
        slug=_unique_slug(name),
        created_by=user,
    )
    WorkspaceMembership.objects.create(
        workspace=workspace,
        user=user,
        role=WorkspaceMembership.Role.OWNER,
    )
    return workspace

Role = WorkspaceMembership.Role

# Who may invite which roles. The Owner role can never be invited.
INVITABLE_ROLES = {
    Role.OWNER: {Role.MANAGER, Role.ACCOUNTANT},
}


class InvitationError(Exception):
    """A rule was broken; the message is safe to show to the user."""


def invitable_roles(membership) -> set:
    return INVITABLE_ROLES.get(membership.role, set())


@transaction.atomic
def invite_member(*, membership, email: str, role: str) -> Invitation:
    """`membership` is the inviter's membership in the target workspace."""
    workspace = membership.workspace
    email = email.strip().lower()

    if role not in invitable_roles(membership):
        raise InvitationError("You can't invite someone with that role.")

    if WorkspaceMembership.objects.filter(
        workspace=workspace, user__email__iexact=email
    ).exists():
        raise InvitationError("That person is already a member.")

    # Retire stale pending invitations so a fresh one can be sent
    Invitation.objects.filter(
        workspace=workspace,
        email=email,
        status=Invitation.Status.PENDING,
        expires_at__lte=timezone.now(),
    ).update(status=Invitation.Status.EXPIRED)

    if Invitation.objects.filter(
        workspace=workspace, email=email, status=Invitation.Status.PENDING
    ).exists():
        raise InvitationError("An invitation is already pending for this email.")

    return Invitation.objects.create(
        workspace=workspace, email=email, role=role, invited_by=membership.user
    )


def pending_invitations_for(user):
    if not user.email:
        return Invitation.objects.none()
    return Invitation.objects.filter(
        email__iexact=user.email,
        status=Invitation.Status.PENDING,
        expires_at__gt=timezone.now(),
    ).select_related("workspace", "invited_by")


def _check_can_respond(invitation, user):
    if invitation.status != Invitation.Status.PENDING:
        raise InvitationError("This invitation is no longer pending.")
    if invitation.expires_at <= timezone.now():
        raise InvitationError("This invitation has expired.")
    if not user.email or user.email.lower() != invitation.email.lower():
        raise InvitationError("This invitation was sent to a different email address.")


@transaction.atomic
def accept_invitation(*, invitation, user) -> WorkspaceMembership:
    invitation = Invitation.objects.select_for_update().get(pk=invitation.pk)
    _check_can_respond(invitation, user)

    if WorkspaceMembership.objects.filter(
        workspace=invitation.workspace, user=user
    ).exists():
        raise InvitationError("You are already a member of this workspace.")

    membership = WorkspaceMembership.objects.create(
        workspace=invitation.workspace, user=user, role=invitation.role
    )
    invitation.status = Invitation.Status.ACCEPTED
    invitation.responded_at = timezone.now()
    invitation.save(update_fields=["status", "responded_at"])
    return membership


@transaction.atomic
def decline_invitation(*, invitation, user) -> None:
    invitation = Invitation.objects.select_for_update().get(pk=invitation.pk)
    _check_can_respond(invitation, user)
    invitation.status = Invitation.Status.DECLINED
    invitation.responded_at = timezone.now()
    invitation.save(update_fields=["status", "responded_at"])


@transaction.atomic
def revoke_invitation(*, membership, invitation) -> None:
    """Cancel a pending invitation; only people who could have sent it may."""
    if invitation.workspace_id != membership.workspace_id:
        raise InvitationError("Invitation not found.")
    if invitation.role not in invitable_roles(membership):
        raise InvitationError("You can't revoke this invitation.")
    if invitation.status != Invitation.Status.PENDING:
        raise InvitationError("This invitation is no longer pending.")
    invitation.status = Invitation.Status.REVOKED
    invitation.responded_at = timezone.now()
    invitation.save(update_fields=["status", "responded_at"])

def send_invitation_email(*, invitation, request):
    link = request.build_absolute_uri(reverse("workspace_list"))
    send_mail(
        subject=f"You're invited to join {invitation.workspace.name} on MRM",
        message=(
            f"You have been invited to join “{invitation.workspace.name}” "
            f"as {invitation.get_role_display()}.\n\n"
            f"Log in (or register with this email address) and accept the "
            f"invitation here:\n{link}\n\n"
            f"This invitation expires on {invitation.expires_at:%d %b %Y}."
        ),
        from_email=None,
        recipient_list=[invitation.email],
    )



def rename_workspace(*, workspace, name):
    workspace.name = name
    workspace.slug = _unique_slug(name, workspace.pk)
    workspace.save(update_fields=["name", "slug"])
    return workspace