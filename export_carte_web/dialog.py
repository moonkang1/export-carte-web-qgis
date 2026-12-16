# -*- coding: utf-8 -*-
# Export Carte Web - extension QGIS
# Conception : Mounkang Souloukna
# Copyright (c) 2026 Mounkang Souloukna
# Licence : GNU GPL v2 ou ultérieure
"""Boîte de dialogue de l'extension Export Carte Web."""

import json
import os
import tempfile

from qgis.PyQt.QtCore import Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QColor, QIcon
from qgis.PyQt.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QTabWidget,
    QWidget,
    QLineEdit,
    QPlainTextEdit,
    QComboBox,
    QCheckBox,
    QSpinBox,
    QPushButton,
    QToolButton,
    QFileDialog,
    QTreeWidget,
    QTreeWidgetItem,
    QHeaderView,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressDialog,
    QApplication,
    QAbstractItemView,
    QGroupBox,
)
from qgis.core import QgsProject, QgsSettings, Qgis

from . import exporter, webgen

try:
    from qgis.gui import QgsColorButton
except ImportError:  # pragma: no cover
    QgsColorButton = None

CLE = 'ExportCarteWeb'
VERSION_REGLAGES = 4
CONCEPTEUR = 'Mounkang Souloukna'
NOMS_FONDS = [(k, webgen.FONDS[k]['nom']) for k in webgen.ORDRE_FONDS]
POSITIONS = [
    ('topright', 'En haut à droite'),
    ('topleft', 'En haut à gauche'),
    ('bottomright', 'En bas à droite'),
    ('bottomleft', 'En bas à gauche'),
]

# Valeurs par défaut (modifiables dans la boîte de dialogue, puis mémorisées)
DEFAUTS = {
    'titre': '',
    'sous_titre': '',
    'sources': '',
    'description': '',
    'auteur': 'Mounkang Souloukna',
    'libelle_auteur': 'Conception',
    'organisation': '',
    'contact': '',
    'auteur_bandeau': True,
    'date': True,
    'logo': '',
    'logo_droite': '',
    'couleur': '#007AC2',
    'couleur_bandeau': '#FFFFFF',
    'couleur_texte': '#151515',
    'police': 'Figtree',
    'bandeau': True,
    'pied': True,
    'panneau_pos': 'topright',
    'panneau_replie': False,
    'legende': True,
    'legende_dans_panneau': False,
    'legende_pos': 'bottomright',
    'legende_repliee': False,
    'mini_pos': 'bottomleft',
    'fond': 'esri_topo',
    'fonds_proposes': list(webgen.ORDRE_FONDS),
    'fonds_perso': [],
    'emprise': 'canevas',
    'filtrer_emprise': False,
    'groupes': True,
    'controle_couches': True,
    'echelle': True,
    'bouton_emprise': True,
    'o_plein_ecran': True,
    'o_mesure': True,
    'o_recherche': True,
    'o_localiser': True,
    'o_coordonnees': True,
    'o_mini_carte': False,
    'o_imprimer': True,
    'o_apropos': True,
    'fichier_unique': False,
    'geojson': False,
    'ouvrir': True,
    'precision': 6,
    'simplifier': 1,
    'graphiques': [],
    'graphiques_pos': 'bottomleft',
    'graphiques_replies': False,
    'disposition': 'laterale',
    'theme': 'clair',
    'accueil': False,
    'o_tableau': True,
    'o_partage': True,
    'o_theme': True,
    'o_signets': True,
}
# Charte graphique par défaut, inspirée d'Esri (Calcite) : bleu Esri, gris
# neutres, police libre Figtree
CHARTE = {
    k: DEFAUTS[k]
    for k in ('couleur', 'couleur_bandeau', 'couleur_texte', 'police')
}
DISPOSITIONS = [
    ('laterale', 'Panneau latéral à onglets (recommandé)'),
    ('flottante', 'Panneaux flottants sur la carte'),
]
THEMES = [('clair', 'Clair'), ('sombre', 'Sombre')]
TYPES_GRAPH = [
    ('barres', 'Barres verticales'),
    ('barresH', 'Barres horizontales'),
    ('secteurs', 'Secteurs'),
    ('anneau', 'Anneau'),
]
AGREGATS = [
    ('nombre', 'Nombre d\'entités'),
    ('somme', 'Somme de'),
    ('moyenne', 'Moyenne de'),
]
# Réglages personnels mémorisés d'un projet à l'autre
PERSONNELS = (
    'auteur',
    'libelle_auteur',
    'organisation',
    'contact',
    'logo',
    'logo_droite',
    'couleur',
    'couleur_bandeau',
    'couleur_texte',
    'police',
    'dossier',
)


def _exec(dlg):
    return dlg.exec()


def lire_reglages_projet(projet=None):
    projet = projet or QgsProject.instance()
    texte, ok = projet.readEntry(CLE, 'reglages', '')
    if not ok or not texte:
        return None
    try:
        return json.loads(texte)
    except ValueError:
        return None


def ecrire_reglages_projet(reglages, projet=None):
    projet = projet or QgsProject.instance()
    projet.writeEntry(
        CLE, 'reglages', json.dumps(reglages, ensure_ascii=False)
    )


def reglages_personnels():
    s = QgsSettings()
    out = {}
    for k in PERSONNELS:
        v = s.value(CLE + '/' + k, None)
        if v not in (None, ''):
            out[k] = v
    return out


def completer(reglages):
    """Ajoute les valeurs par défaut manquantes (réglages d'une ancienne
    version).
    """
    r = dict(DEFAUTS)
    r.update(reglages_personnels())
    reglages = dict(reglages or {})
    if reglages and 'version_reglages' not in reglages:
        # Réglages enregistrés par une préversion : ces champs n'avaient pas
        # été choisis
        for k in ('auteur', 'organisation', 'simplifier', 'logo'):
            if not reglages.get(k):
                reglages.pop(k, None)
    r.update(reglages)
    # Valeurs par défaut d'anciennes versions, jamais choisies par
    # l'utilisateur
    if (
        int(reglages.get('version_reglages', 0) or 0) < 3
        and r.get('libelle_auteur') == 'Réalisée par'
    ):
        r['libelle_auteur'] = 'Conception'
    # Anciennes couleurs par défaut (bandeau bleu clair, Roboto) : passage à la
    # charte Esri
    if (
        int(reglages.get('version_reglages', 0) or 0) < 4
        and 'couleur_bandeau' not in reglages
        and (r.get('couleur') or '').upper() == '#00B2E3'
        and (r.get('couleur_texte') or '').upper() == '#FFFFFF'
    ):
        r.update(
            couleur=CHARTE['couleur'],
            couleur_bandeau=CHARTE['couleur_bandeau'],
            couleur_texte=CHARTE['couleur_texte'],
        )
        if r.get('police') == 'Roboto':
            r['police'] = CHARTE['police']
    return r


