from django.urls import path

from . import paint_views

app_name = "availability"

urlpatterns = [
    path("", paint_views.week_paint, name="list"),
    path("week/", paint_views.week_paint, name="week"),
    path("weekly/", paint_views.typical_paint, name="weekly"),
]