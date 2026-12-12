from django.urls import path
from . import views

urlpatterns = [
    path("", views.artist_list, name="artist_list"),
    path("new/", views.artist_create, name="artist_create"),
    path("<int:pk>/", views.artist_detail, name="artist_detail"),
    path("<int:pk>/edit/", views.artist_update, name="artist_update"),
    path("<int:pk>/delete/", views.artist_delete, name="artist_delete"),
]