from django.urls import path

from . import views

app_name = "grows"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("neu/", views.zelt, name="neu"),
    path("<int:pk>/zelt/", views.zelt, name="zelt"),
    path("<int:pk>/toepfe/", views.toepfe, name="toepfe"),
    path("<int:pk>/sorten/", views.sorten, name="sorten"),
    path("<int:pk>/analyse/", views.analyse_seite, name="analyse"),
    path("<int:pk>/starten/", views.starten, name="starten"),
    path("<int:pk>/loeschen/", views.loeschen, name="loeschen"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/eintrag/", views.eintrag, name="eintrag_neu"),
    path("<int:pk>/eintrag/<int:eintrag_pk>/", views.eintrag, name="eintrag"),
    path("<int:pk>/eintrag/<int:eintrag_pk>/loeschen/", views.eintrag_loeschen, name="eintrag_loeschen"),
    path("hinweis/<int:pk>/bestaetigen/", views.bestaetigen, name="bestaetigen"),
    path("pflanze/<int:pflanze_pk>/ernte/", views.ernte, name="ernte"),
    path("pflanze/<int:pflanze_pk>/rosin/", views.rosin, name="rosin"),
    path("pflanze/<int:pflanze_pk>/rosin/<int:rosin_pk>/", views.rosin, name="rosin_bearbeiten"),
]
