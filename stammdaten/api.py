"""Lese-API für die Stammdaten (Grundlage für die spätere Android-App).

Nur aktive Einträge. Filter per Query-Parameter, z. B. /api/v1/sorten/?hersteller=Ethos%20Genetics&auto=true&suche=cookies
"""
from django.db.models import Prefetch
from rest_framework import routers, viewsets

from . import serializers as s
from .models import Abluft, Duenger, Duengeschema, Lampe, SchemaGabe, SchemaWoche, Sorte, Zelt


class StammdatenViewSet(viewsets.ReadOnlyModelViewSet):
    lookup_field = "slug"
    bool_filter = ()

    def get_queryset(self):
        qs = self.queryset.filter(aktiv=True).select_related("hersteller")
        p = self.request.query_params
        if p.get("hersteller"):
            qs = qs.filter(hersteller__name__iexact=p["hersteller"])
        if p.get("suche"):
            qs = qs.filter(name__icontains=p["suche"])
        for feld in self.bool_filter:
            if p.get(feld) in ("true", "false"):
                qs = qs.filter(**{feld: p[feld] == "true"})
        return qs


class SorteViewSet(StammdatenViewSet):
    queryset = Sorte.objects.all()
    serializer_class = s.SorteSerializer
    bool_filter = ("auto", "feminisiert", "regulaer", "hat_details")


class ZeltViewSet(StammdatenViewSet):
    queryset = Zelt.objects.all()
    serializer_class = s.ZeltSerializer


class LampeViewSet(StammdatenViewSet):
    queryset = Lampe.objects.all()
    serializer_class = s.LampeSerializer
    bool_filter = ("dimmbar",)


class AbluftViewSet(StammdatenViewSet):
    queryset = Abluft.objects.all()
    serializer_class = s.AbluftSerializer


class DuengerViewSet(StammdatenViewSet):
    queryset = Duenger.objects.all()
    serializer_class = s.DuengerSerializer
    bool_filter = ("organisch",)


class DuengeschemaViewSet(StammdatenViewSet):
    queryset = Duengeschema.objects.prefetch_related(
        Prefetch("wochen", SchemaWoche.objects.order_by("woche_nr").prefetch_related(
            Prefetch("gaben", SchemaGabe.objects.select_related("duenger", "alternative_zu").order_by("id")))))
    serializer_class = s.DuengeschemaSerializer


router = routers.DefaultRouter()
router.register("sorten", SorteViewSet)
router.register("zelte", ZeltViewSet)
router.register("lampen", LampeViewSet)
router.register("abluft", AbluftViewSet)
router.register("duenger", DuengerViewSet)
router.register("duengeschemata", DuengeschemaViewSet)
