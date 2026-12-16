# -*- coding: utf-8 -*-
# Export Carte Web - extension QGIS
# Conception : Mounkang Souloukna
# Copyright (c) 2026 Mounkang Souloukna
# Licence : GNU GPL v2 ou ultérieure
import os

from qgis.PyQt.QtGui import QIcon, QPixmap
from qgis.PyQt.QtWidgets import QMessageBox

try:  # Qt6 et QGIS récents : QAction est dans QtGui
    from qgis.PyQt.QtGui import QAction
except ImportError:  # pragma: no cover - QGIS 3 plus anciens (Qt5)
    from qgis.PyQt.QtWidgets import QAction

from .dialog import DialogueExport, lancer_export, lire_reglages_projet, _exec

MENU = '&Export Carte Web'


class ExportCarteWeb:
    def __init__(self, iface):
        self.iface = iface
        self.actions = []

    def initGui(self):  # noqa: N802
        icone = QIcon(os.path.join(os.path.dirname(__file__), 'icon.png'))
        a = QAction(
            icone,
            'Exporter le projet en carte web...',
            self.iface.mainWindow(),
        )
        a.setToolTip('Transformer le projet QGIS en carte web (Leaflet)')
        a.triggered.connect(self.ouvrir)
        self.iface.addPluginToWebMenu(MENU, a)
        self.iface.addWebToolBarIcon(a)
        self.actions.append(a)

        b = QAction(
            icone,
            'Réexporter avec les derniers réglages',
            self.iface.mainWindow(),
        )
        b.setToolTip(
            'Refaire la carte web du projet sans ouvrir la boîte de dialogue'
        )
        b.triggered.connect(self.reexporter)
        self.iface.addPluginToWebMenu(MENU, b)
        self.actions.append(b)

        c = QAction('À propos de l\'extension', self.iface.mainWindow())
        c.triggered.connect(self.apropos)
        self.iface.addPluginToWebMenu(MENU, c)
        self.actions.append(c)

    def apropos(self):
        version = '?'
        try:
            with open(
                os.path.join(os.path.dirname(__file__), 'metadata.txt'),
                encoding='utf-8',
            ) as fh:
                for ligne in fh:
                    if ligne.startswith('version='):
                        version = ligne.split('=', 1)[1].strip()
        except OSError:
            pass
        boite = QMessageBox(self.iface.mainWindow())
        boite.setWindowTitle('Export Carte Web')
        logo = QPixmap(os.path.join(os.path.dirname(__file__), 'logo_128.png'))
        if not logo.isNull():
            boite.setIconPixmap(logo.scaledToWidth(96))
        boite.setWindowIcon(
            QIcon(os.path.join(os.path.dirname(__file__), 'icon.png'))
        )
        boite.setText(
            '<b>Export Carte Web %s</b><br><br>'
            'Transforme le projet QGIS ouvert en carte web autonome : '
            'couches, symbologie, '
            'légende, popups, graphiques et outils.<br><br>'
            'Conception : <b>Mounkang Souloukna</b><br>'
            'Copyright © 2026 Mounkang Souloukna. Logiciel libre sous '
            'licence GNU GPL v2 ou ultérieure.<br><br>'
            '<small>Composants intégrés : Leaflet (BSD 2 clauses), Chart.js '
            '(MIT), icônes Lucide (ISC), '
            'polices Figtree et Roboto (OFL 1.1).</small>' % version
        )
        _exec(boite)

    def unload(self):
        for a in self.actions:
            self.iface.removePluginWebMenu(MENU, a)
            self.iface.removeWebToolBarIcon(a)
        self.actions = []

    def ouvrir(self):
        d = DialogueExport(self.iface, self.iface.mainWindow())
        _exec(d)

    def reexporter(self):
        r = lire_reglages_projet()
        if not r:
            self.ouvrir()
            return
        lancer_export(self.iface, r, self.iface.mainWindow())
