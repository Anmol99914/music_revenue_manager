from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from modules.artists.models import Artist
from modules.artists.services import ArtistError, delete_artist
from modules.workspaces.models import WorkspaceMembership
from modules.workspaces.services import create_workspace
from .models import Release, Track
from .services import add_track, create_release, update_release


# Create your tests here.
User = get_user_model()
Role = WorkspaceMembership.Role


class ReleaseTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", "o@x.com", "pass12345")
        self.acc = User.objects.create_user("acc", "a@x.com", "pass12345")
        self.other = User.objects.create_user("other", "x@x.com", "pass12345")
        self.ws = create_workspace(user=self.owner, name="Anmol Records")
        WorkspaceMembership.objects.create(workspace=self.ws, user=self.acc, role=Role.ACCOUNTANT)
        self.artist = Artist.objects.create(workspace=self.ws, name="Sushant")
        self.kw = {"slug": self.ws.slug}

    def test_owner_can_create_release(self):
        self.client.force_login(self.owner)
        r = self.client.post(reverse("release_create", kwargs=self.kw),
                             {"artist": self.artist.pk, "title": "Maya", "release_type": "single"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Release.objects.filter(workspace=self.ws, title="Maya").exists())

    def test_cannot_use_artist_from_another_workspace(self):
        ws2 = create_workspace(user=self.other, name="Other Label")
        foreign = Artist.objects.create(workspace=ws2, name="Foreign")
        self.client.force_login(self.owner)
        r = self.client.post(reverse("release_create", kwargs=self.kw),
                             {"artist": foreign.pk, "title": "Hack", "release_type": "single"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Release.objects.filter(title="Hack").exists())

    def test_accountant_can_view_but_not_create(self):
        self.client.force_login(self.acc)
        self.assertEqual(self.client.get(reverse("release_list", kwargs=self.kw)).status_code, 200)
        r = self.client.post(reverse("release_create", kwargs=self.kw),
                             {"artist": self.artist.pk, "title": "X", "release_type": "single"})
        self.assertEqual(r.status_code, 403)

    def test_non_member_gets_404(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("release_list", kwargs=self.kw)).status_code, 404)

    def test_tracks_are_numbered_automatically(self):
        rel = Release.objects.create(workspace=self.ws, artist=self.artist, title="EP1", release_type="ep")
        t1 = add_track(release=rel, title="One")
        t2 = add_track(release=rel, title="Two")
        self.assertEqual((t1.track_number, t2.track_number), (1, 2))

    def test_artist_with_releases_cannot_be_deleted(self):
        Release.objects.create(workspace=self.ws, artist=self.artist, title="Maya", release_type="single")
        with self.assertRaises(ArtistError):
            delete_artist(artist=self.artist)
        self.assertTrue(Artist.objects.filter(pk=self.artist.pk).exists())

    def test_single_gets_one_track_automatically(self):
        self.client.force_login(self.owner)
        self.client.post(reverse("release_create", kwargs=self.kw),
                        {"artist": self.artist.pk, "title": "Maya", "release_type": "single"})
        rel = Release.objects.get(title="Maya")
        self.assertEqual(rel.tracks.count(), 1)
        self.assertEqual(rel.tracks.first().title, "Maya")

    def test_single_track_title_follows_release_rename(self):
        rel = create_release(workspace=self.ws, artist=self.artist, title="Maya", release_type="single")
        update_release(release=rel, title="Maya Reloaded")
        self.assertEqual(rel.tracks.get().title, "Maya Reloaded")

    def test_cannot_add_track_to_single(self):
        rel = create_release(workspace=self.ws, artist=self.artist, title="Maya", release_type="single")
        self.client.force_login(self.owner)
        r = self.client.post(reverse("track_create", kwargs={**self.kw, "pk": rel.pk}), {"title": "Extra"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(rel.tracks.count(), 1)

    def test_manager_cannot_delete_release(self):
        mgr = User.objects.create_user("mgr", "m@x.com", "pass12345")
        WorkspaceMembership.objects.create(workspace=self.ws, user=mgr, role=Role.MANAGER)
        rel = Release.objects.create(workspace=self.ws, artist=self.artist, title="Maya", release_type="ep")
        self.client.force_login(mgr)
        r = self.client.post(reverse("release_delete", kwargs={**self.kw, "pk": rel.pk}))
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Release.objects.filter(pk=rel.pk).exists())

    def test_absurd_release_date_rejected(self):
        self.client.force_login(self.owner)
        r = self.client.post(reverse("release_create", kwargs=self.kw),
            {"artist": self.artist.pk, "title": "Old", "release_type": "single", "release_date": "1800-01-01"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Release.objects.filter(title="Old").exists())
    
    def test_featured_artists_saved(self):
        feat = Artist.objects.create(workspace=self.ws, name="Guest")
        self.client.force_login(self.owner)
        self.client.post(reverse("release_create", kwargs=self.kw),
            {"artist": self.artist.pk, "featured_artists": [feat.pk], "title": "Duet", "release_type": "single"})
        self.assertEqual(Release.objects.get(title="Duet").credit, "Sushant feat. Guest")

    def test_primary_cannot_also_be_featured(self):
        self.client.force_login(self.owner)
        r = self.client.post(reverse("release_create", kwargs=self.kw),
            {"artist": self.artist.pk, "featured_artists": [self.artist.pk], "title": "Bad", "release_type": "single"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Release.objects.filter(title="Bad").exists())

    def test_featured_artist_cannot_be_deleted(self):
        feat = Artist.objects.create(workspace=self.ws, name="Guest")
        rel = create_release(workspace=self.ws, artist=self.artist, title="Duet",
                            release_type="single", featured_artists=[feat])
        with self.assertRaises(ArtistError):
            delete_artist(artist=feat)