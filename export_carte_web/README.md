# Export Carte Web (extension QGIS)

Transforme le projet QGIS ouvert en carte web Leaflet autonome, avec légende, popups, graphiques et outils.
Par défaut, la carte suit une charte inspirée d'Esri (style ArcGIS) : bleu #007AC2, bandeau blanc,
gris neutres, police libre Figtree (proche d'Avenir Next) et fond Esri World Topo. Couleurs et police
restent modifiables dans l'onglet Mise en page.

## Auteur

Extension conçue et développée par **Mounkang Souloukna**, géomaticien (Tchad).
Copyright (c) 2026 Mounkang Souloukna. Logiciel libre sous licence GNU GPL v2 ou ultérieure.

Chaque carte exportée porte la signature de l'extension : la mention « Export Carte Web © Mounkang
Souloukna » dans l'attribution de la carte, et les balises `generator` et `copyright` de la page.

## Installation

1. QGIS > Extensions > Installer/Gérer les extensions > Installer depuis un ZIP.
2. Choisir `export_carte_web_1.0.1.zip`, puis Installer l'extension.
3. L'extension apparaît dans le menu Internet > Export Carte Web et dans la barre d'outils Internet (icône projection conique).

## Utilisation

1. Ouvrir le projet, régler la symbologie, les étiquettes, les groupes et l'ordre des couches comme d'habitude.
2. Internet > Export Carte Web > Exporter le projet en carte web...
3. Onglet Carte : titre, sous-titre, sources (pied de page), description (fenêtre À propos), auteur
   (nom, mention, organisation, contact ; le nom s'affiche dans le bandeau et le pied de page,
   avec la mention « Conception » par défaut).
4. Onglet Mise en page : couleur principale, fond et texte du bandeau (bouton Charte Esri pour revenir aux valeurs par défaut), police,
   logo à gauche et à droite, bandeau et pied de page, position du panneau des couches, de la légende
   et de la mini-carte, légende intégrée au panneau, groupes du projet.
5. Onglet Fonds et emprise : fond à l'ouverture, fonds proposés, fond XYZ personnalisé, emprise initiale.
6. Onglet Couches : couches exportées, affichées à l'ouverture, popups, étiquettes. Le bouton de la
   dernière colonne règle la popup de chaque couche : champs, titre, champs vides masqués, recherche,
   ou infobulle HTML de QGIS (Propriétés de la couche > Affichage).
7. Onglet Graphiques : ajouter des graphiques (barres verticales ou horizontales, secteurs, anneau) pour
   une couche : nombre d'entités, somme ou moyenne d'un champ, groupés par un champ. Ils s'affichent dans un
   panneau de la carte, peuvent suivre la partie de la carte affichée, et un clic sur une barre zoome sur
   les entités concernées. Un graphique dans les popups (plusieurs champs numériques d'une entité) se
   règle par couche, dans l'onglet Couches.
8. Onglet Outils : panneau des couches, légende, échelle, recherche, mesure, plein écran, position GPS,
   coordonnées, mini-carte, impression ou PDF, fenêtre À propos.
9. Onglet Export : fichier HTML unique, GeoJSON, précision, simplification (1 m par défaut), modèles.
10. Choisir le dossier de sortie puis Exporter. La carte s'ouvre dans le navigateur.

Les réglages sont enregistrés dans le projet (.qgz) ; le nom, l'organisation, les logos et les couleurs
sont aussi gardés d'un projet à l'autre. Internet > Export Carte Web > Réexporter avec les derniers
réglages refait la carte en un clic. Un modèle de réglages (.json) permet de réutiliser la même mise en
page sur d'autres projets (onglet Export).

## La carte web

- Panneau latéral à onglets (disposition par défaut) : Couches, Légende, Graphiques, Signets, À propos.
  Il se replie d'un clic ; sur téléphone il s'ouvre par le bouton en haut à droite. La disposition à panneaux
  flottants reste disponible (onglet Mise en page).
- Table attributaire (bouton tableau) : tri par colonne, filtre sur un champ ou sur tous, limite à
  l'emprise visible, filtre appliqué à la carte, export CSV (Excel) et GeoJSON des lignes filtrées ; un clic
  sur une ligne zoome sur l'entité et ouvre sa popup.
- Popups : en-tête souligné de la couleur principale, photos en vignettes, bouton Zoomer, entité surlignée.
- Signets : les signets spatiaux du projet QGIS deviennent un onglet du panneau.
- Partage : le bouton de partage copie un lien qui rouvre la carte au même endroit.
- Thème clair ou sombre (bouton, mémorisé par le navigateur) et écran d'accueil facultatif.
- Bouton Aperçu dans la boîte de dialogue : ouvre la carte depuis un dossier temporaire, sans rien enregistrer.

## Résultat

Un sous-dossier portant le nom du titre, qui contient `index.html`, la bibliothèque Leaflet, les polices
Figtree et Roboto, les données en WGS84 (`data/`) et les icônes (`img/`). Le dossier entier peut être copié sur un
serveur web, une clé USB ou partagé tel quel. Avec l'option Fichier HTML unique, tout est dans
`index.html` (pratique pour un envoi par mail ou WhatsApp). Les fonds de carte demandent une connexion
internet ; les couches exportées s'affichent même hors ligne.

## Si la carte ne s'affiche pas

- La page montre un message rouge en haut de la carte quand un fichier manque ou qu'une erreur se produit.
- Pour plus de détail : dans Edge ou Chrome, touche F12, onglet Console. Les lignes en rouge indiquent le problème.
- Une couche très lourde (par exemple une classification vectorisée avec des dizaines de milliers de polygones)
  peut ralentir le navigateur. L'export le signale ; il est alors possible de simplifier les géométries
  (onglet Options), de filtrer à l'emprise du canevas ou de ne pas exporter cette couche.
- Garder le dossier complet : index.html seul ne suffit pas, sauf en mode Fichier HTML unique.

## Ce qui est repris du projet

- Couches vecteur (points, lignes, polygones), dans l'ordre de dessin et les groupes du projet, avec leur opacité.
- Symbologie : symbole unique, catégorisé, gradué, par règles, polygones inversés (masque), rendu par grappes
  (repris comme le rendu intégré). Les catégories décochées dans QGIS ne sont pas exportées.
- Points : cercles simples en vecteur ; tous les autres symboles (SVG, polices, symboles composés) rendus en image par QGIS.
- Lignes : traits superposés (ex. routes avec bordure) repris.
- Légende générée à partir des symboles QGIS, repliable par couche.
- Étiquettes simples (champ ou expression), couleur, taille, tampon, visibilité selon l'échelle ;
  celles qui se chevauchent sont masquées, comme dans QGIS.
- Visibilité des couches selon l'échelle.
- Popups avec les alias des champs ; liens et photos (adresses http) affichés ; infobulle HTML de QGIS en option.
- Couches de tuiles XYZ du projet.

## Fonds de carte

Esri World Topo (par défaut), Esri World Imagery, Esri gris clair, OpenStreetMap (rendu CARTO Voyager),
CARTO clair, aucun fond, ou un fond XYZ personnalisé. Le serveur tile.openstreetmap.org refuse les cartes
ouvertes en local (message 403 Access blocked) : c'est pourquoi le fond OpenStreetMap passe par CARTO.

## Limites de cette version

- Rasters (GeoTIFF, WMS, etc.) non exportés : ils sont signalés à la fin de l'export.
- Symbologies avancées approximées : remplissages par motif, dégradés et effets de bord (aplat léger),
  lignes de marqueurs, valeurs définies par les données.
- Étiquettes : pas de gestion des collisions ni de placement avancé ; une seule règle pour l'étiquetage par règles.
- Cartes de chaleur et rendu 2.5D non pris en charge (style par défaut appliqué).
- Au-delà de quelques dizaines de milliers d'entités, la carte peut devenir lente dans le navigateur.

## Licences

- Extension : GNU GPL v2 ou ultérieure.
- Leaflet 1.9.4 : licence BSD 2 clauses (`web/lib/leaflet/LICENSE`).
- Chart.js 4.6 : licence MIT (`web/lib/chartjs/LICENSE.md`).
- Icônes Lucide : licence ISC (`web/lib/icones/LICENSE`).
- Polices Figtree et Roboto : SIL Open Font License 1.1 (`web/fonts/OFL-Figtree.txt`, `web/fonts/OFL.txt`).
