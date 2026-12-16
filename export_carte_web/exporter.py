# -*- coding: utf-8 -*-
# Export Carte Web - extension QGIS
# Conception : Mounkang Souloukna
# Copyright (c) 2026 Mounkang Souloukna
# Licence : GNU GPL v2 ou ultérieure
"""Lecture du projet QGIS et préparation de la carte web."""

import json
import math
import os
import re
from datetime import date

from qgis.PyQt.QtCore import (
    Qt,
    QPointF,
    QSize,
    QBuffer,
    QByteArray,
    QIODevice,
    QDate,
    QDateTime,
    QTime,
    QVariant,
)
from qgis.PyQt.QtGui import QImage, QPainter, QColor
from qgis.core import (
    QgsVectorLayer,
    QgsRasterLayer,
    QgsWkbTypes,
    QgsGeometry,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsRectangle,
    QgsFeatureRequest,
    QgsRenderContext,
    QgsExpression,
    QgsExpressionContext,
    QgsExpressionContextUtils,
    QgsSymbolLayerUtils,
    QgsUnitTypes,
    QgsVectorLayerSimpleLabeling,
    QgsProviderRegistry,
    QgsMessageLog,
    Qgis,
)

from . import webgen

TAG = 'Export Carte Web'
WGS84 = QgsCoordinateReferenceSystem('EPSG:4326')
DOSSIER_WEB = os.path.join(os.path.dirname(__file__), 'web')
ECHELLE_Z0 = (
    559082264.028  # dénominateur d'échelle du niveau 0 (Web Mercator, 96 dpi)
)
MM_PX = 96.0 / 25.4


class ExportAnnule(Exception):
    pass


def journal(msg, niveau=None):
    try:
        QgsMessageLog.logMessage(
            msg, TAG, niveau if niveau is not None else Qgis.MessageLevel.Info
        )
    except (
        Exception
    ):  # pragma: no cover - journal QGIS indisponible : console Python
        print('[%s] %s' % (TAG, msg))


# ------------------------------------------------------------------
# utilitaires
def echelle_vers_zoom(echelle):
    """Dénominateur d'échelle QGIS -> niveau de zoom Leaflet (arrondi)."""
    if not echelle or echelle <= 0:
        return None
    return int(round(math.log(ECHELLE_Z0 / float(echelle), 2)))


def type_geom(couche):
    """'point', 'line', 'polygon' ou None."""
    g = couche.geometryType()
    try:
        g = int(g)
    except TypeError:
        g = getattr(g, 'value', g)
    return {0: 'point', 1: 'line', 2: 'polygon'}.get(g)


def est_vecteur(couche):
    return isinstance(couche, QgsVectorLayer) and couche.isSpatial()


def est_xyz(couche):
    if not isinstance(couche, QgsRasterLayer):
        return False
    return couche.providerType() == 'wms' and 'type=xyz' in couche.source()


# Fonds de carte reconnus parmi les couches XYZ du projet : ils vont dans la
# liste des fonds
# (un seul affiché à la fois) au lieu de s'empiler par-dessus le fond choisi.
SERVICES_ESRI = {
    'world_topo_map': 'esri_topo',
    'world_imagery': 'esri_imagerie',
    'world_light_gray_base': 'esri_gris',
}
HOTES_FONDS = (
    'arcgisonline.com',
    'google.com',
    'googleapis.com',
    'virtualearth.net',
    'openstreetmap.org',
    'openstreetmap.fr',
    'opentopomap.org',
    'cartocdn.com',
    'stadiamaps.com',
    'mapbox.com',
    'thunderforest.com',
    'maptiler.com',
    'esri.com',
    'arcgis.com',
)
MOTS_SURCOUCHE = (
    'reference',
    'label',
    'hillshade',
    'boundaries',
    'transportation',
    'overlay',
    'places',
    'lyrs=h',
    'lyrs=r,',
    'contours',
)


def fond_integre(url):
    """Clé du fond intégré équivalent à une adresse de tuiles, ou None."""
    u = (url or '').lower()
    if any(m in u for m in MOTS_SURCOUCHE):
        return None
    if 'arcgisonline.com' in u:
        for service, cle in SERVICES_ESRI.items():
            if '/' + service + '/mapserver' in u:
                return cle
    if 'tile.openstreetmap.org' in u or (
        'cartocdn.com' in u and 'voyager' in u
    ):
        return 'osm'
    if 'cartocdn.com' in u and 'light_all' in u:
        return 'carto_clair'
    return None


def est_fond_xyz(url):
    """Vrai pour une couche XYZ qui est un fond de carte opaque (et non une
    surcouche).
    """
    u = (url or '').lower()
    if any(m in u for m in MOTS_SURCOUCHE):
        return False
    return bool(fond_integre(u)) or any(h in u for h in HOTES_FONDS)


def unite_vers_px(valeur, unite, defaut=None):
    """Convertit une taille QGIS en pixels écran (approximatif)."""
    try:
        code = QgsUnitTypes.encodeUnit(unite)
    except Exception:
        code = 'MM'
    facteurs = {'MM': MM_PX, 'Pixel': 1.0, 'Point': 96.0 / 72.0, 'Inch': 96.0}
    if code in facteurs:
        return valeur * facteurs[code]
    return defaut  # unités carte : pas d'équivalent fixe


def epaisseur_px(valeur, unite):
    """Épaisseur de trait en px ; 0 dans QGIS = trait fin d'un pixel."""
    if not valeur:
        return 1.0
    px = unite_vers_px(valeur, unite, None)
    return 1.0 if px is None else px


def couleur(c):
    """QColor -> (hex, opacité 0..1)."""
    if c is None or not c.isValid():
        return '#000000', 0.0
    return c.name(), round(c.alphaF(), 3)


