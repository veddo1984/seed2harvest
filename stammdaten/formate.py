"""Dateiformate für den CSV-Import/-Export im Admin."""
from import_export.formats.base_formats import CSV, XLSX


class SemikolonCSV(CSV):
    """CSV im Excel-freundlichen deutschen Format.

    Import: erkennt `;` oder `,` als Trennzeichen automatisch (anhand der Kopfzeile).
    Export: `;` als Trennzeichen und UTF-8 mit BOM, damit Excel Umlaute korrekt anzeigt.
    """

    def get_title(self):
        return "csv"

    def create_dataset(self, in_stream, **kwargs):
        if isinstance(in_stream, bytes):
            in_stream = in_stream.decode(self.encoding or "utf-8-sig")
        in_stream = in_stream.lstrip("﻿")
        kopf = in_stream.split("\n", 1)[0]
        kwargs.setdefault("delimiter", ";" if kopf.count(";") >= kopf.count(",") else ",")
        return super().create_dataset(in_stream, **kwargs)

    def export_data(self, dataset, **kwargs):
        kwargs.setdefault("delimiter", ";")
        return "﻿" + super().export_data(dataset, **kwargs)


FORMATE = [SemikolonCSV, XLSX]
