from django.db import transaction
from django.db.models import Max

from .models import Release, Track

@transaction.atomic
def create_release(*, workspace, artist, title, release_type, release_date=None):
    release = Release.objects.create(
        workspace=workspace, artist=artist, title=title,
        release_type=release_type, release_date=release_date,
    )
    if release_type == Release.Type.SINGLE:
        add_track(release=release, title=title)
    return release


@transaction.atomic
def update_release(*, release, **fields):
    for key, value in fields.items():
        setattr(release, key, value)
    release.save()
    if release.release_type == Release.Type.SINGLE:
        _sync_single_track(release)
    return release

def _sync_single_track(release):
    track = release.tracks.first()
    if track is None:
        add_track(release=release, title=release.title)
    elif track.title != release.title:
        track.title = release.title
        track.save()

def delete_release(*, release):
    release.delete()   # tracks are removed with it

@transaction.atomic
def add_track(*, release, title):
    last = release.tracks.aggregate(m=Max("track_number"))["m"] or 0
    return Track.objects.create(release=release, title=title, track_number=last + 1)


def update_track(*, track, title):
    track.title = title
    track.save()
    return track


def delete_track(*, track):
    track.delete()

class ReleaseError(Exception):
    pass


def delete_release(*, release):
    if release.expenses.exists():
        raise ReleaseError("This release has expenses recorded. Delete or unlink them first.")
    release.delete()

@transaction.atomic
def create_release(*, workspace, artist, title, release_type, release_date=None, featured_artists=()):
    release = Release.objects.create(
        workspace=workspace, artist=artist, title=title,
        release_type=release_type, release_date=release_date,
    )
    release.featured_artists.set(featured_artists)
    if release_type == Release.Type.SINGLE:
        add_track(release=release, title=title)
    return release


@transaction.atomic
def update_release(*, release, **fields):
    featured = fields.pop("featured_artists", None)
    for key, value in fields.items():
        setattr(release, key, value)
    release.save()
    if featured is not None:
        release.featured_artists.set(featured)
    if release.release_type == Release.Type.SINGLE:
        _sync_single_track(release)
    return release