def emprise_du_canevas(iface):
    try:
        cv = iface.mapCanvas()
        return cv.extent(), cv.mapSettings().destinationCrs()
    except Exception:
        return None


def lancer_export(iface, reglages, parent=None, apercu=False):
    """Exporte avec une barre de progression.

    Retourne le chemin de index.html ou None.

    apercu : export dans un dossier temporaire, sans enregistrer les réglages.
    """
    projet = QgsProject.instance()
    reglages = completer(reglages)
    if apercu:
        reglages['dossier'] = tempfile.mkdtemp(prefix='apercu_carte_web_')
        reglages['ouvrir'] = True
    prog = QProgressDialog(
        'Préparation de la carte web...', 'Annuler', 0, 100, parent
    )
    prog.setWindowTitle('Export Carte Web')
    prog.setWindowModality(Qt.WindowModality.WindowModal)
    prog.setMinimumDuration(300)
    prog.setValue(0)

    def progression(texte, i, n):
        prog.setLabelText(texte)
        prog.setValue(int(100 * i / max(n, 1)))
        QApplication.processEvents()
        return not prog.wasCanceled()

    try:
        index, avert = exporter.exporter(
            projet, reglages, emprise_du_canevas(iface), progression
        )
    except exporter.ExportAnnule:
        prog.close()
        iface.messageBar().pushMessage(
            'Export Carte Web',
            'Export annulé.',
            level=Qgis.MessageLevel.Info,
            duration=4,
        )
        return None
    except Exception as e:
        prog.close()
        QMessageBox.critical(
            parent, 'Export Carte Web', 'L\'export a échoué :\n%s' % e
        )
        exporter.journal(
            'Échec de l\'export : %s' % e, Qgis.MessageLevel.Critical
        )
        return None
    prog.setValue(100)
    prog.close()

    if not apercu:
        reglages['version_reglages'] = VERSION_REGLAGES
        ecrire_reglages_projet(reglages, projet)
        s = QgsSettings()
        for k in PERSONNELS:
            s.setValue(CLE + '/' + k, reglages.get(k, ''))

    if reglages.get('ouvrir', True):
        QDesktopServices.openUrl(QUrl.fromLocalFile(index))

    if apercu:
        iface.messageBar().pushMessage(
            'Export Carte Web',
            'Aperçu ouvert dans le navigateur (dossier temporaire).',
            level=Qgis.MessageLevel.Info,
            duration=5,
        )
        return index
    if avert:
        QMessageBox.warning(
            parent,
            'Export Carte Web',
            'Carte web créée :\n%s\n\nPoints à vérifier :\n- %s'
            % (index, '\n- '.join(avert[:15])),
        )
    else:
        iface.messageBar().pushMessage(
            'Export Carte Web',
            'Carte web créée : %s' % index,
            level=Qgis.MessageLevel.Success,
            duration=8,
        )
    return index


def _bouton_couleur(valeur):
    if QgsColorButton is not None:
        b = QgsColorButton()
        b.setAllowOpacity(False)
        b.setColor(QColor(valeur))
        b.setMinimumWidth(90)
        return b
    e = QLineEdit(valeur)
    e.setPlaceholderText('#RRGGBB')
    return e


def _lire_couleur(w):
    if QgsColorButton is not None and isinstance(w, QgsColorButton):
        return w.color().name().upper()
    return w.text().strip()


def _ecrire_couleur(w, v):
    if QgsColorButton is not None and isinstance(w, QgsColorButton):
        w.setColor(QColor(v))
    else:
        w.setText(v)


class DialoguePopup(QDialog):
    """Réglages de la popup et de la recherche pour une couche."""

    def __init__(self, couche, reglage, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Popup : %s' % couche.name())
        self.resize(440, 680)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel('Champs affichés dans la popup :'))
        self.liste = QListWidget()
        choisis = reglage.get('champs')
        if choisis is None:
            choisis = exporter.champs_par_defaut(couche)
        for i, f in enumerate(couche.fields()):
            alias = couche.attributeDisplayName(i)
            texte = (
                f.name()
                if alias == f.name()
                else '%s (%s)' % (alias, f.name())
            )
            it = QListWidgetItem(texte)
            it.setData(Qt.ItemDataRole.UserRole, f.name())
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(
                Qt.CheckState.Checked
                if f.name() in choisis
                else Qt.CheckState.Unchecked
            )
            self.liste.addItem(it)
        lay.addWidget(self.liste)
        h = QHBoxLayout()
        b1 = QPushButton('Tout')
        b2 = QPushButton('Aucun')
        b1.clicked.connect(lambda: self._tout(Qt.CheckState.Checked))
        b2.clicked.connect(lambda: self._tout(Qt.CheckState.Unchecked))
        h.addWidget(b1)
        h.addWidget(b2)
        h.addStretch()
        lay.addLayout(h)
        f = QFormLayout()
        self.titre = QComboBox()
        self.titre.addItem('(nom de la couche)', '')
        for i, fl in enumerate(couche.fields()):
            self.titre.addItem(couche.attributeDisplayName(i), fl.name())
        self.titre.setCurrentIndex(
            max(0, self.titre.findData(reglage.get('titre_champ') or ''))
        )
        f.addRow('Titre de la popup', self.titre)
        self.vides = QCheckBox('Masquer les champs sans valeur')
        self.vides.setChecked(reglage.get('masquer_vides', True))
        f.addRow('', self.vides)
        self.recherche = QCheckBox('Inclure cette couche dans la recherche')
        self.recherche.setChecked(reglage.get('recherche', True))
        f.addRow('', self.recherche)
        self.infobulle = QCheckBox(
            'Utiliser l\'infobulle HTML définie dans QGIS (Propriétés > '
            'Affichage)'
        )
        try:
            a_infobulle = bool((couche.mapTipTemplate() or '').strip())
        except Exception:
            a_infobulle = False
        self.infobulle.setEnabled(a_infobulle)
        self.infobulle.setChecked(
            a_infobulle and reglage.get('infobulle', False)
        )
        if not a_infobulle:
            self.infobulle.setToolTip(
                'Aucune infobulle n\'est définie pour cette couche dans QGIS.'
            )
        f.addRow('', self.infobulle)
        lay.addLayout(f)
        g = QGroupBox(
            'Graphique dans la popup (champs numériques, facultatif)'
        )
        gl = QVBoxLayout(g)
        self.graph_champs = QListWidget()
        self.graph_champs.setMaximumHeight(110)
        gp = reglage.get('graph_popup') or {}
        for i, fl in enumerate(couche.fields()):
            if not fl.isNumeric():
                continue
            it = QListWidgetItem(couche.attributeDisplayName(i))
            it.setData(Qt.ItemDataRole.UserRole, fl.name())
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(
                Qt.CheckState.Checked
                if fl.name() in (gp.get('champs') or [])
                else Qt.CheckState.Unchecked
            )
            self.graph_champs.addItem(it)
        if not self.graph_champs.count():
            gl.addWidget(QLabel('Aucun champ numérique dans cette couche.'))
        gl.addWidget(self.graph_champs)
        self.graph_type = QComboBox()
        for k, t in TYPES_GRAPH:
            self.graph_type.addItem(t, k)
        i = self.graph_type.findData(gp.get('type') or 'barres')
        self.graph_type.setCurrentIndex(max(0, i))
        gl.addWidget(self.graph_type)
        lay.addWidget(g)
        bb = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _tout(self, etat):
        for i in range(self.liste.count()):
            self.liste.item(i).setCheckState(etat)

    def valeurs(self):
        champs = []
        for i in range(self.liste.count()):
            it = self.liste.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                champs.append(it.data(Qt.ItemDataRole.UserRole))
        gch = [
            self.graph_champs.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.graph_champs.count())
            if self.graph_champs.item(i).checkState() == Qt.CheckState.Checked
        ]
        return {
            'champs': champs,
            'titre_champ': self.titre.currentData() or None,
            'masquer_vides': self.vides.isChecked(),
            'recherche': self.recherche.isChecked(),
            'infobulle': self.infobulle.isChecked(),
            'graph_popup': (
                {'champs': gch, 'type': self.graph_type.currentData()}
                if gch
                else None
            ),
        }


