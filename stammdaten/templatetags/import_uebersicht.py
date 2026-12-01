from django import template
from django.contrib import admin
from django.urls import reverse

from stammdaten.muster import MusterCsvMixin

register = template.Library()


@register.simple_tag(takes_context=True)
def import_kategorien(context):
    """Alle Kategorien mit CSV-Import für die Übersicht auf der Admin-Startseite."""
    request = context["request"]
    zeilen = []
    for model, model_admin in admin.site._registry.items():
        if not isinstance(model_admin, MusterCsvMixin) or not model_admin.has_import_permission(request):
            continue
        opts = model._meta
        zeilen.append({
            "name": str(opts.verbose_name_plural),
            "liste": reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist"),
            "import": reverse(f"admin:{opts.app_label}_{opts.model_name}_import"),
            "muster": model_admin.muster_links(),
            "anzahl": model._default_manager.count(),
        })
    return sorted(zeilen, key=lambda z: z["name"])
