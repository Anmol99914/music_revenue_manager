from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from modules.workspaces.models import WorkspaceMembership
from .forms import ArtistForm
from .models import Artist
from .services import ArtistError, create_artist, delete_artist, update_artist

Role = WorkspaceMembership.Role
WRITE_ROLES = {Role.OWNER, Role.MANAGER}
DELETE_ROLES = {Role.OWNER}


def _membership(request, slug):
    m = get_object_or_404(
        WorkspaceMembership.objects.select_related("workspace"),
        workspace__slug=slug, user=request.user,
    )
    request.workspace = m.workspace
    request.membership = m
    return m


def _require_write(membership):
    if membership.role not in WRITE_ROLES:
        raise PermissionDenied

def _require_delete(membership):
    if membership.role not in DELETE_ROLES:
        raise PermissionDenied

def _ctx(request, m, **extra):
    return {
        "workspace": m.workspace,
        "membership": m,
        "can_write": m.role in WRITE_ROLES,
        "can_delete": m.role in DELETE_ROLES,
        "user_workspaces": WorkspaceMembership.objects.filter(
            user=request.user
        ).select_related("workspace"),
        **extra,
    }


@login_required
def artist_list(request, slug):
    m = _membership(request, slug)
    artists = Artist.objects.filter(workspace=m.workspace)
    return render(request, "artists/artist_list.html", _ctx(request, m, artists=artists))

@login_required
def artist_detail(request, slug, pk):
    m = _membership(request, slug)
    artist = get_object_or_404(Artist, pk=pk, workspace=m.workspace)
    return render(request, "artists/artist_detail.html", _ctx(
        request, m,
        artist=artist,
        primary_releases=artist.releases.all(),
        featured_releases=artist.featured_releases.select_related("artist"),
    ))

@login_required
def artist_create(request, slug):
    m = _membership(request, slug)
    _require_write(m)
    form = ArtistForm(request.POST or None, workspace=m.workspace)
    if request.method == "POST" and form.is_valid():
        artist = create_artist(workspace=m.workspace, **form.cleaned_data)
        messages.success(request, f"Artist “{artist.name}” added.")
        return redirect("artist_list", slug=slug)
    return render(request, "artists/artist_form.html", _ctx(request, m, form=form, title="Add artist"))


@login_required
def artist_update(request, slug, pk):
    m = _membership(request, slug)
    _require_write(m)
    artist = get_object_or_404(Artist, pk=pk, workspace=m.workspace)
    form = ArtistForm(request.POST or None, instance=artist, workspace=m.workspace)
    if request.method == "POST" and form.is_valid():
        update_artist(artist=artist, **form.cleaned_data)
        messages.success(request, "Artist updated.")
        return redirect("artist_list", slug=slug)
    return render(request, "artists/artist_form.html", _ctx(request, m, form=form, artist=artist, title="Edit artist"))


@login_required
def artist_delete(request, slug, pk):
    m = _membership(request, slug)
    _require_delete(m)
    artist = get_object_or_404(Artist, pk=pk, workspace=m.workspace)

    if request.method == "POST":
        try:
            delete_artist(artist=artist)
        except ArtistError as e:
            messages.error(request, str(e))
            return redirect("artist_list", slug=slug)
        messages.success(request, "Artist deleted.")
        return redirect("artist_list", slug=slug)

    return render(
        request,
        "artists/artist_confirm_delete.html",
        _ctx(request, m, artist=artist),
    )