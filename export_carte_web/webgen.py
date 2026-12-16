# -*- coding: utf-8 -*-
# Export Carte Web - extension QGIS
# Conception : Mounkang Souloukna
# Copyright (c) 2026 Mounkang Souloukna
# Licence : GNU GPL v2 ou ultérieure
"""Génération du site web (index.html, config.js, données).

Ce module n'importe pas QGIS : il reçoit une description de la carte
déjà préparée et écrit les fichiers. Il peut donc être testé seul.
"""

import base64
import html
import json
import os
import re
import shutil

MARQUEUR = '.export_carte_web'


CONCEPTEUR = 'Mounkang Souloukna'
COPYRIGHT = 'Copyright (c) 2026 Mounkang Souloukna'


def _lire_version():
    try:
        with open(
            os.path.join(os.path.dirname(__file__), 'metadata.txt'),
            encoding='utf-8',
        ) as fh:
            for ligne in fh:
                if ligne.startswith('version='):
                    return ligne.split('=', 1)[1].strip()
    except OSError:
        pass
    return ''


VERSION = _lire_version()

FONDS = {
    'esri_topo': {
        'nom': 'Esri World Topo',
        'url': (
            'https://server.arcgisonline.com/ArcGIS'
            '/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}'
        ),
        'attribution': 'Fond de carte &copy; <a href="https://www.esri.com" '
        'target="_blank" rel="noopener">Esri</a>, '
        'HERE, Garmin, USGS, OpenStreetMap',
        'maxNativeZoom': 19,
    },
    'esri_imagerie': {
        'nom': 'Esri World Imagery (satellite)',
        'url': (
            'https://server.arcgisonline.com/ArcGIS'
            '/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
        ),
        'attribution': 'Imagerie &copy; <a href="https://www.esri.com" '
        'target="_blank" rel="noopener">Esri</a>, '
        'Maxar, Earthstar Geographics et la communaut&eacute; des '
        'utilisateurs SIG',
        'maxNativeZoom': 19,
    },
    'esri_gris': {
        'nom': 'Esri gris clair',
        'url': (
            'https://server.arcgisonline.com/ArcGIS'
            '/rest/services/Canvas/World_Light_Gray_Base'
            '/MapServer/tile/{z}/{y}/{x}'
        ),
        'attribution': 'Fond de carte &copy; <a href="https://www.esri.com" '
        'target="_blank" rel="noopener">Esri</a>, HERE, '
        'Garmin, OpenStreetMap',
        'maxNativeZoom': 16,
    },
    'osm': {
        # tile.openstreetmap.org refuse les pages ouvertes en local (file://,
        # sans en-tête Referer) :
        # on utilise le rendu OSM de CARTO, qui les accepte.
        'nom': 'OpenStreetMap (CARTO Voyager)',
        'url': (
            'https://{s}.basemaps.cartocdn.com/'
            'rastertiles/voyager/{z}/{x}/{y}{r}.png'
        ),
        'subdomains': 'abcd',
        'attribution': '&copy; <a '
        'href="https://www.openstreetmap.org/copyright" '
        'target="_blank" rel="noopener">contributeurs '
        'OpenStreetMap</a>, &copy; <a '
        'href="https://carto.com/attributions" '
        'target="_blank" rel="noopener">CARTO</a>',
        'maxNativeZoom': 20,
    },
}
FONDS['carto_clair'] = {
    'nom': 'CARTO clair',
    'url': 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
    'subdomains': 'abcd',
    'attribution': '&copy; <a href="https://www.openstreetmap.org/copyright" '
    'target="_blank" rel="noopener">OpenStreetMap</a>, &copy; '
    '<a href="https://carto.com/attributions" target="_blank" '
    'rel="noopener">CARTO</a>',
    'maxNativeZoom': 20,
}
FONDS['aucun'] = {'nom': 'Aucun fond', 'url': '', 'attribution': ''}
ORDRE_FONDS = [
    'esri_topo',
    'esri_imagerie',
    'esri_gris',
    'osm',
    'carto_clair',
    'aucun',
]


def js_json(obj):
    """JSON sûr à placer dans une balise <script>."""
    s = json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
    return (
        s.replace('</', '<\\/').replace(' ', '\\u2028').replace(' ', '\\u2029')
    )


