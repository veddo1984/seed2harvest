from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token

from grows import views as grow_views
from grows.api import RegistrierenView
from grows.api import router as grow_router
from stammdaten.api import router

router.registry.extend(grow_router.registry)

urlpatterns = [
    path("", grow_views.start, name="start"),
    path("registrieren/", grow_views.registrieren, name="registrieren"),
    path("konto/", include("django.contrib.auth.urls")),
    path("grows/", include("grows.urls")),
    path("admin/", admin.site.urls),
    path("api/v1/token/", obtain_auth_token, name="api-token"),
    path("api/v1/registrieren/", RegistrierenView.as_view(), name="api-registrieren"),
    path("api/v1/", include(router.urls)),
    path("api-auth/", include("rest_framework.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
