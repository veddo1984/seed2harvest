from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from stammdaten.models import Abluft, Duenger, Duengeschema, Hersteller, Lampe, Sorte, Zelt

from .models import (DuengerGabe, EintragFoto, Ernte, Grow, GrowHinweis, Pflanze, RosinPressung, TagebuchEintrag,
                     erntetag_schaetzen)


def slug_feld(model, **kwargs):
    return serializers.SlugRelatedField(slug_field="slug", queryset=model.objects.filter(aktiv=True),
                                        allow_null=True, required=False, **kwargs)


class GrowSerializer(serializers.ModelSerializer):
    zelt = slug_feld(Zelt)
    lampe = slug_feld(Lampe)
    abluft = slug_feld(Abluft)
    duengeschema = slug_feld(Duengeschema)
    breite_cm = serializers.IntegerField(read_only=True)
    tiefe_cm = serializers.IntegerField(read_only=True)
    hoehe_cm = serializers.IntegerField(read_only=True)
    zelt_bezeichnung = serializers.CharField(read_only=True)
    tag = serializers.IntegerField(read_only=True)
    kann_starten = serializers.BooleanField(read_only=True)
    offene_warnungen = serializers.SerializerMethodField()
    anzahl_pflanzen = serializers.SerializerMethodField()

    class Meta:
        model = Grow
        fields = ("id", "name", "status", "zelt", "zelt_hersteller", "zelt_breite_cm", "zelt_tiefe_cm",
                  "zelt_hoehe_cm", "breite_cm", "tiefe_cm", "hoehe_cm", "zelt_bezeichnung", "lampe", "abluft",
                  "duengeschema", "substrat", "geplanter_start", "gestartet_am", "abgeschlossen_am", "tag",
                  "analysiert_am", "kann_starten", "offene_warnungen", "anzahl_pflanzen", "notiz",
                  "erstellt_am", "geaendert_am")
        read_only_fields = ("status", "gestartet_am", "abgeschlossen_am", "analysiert_am")

    def get_offene_warnungen(self, obj):
        return obj.offene_warnungen.count()

    def get_anzahl_pflanzen(self, obj):
        return obj.pflanzen.count()

    def validate(self, attrs):
        zelt = attrs.get("zelt", getattr(self.instance, "zelt", None))
        hoehe = attrs.get("zelt_hoehe_cm", getattr(self.instance, "zelt_hoehe_cm", None))
        if not zelt and not hoehe:
            raise serializers.ValidationError(
                {"zelt_hoehe_cm": "Bitte ein Zelt aus den Stammdaten wählen oder die Höhe des Zelts angeben."})
        return attrs


class PflanzeSerializer(serializers.ModelSerializer):
    sorte = slug_feld(Sorte)
    sorte_name = serializers.CharField(read_only=True)
    breeder = serializers.CharField(source="sorte.hersteller.name", read_only=True, default=None)
    ist_auto = serializers.BooleanField(read_only=True)
    topf_hoehe = serializers.IntegerField(read_only=True)
    letzte_hoehe = serializers.FloatField(read_only=True)
    erntetag_geschaetzt = serializers.SerializerMethodField()
    anzahl = serializers.IntegerField(write_only=True, required=False, min_value=1, max_value=50,
                                      help_text="Beim Anlegen: so viele gleiche Töpfe anlegen.")

    class Meta:
        model = Pflanze
        fields = ("id", "grow", "nummer", "bezeichnung", "topf_liter", "topf_hoehe_cm", "topf_hoehe", "sorte",
                  "sorte_freitext", "sorte_name", "breeder", "autoflower", "ist_auto", "wachstum_wochen_geplant",
                  "phase", "keimung_am", "bluete_ab", "geerntet_am", "letzte_hoehe", "erntetag_geschaetzt", "anzahl")
        read_only_fields = ("grow", "nummer")

    def get_erntetag_geschaetzt(self, obj):
        tag = erntetag_schaetzen(obj, obj.grow.startdatum)
        return tag.isoformat() if tag else None


class HinweisSerializer(serializers.ModelSerializer):
    pflanzen = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    bestaetigt = serializers.BooleanField(read_only=True)

    class Meta:
        model = GrowHinweis
        fields = ("id", "regel", "schwere", "titel", "text", "pflanzen", "werte", "bestaetigt", "bestaetigt_am")
        read_only_fields = fields