def js_texte_sur(s):
    """Rend sûr un texte JSON déjà sérialisé (GeoJSON) pour <script>."""
    return (
        s.replace('</', '<\\/').replace(' ', '\\u2028').replace(' ', '\\u2029')
    )


def nom_dossier(titre):
    """Nom de dossier simple à partir du titre."""
    s = titre or 'carte_web'
    rempl = {
        'à': 'a',
        'â': 'a',
        'ä': 'a',
        'é': 'e',
        'è': 'e',
        'ê': 'e',
        'ë': 'e',
        'î': 'i',
        'ï': 'i',
        'ô': 'o',
        'ö': 'o',
        'ù': 'u',
        'û': 'u',
        'ü': 'u',
        'ç': 'c',
        'œ': 'oe',
        'æ': 'ae',
        'ÿ': 'y',
    }
    s = ''.join(rempl.get(ch, ch) for ch in s.lower())
    s = re.sub(r'[^a-z0-9]+', '_', s).strip('_')
    return s[:60] or 'carte_web'


def liste_fonds(defaut, choisis=None, perso=None):
    """Liste des fonds pour config.js, le fond choisi marqué par défaut.

    choisis : clés proposées (None = toutes) ; perso : liste de dict
    nom/url/attribution.
    """
    out = []
    cles = [
        k
        for k in ORDRE_FONDS
        if choisis is None or k in choisis or k == defaut
    ]
    for cle in cles:
        f = dict(FONDS[cle])
        f['defaut'] = cle == defaut
        out.append(f)
    for i, p in enumerate(perso or []):
        if not p.get('url'):
            continue
        out.append(
            {
                'nom': p.get('nom') or 'Fond personnalisé %d' % (i + 1),
                'url': p['url'],
                'attribution': html.escape(p.get('attribution') or ''),
                'maxNativeZoom': 19,
                'defaut': defaut == 'perso%d' % i,
            }
        )
    if not any(f['defaut'] for f in out) and out:
        out[0]['defaut'] = True
    return out


def couleur_foncee(hexa, facteur=0.77):
    """Version plus foncée d'une couleur #RRGGBB."""
    try:
        h = hexa.lstrip('#')
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return '#%02X%02X%02X' % (
            int(r * facteur),
            int(g * facteur),
            int(b * facteur),
        )
    except (ValueError, IndexError):
        return '#00619B'


def couleur_valide(hexa, defaut):
    return (
        hexa
        if isinstance(hexa, str) and re.match(r'^#[0-9A-Fa-f]{6}$', hexa or '')
        else defaut
    )


POLICES = {
    'Figtree': "'Figtree', 'Avenir Next', Avenir, 'Segoe UI', Arial, "
    "sans-serif",
    'Roboto': "'Roboto', Arial, Helvetica, sans-serif",
    'Arial': "Arial, Helvetica, sans-serif",
    'Segoe UI': "'Segoe UI', Roboto, Arial, sans-serif",
    'Calibri': "Calibri, 'Segoe UI', Arial, sans-serif",
    'Georgia': "Georgia, 'Times New Roman', serif",
}

# Polices fournies avec l'extension (préfixe des fichiers woff2 dans web/fonts)
POLICES_INTEGREES = {'Figtree': 'figtree-', 'Roboto': 'roboto-'}


def preparer_dossier(parent, nom):
    """Crée le dossier de sortie.

    Un dossier déjà produit par l'extension (marqueur présent) est réutilisé
    et ses sous-dossiers générés sont vidés. Un dossier existant qui n'a pas
    été produit par l'extension n'est jamais touché : on prend un autre nom.
    """
    base = os.path.join(parent, nom)
    cible = base
    i = 2
    while os.path.exists(cible):
        if os.path.isdir(cible) and os.path.exists(
            os.path.join(cible, MARQUEUR)
        ):
            break
        cible = '%s_%d' % (base, i)
        i += 1
    os.makedirs(cible, exist_ok=True)
    for sous in ('data', 'img'):
        d = os.path.join(cible, sous)
        if os.path.isdir(d):
            shutil.rmtree(d)
    for f in ('index.html', 'config.js', 'app.js', 'style.css'):
        p = os.path.join(cible, f)
        if os.path.isfile(p):
            os.remove(p)
    with open(os.path.join(cible, MARQUEUR), 'w', encoding='utf-8') as fh:
        fh.write('Dossier produit par l\'extension QGIS Export Carte Web.\n')
    return cible


