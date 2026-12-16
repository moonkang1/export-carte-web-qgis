# -*- coding: utf-8 -*-
# Export Carte Web - extension QGIS
# Conception : Mounkang Souloukna
# Copyright (c) 2026 Mounkang Souloukna
# Licence : GNU GPL v2 ou ultérieure
"""Export Carte Web : transforme le projet QGIS ouvert en carte web Leaflet
autonome.
"""


def classFactory(iface):  # noqa: N802 (nom imposé par QGIS)
    from .plugin import ExportCarteWeb

    return ExportCarteWeb(iface)
