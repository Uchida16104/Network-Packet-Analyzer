from django.urls import path
from . import views

urlpatterns = [
    path("health/", views.health),
    path("status/", views.status),
    path("ui/status/", views.ui_status),
    path("interfaces/", views.interfaces),
    path("capture/start/", views.start_capture),
    path("capture/stop/", views.stop_capture),
    path("packets/", views.packets),
    path("stats/", views.stats),
    path("export.csv", views.export_csv),
]