TIRETS = {
    int(Qt.PenStyle.DashLine): '8 4',
    int(Qt.PenStyle.DotLine): '2 4',
    int(Qt.PenStyle.DashDotLine): '8 4 2 4',
    int(Qt.PenStyle.DashDotDotLine): '8 4 2 4 2 4',
}


def _pen_int(v):
    try:
        return int(v)
    except TypeError:
        return int(getattr(v, 'value', 0))


def valeur_json(v):
    """Valeur d'attribut QGIS -> valeur JSON."""
    if v is None:
        return None
    if isinstance(v, QVariant):
        if v.isNull():
            return None
        v = v.value()
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(v, str):
        return reparer_accents(v)
    if isinstance(v, QDateTime):
        return v.toString('yyyy-MM-dd HH:mm') if v.isValid() else None
    if isinstance(v, QDate):
        return v.toString('yyyy-MM-dd') if v.isValid() else None
    if isinstance(v, QTime):
        return v.toString('HH:mm') if v.isValid() else None
    if isinstance(v, (list, tuple)):
        return [valeur_json(x) for x in v]
    if isinstance(v, dict):
        return {str(k): valeur_json(x) for k, x in v.items()}
    if isinstance(v, (bytes, bytearray, QByteArray)):
        return None
    try:
        if hasattr(v, 'isNull') and v.isNull():
            return None
    except Exception as e:
        journal('Valeur non lue (%s) : enregistrée comme texte.' % e)
    return str(v)


def image_png(img):
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, 'PNG')
    buf.close()
    return bytes(ba)


