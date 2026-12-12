from django.db import models

# Create your models here.
class Release(models.Model):
    class Type(models.TextChoices):
        SINGLE = "single", "Single"
        EP = "ep", "EP"
        ALBUM = "album", "Album"

    workspace = models.ForeignKey(
        "workspaces.Workspace", on_delete=models.CASCADE, related_name="releases"
    )
    # PROTECT: an artist with releases can't be deleted by accident
    artist = models.ForeignKey(
        "artists.Artist", on_delete=models.PROTECT, related_name="releases"
    )
    title = models.CharField(max_length=150)
    release_type = models.CharField(max_length=10, choices=Type.choices, default=Type.SINGLE)
    release_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    featured_artists = models.ManyToManyField(
    "artists.Artist", blank=True, related_name="featured_releases"
    )
    
    @property
    def credit(self):
        names = [a.name for a in self.featured_artists.all()]
        return self.artist.name + (f" feat. {', '.join(names)}" if names else "")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "artist", "title"], name="unique_release_per_artist"
            )
        ]

    def __str__(self):
        return self.title


class Track(models.Model):
    release = models.ForeignKey(Release, on_delete=models.CASCADE, related_name="tracks")
    title = models.CharField(max_length=150)
    track_number = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["track_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["release", "track_number"], name="unique_track_number_per_release"
            )
        ]

    def __str__(self):
        return self.title