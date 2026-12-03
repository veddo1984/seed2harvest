"""API für Grow-Planung und Tagebuch. Jeder User sieht nur seine eigenen Grows.

Anmeldung: Session (Web) oder Token (Android): POST /api/v1/token/ mit username und password,
danach Header „Authorization: Token <token>“.
"""
from django.db.models import Count, Q
from rest_framework import generics, mixins, permissions, routers, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from stammdaten.models import Hersteller

from . import analyse, dienste
from . import serializers as s
from .models import EintragFoto, Ernte, Grow, GrowHinweis, Pflanze, RosinPressung, TagebuchEintrag


def abgelehnt(text, code=status.HTTP_409_CONFLICT):
    return Response({"detail": text}, status=code)


class EigeneMixin:
    permission_classes = [permissions.IsAuthenticated]

    def eigene_grows(self):
        return Grow.objects.filter(user=self.request.user)


class GrowViewSet(EigeneMixin, viewsets.ModelViewSet):
    serializer_class = s.GrowSerializer

    def get_queryset(self):
        qs = self.eigene_grows().select_related("zelt__hersteller", "lampe", "abluft", "duengeschema")
        if self.request.query_params.get("status"):
            qs = qs.filter(status=self.request.query_params["status"])
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def perform_update(self, serializer):
        dienste.plan_geaendert(serializer.save())

    @action(detail=True, methods=["get", "post"], serializer_class=s.PflanzeSerializer)
    def pflanzen(self, request, pk=None):
        """GET: Pflanzen des Grows. POST: Topf anlegen, mit „anzahl“ gleich mehrere gleiche Töpfe."""
        grow = self.get_object()
        if request.method == "POST":
            ser = s.PflanzeSerializer(data=request.data, context=self.get_serializer_context())
            ser.is_valid(raise_exception=True)
            daten = dict(ser.validated_data)
            pflanzen = dienste.pflanzen_anlegen(grow, daten.pop("anzahl", 1), **daten)
            return Response(s.PflanzeSerializer(pflanzen, many=True).data, status=status.HTTP_201_CREATED)
        qs = grow.pflanzen.select_related("sorte__hersteller", "grow")
        return Response(s.PflanzeSerializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def analyse(self, request, pk=None):
        grow = self.get_object()
        try:
            hinweise = analyse.analyse_speichern(grow)
        except analyse.AnalyseFehler as e:
            return abgelehnt(str(e), status.HTTP_400_BAD_REQUEST)
        return Response(s.HinweisSerializer(hinweise, many=True).data)

    @action(detail=True, methods=["get"])
    def hinweise(self, request, pk=None):
        return Response(s.HinweisSerializer(self.get_object().hinweise.all(), many=True).data)

    @action(detail=True, methods=["post"])
    def starten(self, request, pk=None):
        grow = self.get_object()
        try:
            dienste.grow_starten(grow)
        except dienste.Abgelehnt as e:
            return Response({"detail": str(e), "hinweise": s.HinweisSerializer(grow.hinweise.all(), many=True).data},
                            status=status.HTTP_409_CONFLICT)
        return Response(s.GrowSerializer(grow, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["get", "post"], serializer_class=s.EintragSerializer)
    def eintraege(self, request, pk=None):
        """GET: Tagebuch (Filter: ?pflanze=<id>, ?von=JJJJ-MM-TT, ?bis=JJJJ-MM-TT). POST: neuer Eintrag."""
        grow = self.get_object()
        if request.method == "POST":
            if grow.status == Grow.Status.PLANUNG:
                return abgelehnt("Das Tagebuch startet, sobald der Grow gestartet ist.")
            ser = s.EintragSerializer(data=request.data, context={**self.get_serializer_context(), "grow": grow})
            ser.is_valid(raise_exception=True)
            eintrag = ser.save(grow=grow)
            dienste.nach_eintrag(eintrag)
            return Response(s.EintragSerializer(eintrag, context=self.get_serializer_context()).data,
                            status=status.HTTP_201_CREATED)
        qs = grow.eintraege.prefetch_related("duengergaben__duenger", "fotos").select_related("grow")
        p = request.query_params
        if p.get("pflanze"):
            qs = qs.filter(Q(pflanze_id=p["pflanze"]) | Q(pflanze__isnull=True))
        if p.get("von"):
            qs = qs.filter(zeitpunkt__date__gte=p["von"])
        if p.get("bis"):
            qs = qs.filter(zeitpunkt__date__lte=p["bis"])
        seite = self.paginate_queryset(qs)
        daten = s.EintragSerializer(seite, many=True, context=self.get_serializer_context()).data
        return self.get_paginated_response(daten)


class PflanzeViewSet(EigeneMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin,
                     viewsets.GenericViewSet):
    serializer_class = s.PflanzeSerializer

    def get_queryset(self):
        return Pflanze.objects.filter(grow__user=self.request.user).select_related("sorte__hersteller", "grow")

    def perform_update(self, serializer):
        dienste.plan_geaendert(serializer.save().grow)

    def perform_destroy(self, instance):
        grow = instance.grow
        if grow.status != Grow.Status.PLANUNG:
            from rest_framework.exceptions import ValidationError
            raise ValidationError("Pflanzen können nur in der Planung gelöscht werden.")
        instance.delete()
        dienste.plan_geaendert(grow)

    @action(detail=True, methods=["get", "put", "patch"], serializer_class=s.ErnteSerializer)
    def ernte(self, request, pk=None):
        pflanze = self.get_object()
        ernte = Ernte.objects.filter(pflanze=pflanze).first()
        if request.method == "GET":
            if not ernte:
                return Response({"detail": "Noch nicht geerntet."}, status=status.HTTP_404_NOT_FOUND)
            return Response(s.ErnteSerializer(ernte).data)
        if pflanze.grow.status == Grow.Status.PLANUNG:
            return abgelehnt("Der Grow ist noch nicht gestartet.")
        ser = s.ErnteSerializer(ernte, data=request.data, partial=request.method == "PATCH")
        ser.is_valid(raise_exception=True)
        ernte = ser.save(pflanze=pflanze)
        dienste.ernte_gespeichert(ernte)
        return Response(s.ErnteSerializer(ernte).data)

    @action(detail=True, methods=["get", "post"], serializer_class=s.RosinSerializer)
    def rosin(self, request, pk=None):
        pflanze = self.get_object()
        if request.method == "POST":
            ser = s.RosinSerializer(data=request.data)
            ser.is_valid(raise_exception=True)
            return Response(s.RosinSerializer(ser.save(pflanze=pflanze)).data, status=status.HTTP_201_CREATED)
        return Response(s.RosinSerializer(pflanze.rosin_pressungen.all(), many=True).data)


class HinweisViewSet(EigeneMixin, viewsets.ReadOnlyModelViewSet):
    serializer_class = s.HinweisSerializer

    def get_queryset(self):
        return GrowHinweis.objects.filter(grow__user=self.request.user).prefetch_related("pflanzen")

    @action(detail=True, methods=["post"])
    def bestaetigen(self, request, pk=None):
        """„Zur Kenntnis genommen“."""
        return Response(s.HinweisSerializer(dienste.hinweis_bestaetigen(self.get_object())).data)


class EintragViewSet(EigeneMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin,
                     viewsets.GenericViewSet):
    serializer_class = s.EintragSerializer

    def get_queryset(self):
        return (TagebuchEintrag.objects.filter(grow__user=self.request.user)
                .select_related("grow").prefetch_related("duengergaben__duenger", "fotos"))

    def perform_update(self, serializer):
        dienste.nach_eintrag(serializer.save())

    @action(detail=True, methods=["post"], serializer_class=s.FotoSerializer,
            parser_classes=[MultiPartParser, FormParser])
    def fotos(self, request, pk=None):
        eintrag = self.get_object()
        ser = s.FotoSerializer(data=request.data, context=self.get_serializer_context())
        ser.is_valid(raise_exception=True)
        ser.save(eintrag=eintrag)
        return Response(ser.data, status=status.HTTP_201_CREATED)


class FotoViewSet(EigeneMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin,
                  viewsets.GenericViewSet):
    serializer_class = s.FotoSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        return EintragFoto.objects.filter(eintrag__grow__user=self.request.user)


class RosinViewSet(EigeneMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin,
                   viewsets.GenericViewSet):
    serializer_class = s.RosinSerializer

    def get_queryset(self):
        return RosinPressung.objects.filter(pflanze__grow__user=self.request.user)


class SamenbankViewSet(viewsets.ReadOnlyModelViewSet):
    """Breeder mit mindestens einer aktiven Sorte (Schritt 3 der Planung)."""
    serializer_class = s.SamenbankSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None

    def get_queryset(self):
        return (Hersteller.objects.filter(ist_breeder=True)
                .annotate(anzahl_sorten=Count("sorten", filter=Q(sorten__aktiv=True)))
                .filter(anzahl_sorten__gt=0).order_by("name"))


class RegistrierenView(generics.CreateAPIView):
    """Neues Konto anlegen; liefert direkt den Token für die App."""
    serializer_class = s.RegistrierenSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"id": user.pk, "username": user.username, "token": token.key},
                        status=status.HTTP_201_CREATED)


router = routers.DefaultRouter()
router.register("grows", GrowViewSet, basename="grow")
router.register("pflanzen", PflanzeViewSet, basename="pflanze")
router.register("hinweise", HinweisViewSet, basename="hinweis")
router.register("eintraege", EintragViewSet, basename="eintrag")
router.register("fotos", FotoViewSet, basename="foto")
router.register("rosin", RosinViewSet, basename="rosin")
router.register("samenbanken", SamenbankViewSet, basename="samenbank")