def png_vide(cote=20):
    img = QImage(cote, cote, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    return image_png(img)


def _contexte_rendu(painter, dpi, couche):
    ctx = QgsRenderContext.fromQPainter(painter)
    ctx.setScaleFactor(dpi / 25.4)
    try:
        ctx.setFlag(Qgis.RenderContextFlag.Antialiasing, True)
    except AttributeError:
        ctx.setFlag(QgsRenderContext.Flag.Antialiasing, True)
    ec = QgsExpressionContext()
    ec.appendScopes(QgsExpressionContextUtils.globalProjectLayerScopes(couche))
    ctx.setExpressionContext(ec)
    return ctx


def rendre_marqueur(symbole, couche, echelle_px=2.0):
    """Rend un symbole ponctuel QGIS en PNG. Retourne (octets, largeur,
    hauteur) en px écran.
    """
    taille = unite_vers_px(symbole.size(), symbole.sizeUnit(), 8.0) or 8.0
    cote_ecran = int(math.ceil(max(taille, 4.0) * 1.5 + 6))
    cote_ecran += cote_ecran % 2
    cote = int(cote_ecran * echelle_px)
    dpi = 96.0 * echelle_px
    img = QImage(cote, cote, QImage.Format.Format_ARGB32_Premultiplied)
    img.setDotsPerMeterX(int(round(dpi / 0.0254)))
    img.setDotsPerMeterY(int(round(dpi / 0.0254)))
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    try:
        ctx = _contexte_rendu(p, dpi, couche)
        s = symbole.clone()
        s.startRender(ctx)
        s.renderPoint(QPointF(cote / 2.0, cote / 2.0), None, ctx)
        s.stopRender(ctx)
    finally:
        p.end()
    return image_png(img), cote_ecran, cote_ecran


def apercu_symbole(symbole, couche, geom):
    """PNG de légende (40 x 40 px, affiché en 20 x 20)."""
    if geom == 'point':
        return rendre_marqueur(symbole, couche)[0]
    pix = QgsSymbolLayerUtils.symbolPreviewPixmap(symbole, QSize(40, 40))
    return image_png(pix.toImage())


def _couches_symbole(symbole):
    out = []
    for i in range(symbole.symbolLayerCount()):
        sl = symbole.symbolLayer(i)
        if sl is not None and (not hasattr(sl, 'enabled') or sl.enabled()):
            out.append(sl)
    return out


def style_polygone(symbole):
    op = symbole.opacity()
    fond = None
    trait = None
    for sl in _couches_symbole(symbole):
        t = sl.layerType()
        if t == 'SimpleFill':
            if fond is None and _pen_int(sl.brushStyle()) != _pen_int(
                Qt.BrushStyle.NoBrush
            ):
                fond = sl.color()
            if trait is None and _pen_int(sl.strokeStyle()) != _pen_int(
                Qt.PenStyle.NoPen
            ):
                trait = (
                    sl.strokeColor(),
                    epaisseur_px(sl.strokeWidth(), sl.strokeWidthUnit()),
                    sl.strokeStyle(),
                )
        elif t == 'SimpleLine':
            if trait is None and _pen_int(sl.penStyle()) != _pen_int(
                Qt.PenStyle.NoPen
            ):
                trait = (
                    sl.color(),
                    epaisseur_px(sl.width(), sl.widthUnit()),
                    sl.penStyle(),
                )
        elif t == 'CentroidFill':
            continue
        elif 'Fill' in t:
            # Remplissages avancés : approximation par un aplat léger
            if fond is None:
                try:
                    c = QColor(sl.color())
                except Exception:
                    c = QColor(symbole.color())
                if not c.isValid():
                    c = QColor(128, 128, 128)
                facteur = {'ShapeburstFill': 0.25, 'GradientFill': 0.7}.get(
                    t, 0.3
                )
                c.setAlphaF(max(0.0, min(1.0, c.alphaF() * facteur)))
                fond = c
                if t == 'ShapeburstFill' and trait is None:
                    trait = (QColor(sl.color()), 2.0, Qt.PenStyle.SolidLine)
    if fond is None and trait is None:
        fond = symbole.color()
    st = {}
    if fond is not None:
        hx, a = couleur(fond)
        st.update(fill=True, fillColor=hx, fillOpacity=round(a * op, 3))
    else:
        st.update(fill=False)
    if trait is not None:
        hx, a = couleur(trait[0])
        largeur = trait[1] if trait[1] is not None else 1.0
        st.update(
            stroke=True,
            color=hx,
            opacity=round(a * op, 3),
            weight=round(max(largeur, 0.5), 2),
        )
        da = TIRETS.get(_pen_int(trait[2]))
        if da:
            st['dashArray'] = da
    else:
        st.update(stroke=False, weight=0)
    return st


def style_ligne(symbole):
    op = symbole.opacity()
    traits = []
    for sl in _couches_symbole(symbole):
        t = sl.layerType()
        if t == 'SimpleLine':
            if _pen_int(sl.penStyle()) == _pen_int(Qt.PenStyle.NoPen):
                continue
            hx, a = couleur(sl.color())
            w = epaisseur_px(sl.width(), sl.widthUnit()) or 1.0
            tr = {
                'color': hx,
                'opacity': round(a * op, 3),
                'weight': round(max(w, 0.5), 2),
                'lineCap': 'round',
                'lineJoin': 'round',
            }
            da = TIRETS.get(_pen_int(sl.penStyle()))
            if da:
                tr['dashArray'] = da
            traits.append(tr)
        else:
            # Lignes de marqueurs, flèches, etc. : approximation par un trait
            try:
                c = sl.color()
            except Exception:
                c = symbole.color()
            hx, a = couleur(c)
            w = epaisseur_px(symbole.width(), symbole.widthUnit()) or 1.0
            tr = {
                'color': hx,
                'opacity': round(a * op, 3),
                'weight': round(max(w, 0.5), 2),
                'lineCap': 'round',
                'lineJoin': 'round',
            }
            if t == 'MarkerLine':
                tr['dashArray'] = '1 6'
                tr['weight'] = max(tr['weight'], 3)
            traits.append(tr)
    if not traits:
        hx, a = couleur(symbole.color())
        traits.append(
            {'color': hx, 'opacity': round(a * op, 3), 'weight': 1.5}
        )
    return {'traits': traits}


def style_point(symbole, couche, ressources, nom_fichier):
    """Cercle simple -> cercle Leaflet ; tout autre symbole -> icône PNG rendue
    par QGIS.
    """
    couches_s = _couches_symbole(symbole)
    op = symbole.opacity()
    if len(couches_s) == 1 and couches_s[0].layerType() == 'SimpleMarker':
        sl = couches_s[0]
        forme = None
        try:
            from qgis.core import QgsSimpleMarkerSymbolLayerBase

            forme = QgsSimpleMarkerSymbolLayerBase.encodeShape(sl.shape())
        except Exception as e:
            journal('Forme du symbole non lue (%s) : image utilisée.' % e)
        sans_dd = True
        try:
            sans_dd = not sl.dataDefinedProperties().hasActiveProperties()
        except Exception as e:
            journal('Propriétés définies par les données non lues (%s).' % e)
        decale = False
        try:
            o = sl.offset()
            decale = o.x() != 0 or o.y() != 0
        except Exception as e:
            journal('Décalage du symbole non lu (%s).' % e)
        if forme == 'circle' and sans_dd and not decale:
            taille = unite_vers_px(sl.size(), sl.sizeUnit(), 6.0) or 6.0
            hx, a = couleur(sl.color())
            sx, sa = couleur(sl.strokeColor())
            ep = epaisseur_px(sl.strokeWidth(), sl.strokeWidthUnit())
            if ep is None:
                ep = 1.0
            avec_trait = (
                _pen_int(sl.strokeStyle()) != _pen_int(Qt.PenStyle.NoPen)
                and sa > 0
            )
            return {
                'type': 'cercle',
                'radius': round(max(taille / 2.0, 1.5), 2),
                'fill': True,
                'fillColor': hx,
                'fillOpacity': round(a * op, 3),
                'stroke': bool(avec_trait),
                'color': sx,
                'opacity': round(sa * op, 3),
                'weight': round(max(ep, 0.4), 2) if avec_trait else 0,
            }
    octets, w, h = rendre_marqueur(symbole, couche)
    ressources[nom_fichier] = octets
    return {'type': 'icone', 'url': nom_fichier, 'w': w, 'h': h}


# ------------------------------------------------------------------ étiquettes
def lire_etiquettes(couche):
    """Retourne (dict de style, QgsExpression) ou (None, None)."""
    if not couche.labelsEnabled() or couche.labeling() is None:
        return None, None
    lab = couche.labeling()
    reglages = None
    if isinstance(lab, QgsVectorLayerSimpleLabeling):
        reglages = lab.settings()
    else:
        try:
            for r in lab.rootRule().children():
                if r.settings() is not None and r.active():
                    reglages = r.settings()
                    break
        except Exception:
            reglages = None
    if reglages is None or not reglages.fieldName:
        return None, None
    texte = (
        reglages.fieldName
        if reglages.isExpression
        else QgsExpression.quotedColumnRef(reglages.fieldName)
    )
    expr = QgsExpression(texte)
    if expr.hasParserError():
        journal(
            'Étiquettes de %s : expression non lue (%s)'
            % (couche.name(), expr.parserErrorString()),
            Qgis.MessageLevel.Warning,
        )
        return None, None
    fmt = reglages.format()
    taille = unite_vers_px(fmt.size(), fmt.sizeUnit(), 12.0) or 12.0
    hx, _a = couleur(fmt.color())
    st = {
        'couleur': hx,
        'taille': round(max(taille, 7), 1),
        'gras': bool(fmt.font().bold()),
        'police': fmt.font().family(),
    }
    tampon = fmt.buffer()
    if tampon.enabled():
        bx, _ba = couleur(tampon.color())
        bt = unite_vers_px(tampon.size(), tampon.sizeUnit(), 1.0) or 1.0
        st['tampon'] = {
            'couleur': bx,
            'taille': round(min(max(bt * 0.5, 1.0), 2.0), 1),
        }
    try:
        if reglages.scaleVisibility:
            st['zmin'] = echelle_vers_zoom(reglages.minimumScale)
            st['zmax'] = echelle_vers_zoom(reglages.maximumScale)
    except Exception as e:
        journal(
            'Échelles des étiquettes non lues (%s) : étiquettes visibles à '
            'toutes les échelles.' % e
        )
    return st, expr


# ------------------------------------------------------------------ export
CHAMPS_TECHNIQUES = re.compile(
    r'^(fid|ogc_fid|objectid(_\d+)?|shape_leng|shape_length|shape_area'
    r'|shape__length|shape__area)$',
    re.I,
)


def reparer_accents(v):
    """Répare un texte lu avec le mauvais encodage (ex. « AbÃ©lÃ© » au lieu de
    « Abélé »).
    """
    if not isinstance(v, str) or not re.search(
        '[ÃÂ][\x80-\xbf\u00a0-\u00bf\u0152\u0153\u0160\u0161\u0178'
        '\u017d\u017e\u02c6\u02dc\u2013-\u203a\u20ac\u2122]',
        v,
    ):
        return v
    for codec in ('cp1252', 'latin-1'):
        try:
            r = v.encode(codec).decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        if 'Ã' not in r:
            return r
    return v


def champs_par_defaut(couche):
    """Champs proposés dans les popups.

    Tous sauf ceux masqués dans le formulaire et les identifiants
    techniques (fid, OBJECTID, Shape_Length...).
    """
    out = []
    for i, f in enumerate(couche.fields()):
        if CHAMPS_TECHNIQUES.match(f.name()):
            continue
        try:
            if couche.editorWidgetSetup(i).type() == 'Hidden':
                continue
        except Exception as e:
            journal(
                '%s : formulaire du champ %s non lu (%s).'
                % (couche.name(), f.name(), e)
            )
        out.append(f.name())
    return out


def exporter_couche(
    couche,
    cid,
    reglage,
    projet,
    emprise_filtre,
    precision,
    ressources,
    avertir,
    progression,
    tolerance_m=0.0,
    champs_sup=None,
):
    """Exporte une couche vecteur. Retourne (définition, texte GeoJSON,
    rectangle WGS84).
    """
    geom = type_geom(couche)
    if geom is None:
        avertir(
            '%s : type de géométrie non pris en charge, couche ignorée.'
            % couche.name()
        )
        return None, None, None

    renderer = couche.renderer()
    if renderer is None:
        avertir('%s : pas de symbologie, couche ignorée.' % couche.name())
        return None, None, None
    renderer = renderer.clone()
    inverse = renderer.type() == 'invertedPolygonRenderer'

    # Symboles de légende -> styles
    elements = []
    try:
        for it in renderer.legendSymbolItems():
            if it.symbol() is None:
                continue
            try:
                if it.isCheckable() and not renderer.legendSymbolItemChecked(
                    it.ruleKey()
                ):
                    continue
            except Exception as e:
                journal('Classe de légende non vérifiée (%s) : gardée.' % e)
            elements.append(it)
    except Exception as e:
        journal(
            '%s : légende non lue (%s)' % (couche.name(), e),
            Qgis.MessageLevel.Warning,
        )

    styles, legende, cle_index = [], [], {}
    for i, it in enumerate(elements):
        sym = it.symbol()
        nom_img = 'img/%s_s%d.png' % (cid, i)
        try:
            if geom == 'polygon':
                styles.append(style_polygone(sym))
            elif geom == 'line':
                styles.append(style_ligne(sym))
            else:
                styles.append(
                    style_point(
                        sym, couche, ressources, 'img/%s_m%d.png' % (cid, i)
                    )
                )
            ressources[nom_img] = apercu_symbole(sym, couche, geom)
        except Exception as e:
            journal(
                '%s : symbole %d non converti (%s)' % (couche.name(), i, e),
                Qgis.MessageLevel.Warning,
            )
            styles.append(_style_defaut(geom))
            ressources[nom_img] = png_vide()
        legende.append({'label': it.label() or '', 'img': nom_img})
        cle_index[it.ruleKey()] = i

    repli = not styles
    if repli:
        avertir(
            '%s : symbologie non reconnue (%s), style par défaut utilisé.'
            % (couche.name(), renderer.type())
        )
        styles = [_style_defaut(geom)]
        legende = []

    # Champs des popups
    noms_champs = couche.fields().names()
    choisis = [
        n
        for n in (
            reglage.get('champs')
            if reglage.get('champs') is not None
            else champs_par_defaut(couche)
        )
        if n in noms_champs
    ]
    if (
        reglage.get('titre_champ') in noms_champs
        and reglage.get('titre_champ') not in choisis
    ):
        choisis.insert(0, reglage.get('titre_champ'))
    idx_champs = [(n, couche.fields().indexOf(n)) for n in choisis]
    champs_def = [[n, couche.attributeDisplayName(i)] for n, i in idx_champs]
    # Champs utilisés par les graphiques (exportés même s'ils ne sont pas dans
    # la popup)
    gp = reglage.get('graph_popup') or {}
    graph_popup = None
    if gp.get('champs'):
        gch = [n for n in gp['champs'] if n in noms_champs]
        if gch:
            graph_popup = {
                'type': gp.get('type') or 'barres',
                'champs': [
                    [
                        n,
                        couche.attributeDisplayName(
                            couche.fields().indexOf(n)
                        ),
                    ]
                    for n in gch
                ],
            }
    sup = list(champs_sup or []) + [
        n for n, _l in (graph_popup or {}).get('champs', [])
    ]
    for n in sup:
        if n in noms_champs and n not in choisis:
            choisis.append(n)
            idx_champs.append((n, couche.fields().indexOf(n)))

    # Étiquettes
    etq, etq_expr = (None, None)
    if reglage.get('etiquettes', True):
        etq, etq_expr = lire_etiquettes(couche)

    # Rendu : contexte d'évaluation (avec un peintre factice, certains symboles
    # en ont besoin)
    img_fictive = QImage(16, 16, QImage.Format.Format_ARGB32_Premultiplied)
    peintre = QPainter(img_fictive)
    ctx = _contexte_rendu(peintre, 96.0, couche)
    ec = ctx.expressionContext()
    if etq_expr is not None:
        etq_expr.prepare(ec)

    # Infobulle HTML de QGIS (map tip) utilisée comme popup
    modele_popup = ''
    if reglage.get('infobulle'):
        try:
            modele_popup = couche.mapTipTemplate() or ''
        except Exception:
            modele_popup = ''
        if not modele_popup.strip():
            modele_popup = ''

    xform = QgsCoordinateTransform(couche.crs(), WGS84, projet)
    tol = 0.0
    if tolerance_m and geom in ('line', 'polygon'):
        tol = (
            tolerance_m / 111320.0
            if couche.crs().isGeographic()
            else float(tolerance_m)
        )
    requete = QgsFeatureRequest()
    if emprise_filtre is not None:
        try:
            requete.setFilterRect(emprise_filtre(couche))
        except Exception as e:
            journal(
                '%s : filtre d\'emprise ignoré (%s)' % (couche.name(), e),
                Qgis.MessageLevel.Warning,
            )

    total = max(couche.featureCount(), 1)
    morceaux = []
    rect = QgsRectangle()
    rect.setMinimal()
    n = 0
    ignores = 0
    renderer.startRender(ctx, couche.fields())
    try:
        avec_cles = hasattr(renderer, 'legendKeysForFeature')
        for f in couche.getFeatures(requete):
            n += 1
            if n % 500 == 0:
                progression(n, total)
            g = f.geometry()
            if g is None or g.isNull() or g.isEmpty():
                continue
            ec.setFeature(f)
            if not repli and not renderer.willRenderFeature(f, ctx):
                ignores += 1
                continue
            s = 0
            if cle_index and avec_cles:
                try:
                    cles = renderer.legendKeysForFeature(f, ctx)
                    rangs = [cle_index[k] for k in cles if k in cle_index]
                    if rangs:
                        s = min(rangs)
                    elif len(cle_index) > 1:
                        ignores += 1
                        continue
                except Exception:
                    s = 0
            g = QgsGeometry(g)
            if QgsWkbTypes.isCurvedType(g.wkbType()):
                g = QgsGeometry(g.constGet().segmentize())
            if tol > 0:
                gs = g.simplify(tol)
                if gs is not None and not gs.isNull() and not gs.isEmpty():
                    g = gs
            if g.transform(xform) != 0:
                continue
            props = {}
            attrs = f.attributes()
            for nom, i in idx_champs:
                props[nom] = valeur_json(attrs[i])
            props['__s'] = s
            if modele_popup:
                try:
                    props['__p'] = QgsExpression.replaceExpressionText(
                        modele_popup, ec
                    )
                except Exception as e:
                    journal(
                        'Infobulle QGIS non calculée pour une entité (%s) : '
                        'popup standard.' % e
                    )
            if etq_expr is not None:
                v = valeur_json(etq_expr.evaluate(ec))
                if v is not None and v != '':
                    props['__l'] = reparer_accents(
                        v if isinstance(v, str) else str(v)
                    )
            gj = g.asJson(precision)
            if 'nan' in gj or 'inf' in gj:
                ignores += 1
                continue
            rect.combineExtentWith(g.boundingBox())
            morceaux.append(
                '{"type":"Feature","properties":%s,"geometry":%s}'
                % (
                    json.dumps(
                        props, ensure_ascii=False, separators=(',', ':')
                    ),
                    gj,
                )
            )
    finally:
        renderer.stopRender(ctx)
        peintre.end()
    progression(total, total)

    if not morceaux:
        avertir('%s : aucune entité à exporter.' % couche.name())
    if ignores:
        journal(
            '%s : %d entités non dessinées dans QGIS (catégories décochées '
            'ou filtres) ignorées.' % (couche.name(), ignores)
        )

    texte = '{"type":"FeatureCollection","features":[%s]}' % ','.join(morceaux)

    definition = {
        'id': cid,
        'nom': couche.name(),
        'geom': geom,
        'styles': styles,
        'legende': legende,
        'champs': champs_def,
        'popup': bool(reglage.get('popup', True))
        and (bool(champs_def) or bool(modele_popup)),
        'titreChamp': (
            reglage.get('titre_champ')
            if reglage.get('titre_champ') in noms_champs
            else None
        ),
        'masquerVides': bool(reglage.get('masquer_vides', True)),
        'recherche': bool(reglage.get('recherche', True)),
        'inverse': inverse,
        'graphPopup': graph_popup,
        'etiquette': etq,
        'opacite': (
            round(couche.opacity(), 3) if hasattr(couche, 'opacity') else 1
        ),
        'visible': bool(reglage.get('visible', True)),
        'zmin': None,
        'zmax': None,
        'nb': len(morceaux),
        'canvas': len(morceaux) > 1500 or len(texte) > 2000000,
        'taille': len(texte.encode('utf-8')),
    }
    if couche.hasScaleBasedVisibility():
        definition['zmin'] = echelle_vers_zoom(couche.minimumScale())
        definition['zmax'] = echelle_vers_zoom(couche.maximumScale())
    return definition, texte, (rect if morceaux else None)


def _style_defaut(geom):
    if geom == 'polygon':
        return {
            'fill': True,
            'fillColor': '#007AC2',
            'fillOpacity': 0.35,
            'stroke': True,
            'color': '#00619B',
            'weight': 1,
            'opacity': 1,
        }
    if geom == 'line':
        return {'traits': [{'color': '#00619B', 'weight': 2, 'opacity': 1}]}
    return {
        'type': 'cercle',
        'radius': 5,
        'fill': True,
        'fillColor': '#007AC2',
        'fillOpacity': 1,
        'stroke': True,
        'color': '#ffffff',
        'weight': 1,
        'opacity': 1,
    }


def definition_xyz(couche):
    """Couche de tuiles XYZ -> définition Leaflet."""
    try:
        parts = QgsProviderRegistry.instance().decodeUri(
            'wms', couche.source()
        )
    except Exception:
        parts = {}
    url = parts.get('url') or ''
    if not url:
        return None
    d = {
        'nom': couche.name(),
        'url': url,
        'opacite': (
            round(couche.opacity(), 3) if hasattr(couche, 'opacity') else 1
        ),
        'attribution': (
            couche.attribution() if hasattr(couche, 'attribution') else ''
        ),
    }
    try:
        if parts.get('zmax'):
            d['zmax'] = int(parts['zmax'])
        if parts.get('zmin'):
            d['zmin'] = int(parts['zmin'])
    except (TypeError, ValueError):
        pass
    if not d['attribution']:
        try:
            d['attribution'] = (
                couche.metadata().rights()[0]
                if couche.metadata().rights()
                else ''
            )
        except Exception:
            d['attribution'] = ''
    return d


def couches_ordonnees(projet):
    """Couches du projet dans l'ordre de dessin (haut en premier)."""
    racine = projet.layerTreeRoot()
    try:
        ordre = racine.layerOrder()
    except Exception:
        ordre = [n.layer() for n in racine.findLayers()]
    return [c for c in ordre if c is not None]


def signets_projet(projet):
    """Signets spatiaux du projet -> [{nom, emprise [[s, o], [n, e]]}]."""
    out = []
    try:
        gestion = projet.bookmarkManager()
        signets = gestion.bookmarks()
    except Exception:
        return out
    for b in signets:
        try:
            r = b.extent()
            crs = (
                r.crs()
                if hasattr(r, 'crs') and r.crs().isValid()
                else projet.crs()
            )
            r84 = QgsCoordinateTransform(
                crs, WGS84, projet
            ).transformBoundingBox(QgsRectangle(r))
            em = [
                [r84.yMinimum(), r84.xMinimum()],
                [r84.yMaximum(), r84.xMaximum()],
            ]
            if all(math.isfinite(v) for pt in em for v in pt):
                out.append({'nom': b.name() or 'Signet', 'emprise': em})
        except Exception as e:
            journal('Signet ignoré (%s)' % e, Qgis.MessageLevel.Warning)
    return out


def chemin_groupe(projet, couche):
    """Chemin des groupes QGIS de la couche, par exemple
    'Diagnostic/Équipements'.
    """
    n = projet.layerTreeRoot().findLayer(couche.id())
    noms = []
    p = n.parent() if n is not None else None
    while p is not None and p.parent() is not None:
        noms.append(p.name().replace('/', '-'))
        p = p.parent()
    return '/'.join(reversed(noms))


def couche_visible(projet, couche):
    n = projet.layerTreeRoot().findLayer(couche.id())
    return bool(n and n.isVisible())


def exporter(projet, reglages, emprise_canevas=None, progression=None):
    """Exporte le projet en carte web.

    reglages : dict (voir dialog.py) avec titre, sous_titre, sources, auteur,
    logo,
               fond, emprise ('canevas'|'couches'), filtrer_emprise, dossier,
               fichier_unique, geojson, precision, legende, controle_couches,
               echelle, bouton_emprise, couches {id: {...}}
    emprise_canevas : (QgsRectangle, QgsCoordinateReferenceSystem) ou None
    Retourne (chemin index.html, liste d'avertissements).
    """
    avert = []

    def avertir(m):
        avert.append(m)
        journal(m, Qgis.MessageLevel.Warning)

    def prog(texte, i, n):
        if progression is not None and progression(texte, i, n) is False:
            raise ExportAnnule()

    choix = reglages.get('couches', {})
    precision = int(reglages.get('precision', 6))

    filtre = None
    if reglages.get('filtrer_emprise') and emprise_canevas is not None:
        rect_c, crs_c = emprise_canevas

        def rect_dans_crs(couche):
            return QgsCoordinateTransform(
                crs_c, couche.crs(), projet
            ).transformBoundingBox(rect_c)

        filtre = rect_dans_crs

    ressources = {}
    donnees = {}
    defs = []
    tuiles = []
    fonds_connus = []  # fonds intégrés présents dans le projet en XYZ
    fonds_projet = []  # autres fonds XYZ du projet (Google, Bing...)
    rect_total = QgsRectangle()
    rect_total.setMinimal()

    a_exporter = [
        c
        for c in couches_ordonnees(projet)
        if c.id() in choix and choix[c.id()].get('exporter', True)
    ]
    champs_graph = {}
    for g in reglages.get('graphiques') or []:
        champs_graph.setdefault(g.get('couche'), []).extend(
            [x for x in (g.get('categorie'), g.get('valeur')) if x]
        )
    cid_par_couche = {}
    if not a_exporter:
        raise ValueError('Aucune couche sélectionnée pour l\'export.')

    for k, couche in enumerate(a_exporter):
        reglage = choix.get(couche.id(), {})
        cid = 'c%d' % k
        prog(
            'Couche %d/%d : %s' % (k + 1, len(a_exporter), couche.name()),
            k,
            len(a_exporter),
        )
        if est_vecteur(couche):

            def p_couche(i, n, _k=k, _nom=couche.name()):
                prog(
                    'Couche %d/%d : %s (%d entités)'
                    % (_k + 1, len(a_exporter), _nom, i),
                    _k,
                    len(a_exporter),
                )

            try:
                d, texte, rect = exporter_couche(
                    couche,
                    cid,
                    reglage,
                    projet,
                    filtre,
                    precision,
                    ressources,
                    avertir,
                    p_couche,
                    tolerance_m=float(reglages.get('simplifier', 0) or 0),
                    champs_sup=champs_graph.get(couche.id()),
                )
            except ExportAnnule:
                raise
            except Exception as e:
                avertir(
                    '%s : erreur pendant l\'export (%s), couche ignorée.'
                    % (couche.name(), e)
                )
                continue
            if d is None:
                continue
            mo = d['taille'] / 1048576.0
            if d['nb'] > 30000 or mo > 15:
                avertir(
                    '%s : %d entités, %.0f Mo de données. La carte risque '
                    'd\'être lente ou de ne pas '
                    's\'afficher : utiliser l\'option de simplification '
                    '(onglet Options), filtrer à '
                    'l\'emprise ou ne pas exporter cette couche.'
                    % (couche.name(), d['nb'], mo)
                )
            d['groupe'] = (
                chemin_groupe(projet, couche)
                if reglages.get('groupes', True)
                else ''
            )
            defs.append(d)
            donnees[cid] = texte
            cid_par_couche[couche.id()] = cid
            if rect is not None:
                rect_total.combineExtentWith(rect)
        elif est_xyz(couche):
            d = definition_xyz(couche)
            if d is None:
                avertir(
                    '%s : adresse des tuiles non lue, couche ignorée.'
                    % couche.name()
                )
                continue
            if est_fond_xyz(d['url']):
                cle = fond_integre(d['url'])
                if cle:
                    if cle not in fonds_connus:
                        fonds_connus.append(cle)
                elif not any(p['url'] == d['url'] for p in fonds_projet):
                    fonds_projet.append(
                        {
                            'nom': d['nom'],
                            'url': d['url'],
                            'attribution': d.get('attribution') or '',
                        }
                    )
                journal(
                    '%s : fond de carte du projet, ajouté à la liste des '
                    'fonds.' % couche.name()
                )
                continue
            d['visible'] = bool(reglage.get('visible', True))
            d['groupe'] = (
                chemin_groupe(projet, couche)
                if reglages.get('groupes', True)
                else ''
            )
            if 'tile.openstreetmap.org' in d['url']:
                avertir(
                    '%s : les serveurs tile.openstreetmap.org refusent les '
                    'cartes ouvertes en local '
                    '(message 403 Access blocked). Elle s\'affichera '
                    'seulement une fois la carte '
                    'publiée sur un serveur web ; sinon, utiliser le fond '
                    'OpenStreetMap (CARTO Voyager).' % couche.name()
                )
            tuiles.append(d)
        else:
            avertir(
                '%s : couche raster ou d\'un autre type, non prise en charge '
                'dans cette version.' % couche.name()
            )

    if not defs and not tuiles:
        raise ValueError(
            'Aucune couche n\'a pu être exportée. Voir le journal "%s".' % TAG
        )

    # Emprise
    emprise = None
    if reglages.get('emprise') == 'canevas' and emprise_canevas is not None:
        rect_c, crs_c = emprise_canevas
        try:
            r = QgsCoordinateTransform(
                crs_c, WGS84, projet
            ).transformBoundingBox(rect_c)
            emprise = [
                [r.yMinimum(), r.xMinimum()],
                [r.yMaximum(), r.xMaximum()],
            ]
        except Exception as e:
            avertir(
                'Emprise du canevas non convertie (%s), emprise des couches '
                'utilisée.' % e
            )
    if emprise is not None and not all(
        math.isfinite(v) for pt in emprise for v in pt
    ):
        emprise = None
    if emprise is None and not rect_total.isEmpty():
        r = rect_total
        if r.width() == 0 and r.height() == 0:
            r = QgsRectangle(
                r.xMinimum() - 0.01,
                r.yMinimum() - 0.01,
                r.xMaximum() + 0.01,
                r.yMaximum() + 0.01,
            )
        emprise = [[r.yMinimum(), r.xMinimum()], [r.yMaximum(), r.xMaximum()]]

    # Logos
    def copier_logo(chemin, nom):
        chemin = (chemin or '').strip()
        if not chemin:
            return None
        if not os.path.isfile(chemin):
            avertir('Logo introuvable : %s' % chemin)
            return None
        ext = os.path.splitext(chemin)[1].lower() or '.png'
        rel = 'img/%s%s' % (nom, ext)
        with open(chemin, 'rb') as fh:
            ressources[rel] = fh.read()
        return rel

    logo_rel = copier_logo(reglages.get('logo'), 'logo')
    logo_d_rel = copier_logo(reglages.get('logo_droite'), 'logo_droite')

    # Graphiques du panneau
    graphiques = []
    for g in reglages.get('graphiques') or []:
        cid = cid_par_couche.get(g.get('couche'))
        if not cid:
            avertir(
                'Graphique « %s » : sa couche n\'est pas exportée, graphique '
                'ignoré.' % (g.get('titre') or '')
            )
            continue
        agregat = (
            g.get('agregat')
            if g.get('agregat') in ('nombre', 'somme', 'moyenne')
            else 'nombre'
        )
        if agregat != 'nombre' and not g.get('valeur'):
            agregat = 'nombre'
        graphiques.append(
            {
                'titre': g.get('titre') or '',
                'couche': cid,
                'type': g.get('type') or 'barres',
                'categorie': g.get('categorie') or '',
                'agregat': agregat,
                'valeur': g.get('valeur') or '',
                'emprise': bool(g.get('emprise', True)),
                'max': int(g.get('max', 10) or 10),
                'tri': bool(g.get('tri', True)),
            }
        )

    tuiles.reverse()  # du bas vers le haut pour l'empilement Leaflet
    date_txt = (
        date.today().strftime('%d/%m/%Y') if reglages.get('date', True) else ''
    )
    auteur = (reglages.get('auteur') or '').strip()
    organisation = (reglages.get('organisation') or '').strip()
    carte = {
        'titre': reglages.get('titre') or '',
        'fonds': webgen.liste_fonds(
            reglages.get('fond', 'esri_topo'),
            (
                None
                if reglages.get('fonds_proposes') is None
                else list(reglages['fonds_proposes']) + fonds_connus
            ),
            list(reglages.get('fonds_perso') or []) + fonds_projet,
        ),
        'emprise': emprise,
        'couches': [
            {k: v for k, v in d.items() if k not in ('nb', 'taille')}
            for d in defs
        ],
        'tuiles': tuiles,
        'graphiques': graphiques,
        'options': {
            'legende': bool(reglages.get('legende', True)),
            'controleCouches': bool(reglages.get('controle_couches', True)),
            'echelle': bool(reglages.get('echelle', True)),
            'boutonEmprise': bool(reglages.get('bouton_emprise', True)),
        },
        'mise': {
            'disposition': reglages.get('disposition', 'laterale'),
            'theme': reglages.get('theme', 'clair'),
            'panneauPos': reglages.get('panneau_pos', 'topright'),
            'panneauReplie': bool(reglages.get('panneau_replie', False)),
            'legendePos': reglages.get('legende_pos', 'bottomright'),
            'legendeRepliee': bool(reglages.get('legende_repliee', False)),
            'legendeDansPanneau': bool(
                reglages.get('legende_dans_panneau', False)
            ),
            'miniPos': reglages.get('mini_pos', 'bottomleft'),
            'graphiquesPos': reglages.get('graphiques_pos', 'bottomleft'),
            'graphiquesReplies': bool(
                reglages.get('graphiques_replies', False)
            ),
        },
        'outils': {
            'pleinEcran': bool(reglages.get('o_plein_ecran', True)),
            'mesure': bool(reglages.get('o_mesure', True)),
            'recherche': bool(reglages.get('o_recherche', True)),
            'localiser': bool(reglages.get('o_localiser', True)),
            'coordonnees': bool(reglages.get('o_coordonnees', True)),
            'miniCarte': bool(reglages.get('o_mini_carte', False)),
            'imprimer': bool(reglages.get('o_imprimer', True)),
            'aPropos': bool(reglages.get('o_apropos', True)),
            'tableau': bool(reglages.get('o_tableau', True)),
            'partage': bool(reglages.get('o_partage', True)),
            'theme': bool(reglages.get('o_theme', True)),
            'signets': bool(reglages.get('o_signets', True)),
        },
        'sousTitre': reglages.get('sous_titre') or '',
        'accueil': bool(reglages.get('accueil', False)),
        'signets': (
            signets_projet(projet) if reglages.get('o_signets', True) else []
        ),
        'apropos': {
            'libelle': reglages.get('libelle_auteur') or 'Conception',
            'texte': reglages.get('description') or '',
            'auteur': auteur,
            'organisation': organisation,
            'contact': reglages.get('contact') or '',
            'sources': reglages.get('sources') or '',
            'date': date_txt,
        },
    }
    entete = {
        'titre': reglages.get('titre') or 'Carte',
        'sous_titre': reglages.get('sous_titre') or '',
        'sources': reglages.get('sources') or '',
        'auteur': auteur,
        'libelle_auteur': reglages.get('libelle_auteur') or 'Conception',
        'auteur_bandeau': bool(reglages.get('auteur_bandeau', True)),
        'organisation': organisation,
        'contact': reglages.get('contact') or '',
        'date': date_txt,
        'logo': logo_rel,
        'logo_droite': logo_d_rel,
        'couleur': reglages.get('couleur', '#007AC2'),
        'couleur_bandeau': reglages.get('couleur_bandeau', '#FFFFFF'),
        'couleur_texte': reglages.get('couleur_texte', '#151515'),
        'police': reglages.get('police', 'Figtree'),
        'bandeau': bool(reglages.get('bandeau', True)),
        'pied': bool(reglages.get('pied', True)),
        'apropos': bool(reglages.get('o_apropos', True)),
    }

    prog('Écriture des fichiers', len(a_exporter), len(a_exporter))
    parent = reglages.get('dossier') or os.path.expanduser('~')
    dossier = webgen.preparer_dossier(
        parent, webgen.nom_dossier(reglages.get('titre'))
    )
    index = webgen.ecrire_site(
        dossier,
        DOSSIER_WEB,
        carte,
        entete,
        donnees,
        ressources,
        fichier_unique=bool(reglages.get('fichier_unique', False)),
        geojson_aussi=bool(reglages.get('geojson', False)),
    )
    journal('Carte web écrite : %s' % index)
    return index, avert
