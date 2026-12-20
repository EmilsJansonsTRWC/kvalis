from django.urls import path

from . import views

app_name = "activities"

urlpatterns = [
    path("group/<int:group_pk>/new/", views.activity_create, name="create"),
    path("<int:pk>/edit/", views.activity_edit, name="edit"),
    path("<int:pk>/respond/", views.activity_respond, name="respond"),
    path("<int:pk>/delete/", views.activity_delete, name="delete"),
]