from django.urls import path
from . import views

urlpatterns = [
    path("", views.release_list, name="release_list"),
    path("new/", views.release_create, name="release_create"),
    path("<int:pk>/", views.release_detail, name="release_detail"),
    path("<int:pk>/edit/", views.release_update, name="release_update"),
    path("<int:pk>/delete/", views.release_delete, name="release_delete"),
    path("<int:pk>/tracks/new/", views.track_create, name="track_create"),
    path("<int:pk>/tracks/<int:track_pk>/edit/", views.track_update, name="track_update"),
    path("<int:pk>/tracks/<int:track_pk>/delete/", views.track_delete, name="track_delete"),
]