from django.urls import path

from . import views

app_name = "groups"

urlpatterns = [
    path("", views.group_list, name="list"),
    path("groups/new/", views.group_create, name="create"),
    path("groups/join/", views.group_join, name="join"),
    path("groups/<int:pk>/", views.group_detail, name="detail"),
]