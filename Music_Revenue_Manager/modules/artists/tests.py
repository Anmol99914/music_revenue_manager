from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from modules.workspaces.models import WorkspaceMembership
from modules.workspaces.services import create_workspace
from .models import Artist

# Create your tests here.
User = get_user_model()
Role = WorkspaceMembership.Role


class ArtistCrudTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", "o@x.com", "pass12345")
        self.acc = User.objects.create_user("acc", "a@x.com", "pass12345")
        self.other = User.objects.create_user("other", "x@x.com", "pass12345")
        self.ws = create_workspace(user=self.owner, name="Anmol Records")
        WorkspaceMembership.objects.create(workspace=self.ws, user=self.acc, role=Role.ACCOUNTANT)
        self.artist = Artist.objects.create(workspace=self.ws, name="Sushant")
        self.kw = {"slug": self.ws.slug}

    def test_owner_can_create(self):
        self.client.force_login(self.owner)
        r = self.client.post(reverse("artist_create", kwargs=self.kw), {"name": "Aavash"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Artist.objects.filter(workspace=self.ws, name="Aavash").exists())

    def test_duplicate_name_rejected_case_insensitive(self):
        self.client.force_login(self.owner)
        r = self.client.post(reverse("artist_create", kwargs=self.kw), {"name": "sushant"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Artist.objects.filter(workspace=self.ws).count(), 1)

    def test_accountant_can_view_but_not_write(self):
        self.client.force_login(self.acc)
        self.assertEqual(self.client.get(reverse("artist_list", kwargs=self.kw)).status_code, 200)
        self.assertEqual(self.client.post(reverse("artist_create", kwargs=self.kw), {"name": "X"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("artist_delete", kwargs={**self.kw, "pk": self.artist.pk})).status_code, 403)

    def test_non_member_gets_404(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("artist_list", kwargs=self.kw)).status_code, 404)

    def test_artist_from_other_workspace_is_404(self):
        ws2 = create_workspace(user=self.other, name="Other Label")
        self.client.force_login(self.other)
        url = reverse("artist_detail", kwargs={"slug": ws2.slug, "pk": self.artist.pk})
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_update_and_delete(self):
        self.client.force_login(self.owner)
        self.client.post(reverse("artist_update", kwargs={**self.kw, "pk": self.artist.pk}), {"name": "Sushant S"})
        self.artist.refresh_from_db()
        self.assertEqual(self.artist.name, "Sushant S")
        self.client.post(reverse("artist_delete", kwargs={**self.kw, "pk": self.artist.pk}))
        self.assertFalse(Artist.objects.filter(pk=self.artist.pk).exists())
    
    def test_invalid_phone_rejected(self):
        self.client.force_login(self.owner)
        r = self.client.post(reverse("artist_create", kwargs=self.kw), {"name": "Bad", "phone": "12345678"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Artist.objects.filter(name="Bad").exists())

    def test_valid_phone_is_normalised(self):
        self.client.force_login(self.owner)
        self.client.post(reverse("artist_create", kwargs=self.kw), {"name": "Good", "phone": "+977 98-4123 4567"})
        self.assertEqual(Artist.objects.get(name="Good").phone, "9841234567")

    def test_manager_can_edit_but_not_delete(self):
        mgr = User.objects.create_user("mgr", "m@x.com", "pass12345")
        WorkspaceMembership.objects.create(workspace=self.ws, user=mgr, role=Role.MANAGER)
        self.client.force_login(mgr)
        r = self.client.post(reverse("artist_update", kwargs={**self.kw, "pk": self.artist.pk}), {"name": "Sushant S"})
        self.assertEqual(r.status_code, 302)
        r = self.client.post(reverse("artist_delete", kwargs={**self.kw, "pk": self.artist.pk}))
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Artist.objects.filter(pk=self.artist.pk).exists())

    def test_artist_detail_shows_primary_and_featured(self):
        from modules.releases.services import create_release
        guest = Artist.objects.create(workspace=self.ws, name="Guest")
        create_release(workspace=self.ws, artist=self.artist, title="Duet",
                    release_type="single", featured_artists=[guest])
        self.client.force_login(self.owner)
        r = self.client.get(reverse("artist_detail", kwargs={**self.kw, "pk": guest.pk}))
        self.assertEqual(list(r.context["featured_releases"])[0].title, "Duet")
        self.assertEqual(r.context["primary_releases"].count(), 0)