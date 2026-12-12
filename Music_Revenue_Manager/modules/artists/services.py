from .models import Artist

def create_artist(*, workspace, name, bio="", email="", phone=""):
    return Artist.objects.create(
        workspace=workspace, name=name, bio=bio, email=email, phone=phone
    )


def update_artist(*, artist, **fields):
    for key, value in fields.items():
        setattr(artist, key, value)
    artist.save()
    return artist


def delete_artist(*, artist):
    artist.delete()

class ArtistError(Exception):
    pass

def delete_artist(*, artist):
    if artist.releases.exists() or artist.featured_releases.exists():
        raise ArtistError("This artist is credited on releases. Remove them from those releases first.")
    artist.delete()
