from rest_framework import serializers

from .models import Abluft, Duenger, Duengeschema, Lampe, SchemaGabe, SchemaWoche, Sorte, Zelt


class StammdatenSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source="slug", read_only=True)
    hersteller = serializers.CharField(source="hersteller.name", read_only=True)

    class Meta:
        exclude = ("slug", "erstellt_am")


def serializer_fuer(model_cls):
    meta = type("Meta", (StammdatenSerializer.Meta,), {"model": model_cls})
    return type(f"{model_cls.__name__}Serializer", (StammdatenSerializer,), {"Meta": meta})


SorteSerializer = serializer_fuer(Sorte)
ZeltSerializer = serializer_fuer(Zelt)
LampeSerializer = serializer_fuer(Lampe)
AbluftSerializer = serializer_fuer(Abluft)
DuengerSerializer = serializer_fuer(Duenger)


class SchemaGabeSerializer(serializers.ModelSerializer):
    duenger_id = serializers.CharField(source="duenger.slug")
    duenger_name = serializers.CharField(source="duenger.name")
    alternative_zu = serializers.CharField(source="alternative_zu.slug", default=None)

    class Meta:
        model = SchemaGabe
        fields = ("duenger_id", "duenger_name", "menge", "einheit", "alternative_zu")


class SchemaWocheSerializer(serializers.ModelSerializer):
    gaben = SchemaGabeSerializer(many=True)

    class Meta:
        model = SchemaWoche
        fields = ("woche_nr", "phase", "label", "licht_h", "ec_ms_cm", "hinweis", "gaben")


class DuengeschemaSerializer(StammdatenSerializer):
    wochen = SchemaWocheSerializer(many=True)

    class Meta(StammdatenSerializer.Meta):
        model = Duengeschema
