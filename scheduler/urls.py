from django.urls import path

from . import views

app_name = "scheduler"

urlpatterns = [
    path("group/<int:group_pk>/", views.group_schedule, name="schedule"),
    path("event/<int:pk>/confirm/", views.event_confirm, name="confirm"),
    path("event/<int:pk>/decline/", views.event_decline, name="decline"),
    path("activity/<int:pk>/why/", views.activity_diagnosis, name="diagnosis"),
]