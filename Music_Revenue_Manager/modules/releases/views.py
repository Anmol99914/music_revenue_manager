from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from modules.artists.views import WRITE_ROLES, _ctx, _membership, _require_write
from .forms import ReleaseForm, TrackForm
from .models import Release, Track
from .services import (
    add_track, create_release, delete_release, delete_track,
    update_release, update_track,ReleaseError
)
from modules.artists.views import WRITE_ROLES, _ctx, _membership, _require_delete, _require_write 

# Create your views here.

def _release(m, pk):
    return get_object_or_404(
        Release.objects.select_related("artist"), pk=pk, workspace=m.workspace
    )
def _single_guard(request, release, slug):
    if release.release_type == Release.Type.SINGLE:
        messages.info(request, "A single has exactly one track, which follows the release title.")
        return redirect("release_detail", slug=slug, pk=release.pk)
    return None

@login_required
def release_list(request, slug):
    m = _membership(request, slug)
    releases = Release.objects.filter(workspace=m.workspace).select_related("artist").prefetch_related("featured_artists")
    return render(request, "releases/release_list.html", _ctx(request, m, releases=releases, active="releases"))


@login_required
def release_detail(request, slug, pk):
    m = _membership(request, slug)
    release = _release(m, pk)
    return render(request, "releases/release_detail.html",
                  _ctx(request, m, release=release, tracks=release.tracks.all(), 
                       is_single=release.release_type == Release.Type.SINGLE, active="releases"))


@login_required
def release_create(request, slug):
    m = _membership(request, slug)
    _require_write(m)
    form = ReleaseForm(request.POST or None, workspace=m.workspace)
    if request.method == "POST" and form.is_valid():
        release = create_release(workspace=m.workspace, **form.cleaned_data)
        if release.release_type == Release.Type.SINGLE:
            messages.success(request, f"Single “{release.title}” created.")
        else:
            messages.success(request, f"Release “{release.title}” created. Now add its tracks.")
        return redirect("release_detail", slug=slug, pk=release.pk)
    return render(request, "releases/release_form.html",
                  _ctx(request, m, form=form, title="New release", active="releases"))

@login_required
def release_update(request, slug, pk):
    m = _membership(request, slug)
    _require_write(m)
    release = _release(m, pk)
    form = ReleaseForm(request.POST or None, instance=release, workspace=m.workspace)
    if request.method == "POST" and form.is_valid():
        update_release(release=release, **form.cleaned_data)
        messages.success(request, "Release updated.")
        return redirect("release_detail", slug=slug, pk=release.pk)
    return render(request, "releases/release_form.html", _ctx(request, m, form=form, release=release, title="Edit release", active="releases"))


@login_required
def release_delete(request, slug, pk):
    m = _membership(request, slug)
    _require_delete(m)
    release = _release(m, pk)
    if request.method == "POST":
        try:
            delete_release(release=release)
        except ReleaseError as e:
            messages.error(request, str(e))
            return redirect("release_detail", slug=slug, pk=release.pk)
        messages.success(request, "Release deleted.")
        return redirect("release_list", slug=slug)
    return render(request, "releases/release_confirm_delete.html", _ctx(request, m, release=release, active="releases"))


@login_required
def track_create(request, slug, pk):
    m = _membership(request, slug)
    _require_write(m)
    release = _release(m, pk)
    blocked = _single_guard(request, release, slug)
    if blocked:
        return blocked
    form = TrackForm(request.POST or None, release=release)
    if request.method == "POST" and form.is_valid():
        add_track(release=release, title=form.cleaned_data["title"])
        messages.success(request, "Track added.")
        return redirect("release_detail", slug=slug, pk=release.pk)
    return render(request, "releases/track_form.html", _ctx(request, m, form=form, release=release, title="Add track", active="releases"))


@login_required
def track_update(request, slug, pk, track_pk):
    m = _membership(request, slug)
    _require_write(m)
    release = _release(m, pk)
    blocked = _single_guard(request, release, slug)
    if blocked:
        return blocked
    track = get_object_or_404(Track, pk=track_pk, release=release)
    form = TrackForm(request.POST or None, instance=track, release=release)
    if request.method == "POST" and form.is_valid():
        update_track(track=track, title=form.cleaned_data["title"])
        messages.success(request, "Track updated.")
        return redirect("release_detail", slug=slug, pk=release.pk)
    return render(request, "releases/track_form.html", _ctx(request, m, form=form, release=release, title="Edit track", active="releases"))


@login_required
@require_POST
def track_delete(request, slug, pk, track_pk):
    m = _membership(request, slug)
    _require_delete(m)
    release = _release(m, pk)
    blocked = _single_guard(request, release, slug)
    if blocked:
        return blocked
    track = get_object_or_404(Track, pk=track_pk, release=release)
    delete_track(track=track)
    messages.success(request, "Track deleted.")
    return redirect("release_detail", slug=slug, pk=release.pk)