class DuengerGabeSerializer(serializers.ModelSerializer):
    duenger = slug_feld(Duenger)
    duenger_name = serializers.CharField(read_only=True)

    class Meta:
        model = DuengerGabe
        fields = ("id", "duenger", "duenger_freitext", "duenger_name", "menge", "einheit")

    def validate(self, attrs):
        if not attrs.get("duenger") and not attrs.get("duenger_freitext"):
            raise serializers.ValidationError("Bitte einen Dünger wählen oder eintragen.")
        return attrs


class FotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = EintragFoto
        fields = ("id", "bild", "beschreibung", "hochgeladen_am")


class EintragSerializer(serializers.ModelSerializer):
    duengergaben = DuengerGabeSerializer(many=True, required=False)
    fotos = FotoSerializer(many=True, read_only=True)
    vpd_kpa = serializers.FloatField(read_only=True)
    tag = serializers.IntegerField(read_only=True)
    massnahmen = serializers.ListField(
        child=serializers.ChoiceField(choices=TagebuchEintrag.Massnahme.choices), required=False)

    class Meta:
        model = TagebuchEintrag
        fields = ("id", "grow", "pflanze", "zeitpunkt", "tag", "phase", "hoehe_cm", "temperatur_c",
                  "luftfeuchte_prozent", "vpd_kpa", "ph", "ec_ms_cm", "wasser_l", "licht_h", "lampe_dimmung_prozent",
                  "lampe_abstand_cm", "massnahmen", "notiz", "duengergaben", "fotos")
        read_only_fields = ("grow",)

    def validate_pflanze(self, pflanze):
        grow = self.context.get("grow") or getattr(self.instance, "grow", None)
        if pflanze and grow and pflanze.grow_id != grow.pk:
            raise serializers.ValidationError("Diese Pflanze gehört nicht zu diesem Grow.")
        return pflanze

    @transaction.atomic
    def create(self, validated_data):
        gaben = validated_data.pop("duengergaben", [])
        eintrag = super().create(validated_data)
        for g in gaben:
            DuengerGabe.objects.create(eintrag=eintrag, **g)
        return eintrag

    @transaction.atomic
    def update(self, instance, validated_data):
        gaben = validated_data.pop("duengergaben", None)
        eintrag = super().update(instance, validated_data)
        if gaben is not None:  # Liste wird komplett ersetzt
            eintrag.duengergaben.all().delete()
            for g in gaben:
                DuengerGabe.objects.create(eintrag=eintrag, **g)
        return eintrag


class ErnteSerializer(serializers.ModelSerializer):
    trocknungsverlust_prozent = serializers.FloatField(read_only=True)
    gramm_pro_liter = serializers.FloatField(read_only=True)
    gramm_pro_watt = serializers.FloatField(read_only=True)
    trocknungsdauer_tage = serializers.IntegerField(read_only=True)

    class Meta:
        model = Ernte
        fields = ("pflanze", "geerntet_am", "nassgewicht_g", "trockengewicht_g", "trocken_am", "notiz",
                  "trocknungsverlust_prozent", "gramm_pro_liter", "gramm_pro_watt", "trocknungsdauer_tage")
        read_only_fields = ("pflanze",)


class RosinSerializer(serializers.ModelSerializer):
    ausbeute_prozent = serializers.FloatField(read_only=True)

    class Meta:
        model = RosinPressung
        fields = ("id", "pflanze", "datum", "material", "einsatz_g", "ausbeute_g", "ausbeute_prozent",
                  "temperatur_c", "dauer_s", "bewertung", "notiz")
        read_only_fields = ("pflanze",)


class SamenbankSerializer(serializers.ModelSerializer):
    anzahl_sorten = serializers.IntegerField(read_only=True)

    class Meta:
        model = Hersteller
        fields = ("id", "name", "website", "anzahl_sorten")


class RegistrierenSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate_username(self, wert):
        if get_user_model().objects.filter(username__iexact=wert).exists():
            raise serializers.ValidationError("Dieser Benutzername ist schon vergeben.")
        return wert

    def validate(self, attrs):
        user = get_user_model()(username=attrs["username"], email=attrs["email"])
        try:
            validate_password(attrs["password"], user)
        except DjangoValidationError as e:
            raise serializers.ValidationError({"password": list(e.messages)})
        return attrs

    def create(self, validated_data):
        return get_user_model().objects.create_user(**validated_data)
