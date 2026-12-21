from django.urls import path

from . import calendar_views, export_views, heatmap_views, views

app_name = "scheduler"

urlpatterns = [
    path("calendar/", calendar_views.my_calendar, name="calendar"),
    path("group/<int:group_pk>/", views.group_schedule, name="schedule"),
    path("group/<int:group_pk>/heatmap/", heatmap_views.group_heatmap, name="heatmap"),
    path("event/<int:pk>/confirm/", views.event_confirm, name="confirm"),
    path("event/<int:pk>/decline/", views.event_decline, name="decline"),
    path("activity/<int:pk>/why/", views.activity_diagnosis, name="diagnosis"),
    path("activity/<int:pk>/options/", views.activity_options, name="options"),
    path("export.ics", export_views.calendar_export, name="export"),
    path(
        "group/<int:group_pk>/export.ics",
        export_views.calendar_export,
        name="export_group",
    ),
]