def avec_graphiques(carte):
    return bool(carte.get('graphiques')) or any(
        c.get('graphPopup') for c in carte.get('couches', [])
    )


def _data_uri(octets, nom):
    ext = os.path.splitext(nom)[1].lower()
    mime = {
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.svg': 'image/svg+xml',
        '.gif': 'image/gif',
        '.webp': 'image/webp',
        '.woff2': 'font/woff2',
    }.get(ext, 'application/octet-stream')
    return 'data:%s;base64,%s' % (
        mime,
        base64.b64encode(octets).decode('ascii'),
    )


def _remplacer_ressources(obj, ressources):
    """Remplace dans la config les chemins relatifs par des data URI."""
    if isinstance(obj, dict):
        return {
            k: _remplacer_ressources(v, ressources) for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [_remplacer_ressources(v, ressources) for v in obj]
    if isinstance(obj, str) and obj in ressources:
        return _data_uri(ressources[obj], obj)
    return obj


def _texte_html(t):
    return '<br>'.join(
        html.escape(ligne) for ligne in (t or '').strip().splitlines()
    )


def construire_html(entete, css_bloc, js_blocs, logos):
    """Assemble la page. css_bloc / js_blocs : balises déjà prêtes ; logos :
    (gauche, droite) src ou None.
    """
    titre = entete.get('titre') or 'Carte'
    sous_titre = entete.get('sous_titre') or ''
    sources = entete.get('sources') or ''
    auteur = entete.get('auteur') or ''
    organisation = entete.get('organisation') or ''
    contact = entete.get('contact') or ''
    date = entete.get('date') or ''
    principale = couleur_valide(entete.get('couleur'), '#007AC2')
    fond_b = couleur_valide(entete.get('couleur_bandeau'), '#FFFFFF')
    texte_b = couleur_valide(entete.get('couleur_texte'), '#151515')
    police = POLICES.get(entete.get('police') or 'Figtree', POLICES['Figtree'])
    logo_g, logo_d = logos

    h = []
    h.append('<!DOCTYPE html>')
    h.append(
        '<!-- Carte produite avec QGIS et l\'extension Export Carte Web %s, '
        'conçue par Mounkang Souloukna. %s. -->' % (VERSION, COPYRIGHT)
    )
    h.append('<html lang="fr">')
    h.append('<head>')
    h.append('<meta charset="utf-8">')
    h.append(
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
    )
    h.append(
        '<meta name="generator" content="Export Carte Web %s - extension '
        'QGIS de Mounkang Souloukna">' % VERSION
    )
    h.append(
        '<meta name="copyright" content="Extension Export Carte Web : %s">'
        % COPYRIGHT
    )
    if auteur:
        h.append(
            '<meta name="author" content="%s">'
            % html.escape(auteur, quote=True)
        )
    if sous_titre:
        h.append(
            '<meta name="description" content="%s">'
            % html.escape(sous_titre, quote=True)
        )
    h.append('<title>%s</title>' % html.escape(titre))
    h.append(css_bloc)
    h.append(
        '<style>:root{--principale:%s;--principale-fonce:%s;'
        '--fond-bandeau:%s;--texte-bandeau:%s;--police:%s;}</style>'
        % (principale, couleur_foncee(principale), fond_b, texte_b, police)
    )
    h.append('</head>')
    h.append('<body>')
    if entete.get('bandeau', True):
        h.append('<header class="entete">')
        if logo_g:
            h.append(
                '<img class="logo" src="%s" alt="Logo">'
                % html.escape(logo_g, quote=True)
            )
        h.append('<div class="titres"><h1>%s</h1>' % html.escape(titre))
        if sous_titre:
            h.append('<p class="sous-titre">%s</p>' % html.escape(sous_titre))
        h.append('</div>')
        if auteur and entete.get('auteur_bandeau', True):
            bloc = (
                '<div class="auteur-bandeau"><div>%s <span '
                'class="nom">%s</span></div>'
                % (
                    html.escape(entete.get('libelle_auteur') or 'Conception'),
                    html.escape(auteur),
                )
            )
            if organisation:
                bloc += '<div class="org">%s</div>' % html.escape(organisation)
            bloc += '</div>'
            h.append(bloc)
        if logo_d:
            h.append(
                '<img class="logo" src="%s" alt="Logo">'
                % html.escape(logo_d, quote=True)
            )
        h.append('</header>')
    h.append(
        '<div class="app"><aside id="barre" class="barre" '
        'aria-label="Panneau de la carte"></aside><div '
        'id="carte"></div></div>'
    )
    if entete.get('pied', True):
        h.append('<footer class="pied">')
        gauche = []
        if sources:
            gauche.append(
                '<span class="pied-label">Sources :</span> %s'
                % _texte_html(sources)
            )
        h.append('<div class="pied-gauche">%s</div>' % '<br>'.join(gauche))
        droite = []
        if auteur:
            a = '<span class="pied-label">%s :</span> %s' % (
                html.escape(entete.get('libelle_auteur') or 'Conception'),
                html.escape(auteur),
            )
            if organisation:
                a += ', %s' % html.escape(organisation)
            droite.append(a)
        if contact:
            droite.append(html.escape(contact))
        if date:
            droite.append(
                '<span class="pied-label">Date :</span> %s' % html.escape(date)
            )
        if entete.get('apropos'):
            droite.append('<a href="#" id="lien-apropos">À propos</a>')
        h.append(
            '<div class="pied-droite">%s</div>'
            % ' &nbsp;|&nbsp; '.join(droite)
        )
        h.append('</footer>')
    h.extend(js_blocs)
    h.append('</body>')
    h.append('</html>')
    return '\n'.join(h) + '\n'


def ecrire_site(
    dossier,
    web_dir,
    carte,
    entete,
    donnees,
    ressources,
    fichier_unique=False,
    geojson_aussi=False,
):
    """Écrit la carte web.

    dossier     : dossier de sortie (déjà préparé)
    web_dir     : dossier 'web' de l'extension (Leaflet, polices, app.js,
    style.css)
    carte       : dict sérialisé dans window.CARTE
    entete      : dict titre, sous_titre, sources, auteur, date, logo (chemin
    relatif ou None)
    donnees     : dict id de couche -> texte GeoJSON (FeatureCollection)
    ressources  : dict chemin relatif -> octets (icônes, légende, logo)
    Retourne le chemin de index.html.
    """

    def lire(rel, binaire=False):
        p = os.path.join(web_dir, rel)
        with open(
            p,
            'rb' if binaire else 'r',
            **({} if binaire else {'encoding': 'utf-8'})
        ) as fh:
            return fh.read()

    carte = dict(carte)
    carte['extension'] = {
        'nom': 'Export Carte Web',
        'version': VERSION,
        'concepteur': CONCEPTEUR,
        'copyright': COPYRIGHT,
    }
    logos_rel = (entete.get('logo'), entete.get('logo_droite'))
    index = os.path.join(dossier, 'index.html')

    if fichier_unique:
        leaflet_css = lire('lib/leaflet/leaflet.css')
        for img in ('layers.png', 'layers-2x.png', 'marker-icon.png'):
            octets = lire('lib/leaflet/images/' + img, binaire=True)
            leaflet_css = leaflet_css.replace(
                'url(images/%s)' % img, 'url(%s)' % _data_uri(octets, img)
            )
        style_css = lire('style.css')
        # Seule la police intégrée choisie est incorporée, pour garder le
        # fichier léger
        choisie = POLICES_INTEGREES.get(entete.get('police') or 'Figtree')
        for nomf in sorted(os.listdir(os.path.join(web_dir, 'fonts'))):
            if not nomf.endswith('.woff2'):
                continue
            if choisie and nomf.startswith(choisie):
                cible = _data_uri(lire('fonts/' + nomf, binaire=True), nomf)
            else:
                cible = 'about:blank'
            style_css = style_css.replace(
                'url(fonts/%s)' % nomf, 'url(%s)' % cible
            )
        css_bloc = '<style>\n%s\n</style>\n<style>\n%s\n</style>' % (
            leaflet_css,
            style_css,
        )

        carte_inl = _remplacer_ressources(carte, ressources)
        js = [
            '<script>\n%s\n</script>'
            % lire('lib/leaflet/leaflet.js').replace('</script', '<\\/script'),
            (
                '<script>\n%s\n</script>'
                % lire('lib/chartjs/chart.umd.min.js').replace(
                    '</script', '<\\/script'
                )
                if avec_graphiques(carte)
                else ''
            ),
            '<script>window.CARTE = %s;</script>' % js_json(carte_inl),
            '<script>window.DONNEES = window.DONNEES || {};</script>',
            '<script>\n%s\n</script>' % lire('lib/icones/icones.js'),
            '<script>\n%s\n</script>' % lire('app.js'),
        ]
        # Données en blocs JSON lus après l'affichage de la carte
        for cid, gj in donnees.items():
            js.append(
                '<script type="application/json" id="donnees-%s">%s</script>'
                % (cid, js_texte_sur(gj))
            )
        logos = tuple(
            _data_uri(ressources[r], r) if r and r in ressources else None
            for r in logos_rel
        )
        page = construire_html(entete, css_bloc, js, logos)
        with open(index, 'w', encoding='utf-8') as fh:
            fh.write(page)
        if geojson_aussi:
            _ecrire_geojson(dossier, donnees, carte)
        return index

    # Mode dossier : fichiers séparés
    for rel in ('lib', 'fonts'):
        src = os.path.join(web_dir, rel)
        dst = os.path.join(dossier, rel)
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    shutil.copy2(
        os.path.join(web_dir, 'app.js'), os.path.join(dossier, 'app.js')
    )
    shutil.copy2(
        os.path.join(web_dir, 'style.css'), os.path.join(dossier, 'style.css')
    )

    for rel, octets in ressources.items():
        p = os.path.join(dossier, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as fh:
            fh.write(octets)

    carte = dict(carte)
    carte['couches'] = [
        dict(c, fichier='data/%s.js' % c['id']) if c['id'] in donnees else c
        for c in carte.get('couches', [])
    ]
    with open(os.path.join(dossier, 'config.js'), 'w', encoding='utf-8') as fh:
        fh.write('window.CARTE = %s;\n' % js_json(carte))

    os.makedirs(os.path.join(dossier, 'data'), exist_ok=True)
    js = [
        '<script src="lib/leaflet/leaflet.js"></script>',
        (
            '<script src="lib/chartjs/chart.umd.min.js"></script>'
            if avec_graphiques(carte)
            else ''
        ),
        '<script src="config.js"></script>',
        '<script>window.DONNEES = window.DONNEES || {};</script>',
    ]
    for cid, gj in donnees.items():
        with open(
            os.path.join(dossier, 'data', '%s.js' % cid), 'w', encoding='utf-8'
        ) as fh:
            fh.write(
                'window.DONNEES = window.DONNEES || {};\nwindow.DONNEES[%s] = '
                % js_json(cid)
            )
            fh.write(js_texte_sur(gj))
            fh.write(';\n')
    js.append('<script src="lib/icones/icones.js"></script>')
    js.append('<script src="app.js"></script>')
    css_bloc = (
        '<link rel="stylesheet" href="lib/leaflet/leaflet.css">\n'
        '<link rel="stylesheet" href="style.css">'
    )
    page = construire_html(entete, css_bloc, js, logos_rel)
    with open(index, 'w', encoding='utf-8') as fh:
        fh.write(page)
    if geojson_aussi:
        _ecrire_geojson(dossier, donnees, carte)
    return index


def _ecrire_geojson(dossier, donnees, carte):
    """Copie les données en .geojson (WGS84) avec un nom lisible."""
    noms = {c['id']: c.get('nom', c['id']) for c in carte.get('couches', [])}
    d = os.path.join(dossier, 'data')
    os.makedirs(d, exist_ok=True)
    for cid, gj in donnees.items():
        nom = '%s_%s.geojson' % (cid, nom_dossier(noms.get(cid, cid)))
        with open(os.path.join(d, nom), 'w', encoding='utf-8') as fh:
            fh.write(gj)
