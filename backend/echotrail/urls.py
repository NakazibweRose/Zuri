from django.contrib import admin
from django.urls import path, re_path

from engine import config
from tourism import views

admin.site.site_header = f"{config.app_name()} administration"
admin.site.site_title = config.app_name()
admin.site.index_title = "Destinations, stays, guides, bookings and safety"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("dashboard/", views.dashboard, name="dashboard"),
    # Every API + Africa's Talking callback goes through the shared engine.
    re_path(r"^(?:api|at)/.*$", views.engine_view),
    # Everything else is the PWA frontend (not admin/static/dashboard).
    re_path(r"^(?!admin|static/|dashboard)(?P<path>.*)$", views.frontend_view),
]
