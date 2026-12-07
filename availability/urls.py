from django.urls import path

from . import views

app_name = "availability"

urlpatterns = [
    path("", views.slot_list, name="list"),
    path("<int:pk>/delete/", views.slot_delete, name="delete"),
    path("weekly/", views.weekly_list, name="weekly"),
    path("weekly/<int:pk>/delete/", views.weekly_delete, name="weekly_delete"),
]