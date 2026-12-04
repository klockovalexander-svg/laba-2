from django.contrib import admin
from django.urls import path

from matrix_storage import views

urlpatterns = [
    path("", views.dashboard, name="matrix-dashboard"),
    path("admin/", admin.site.urls),
    path("api/matrices/", views.matrix_list),
    path("api/matrices/<int:matrix_id>/", views.matrix_detail),
]
