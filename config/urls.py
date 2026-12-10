from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("accounts/", include("django.contrib.auth.urls")),
    path("availability/", include("availability.urls")),
    path("activities/", include("activities.urls")),
    path("scheduler/", include("scheduler.urls")),
    path("notifications/", include("notifications.urls")),
    path("", include("groups.urls")),
]