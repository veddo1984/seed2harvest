"""Web-Oberfläche: Planung (Assistent), Analyse, Grow-Übersicht, Tagebuch, Ernte, Rosin."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from stammdaten.models import Hersteller, SchemaWoche, Sorte

from . import analyse, dienste
from .forms import (DuengerFormSet, EintragForm, ErnteForm, FotosForm, PflanzenFormSet, RegistrierenForm,
                    RosinForm, ToepfeForm, ZeltForm)
from .models import EintragFoto, Ernte, Grow, GrowHinweis, Pflanze, RosinPressung, TagebuchEintrag, erntetag_schaetzen

SCHRITTE = [("zelt", "Zelt"), ("toepfe", "Töpfe"), ("sorten", "Sorten"), ("analyse", "Analyse")]


def start(request):
    if request.user.is_authenticated:
        return redirect("grows:liste")
    return render(request, "start.html")


def registrieren(request):
    if request.user.is_authenticated:
        return redirect("grows:liste")
    form = RegistrierenForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Willkommen bei Seed2Harvest, {user}! Plane jetzt deinen ersten Grow.")
        return redirect("grows:liste")
    return render(request, "registration/registrieren.html", {"form": form})


def eigener_grow(request, pk):
    return get_object_or_404(Grow, pk=pk, user=request.user)


def nur_planung(request, grow):
    if grow.status != Grow.Status.PLANUNG:
        messages.info(request, "Dieser Grow läuft schon, der Plan kann nicht mehr geändert werden.")
        return redirect("grows:detail", grow.pk)
    return None


def assistent(grow, schritt, **context):
    return {"grow": grow, "schritte": SCHRITTE, "schritt": schritt,
            "schritt_nr": [s for s, _ in SCHRITTE].index(schritt) + 1, **context}


@login_required
def liste(request):
    grows = (request.user.grows.prefetch_related("pflanzen__sorte").select_related("zelt__hersteller"))
    return render(request, "grows/liste.html", {"grows": grows})


# ---------------------------------------------------------------- Planung

@login_required
def zelt(request, pk=None):
    grow = eigener_grow(request, pk) if pk else Grow(user=request.user)
    if pk and (umleitung := nur_planung(request, grow)):
        return umleitung
    form = ZeltForm(request.POST or None, instance=grow)
    if request.method == "POST" and form.is_valid():
        grow = form.save()
        dienste.plan_geaendert(grow)
        return redirect("grows:toepfe", grow.pk)
    return render(request, "grows/plan_zelt.html", assistent(grow, "zelt", form=form))


@login_required
def toepfe(request, pk):
    grow = eigener_grow(request, pk)
    if umleitung := nur_planung(request, grow):
        return umleitung
    form = ToepfeForm(request.POST or None)
    if request.method == "POST":
        if "loeschen" in request.POST:
            grow.pflanzen.filter(pk=request.POST["loeschen"]).delete()
            for i, p in enumerate(grow.pflanzen.order_by("nummer"), start=1):
                if p.nummer != i:
                    Pflanze.objects.filter(pk=p.pk).update(nummer=i)
            dienste.plan_geaendert(grow)
            return redirect("grows:toepfe", grow.pk)
        if form.is_valid():
            d = form.cleaned_data
            dienste.pflanzen_anlegen(grow, d["anzahl"], topf_liter=d["topf_liter"],
                                     topf_hoehe_cm=d["topf_hoehe_cm"])
            messages.success(request, f"{d['anzahl']} {'Topf' if d['anzahl'] == 1 else 'Töpfe'} angelegt.")
            return redirect("grows:toepfe", grow.pk)
    return render(request, "grows/plan_toepfe.html",
                  assistent(grow, "toepfe", form=form, pflanzen=grow.pflanzen.order_by("nummer")))


@login_required
def sorten(request, pk):
    grow = eigener_grow(request, pk)
    if umleitung := nur_planung(request, grow):
        return umleitung
    qs = grow.pflanzen.select_related("sorte__hersteller").order_by("nummer")
    if not qs.exists():
        messages.info(request, "Lege zuerst mindestens einen Topf an.")
        return redirect("grows:toepfe", grow.pk)
    formset = PflanzenFormSet(request.POST or None, queryset=qs)
    if request.method == "POST" and formset.is_valid():
        formset.save()
        dienste.plan_geaendert(grow)
        return redirect("grows:analyse", grow.pk)
    # Sorten je Samenbank für die Auswahl im Browser
    breeder = (Hersteller.objects.filter(ist_breeder=True, sorten__aktiv=True).distinct().order_by("name"))
    sorten_daten = {}
    for s in Sorte.objects.filter(aktiv=True).order_by("name").values("id", "name", "auto", "hersteller_id"):
        sorten_daten.setdefault(s["hersteller_id"], []).append([s["id"], s["name"], s["auto"]])
    return render(request, "grows/plan_sorten.html",
                  assistent(grow, "sorten", formset=formset, breeder=breeder, sorten_daten=sorten_daten))


@login_required
def analyse_seite(request, pk):
    grow = eigener_grow(request, pk)
    if grow.status == Grow.Status.PLANUNG:
        try:
            analyse.analyse_speichern(grow)
        except analyse.AnalyseFehler as e:
            messages.warning(request, str(e))
            return redirect("grows:toepfe" if grow.hoehe_cm else "grows:zelt", grow.pk)
    pflanzen = list(grow.pflanzen.select_related("sorte").order_by("nummer"))
    for p in pflanzen:
        p.erntetag = erntetag_schaetzen(p, grow.startdatum)
        p.nutzbar = analyse.nutzbare_hoehe_cm(grow, p)
    hinweise = grow.hinweise.prefetch_related("pflanzen")
    return render(request, "grows/plan_analyse.html",
                  assistent(grow, "analyse", hinweise=hinweise, pflanzen=pflanzen,
                            lampenraum=analyse.lampenraum_cm(grow)))


@login_required
@require_POST
def bestaetigen(request, pk):
    hinweis = get_object_or_404(GrowHinweis, pk=pk, grow__user=request.user)
    dienste.hinweis_bestaetigen(hinweis)
    ziel = request.POST.get("weiter") or reverse("grows:analyse", args=[hinweis.grow_id])
    if not ziel.startswith("/"):
        ziel = reverse("grows:analyse", args=[hinweis.grow_id])
    return redirect(f"{ziel}#hinweise")


@login_required
@require_POST
def starten(request, pk):
    grow = eigener_grow(request, pk)
    try:
        dienste.grow_starten(grow)
    except dienste.Abgelehnt as e:
        messages.warning(request, str(e))
        return redirect("grows:analyse", grow.pk)
    messages.success(request, "Dein Grow ist gestartet. Viel Erfolg! Halte ihn jetzt im Tagebuch fest.")
    return redirect("grows:detail", grow.pk)


@login_required
@require_POST
def loeschen(request, pk):
    grow = eigener_grow(request, pk)
    name = grow.name
    for foto in EintragFoto.objects.filter(eintrag__grow=grow):
        foto.delete()
    grow.delete()
    messages.success(request, f"„{name}“ wurde gelöscht.")
    return redirect("grows:liste")


# ---------------------------------------------------------------- Laufender Grow

@login_required
def detail(request, pk):
    grow = eigener_grow(request, pk)
    if grow.status == Grow.Status.PLANUNG:
        return redirect("grows:analyse" if grow.analysiert_am else "grows:toepfe", grow.pk)
    pflanzen = list(grow.pflanzen.select_related("sorte__hersteller").prefetch_related("rosin_pressungen")
                    .order_by("nummer"))
    for p in pflanzen:
        p.ernte_obj = Ernte.objects.filter(pflanze=p).first()
        p.erntetag = erntetag_schaetzen(p, grow.startdatum)
        p.foto = p.letztes_foto
    eintraege = grow.eintraege.select_related("pflanze__sorte").prefetch_related("fotos", "duengergaben__duenger")
    # Höhenverlauf je Pflanze für das Diagramm
    verlauf = []
    for p in pflanzen:
        punkte = [{"x": e.zeitpunkt.date().isoformat(), "y": e.hoehe_cm}
                  for e in p.eintraege.filter(hoehe_cm__isnull=False).order_by("zeitpunkt")]
        if punkte:
            verlauf.append({"label": str(p), "data": punkte})
    # Hinweise aus dem Tagebuch; die Hinweise der Planung stehen unter „Plan & Analyse“
    offene = grow.hinweise.filter(bestaetigt_am__isnull=True, regel__in=analyse.TAGEBUCH_REGELN).prefetch_related("pflanzen")
    return render(request, "grows/detail.html", {
        "grow": grow, "pflanzen": pflanzen, "eintraege": eintraege, "hinweise": offene,
        "verlauf": verlauf, "pflanzen_offen": [p for p in pflanzen if not p.ernte_obj]})


def schema_vorschlag(grow):
    """Gaben der passenden Düngeschema-Woche (Woche = Tag des Grows / 7)."""
    if not grow.duengeschema_id or not grow.tag:
        return None, []
    woche = (SchemaWoche.objects.filter(schema=grow.duengeschema, woche_nr=(grow.tag - 1) // 7)
             .prefetch_related("gaben__duenger").first())
    if not woche:
        return None, []
    return woche, [{"duenger": g.duenger_id, "menge": g.menge, "einheit": g.einheit}
                   for g in woche.gaben.all() if g.menge and not g.alternative_zu_id]


@login_required
def eintrag(request, pk, eintrag_pk=None):
    grow = eigener_grow(request, pk)
    if grow.status == Grow.Status.PLANUNG:
        messages.info(request, "Das Tagebuch startet, sobald der Grow gestartet ist.")
        return redirect("grows:analyse", grow.pk)
    obj = get_object_or_404(TagebuchEintrag, pk=eintrag_pk, grow=grow) if eintrag_pk else TagebuchEintrag(grow=grow)
    initial = {}
    if not eintrag_pk and request.GET.get("pflanze"):
        initial["pflanze"] = request.GET["pflanze"]
    woche, vorschlag = (None, []) if eintrag_pk else schema_vorschlag(grow)
    form = EintragForm(request.POST or None, instance=obj, grow=grow, initial=initial)
    gaben = DuengerFormSet(request.POST or None, instance=obj, prefix="gaben",
                           initial=vorschlag if request.GET.get("schema") else None)
    if vorschlag and request.GET.get("schema"):
        gaben.extra = len(vorschlag) + 1
    fotos = FotosForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid() and gaben.is_valid() and fotos.is_valid():
        with transaction.atomic():
            obj = form.save()
            gaben.instance = obj
            gaben.save()
            for datei in fotos.cleaned_data["fotos"]:
                EintragFoto.objects.create(eintrag=obj, bild=datei)
            for foto_id in request.POST.getlist("foto_loeschen"):
                if f := obj.fotos.filter(pk=foto_id).first():
                    f.delete()
        dienste.nach_eintrag(obj)
        messages.success(request, "Eintrag gespeichert.")
        return redirect(f"{reverse('grows:detail', args=[grow.pk])}#tagebuch")
    return render(request, "grows/eintrag.html", {"grow": grow, "form": form, "gaben": gaben, "fotos": fotos,
                                                  "eintrag": obj, "woche": woche, "vorschlag": vorschlag})


@login_required
@require_POST
def eintrag_loeschen(request, pk, eintrag_pk):
    obj = get_object_or_404(TagebuchEintrag, pk=eintrag_pk, grow__pk=pk, grow__user=request.user)
    for f in obj.fotos.all():
        f.delete()
    obj.delete()
    messages.success(request, "Eintrag gelöscht.")
    return redirect(f"{reverse('grows:detail', args=[pk])}#tagebuch")


@login_required
def ernte(request, pflanze_pk):
    pflanze = get_object_or_404(Pflanze, pk=pflanze_pk, grow__user=request.user)
    if pflanze.grow.status == Grow.Status.PLANUNG:
        return redirect("grows:analyse", pflanze.grow_id)
    obj = Ernte.objects.filter(pflanze=pflanze).first() or Ernte(pflanze=pflanze)
    form = ErnteForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        dienste.ernte_gespeichert(obj)
        messages.success(request, f"Ernte von {pflanze} gespeichert.")
        return redirect("grows:detail", pflanze.grow_id)
    return render(request, "grows/ernte.html", {"pflanze": pflanze, "grow": pflanze.grow, "form": form,
                                                "ernte": obj if obj.pk else None})


@login_required
def rosin(request, pflanze_pk, rosin_pk=None):
    pflanze = get_object_or_404(Pflanze, pk=pflanze_pk, grow__user=request.user)
    obj = get_object_or_404(RosinPressung, pk=rosin_pk, pflanze=pflanze) if rosin_pk else RosinPressung(pflanze=pflanze)
    form = RosinForm(request.POST or None, instance=obj, initial={"bewertung": 5})
    if request.method == "POST":
        if "loeschen" in request.POST and obj.pk:
            obj.delete()
            return redirect("grows:rosin", pflanze.pk)
        if form.is_valid():
            form.save()
            messages.success(request, "Pressung gespeichert.")
            return redirect("grows:rosin", pflanze.pk)
    return render(request, "grows/rosin.html", {"pflanze": pflanze, "grow": pflanze.grow, "form": form,
                                                "pressung": obj, "pressungen": pflanze.rosin_pressungen.all()})
