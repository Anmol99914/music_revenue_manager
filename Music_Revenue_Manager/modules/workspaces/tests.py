from django.core import mail
from django.test import TestCase

from django.contrib.auth import get_user_model

from .models import WorkspaceMembership
from .services import create_workspace

# Create your tests here.
User = get_user_model()


class CreateWorkspaceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="anmol", password="pass12345")

    def test_creator_becomes_owner(self):
        ws = create_workspace(user=self.user, name="Anmol Records")
        membership = WorkspaceMembership.objects.get(workspace=ws, user=self.user)
        self.assertEqual(membership.role, WorkspaceMembership.Role.OWNER)

    def test_duplicate_names_get_unique_slugs(self):
        a = create_workspace(user=self.user, name="Anmol Records")
        b = create_workspace(user=self.user, name="Anmol Records")
        self.assertNotEqual(a.slug, b.slug)

from django.urls import reverse


class WorkspaceAccessTests(TestCase):
    def setUp(self):
        self.anmol = User.objects.create_user(username="anmol", password="pass12345")
        self.rahul = User.objects.create_user(username="rahul", password="pass12345")
        self.ws = create_workspace(user=self.anmol, name="Anmol Records")

    def test_anonymous_is_redirected_to_login(self):
        response = self.client.get(reverse("workspace_dashboard", kwargs={"slug": self.ws.slug}))
        self.assertEqual(response.status_code, 302)

    def test_member_can_open_workspace(self):
        self.client.force_login(self.anmol)
        response = self.client.get(reverse("workspace_dashboard", kwargs={"slug": self.ws.slug}))
        self.assertEqual(response.status_code, 200)

    def test_non_member_gets_404(self):
        self.client.force_login(self.rahul)
        response = self.client.get(reverse("workspace_dashboard", kwargs={"slug": self.ws.slug}))
        self.assertEqual(response.status_code, 404)

    def test_list_shows_only_own_workspaces(self):
        create_workspace(user=self.rahul, name="Rahul Music Studio")
        self.client.force_login(self.rahul)
        response = self.client.get(reverse("workspace_list"))
        self.assertContains(response, "Rahul Music Studio")
        self.assertNotContains(response, "Anmol Records")

    def test_owner_can_rename_workspace(self):
        self.client.force_login(self.anmol)
        r = self.client.post(reverse("workspace_edit", kwargs={"slug": self.ws.slug}), {"name": "Anmol Music"})
        self.assertEqual(r.status_code, 302)
        self.ws.refresh_from_db()
        self.assertEqual(self.ws.name, "Anmol Music")

    def test_manager_cannot_rename_workspace(self):
        from .models import WorkspaceMembership as WM
        WM.objects.create(workspace=self.ws, user=self.rahul, role=WM.Role.MANAGER)
        self.client.force_login(self.rahul)
        r = self.client.post(reverse("workspace_edit", kwargs={"slug": self.ws.slug}), {"name": "Hacked"})
        self.assertEqual(r.status_code, 403)

    def test_rename_updates_slug(self):
        self.client.force_login(self.anmol)
        self.client.post(reverse("workspace_edit", kwargs={"slug": self.ws.slug}), {"name": "Demo Music"})
        self.ws.refresh_from_db()
        self.assertEqual(self.ws.slug, "demo-music")
        old = reverse("workspace_dashboard", kwargs={"slug": "anmol-records"})
        self.assertEqual(self.client.get(old).status_code, 404)

from datetime import timedelta

from django.utils import timezone

from .models import Invitation
from .services import (
    InvitationError,
    accept_invitation,
    decline_invitation,
    invite_member,
    revoke_invitation,
)

Role = WorkspaceMembership.Role


class InvitationTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", "owner@x.com", "pass12345")
        self.guest = User.objects.create_user("guest", "guest@x.com", "pass12345")
        self.ws = create_workspace(user=self.owner, name="Anmol Records")
        self.owner_m = WorkspaceMembership.objects.get(workspace=self.ws, user=self.owner)

    def _invite(self, email="guest@x.com", role=Role.MANAGER):
        return invite_member(membership=self.owner_m, email=email, role=role)

    def test_owner_can_invite_and_email_is_normalised(self):
        inv = self._invite(email="  Guest@X.com ")
        self.assertEqual(inv.email, "guest@x.com")
        self.assertEqual(inv.status, Invitation.Status.PENDING)

    def test_nobody_can_invite_an_owner(self):
        with self.assertRaises(InvitationError):
            self._invite(role=Role.OWNER)

    def test_manager_cannot_invite(self):
        mgr_user = User.objects.create_user("mgr", "mgr@x.com", "pass12345")
        mgr_m = WorkspaceMembership.objects.create(
            workspace=self.ws, user=mgr_user, role=Role.MANAGER
        )
        with self.assertRaises(InvitationError):
            invite_member(membership=mgr_m, email="new@x.com", role=Role.ACCOUNTANT)

    def test_duplicate_pending_invitation_blocked(self):
        self._invite()
        with self.assertRaises(InvitationError):
            self._invite()

    def test_existing_member_cannot_be_invited(self):
        with self.assertRaises(InvitationError):
            self._invite(email="owner@x.com")

    def test_accept_creates_membership_with_invited_role(self):
        inv = self._invite(role=Role.ACCOUNTANT)
        membership = accept_invitation(invitation=inv, user=self.guest)
        self.assertEqual(membership.role, Role.ACCOUNTANT)
        inv.refresh_from_db()
        self.assertEqual(inv.status, Invitation.Status.ACCEPTED)

    def test_wrong_email_cannot_accept(self):
        inv = self._invite()
        other = User.objects.create_user("other", "other@x.com", "pass12345")
        with self.assertRaises(InvitationError):
            accept_invitation(invitation=inv, user=other)

    def test_expired_invitation_cannot_be_accepted(self):
        inv = self._invite()
        Invitation.objects.filter(pk=inv.pk).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        inv.refresh_from_db()
        with self.assertRaises(InvitationError):
            accept_invitation(invitation=inv, user=self.guest)

    def test_decline_and_reinvite(self):
        inv = self._invite()
        decline_invitation(invitation=inv, user=self.guest)
        self._invite()  # allowed again after a decline

    def test_revoke(self):
        inv = self._invite()
        revoke_invitation(membership=self.owner_m, invitation=inv)
        inv.refresh_from_db()
        self.assertEqual(inv.status, Invitation.Status.REVOKED)

class InvitationViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", "owner@x.com", "pass12345")
        self.guest = User.objects.create_user("guest", "guest@x.com", "pass12345")
        self.other = User.objects.create_user("other", "other@x.com", "pass12345")
        self.ws = create_workspace(user=self.owner, name="Anmol Records")
        self.members_url = reverse("workspace_members", kwargs={"slug": self.ws.slug})

    def test_manager_cannot_open_members_page(self):
        manager = User.objects.create_user("mgr", "mgr@x.com", "pass12345")
        WorkspaceMembership.objects.create(workspace=self.ws, user=manager, role=Role.MANAGER)
        self.client.force_login(manager)
        self.assertEqual(self.client.get(self.members_url).status_code, 403)

    def test_owner_can_invite_through_the_page(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.members_url, {"email": "guest@x.com", "role": "manager"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Invitation.objects.filter(email="guest@x.com", workspace=self.ws).exists())

    def test_guest_can_accept_via_view(self):
        owner_m = WorkspaceMembership.objects.get(workspace=self.ws, user=self.owner)
        inv = invite_member(membership=owner_m, email="guest@x.com", role=Role.ACCOUNTANT)
        self.client.force_login(self.guest)
        response = self.client.post(reverse("invitation_accept", kwargs={"pk": inv.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            WorkspaceMembership.objects.filter(workspace=self.ws, user=self.guest, role=Role.ACCOUNTANT).exists()
        )

    def test_someone_else_cannot_accept_my_invitation(self):
        owner_m = WorkspaceMembership.objects.get(workspace=self.ws, user=self.owner)
        inv = invite_member(membership=owner_m, email="guest@x.com", role=Role.MANAGER)
        self.client.force_login(self.other)
        response = self.client.post(reverse("invitation_accept", kwargs={"pk": inv.pk}))
        self.assertEqual(response.status_code, 404)

    def test_cannot_revoke_another_workspaces_invitation(self):
        owner_m = WorkspaceMembership.objects.get(workspace=self.ws, user=self.owner)
        inv = invite_member(membership=owner_m, email="guest@x.com", role=Role.MANAGER)
        ws2 = create_workspace(user=self.other, name="Other Label")
        self.client.force_login(self.other)
        url = reverse("invitation_revoke", kwargs={"slug": ws2.slug, "pk": inv.pk})
        self.assertEqual(self.client.post(url).status_code, 404)


    def test_invitation_email_is_sent(self):
        self.client.force_login(self.owner)
        self.client.post(self.members_url, {"email": "guest@x.com", "role": "manager"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["guest@x.com"])

    def test_dashboard_shows_real_artist_count(self):
        from modules.artists.models import Artist
        Artist.objects.create(workspace=self.ws, name="A")
        Artist.objects.create(workspace=self.ws, name="B")
        self.client.force_login(self.owner)
        response = self.client.get(reverse("workspace_dashboard", kwargs={"slug": self.ws.slug}))
        self.assertEqual(response.context["artist_count"], 2)