class DialogueGraphique(QDialog):
    """Définition d'un graphique du panneau Graphiques."""

    def __init__(self, couches, g, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Graphique')
        self.resize(440, 360)
        self.couches = couches
        f = QFormLayout(self)
        self.titre = QLineEdit(g.get('titre', ''))
        self.titre.setPlaceholderText('Ex. : Formations sanitaires par type')
        self.couche = QComboBox()
        for c in couches:
            self.couche.addItem(c.name(), c.id())
        self.type = QComboBox()
        for k, t in TYPES_GRAPH:
            self.type.addItem(t, k)
        self.categorie = QComboBox()
        self.agregat = QComboBox()
        for k, t in AGREGATS:
            self.agregat.addItem(t, k)
        self.valeur = QComboBox()
        self.emprise = QCheckBox(
            'Recalculer selon la partie de la carte affichée'
        )
        self.max = QSpinBox()
        self.max.setRange(3, 40)
        self.tri = QCheckBox('Trier par valeur décroissante')
        f.addRow('Titre', self.titre)
        f.addRow('Couche', self.couche)
        f.addRow('Type', self.type)
        f.addRow('Grouper par', self.categorie)
        h = QHBoxLayout()
        h.addWidget(self.agregat)
        h.addWidget(self.valeur)
        f.addRow('Valeur', h)
        f.addRow('Catégories au plus', self.max)
        f.addRow('', self.tri)
        f.addRow('', self.emprise)
        bb = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        bb.accepted.connect(self._valider)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        self.couche.currentIndexChanged.connect(self._champs)
        self.agregat.currentIndexChanged.connect(self._etat)
        i = self.couche.findData(g.get('couche'))
        self.couche.setCurrentIndex(max(0, i))
        self._champs()
        for combo, cle in (
            (self.type, 'type'),
            (self.agregat, 'agregat'),
            (self.categorie, 'categorie'),
            (self.valeur, 'valeur'),
        ):
            j = combo.findData(g.get(cle))
            if j >= 0:
                combo.setCurrentIndex(j)
        self.max.setValue(int(g.get('max', 10) or 10))
        self.tri.setChecked(bool(g.get('tri', True)))
        self.emprise.setChecked(bool(g.get('emprise', True)))
        self._etat()

    def _couche(self):
        cid = self.couche.currentData()
        for c in self.couches:
            if c.id() == cid:
                return c
        return None

    def _champs(self):
        c = self._couche()
        self.categorie.clear()
        self.valeur.clear()
        self.categorie.addItem('(aucun : un seul total)', '')
        if c is None:
            return
        for i, fl in enumerate(c.fields()):
            self.categorie.addItem(c.attributeDisplayName(i), fl.name())
            if fl.isNumeric():
                self.valeur.addItem(c.attributeDisplayName(i), fl.name())
        self._etat()

    def _etat(self):
        self.valeur.setEnabled(self.agregat.currentData() != 'nombre')

    def _valider(self):
        if (
            self.agregat.currentData() != 'nombre'
            and not self.valeur.currentData()
        ):
            QMessageBox.information(
                self,
                'Graphique',
                'Cette couche n\'a pas de champ numérique : choisir Nombre '
                'd\'entités.',
            )
            return
        self.accept()

    def valeurs(self):
        return {
            'titre': self.titre.text().strip() or self.couche.currentText(),
            'couche': self.couche.currentData(),
            'type': self.type.currentData(),
            'categorie': self.categorie.currentData() or '',
            'agregat': self.agregat.currentData(),
            'valeur': (
                self.valeur.currentData()
                if self.agregat.currentData() != 'nombre'
                else ''
            ),
            'max': self.max.value(),
            'tri': self.tri.isChecked(),
            'emprise': self.emprise.isChecked(),
        }


class DialogueExport(QDialog):
    COL_NOM, COL_TYPE, COL_VISIBLE, COL_POPUP, COL_ETQ, COL_REGLAGES = range(6)

    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.projet = QgsProject.instance()
        self.setWindowTitle(
            'Export Carte Web - transformer le projet en carte web'
        )
        self.setWindowIcon(
            QIcon(os.path.join(os.path.dirname(__file__), 'icon.png'))
        )
        self.resize(860, 680)
        self.popups = {}  # id couche -> réglages de popup

        prec = lire_reglages_projet(self.projet) or {}
        r = completer(prec)
        if not r.get('titre'):
            r['titre'] = (
                self.projet.title()
                or os.path.splitext(
                    os.path.basename(self.projet.fileName() or '')
                )[0]
                or 'Carte'
            )
        if not r.get('dossier'):
            r['dossier'] = (
                os.path.dirname(self.projet.fileName())
                if self.projet.fileName()
                else os.path.expanduser('~')
            )

        lay = QVBoxLayout(self)
        onglets = QTabWidget()
        lay.addWidget(onglets)

        # --- Onglet Carte
        w = QWidget()
        f = QFormLayout(w)
        self.titre = QLineEdit()
        self.sous_titre = QLineEdit()
        self.sources = QPlainTextEdit()
        self.sources.setPlaceholderText(
            'Ex. : enquêtes de terrain 2026 ; OpenStreetMap ; Sentinel-2'
        )
        self.sources.setFixedHeight(56)
        self.description = QPlainTextEdit()
        self.description.setPlaceholderText(
            'Texte affiché dans la fenêtre À propos : objet de la carte, '
            'méthode, avertissements...'
        )
        self.description.setFixedHeight(56)
        self.date = QCheckBox('Afficher la date du jour')
        f.addRow('Titre', self.titre)
        f.addRow('Sous-titre', self.sous_titre)
        f.addRow('Sources (pied de page)', self.sources)
        f.addRow('Description (À propos)', self.description)
        f.addRow('', self.date)
        self.accueil = QCheckBox(
            'Écran d\'accueil à l\'ouverture (titre, description, auteur)'
        )
        f.addRow('', self.accueil)
        g = QGroupBox('Auteur')
        fa = QFormLayout(g)
        self.auteur = QLineEdit()
        self.libelle = QComboBox()
        self.libelle.setEditable(True)
        self.libelle.addItems(
            [
                'Conception',
                'Conception et réalisation',
                'Réalisée par',
                'Cartographie',
                'Auteur',
            ]
        )
        self.organisation = QLineEdit()
        self.contact = QLineEdit()
        self.contact.setPlaceholderText(
            'Facultatif : adresse électronique, téléphone ou site'
        )
        self.auteur_bandeau = QCheckBox(
            'Afficher aussi le nom dans le bandeau (en plus du pied de page)'
        )
        fa.addRow('Nom', self.auteur)
        fa.addRow('Mention', self.libelle)
        fa.addRow('Organisation', self.organisation)
        fa.addRow('Contact', self.contact)
        fa.addRow('', self.auteur_bandeau)
        f.addRow(g)
        onglets.addTab(w, 'Carte')

        # --- Onglet Mise en page
        w = QWidget()
        f = QFormLayout(w)
        self.disposition = self._combo(DISPOSITIONS)
        f.addRow('Disposition', self.disposition)
        self.theme = self._combo(THEMES)
        f.addRow('Thème à l\'ouverture', self.theme)
        self.couleur = _bouton_couleur(CHARTE['couleur'])
        self.couleur_bandeau = _bouton_couleur(CHARTE['couleur_bandeau'])
        self.couleur_texte = _bouton_couleur(CHARTE['couleur_texte'])
        b_charte = QPushButton('Charte Esri (par défaut)')
        b_charte.setToolTip(
            'Bleu #007AC2, bandeau blanc, texte gris foncé, police Figtree'
        )
        b_charte.clicked.connect(self._charte)
        hc = QHBoxLayout()
        hc.addWidget(self.couleur)
        hc.addWidget(QLabel('Fond du bandeau'))
        hc.addWidget(self.couleur_bandeau)
        hc.addWidget(QLabel('Texte du bandeau'))
        hc.addWidget(self.couleur_texte)
        hc.addWidget(b_charte)
        hc.addStretch()
        f.addRow('Couleur principale', hc)
        self.police = QComboBox()
        for nom in webgen.POLICES:
            self.police.addItem(
                nom
                + (' (intégrée)' if nom in webgen.POLICES_INTEGREES else ''),
                nom,
            )
        f.addRow('Police', self.police)
        self.logo, h_logo = self._champ_fichier(
            'Images (*.png *.jpg *.jpeg *.svg *.gif *.webp)'
        )
        self.logo_droite, h_logo2 = self._champ_fichier(
            'Images (*.png *.jpg *.jpeg *.svg *.gif *.webp)'
        )
        f.addRow('Logo à gauche', h_logo)
        f.addRow('Logo à droite', h_logo2)
        self.bandeau = QCheckBox('Bandeau de titre')
        self.pied = QCheckBox('Pied de page')
        hb = QHBoxLayout()
        hb.addWidget(self.bandeau)
        hb.addWidget(self.pied)
        hb.addStretch()
        f.addRow('Afficher', hb)
        self.panneau_pos = self._combo(POSITIONS)
        self.panneau_replie = QCheckBox('Replié à l\'ouverture')
        hp = QHBoxLayout()
        hp.addWidget(self.panneau_pos)
        hp.addWidget(self.panneau_replie)
        hp.addStretch()
        f.addRow('Panneau des couches', hp)
        f.addRow(
            '',
            QLabel(
                '<small>Les positions ne servent qu\'en disposition '
                'flottante ; « Replié » vaut aussi pour le panneau '
                'latéral.</small>'
            ),
        )
        self.legende_dans_panneau = QCheckBox(
            'Légende sous chaque couche (au lieu d\'un onglet ou d\'un '
            'panneau séparé)'
        )
        f.addRow('', self.legende_dans_panneau)
        self.legende_pos = self._combo(POSITIONS)
        self.legende_repliee = QCheckBox('Repliée à l\'ouverture')
        hl = QHBoxLayout()
        hl.addWidget(self.legende_pos)
        hl.addWidget(self.legende_repliee)
        hl.addStretch()
        f.addRow('Légende séparée', hl)
        self.mini_pos = self._combo(POSITIONS)
        f.addRow('Mini-carte', self.mini_pos)
        self.groupes = QCheckBox(
            'Reprendre les groupes du projet dans le panneau des couches'
        )
        f.addRow('', self.groupes)
        onglets.addTab(w, 'Mise en page')

        # --- Onglet Fonds
        w = QWidget()
        v = QVBoxLayout(w)
        f = QFormLayout()
        self.fond = QComboBox()
        f.addRow('Fond affiché à l\'ouverture', self.fond)
        v.addLayout(f)
        v.addWidget(QLabel('Fonds proposés dans le panneau :'))
        self.liste_fonds = QListWidget()
        for k, nom in NOMS_FONDS:
            it = QListWidgetItem(nom)
            it.setData(Qt.ItemDataRole.UserRole, k)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked)
            self.liste_fonds.addItem(it)
        self.liste_fonds.setMaximumHeight(150)
        v.addWidget(self.liste_fonds)
        g = QGroupBox('Fond personnalisé (tuiles XYZ, facultatif)')
        fp = QFormLayout(g)
        self.perso_nom = QLineEdit()
        self.perso_url = QLineEdit()
        self.perso_url.setPlaceholderText('https://serveur/{z}/{x}/{y}.png')
        self.perso_attr = QLineEdit()
        fp.addRow('Nom', self.perso_nom)
        fp.addRow('Adresse', self.perso_url)
        fp.addRow('Attribution', self.perso_attr)
        v.addWidget(g)
        self.perso_nom.textChanged.connect(self._remplir_combo_fonds)
        self.perso_url.textChanged.connect(self._remplir_combo_fonds)
        v.addStretch()
        f2 = QFormLayout()
        self.emprise = QComboBox()
        self.emprise.addItem('Emprise actuelle du canevas', 'canevas')
        self.emprise.addItem('Ensemble des couches exportées', 'couches')
        self.filtrer = QCheckBox(
            'N\'exporter que les entités situées dans l\'emprise du canevas'
        )
        f2.addRow('Emprise initiale', self.emprise)
        f2.addRow('', self.filtrer)
        v.addLayout(f2)
        onglets.addTab(w, 'Fonds et emprise')

        # --- Onglet Couches
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(
            QLabel(
                'Couches cochées = exportées. L\'ordre, les groupes et la '
                'symbologie sont ceux du projet.'
            )
        )
        self.arbre = QTreeWidget()
        self.arbre.setColumnCount(6)
        self.arbre.setHeaderLabels(
            [
                'Couche',
                'Type',
                'Affichée',
                'Popup',
                'Étiquettes',
                'Popup et recherche',
            ]
        )
        self.arbre.setRootIsDecorated(False)
        self.arbre.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )
        self.arbre.header().setSectionResizeMode(
            self.COL_NOM, QHeaderView.ResizeMode.Stretch
        )
        v.addWidget(self.arbre)
        h = QHBoxLayout()
        b = QPushButton('Tout cocher')
        b.clicked.connect(lambda: self._cocher(None))
        h.addWidget(b)
        b = QPushButton('Couches visibles seulement')
        b.clicked.connect(lambda: self._cocher('visibles'))
        h.addWidget(b)
        h.addStretch()
        v.addLayout(h)
        onglets.addTab(w, 'Couches')

        # --- Onglet Graphiques
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(
            QLabel(
                'Graphiques affichés dans un panneau de la carte, calculés à '
                'partir des données exportées.\n'
                'Un graphique dans les popups se règle par couche (onglet '
                'Couches, dernière colonne).'
            )
        )
        self.liste_graph = QListWidget()
        self.liste_graph.itemDoubleClicked.connect(
            lambda _it: self._modifier_graph()
        )
        v.addWidget(self.liste_graph)
        h = QHBoxLayout()
        for texte, fn in (
            ('Ajouter...', self._ajouter_graph),
            ('Modifier...', self._modifier_graph),
            ('Supprimer', self._supprimer_graph),
            ('Monter', lambda: self._deplacer_graph(-1)),
            ('Descendre', lambda: self._deplacer_graph(1)),
        ):
            b = QPushButton(texte)
            b.clicked.connect(fn)
            h.addWidget(b)
        h.addStretch()
        v.addLayout(h)
        f = QFormLayout()
        self.graphiques_pos = self._combo(POSITIONS)
        self.graphiques_replies = QCheckBox('Replié à l\'ouverture')
        hg = QHBoxLayout()
        hg.addWidget(self.graphiques_pos)
        hg.addWidget(self.graphiques_replies)
        hg.addStretch()
        f.addRow('Position du panneau', hg)
        v.addLayout(f)
        self.graphiques = []
        onglets.addTab(w, 'Graphiques')

        # --- Onglet Outils
        w = QWidget()
        f = QFormLayout(w)
        self.o_controle = QCheckBox(
            'Panneau des couches et des fonds de carte'
        )
        self.o_legende = QCheckBox('Légende')
        self.o_echelle = QCheckBox('Barre d\'échelle')
        self.o_bouton = QCheckBox('Bouton de retour à l\'emprise initiale')
        self.o_recherche = QCheckBox(
            'Recherche dans les données (champs des popups et étiquettes)'
        )
        self.o_mesure = QCheckBox('Mesure de distances et de surfaces')
        self.o_plein_ecran = QCheckBox('Plein écran')
        self.o_localiser = QCheckBox(
            'Ma position (GPS du téléphone ou de l\'ordinateur)'
        )
        self.o_coordonnees = QCheckBox('Coordonnées du curseur')
        self.o_mini_carte = QCheckBox('Mini-carte de situation')
        self.o_imprimer = QCheckBox('Impression et enregistrement en PDF')
        self.o_apropos = QCheckBox(
            'À propos (titre, description, auteur, sources)'
        )
        self.o_tableau = QCheckBox(
            'Table attributaire (tri, filtre de la carte, export CSV et '
            'GeoJSON)'
        )
        self.o_partage = QCheckBox('Partage de la vue par lien')
        self.o_theme = QCheckBox('Bouton thème clair ou sombre')
        self.o_signets = QCheckBox(
            'Signets du projet QGIS (onglet du panneau latéral)'
        )
        for cb in (
            self.o_controle,
            self.o_legende,
            self.o_echelle,
            self.o_bouton,
            self.o_recherche,
            self.o_mesure,
            self.o_plein_ecran,
            self.o_localiser,
            self.o_coordonnees,
            self.o_mini_carte,
            self.o_imprimer,
            self.o_apropos,
            self.o_tableau,
            self.o_partage,
            self.o_theme,
            self.o_signets,
        ):
            f.addRow('', cb)
        onglets.addTab(w, 'Outils')

        # --- Onglet Export
        w = QWidget()
        f = QFormLayout(w)
        self.o_unique = QCheckBox(
            'Fichier HTML unique (tout est intégré, facile à envoyer)'
        )
        self.o_geojson = QCheckBox(
            'Enregistrer aussi les données en GeoJSON (WGS84)'
        )
        self.o_ouvrir = QCheckBox(
            'Ouvrir la carte dans le navigateur après l\'export'
        )
        for cb in (self.o_unique, self.o_geojson, self.o_ouvrir):
            f.addRow('', cb)
        self.o_precision = QSpinBox()
        self.o_precision.setRange(3, 9)
        self.o_precision.setSuffix(' décimales')
        f.addRow('Précision des coordonnées', self.o_precision)
        self.o_simplifier = QSpinBox()
        self.o_simplifier.setRange(0, 1000)
        self.o_simplifier.setSuffix(' m')
        self.o_simplifier.setSpecialValueText('Aucune')
        self.o_simplifier.setToolTip(
            'Tolérance de simplification des lignes et polygones (0 = '
            'aucune). '
            'Utile pour les couches lourdes, par exemple une classification '
            'vectorisée.'
        )
        f.addRow('Simplifier les géométries', self.o_simplifier)
        hm = QHBoxLayout()
        b = QPushButton('Enregistrer un modèle...')
        b.setToolTip(
            'Enregistre la mise en page, les fonds et les outils dans un '
            'fichier, pour les réutiliser sur d\'autres projets.'
        )
        b.clicked.connect(self._enregistrer_modele)
        hm.addWidget(b)
        b = QPushButton('Charger un modèle...')
        b.clicked.connect(self._charger_modele)
        hm.addWidget(b)
        b = QPushButton('Valeurs par défaut')
        b.clicked.connect(self._defauts)
        hm.addWidget(b)
        hm.addStretch()
        f.addRow('Modèles de réglages', hm)
        onglets.addTab(w, 'Export')

        # --- Dossier et boutons
        h = QHBoxLayout()
        h.addWidget(QLabel('Dossier de sortie'))
        self.dossier = QLineEdit()
        h.addWidget(self.dossier)
        b = QToolButton()
        b.setText('...')
        b.clicked.connect(self._choisir_dossier)
        h.addWidget(b)
        lay.addLayout(h)
        lay.addWidget(
            QLabel(
                '<small>La carte est écrite dans un sous-dossier portant le '
                'nom du titre. '
                'Extension conçue par %s.</small>' % CONCEPTEUR
            )
        )

        bb = QDialogButtonBox()
        self.b_apercu = bb.addButton(
            'Aperçu', QDialogButtonBox.ButtonRole.ActionRole
        )
        self.b_apercu.setToolTip(
            'Ouvre la carte dans le navigateur à partir d\'un dossier '
            'temporaire, sans enregistrer'
        )
        self.b_apercu.clicked.connect(self._apercu)
        self.b_export = bb.addButton(
            'Exporter', QDialogButtonBox.ButtonRole.AcceptRole
        )
        bb.addButton('Fermer', QDialogButtonBox.ButtonRole.RejectRole)
        bb.accepted.connect(self._exporter)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

        self.appliquer(r)
        self._remplir_couches(r.get('couches', {}))

    # ------------------------------------------------------------ outils
    # d'interface
    def _combo(self, paires):
        c = QComboBox()
        for k, t in paires:
            c.addItem(t, k)
        return c

    def _champ_fichier(self, filtre):
        e = QLineEdit()
        b = QToolButton()
        b.setText('...')

        def choisir():
            p, _f = QFileDialog.getOpenFileName(
                self, 'Choisir un fichier', e.text() or '', filtre
            )
            if p:
                e.setText(p)

        b.clicked.connect(choisir)
        h = QHBoxLayout()
        h.addWidget(e)
        h.addWidget(b)
        return e, h

    def _choix(self, combo, valeur):
        i = combo.findData(valeur)
        if i >= 0:
            combo.setCurrentIndex(i)

    def _charte(self):
        _ecrire_couleur(self.couleur, CHARTE['couleur'])
        _ecrire_couleur(self.couleur_bandeau, CHARTE['couleur_bandeau'])
        _ecrire_couleur(self.couleur_texte, CHARTE['couleur_texte'])
        self._choix(self.police, CHARTE['police'])

    def _remplir_combo_fonds(self):
        actuel = self.fond.currentData()
        self.fond.blockSignals(True)
        self.fond.clear()
        for k, nom in NOMS_FONDS:
            self.fond.addItem(nom, k)
        if self.perso_url.text().strip():
            self.fond.addItem(
                self.perso_nom.text().strip() or 'Fond personnalisé', 'perso0'
            )
        self.fond.blockSignals(False)
        self._choix(self.fond, actuel or 'esri_topo')

    # ------------------------------------------------------------ réglages <->
    # widgets
    def appliquer(self, r):
        self.titre.setText(r.get('titre', ''))
        self.sous_titre.setText(r.get('sous_titre', ''))
        self.sources.setPlainText(r.get('sources', ''))
        self.description.setPlainText(r.get('description', ''))
        self.date.setChecked(bool(r.get('date', True)))
        self.accueil.setChecked(bool(r.get('accueil', False)))
        self._choix(self.disposition, r.get('disposition', 'laterale'))
        self._choix(self.theme, r.get('theme', 'clair'))
        self.auteur.setText(r.get('auteur', ''))
        self.libelle.setEditText(r.get('libelle_auteur', 'Conception'))
        self.organisation.setText(r.get('organisation', ''))
        self.contact.setText(r.get('contact', ''))
        self.auteur_bandeau.setChecked(bool(r.get('auteur_bandeau', True)))
        _ecrire_couleur(self.couleur, r.get('couleur', CHARTE['couleur']))
        _ecrire_couleur(
            self.couleur_bandeau,
            r.get('couleur_bandeau', CHARTE['couleur_bandeau']),
        )
        _ecrire_couleur(
            self.couleur_texte, r.get('couleur_texte', CHARTE['couleur_texte'])
        )
        self._choix(self.police, r.get('police', CHARTE['police']))
        self.logo.setText(r.get('logo', ''))
        self.logo_droite.setText(r.get('logo_droite', ''))
        self.bandeau.setChecked(bool(r.get('bandeau', True)))
        self.pied.setChecked(bool(r.get('pied', True)))
        self._choix(self.panneau_pos, r.get('panneau_pos', 'topright'))
        self.panneau_replie.setChecked(bool(r.get('panneau_replie', False)))
        self.legende_dans_panneau.setChecked(
            bool(r.get('legende_dans_panneau', False))
        )
        self._choix(self.legende_pos, r.get('legende_pos', 'bottomright'))
        self.legende_repliee.setChecked(bool(r.get('legende_repliee', False)))
        self._choix(self.mini_pos, r.get('mini_pos', 'bottomleft'))
        self.groupes.setChecked(bool(r.get('groupes', True)))
        perso = (
            (r.get('fonds_perso') or [{}])[0] if r.get('fonds_perso') else {}
        )
        self.perso_nom.setText(perso.get('nom', ''))
        self.perso_url.setText(perso.get('url', ''))
        self.perso_attr.setText(perso.get('attribution', ''))
        self._remplir_combo_fonds()
        self._choix(self.fond, r.get('fond', 'esri_topo'))
        proposes = r.get('fonds_proposes') or [k for k, _n in NOMS_FONDS]
        for i in range(self.liste_fonds.count()):
            it = self.liste_fonds.item(i)
            it.setCheckState(
                Qt.CheckState.Checked
                if it.data(Qt.ItemDataRole.UserRole) in proposes
                else Qt.CheckState.Unchecked
            )
        self._choix(self.emprise, r.get('emprise', 'canevas'))
        self.filtrer.setChecked(bool(r.get('filtrer_emprise', False)))
        for cb, cle in (
            (self.o_controle, 'controle_couches'),
            (self.o_legende, 'legende'),
            (self.o_echelle, 'echelle'),
            (self.o_bouton, 'bouton_emprise'),
            (self.o_recherche, 'o_recherche'),
            (self.o_mesure, 'o_mesure'),
            (self.o_plein_ecran, 'o_plein_ecran'),
            (self.o_localiser, 'o_localiser'),
            (self.o_coordonnees, 'o_coordonnees'),
            (self.o_mini_carte, 'o_mini_carte'),
            (self.o_imprimer, 'o_imprimer'),
            (self.o_apropos, 'o_apropos'),
            (self.o_tableau, 'o_tableau'),
            (self.o_partage, 'o_partage'),
            (self.o_theme, 'o_theme'),
            (self.o_signets, 'o_signets'),
            (self.o_unique, 'fichier_unique'),
            (self.o_geojson, 'geojson'),
            (self.o_ouvrir, 'ouvrir'),
        ):
            cb.setChecked(bool(r.get(cle, DEFAUTS.get(cle, True))))
        self.o_precision.setValue(int(r.get('precision', 6)))
        self.o_simplifier.setValue(int(r.get('simplifier', 1) or 0))
        if r.get('dossier'):
            self.dossier.setText(r.get('dossier'))
        if 'graphiques' in r:
            self.graphiques = [
                dict(g)
                for g in (r.get('graphiques') or [])
                if isinstance(g, dict)
            ]
            self._maj_liste_graph()
        self._choix(self.graphiques_pos, r.get('graphiques_pos', 'bottomleft'))
        self.graphiques_replies.setChecked(
            bool(r.get('graphiques_replies', False))
        )

    def reglages_generaux(self):
        perso = []
        if self.perso_url.text().strip():
            perso.append(
                {
                    'nom': self.perso_nom.text().strip(),
                    'url': self.perso_url.text().strip(),
                    'attribution': self.perso_attr.text().strip(),
                }
            )
        proposes = [
            self.liste_fonds.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.liste_fonds.count())
            if self.liste_fonds.item(i).checkState() == Qt.CheckState.Checked
        ]
        return {
            'titre': self.titre.text().strip(),
            'sous_titre': self.sous_titre.text().strip(),
            'sources': self.sources.toPlainText().strip(),
            'description': self.description.toPlainText().strip(),
            'date': self.date.isChecked(),
            'accueil': self.accueil.isChecked(),
            'disposition': self.disposition.currentData(),
            'theme': self.theme.currentData(),
            'o_tableau': self.o_tableau.isChecked(),
            'o_partage': self.o_partage.isChecked(),
            'o_theme': self.o_theme.isChecked(),
            'o_signets': self.o_signets.isChecked(),
            'auteur': self.auteur.text().strip(),
            'libelle_auteur': self.libelle.currentText().strip()
            or 'Conception',
            'organisation': self.organisation.text().strip(),
            'contact': self.contact.text().strip(),
            'auteur_bandeau': self.auteur_bandeau.isChecked(),
            'couleur': _lire_couleur(self.couleur) or CHARTE['couleur'],
            'couleur_bandeau': _lire_couleur(self.couleur_bandeau)
            or CHARTE['couleur_bandeau'],
            'couleur_texte': _lire_couleur(self.couleur_texte)
            or CHARTE['couleur_texte'],
            'police': self.police.currentData(),
            'logo': self.logo.text().strip(),
            'logo_droite': self.logo_droite.text().strip(),
            'bandeau': self.bandeau.isChecked(),
            'pied': self.pied.isChecked(),
            'panneau_pos': self.panneau_pos.currentData(),
            'panneau_replie': self.panneau_replie.isChecked(),
            'legende_dans_panneau': self.legende_dans_panneau.isChecked(),
            'legende_pos': self.legende_pos.currentData(),
            'legende_repliee': self.legende_repliee.isChecked(),
            'mini_pos': self.mini_pos.currentData(),
            'groupes': self.groupes.isChecked(),
            'fond': self.fond.currentData(),
            'fonds_proposes': proposes,
            'fonds_perso': perso,
            'emprise': self.emprise.currentData(),
            'filtrer_emprise': self.filtrer.isChecked(),
            'controle_couches': self.o_controle.isChecked(),
            'legende': self.o_legende.isChecked(),
            'echelle': self.o_echelle.isChecked(),
            'bouton_emprise': self.o_bouton.isChecked(),
            'o_recherche': self.o_recherche.isChecked(),
            'o_mesure': self.o_mesure.isChecked(),
            'o_plein_ecran': self.o_plein_ecran.isChecked(),
            'o_localiser': self.o_localiser.isChecked(),
            'o_coordonnees': self.o_coordonnees.isChecked(),
            'o_mini_carte': self.o_mini_carte.isChecked(),
            'o_imprimer': self.o_imprimer.isChecked(),
            'o_apropos': self.o_apropos.isChecked(),
            'fichier_unique': self.o_unique.isChecked(),
            'geojson': self.o_geojson.isChecked(),
            'ouvrir': self.o_ouvrir.isChecked(),
            'precision': self.o_precision.value(),
            'simplifier': self.o_simplifier.value(),
            'dossier': self.dossier.text().strip(),
            'graphiques': [dict(g) for g in self.graphiques],
            'graphiques_pos': self.graphiques_pos.currentData(),
            'graphiques_replies': self.graphiques_replies.isChecked(),
        }

    # ------------------------------------------------------------ graphiques
    def _couches_vecteur(self):
        return [
            c
            for c in exporter.couches_ordonnees(self.projet)
            if exporter.est_vecteur(c)
        ]

    def _texte_graph(self, g):
        noms = {c.id(): c.name() for c in self._couches_vecteur()}
        agr = dict(AGREGATS).get(g.get('agregat'), '')
        val = (
            ''
            if g.get('agregat') == 'nombre'
            else ' ' + (g.get('valeur') or '')
        )
        par = (' par ' + g['categorie']) if g.get('categorie') else ''
        return '%s  -  %s : %s%s%s (%s)' % (
            g.get('titre', ''),
            noms.get(g.get('couche'), 'couche absente'),
            agr.lower(),
            val,
            par,
            dict(TYPES_GRAPH).get(g.get('type'), ''),
        )

    def _maj_liste_graph(self):
        self.liste_graph.clear()
        for g in self.graphiques:
            self.liste_graph.addItem(self._texte_graph(g))

    def _ajouter_graph(self):
        couches = self._couches_vecteur()
        if not couches:
            QMessageBox.information(
                self,
                'Graphiques',
                'Le projet ne contient aucune couche vecteur.',
            )
            return
        d = DialogueGraphique(couches, {}, self)
        if _exec(d):
            self.graphiques.append(d.valeurs())
            self._maj_liste_graph()

    def _modifier_graph(self):
        i = self.liste_graph.currentRow()
        if i < 0:
            return
        d = DialogueGraphique(
            self._couches_vecteur(), self.graphiques[i], self
        )
        if _exec(d):
            self.graphiques[i] = d.valeurs()
            self._maj_liste_graph()

    def _supprimer_graph(self):
        i = self.liste_graph.currentRow()
        if i >= 0:
            del self.graphiques[i]
            self._maj_liste_graph()

    def _deplacer_graph(self, sens):
        i = self.liste_graph.currentRow()
        j = i + sens
        if i < 0 or j < 0 or j >= len(self.graphiques):
            return
        self.graphiques[i], self.graphiques[j] = (
            self.graphiques[j],
            self.graphiques[i],
        )
        self._maj_liste_graph()
        self.liste_graph.setCurrentRow(j)

    # ------------------------------------------------------------ modèles
    def _enregistrer_modele(self):
        p, _f = QFileDialog.getSaveFileName(
            self,
            'Enregistrer un modèle de réglages',
            os.path.join(self.dossier.text() or '', 'modele_carte_web.json'),
            'Modèle Export Carte Web (*.json)',
        )
        if not p:
            return
        r = self.reglages_generaux()
        for k in (
            'titre',
            'sous_titre',
            'description',
            'dossier',
            'graphiques',
        ):
            r.pop(k, None)
        r['version_reglages'] = VERSION_REGLAGES
        with open(p, 'w', encoding='utf-8') as fh:
            json.dump(r, fh, ensure_ascii=False, indent=2)
        self.iface.messageBar().pushMessage(
            'Export Carte Web',
            'Modèle enregistré : %s' % p,
            level=Qgis.MessageLevel.Success,
            duration=5,
        )

    def _charger_modele(self):
        p, _f = QFileDialog.getOpenFileName(
            self,
            'Charger un modèle de réglages',
            self.dossier.text() or '',
            'Modèle Export Carte Web (*.json)',
        )
        if not p:
            return
        try:
            with open(p, 'r', encoding='utf-8') as fh:
                m = json.load(fh)
        except (OSError, ValueError) as e:
            QMessageBox.warning(
                self, 'Export Carte Web', 'Modèle illisible :\n%s' % e
            )
            return
        if not isinstance(m, dict):
            QMessageBox.warning(
                self,
                'Export Carte Web',
                'Ce fichier n\'est pas un modèle Export Carte Web.',
            )
            return
        r = self.reglages_generaux()
        r.update({k: v for k, v in m.items() if k in DEFAUTS})
        self.appliquer(r)

    def _defauts(self):
        r = self.reglages_generaux()
        garder = {
            k: r[k]
            for k in (
                'titre',
                'sous_titre',
                'sources',
                'description',
                'dossier',
                'graphiques',
            )
        }
        d = dict(DEFAUTS)
        d.update(garder)
        self.appliquer(d)

    # ------------------------------------------------------------ couches
    def _remplir_couches(self, prec_couches):
        self.arbre.clear()
        self.items = []
        for c in exporter.couches_ordonnees(self.projet):
            visible = exporter.couche_visible(self.projet, c)
            p = prec_couches.get(c.id(), {})
            grp = exporter.chemin_groupe(self.projet, c)
            it = QTreeWidgetItem(
                [
                    c.name() if not grp else '%s  (%s)' % (c.name(), grp),
                    '',
                    '',
                    '',
                    '',
                    '',
                ]
            )
            it.setData(self.COL_NOM, Qt.ItemDataRole.UserRole, c.id())
            pris = True
            if exporter.est_vecteur(c):
                g = exporter.type_geom(c)
                it.setText(
                    self.COL_TYPE,
                    {
                        'point': 'points',
                        'line': 'lignes',
                        'polygon': 'polygones',
                    }.get(g, 'autre'),
                )
                if g is None:
                    pris = False
            elif exporter.est_xyz(c):
                it.setText(self.COL_TYPE, 'tuiles XYZ')
            else:
                it.setText(self.COL_TYPE, 'raster (non pris en charge)')
                pris = False
            if not pris:
                it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEnabled)
                self.arbre.addTopLevelItem(it)
                continue
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            exporte = p.get('exporter', visible) if p else visible
            it.setCheckState(
                self.COL_NOM,
                Qt.CheckState.Checked if exporte else Qt.CheckState.Unchecked,
            )
            it.setCheckState(
                self.COL_VISIBLE,
                (
                    Qt.CheckState.Checked
                    if p.get('visible', visible)
                    else Qt.CheckState.Unchecked
                ),
            )
            self.arbre.addTopLevelItem(it)
            if exporter.est_vecteur(c):
                it.setCheckState(
                    self.COL_POPUP,
                    (
                        Qt.CheckState.Checked
                        if p.get('popup', True)
                        else Qt.CheckState.Unchecked
                    ),
                )
                if c.labelsEnabled():
                    it.setCheckState(
                        self.COL_ETQ,
                        (
                            Qt.CheckState.Checked
                            if p.get('etiquettes', True)
                            else Qt.CheckState.Unchecked
                        ),
                    )
                else:
                    it.setText(self.COL_ETQ, '-')
                pop = {
                    k: p[k]
                    for k in (
                        'champs',
                        'titre_champ',
                        'masquer_vides',
                        'recherche',
                        'infobulle',
                        'graph_popup',
                    )
                    if k in p
                }
                if pop.get('champs') is None:
                    pop['champs'] = exporter.champs_par_defaut(c)
                pop['champs'] = [
                    n for n in pop['champs'] if n in c.fields().names()
                ]
                self.popups[c.id()] = pop
                b = QPushButton()
                b.clicked.connect(
                    lambda _=False, couche=c, bouton=b: self._regler_popup(
                        couche, bouton
                    )
                )
                self._texte_bouton(b, c)
                self.arbre.setItemWidget(it, self.COL_REGLAGES, b)
            self.items.append((it, c, visible))
        for col in range(1, 5):
            self.arbre.resizeColumnToContents(col)

    def _texte_bouton(self, bouton, couche):
        p = self.popups.get(couche.id(), {})
        txt = '%d / %d champs' % (
            len(p.get('champs', [])),
            len(couche.fields()),
        )
        if p.get('infobulle'):
            txt = 'infobulle QGIS'
        if p.get('graph_popup'):
            txt += ' + graphique'
        bouton.setText(txt + '...')

    def _regler_popup(self, couche, bouton):
        d = DialoguePopup(couche, self.popups.get(couche.id(), {}), self)
        if _exec(d):
            self.popups[couche.id()] = d.valeurs()
            self._texte_bouton(bouton, couche)

    def _cocher(self, mode):
        for it, c, visible in self.items:
            ok = True if mode is None else visible
            it.setCheckState(
                self.COL_NOM,
                Qt.CheckState.Checked if ok else Qt.CheckState.Unchecked,
            )

    def _choisir_dossier(self):
        p = QFileDialog.getExistingDirectory(
            self, 'Dossier de sortie', self.dossier.text() or ''
        )
        if p:
            self.dossier.setText(p)

    # ------------------------------------------------------------ export
    def reglages(self):
        r = self.reglages_generaux()
        couches = {}
        for it, c, _visible in self.items:
            cr = {
                'exporter': it.checkState(self.COL_NOM)
                == Qt.CheckState.Checked,
                'visible': it.checkState(self.COL_VISIBLE)
                == Qt.CheckState.Checked,
            }
            if exporter.est_vecteur(c):
                cr['popup'] = (
                    it.checkState(self.COL_POPUP) == Qt.CheckState.Checked
                )
                cr['etiquettes'] = (
                    (it.checkState(self.COL_ETQ) == Qt.CheckState.Checked)
                    if c.labelsEnabled()
                    else False
                )
                cr.update(self.popups.get(c.id(), {}))
            couches[c.id()] = cr
        r['couches'] = couches
        return r

    def _apercu(self):
        r = self.reglages()
        if not any(v.get('exporter') for v in r['couches'].values()):
            QMessageBox.information(
                self,
                'Export Carte Web',
                'Cocher au moins une couche dans l\'onglet Couches.',
            )
            return
        self.b_apercu.setEnabled(False)
        try:
            lancer_export(self.iface, r, self, apercu=True)
        finally:
            self.b_apercu.setEnabled(True)

    def _exporter(self):
        r = self.reglages()
        if not any(v.get('exporter') for v in r['couches'].values()):
            QMessageBox.information(
                self,
                'Export Carte Web',
                'Cocher au moins une couche dans l\'onglet Couches.',
            )
            return
        if not r['dossier'] or not os.path.isdir(r['dossier']):
            QMessageBox.information(
                self,
                'Export Carte Web',
                'Choisir un dossier de sortie existant.',
            )
            return
        self.b_export.setEnabled(False)
        try:
            index = lancer_export(self.iface, r, self)
        finally:
            self.b_export.setEnabled(True)
        if index:
            self.accept()
