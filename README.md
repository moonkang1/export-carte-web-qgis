<img src="logos/logo_export_carte_web_128.png" width="96" align="right" alt="Logo Export Carte Web">

# Export Carte Web

Extension QGIS qui transforme le projet ouvert en carte web Leaflet autonome : couches, symbologie,
étiquettes, légende, popups, graphiques, table attributaire et outils. La carte s'ouvre en local
(file://) ou se publie sur n'importe quel serveur web. Style par défaut inspiré d'Esri (bleu #007AC2,
bandeau blanc, gris neutres, police libre Figtree) et fond Esri World Topo ; tout reste modifiable.

**Conception et développement : Mounkang Souloukna**, géomaticien (Tchad).
Copyright (c) 2026 Mounkang Souloukna. Logiciel libre sous licence GNU GPL v2 ou ultérieure.

![Aperçu d'une carte exportée](docs/apercu.png)

## Installation

1. Télécharger `export_carte_web_1.0.1.zip` dans l'onglet [Releases](../../releases).
2. QGIS > Extensions > Installer/Gérer les extensions > Installer depuis un ZIP.
3. L'extension apparaît dans le menu Internet > Export Carte Web et dans la barre d'outils Internet.

Versions de QGIS : 3.22 à 3.x.

## Contenu du dépôt

- `export_carte_web/` : code source de l'extension (Python, et le moteur de la carte en JavaScript).
- `logos/` : logo de l'extension (SVG, PNG 64 et 128 px).
- `docs/` : aperçu d'une carte de test.

Le mode d'emploi détaillé est dans [export_carte_web/README.md](export_carte_web/README.md).

## Signature de l'auteur

Chaque carte exportée porte la mention « Export Carte Web © Mounkang Souloukna » dans l'attribution
de la carte, ainsi que les balises `generator` et `copyright` de la page.

## Licences

- Extension : GNU GPL v2 ou ultérieure (voir `LICENSE`).
- Composants intégrés : Leaflet 1.9.4 (BSD 2 clauses), Chart.js 4.6 (MIT), icônes Lucide (ISC),
  polices Figtree et Roboto (SIL Open Font License 1.1).
