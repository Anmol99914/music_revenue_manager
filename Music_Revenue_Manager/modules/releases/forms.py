from django import forms

from modules.artists.models import Artist
from .models import Release, Track
from datetime import date, timedelta

class ReleaseForm(forms.ModelForm):
    class Meta:
        model = Release
        fields = ["artist", "featured_artists", "title", "release_type", "release_date"]
        widgets = {
            "release_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "featured_artists": forms.CheckboxSelectMultiple,
        }
    def __init__(self, *args, workspace, **kwargs):
        super().__init__(*args, **kwargs)
        self.workspace = workspace

        workspace_artists = Artist.objects.filter(workspace=workspace)

        # Only this workspace's artists can be chosen
        self.fields["artist"].queryset = workspace_artists
        self.fields["artist"].label = "Primary artist"
        self.fields["artist"].empty_label = "Select an artist"

        self.fields["featured_artists"].queryset = workspace_artists
        self.fields["featured_artists"].required = False

        for name, f in self.fields.items():
            if isinstance(f.widget, forms.CheckboxSelectMultiple):
                f.widget.attrs.setdefault("class", "checkbox checkbox-sm")
                continue
            base = "select select-bordered" if isinstance(f.widget, forms.Select) else "input input-bordered"
            f.widget.attrs.setdefault("class", f"{base} w-full")

    def clean(self):
        cleaned = super().clean()

        # A release with several tracks can't be switched to a single
        if (
            self.instance.pk
            and cleaned.get("release_type") == Release.Type.SINGLE
            and self.instance.tracks.count() > 1
        ):
            self.add_error(
                "release_type",
                "This release has several tracks. Remove them before making it a single.",
            )

        # Same artist can't have two releases with the same title
        title = (cleaned.get("title") or "").strip()
        artist = cleaned.get("artist")
        if title and artist:
            qs = Release.objects.filter(
                workspace=self.workspace, artist=artist, title__iexact=title
            )
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error("title", "This artist already has a release with this title.")
            cleaned["title"] = title
            
        featured = cleaned.get("featured_artists")
        if featured and artist and artist in featured:
            self.add_error("featured_artists", "The primary artist can't also be a featured artist.")

        return cleaned
    

    def clean_release_date(self):
        d = self.cleaned_data.get("release_date")
        if d is None:
            return d
        if d.year < 1950:
            raise forms.ValidationError("Release date looks too far in the past.")
        if d > date.today() + timedelta(days=730):
            raise forms.ValidationError("Release date can be at most 2 years in the future.")
        return d
class TrackForm(forms.ModelForm):
    class Meta:
        model = Track
        fields = ["title"]

    def __init__(self, *args, release, **kwargs):
        super().__init__(*args, **kwargs)
        self.release = release
        self.fields["title"].widget.attrs.setdefault("class", "input input-bordered w-full")

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        qs = Track.objects.filter(release=self.release, title__iexact=title)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("This release already has a track with this title.")
        return title