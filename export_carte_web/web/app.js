/* Export Carte Web - moteur de la carte (Leaflet 1.9)
 * Conception : Mounkang Souloukna
 * Copyright (c) 2026 Mounkang Souloukna. Licence GNU GPL v2 ou ultérieure.
 * Lit window.CARTE (config.js) puis charge les données couche par couche
 * (data/*.js, ou blocs JSON intégrés en mode fichier unique).
 */
(function () {
  'use strict';

  // ------------------------------------------------ messages à l'écran
  var zoneCarte = document.getElementById('carte');
  var boiteMsg = null;
  function afficherMessage(txt, erreur) {
    if (!zoneCarte) { return; }
    if (!boiteMsg) {
      boiteMsg = document.createElement('div');
      boiteMsg.className = 'message-carte';
      zoneCarte.appendChild(boiteMsg);
    }
    if (!txt) { boiteMsg.style.display = 'none'; return; }
    boiteMsg.style.display = '';
    if (erreur) {
      var p = document.createElement('div');
      p.className = 'message-erreur';
      p.textContent = txt;
      var x = document.createElement('span');
      x.className = 'message-fermer';
      x.innerHTML = '&times;';
      x.title = 'Fermer';
      x.onclick = function () { p.parentNode.removeChild(p); };
      p.appendChild(x);
      boiteMsg.appendChild(p);
    } else {
      var q = boiteMsg.querySelector('.message-info');
      if (!q) { q = document.createElement('div'); q.className = 'message-info'; boiteMsg.insertBefore(q, boiteMsg.firstChild); }
      q.textContent = txt;
    }
  }
  function masquerInfo() {
    if (!boiteMsg) { return; }
    var q = boiteMsg.querySelector('.message-info');
    if (q) { q.parentNode.removeChild(q); }
    if (!boiteMsg.querySelector('.message-erreur')) { boiteMsg.style.display = 'none'; }
  }
  window.addEventListener('error', function (ev) {
    var ou = ev.filename ? ' (' + String(ev.filename).split('/').pop() + ', ligne ' + ev.lineno + ')' : '';
    afficherMessage('Erreur : ' + (ev.message || 'inconnue') + ou + '. Le détail est dans la console du navigateur (touche F12).', true);
  });
  if (typeof L === 'undefined') {
    afficherMessage('La bibliothèque Leaflet (lib/leaflet/leaflet.js) n\'a pas pu être chargée. Il faut garder le dossier complet à côté de index.html.', true);
    return;
  }

  var C = window.CARTE || {};
  window.DONNEES = window.DONNEES || {};
  var couches = C.couches || [];
  var tuiles = C.tuiles || [];
  var opts = C.options || {};
  var mise = C.mise || {};
  var outils = C.outils || {};
  C.graphiques = C.graphiques || [];
  var petitEcran = window.innerWidth < 760;
  var laterale = (mise.disposition || 'laterale') === 'laterale' && !!document.getElementById('barre');
  var CLE_LOCALE = 'carteweb:' + (C.titre || location.pathname);

  function ico(nom, taille) {
    var t = taille || 18;
    var d = (window.ICONES || {})[nom] || '';
    return '<svg class="ico" xmlns="http://www.w3.org/2000/svg" width="' + t + '" height="' + t + '" viewBox="0 0 24 24" fill="none" ' +
      'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + d + '</svg>';
  }
  function lireLocal(k, defaut) { try { var v = localStorage.getItem(CLE_LOCALE + ':' + k); return v === null ? defaut : v; } catch (e) { return defaut; } }
  function ecrireLocal(k, v) { try { localStorage.setItem(CLE_LOCALE + ':' + k, v); } catch (e) { /* stockage indisponible */ } }

  // Thème clair ou sombre
  function appliquerTheme(t) {
    if (t === 'sombre') { L.DomUtil.addClass(document.body, 'sombre'); } else { L.DomUtil.removeClass(document.body, 'sombre'); }
  }
  appliquerTheme(lireLocal('theme', mise.theme || 'clair'));

  function esc(v) {
    return String(v)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function vide(v) { return v === null || v === undefined || v === ''; }

  function formatValeur(v) {
    if (vide(v)) { return ''; }
    if (typeof v === 'object') { return esc(JSON.stringify(v)); }
    if (typeof v === 'number') { return esc(v.toLocaleString('fr-FR', { maximumFractionDigits: 6 })); }
    var s = String(v);
    if (/^https?:\/\/\S+$/i.test(s)) {
      if (/\.(jpe?g|png|gif|webp)(\?.*)?$/i.test(s)) {
        return '<a href="' + esc(s) + '" target="_blank" rel="noopener"><img class="popup-img" src="' + esc(s) + '" alt=""></a>';
      }
      return '<a href="' + esc(s) + '" target="_blank" rel="noopener">' + esc(s) + '</a>';
    }
    return esc(s).replace(/\n/g, '<br>');
  }

  function dansPlage(z, zmin, zmax) {
    if (zmin !== null && zmin !== undefined && z < zmin) { return false; }
    if (zmax !== null && zmax !== undefined && z > zmax) { return false; }
    return true;
  }

  function bouton(parent, classe, titre, html, action) {
    var a = L.DomUtil.create('a', classe, parent);
    a.href = '#';
    a.title = titre;
    a.setAttribute('role', 'button');
    a.setAttribute('aria-label', titre);
    a.innerHTML = html;
    L.DomEvent.on(a, 'click', function (ev) { L.DomEvent.stop(ev); action(a); });
    return a;
  }

  // ---------------------------------------------------------------- carte
  var map = L.map('carte', { zoomControl: false, maxZoom: 20 });
  // Signature permanente de l'extension, distincte de la mention d'auteur réglable
  map.attributionControl.setPrefix('<a href="https://leafletjs.com" target="_blank" rel="noopener">Leaflet</a> | ' +
    '<span class="signature-ecw" title="Extension QGIS conçue par Mounkang Souloukna">Export Carte Web &copy; Mounkang Souloukna</span>');
  L.control.zoom({ position: 'topleft', zoomInTitle: 'Zoom avant', zoomOutTitle: 'Zoom arrière' }).addTo(map);

  // Fonds de carte
  var fonds = [];
  var fondActif = null;
  (C.fonds || []).forEach(function (f) {
    var o = { attribution: f.attribution || '', maxZoom: 20, maxNativeZoom: f.maxNativeZoom || 19, zIndex: 1 };
    if (f.subdomains) { o.subdomains = f.subdomains; }
    var t = f.url ? L.tileLayer(f.url, o) : L.layerGroup();
    fonds.push({ nom: f.nom, couche: t, url: f.url, o: o });
    if (f.defaut && !fondActif) { fondActif = fonds[fonds.length - 1]; }
  });
  if (!fondActif && fonds.length) { fondActif = fonds[0]; }
  if (fondActif) { fondActif.couche.addTo(map); }
  function choisirFond(i) {
    if (fondActif) { map.removeLayer(fondActif.couche); }
    fondActif = fonds[i];
    if (fondActif) { fondActif.couche.addTo(map); }
    if (mini) { mini.majFond(); }
  }

  // Styles des étiquettes (une règle CSS par couche)
  var css = [];
  couches.forEach(function (c) {
    var e = c.etiquette;
    if (!e) { return; }
    var r = '.etq-' + c.id + '{color:' + e.couleur + ';font-size:' + e.taille + 'px;font-weight:' + (e.gras ? '700' : '400') + ';';
    if (e.police) { r += "font-family:'" + String(e.police).replace(/'/g, '') + "',var(--police);"; }
    if (e.tampon) {
      var b = e.tampon.taille, col = e.tampon.couleur, d = Math.round(b * 0.7 * 10) / 10;
      r += 'text-shadow:' + [
        b + 'px 0 1px ' + col, (-b) + 'px 0 1px ' + col, '0 ' + b + 'px 1px ' + col, '0 ' + (-b) + 'px 1px ' + col,
        d + 'px ' + d + 'px 1px ' + col, (-d) + 'px ' + (-d) + 'px 1px ' + col, d + 'px ' + (-d) + 'px 1px ' + col, (-d) + 'px ' + d + 'px 1px ' + col
      ].join(',') + ';';
    }
    r += '}';
    css.push(r);
  });
  if (css.length) {
    var st = document.createElement('style');
    st.textContent = css.join('\n');
    document.head.appendChild(st);
  }

  function styleDe(c, f) {
    var i = (f && f.properties && typeof f.properties.__s === 'number') ? f.properties.__s : 0;
    return c.styles[i] || c.styles[0] || {};
  }

  function estImage(nom, v) {
    if (typeof v !== 'string' || !/^https?:\/\/\S+$/i.test(v)) { return false; }
    return /\.(jpe?g|png|gif|webp)(\?.*)?$/i.test(v) || /photo|image|img|picture/i.test(nom || '');
  }
  // Champ qui sert de titre : celui choisi dans le plugin, sinon un champ « nom », « libellé »...
  var RE_TITRE = /^(nom|name|libelle|label|titre|title|designation|intitule|localite|village|site|toponyme)(_?\d*|_fr|_court)?$/;
  var RE_TECHNIQUE = /^(fid|ogc_fid|objectid(_\d+)?|shape_leng|shape_length|shape_area|shape__length|shape__area)$/i;
  function champTitre(c) {
    if (c._titre !== undefined) { return c._titre; }
    c._titre = c.titreChamp || null;
    if (!c._titre) {
      for (var i = 0; i < (c.champs || []).length; i++) {
        if (RE_TITRE.test(sansAccents(c.champs[i][0]))) { c._titre = c.champs[i][0]; break; }
      }
    }
    return c._titre;
  }
  function titreEntite(c, p) {
    var t = champTitre(c);
    return (t && !vide(p[t])) ? String(p[t]) : null;
  }
  function contenuPopup(c, f) {
    var p = f.properties || {};
    var graphe = (c.graphPopup && window.Chart) ? '<div class="popup-graph"><canvas></canvas></div>' : '';
    var actions = '<div class="popup-actions"><button type="button" class="popup-zoom">' + ico('zoom-in', 14) + ' Zoomer</button></div>';
    if (p.__p) {
      return '<div class="popup-qgis">' + p.__p + '</div>' + graphe + actions;
    }
    var titre = titreEntite(c, p);
    var h = '<div class="popup-entete"><div class="popup-titre">' + esc(titre || c.nom) + '</div>';
    if (titre) { h += '<div class="popup-couche">' + esc(c.nom) + '</div>'; }
    h += '</div>';
    var images = [], lignes = '';
    var champT = titre ? champTitre(c) : null;
    (c.champs || []).forEach(function (ch) {
      if (ch[0] === champT || RE_TECHNIQUE.test(ch[0])) { return; }
      var v = p[ch[0]];
      if (c.masquerVides && vide(v)) { return; }
      if (estImage(ch[0], v)) { images.push([ch[1], v]); return; }
      lignes += '<tr><th>' + esc(ch[1]) + '</th><td>' + formatValeur(v) + '</td></tr>';
    });
    if (images.length) {
      h += '<div class="popup-photos">';
      images.forEach(function (im) {
        h += '<a href="' + esc(im[1]) + '" target="_blank" rel="noopener" title="' + esc(im[0]) + '"><img src="' + esc(im[1]) + '" alt="' + esc(im[0]) + '" loading="lazy"></a>';
      });
      h += '</div>';
    }
    if (lignes) { h += '<table class="popup-table">' + lignes + '</table>'; }
    return h + graphe + actions;
  }

  // ------------------------------------------------------- recherche
  var index = [];
  function indexer(c, f, layer) {
    var p = f.properties || {};
    var morceaux = [];
    (c.champs || []).forEach(function (ch) { if (!vide(p[ch[0]]) && typeof p[ch[0]] !== 'object') { morceaux.push(String(p[ch[0]])); } });
    if (!vide(p.__l)) { morceaux.push(String(p.__l)); }
    if (!morceaux.length) { return; }
    var aff = !vide(p.__l) ? String(p.__l) : titreEntite(c, p);
    index.push({ t: sansAccents(morceaux.join(' | ')), aff: aff, m: morceaux, c: c, l: layer });
  }
  function sansAccents(s) {
    s = String(s).toLowerCase();
    return s.normalize ? s.normalize('NFD').replace(/[̀-ͯ]/g, '') : s;
  }

  // Les étiquettes sont créées seulement pour les entités visibles à l'écran
  var MAX_ETIQUETTES = 1500;
  var entites = {};  // id de couche -> [{p: propriétés, l: couche Leaflet}] pour les graphiques
  function lier(c, lpane, decalage, liste) {
    if (!entites[c.id]) { entites[c.id] = []; }
    var reg = entites[c.id];
    return function (f, layer) {
      var p = f.properties || {};
      layer._cw = c;
      reg.push({ p: p, l: layer, f: f });
      if (c.popup && ((c.champs && c.champs.length) || p.__p || c.graphPopup)) {
        layer.bindPopup(function () { return contenuPopup(c, f); }, { maxWidth: 380, autoPanPadding: [20, 20] });
      }
      if (c.recherche) { indexer(c, f, layer); }
      if (c.etiquette && !vide(p.__l)) {
        var ponctuel = (c.geom === 'point');
        layer._etq = {
          texte: esc(p.__l),
          options: {
            permanent: true,
            interactive: false,
            direction: ponctuel ? 'right' : 'center',
            offset: ponctuel ? [decalage(f), 0] : [0, 0],
            className: 'etiquette etq-' + c.id,
            pane: lpane,
            opacity: 1
          },
          lie: false
        };
        liste.push(layer);
      }
    };
  }

  function retirerEtiquette(l) {
    if (l._etq && l._etq.lie) { l.unbindTooltip(); l._etq.lie = false; }
  }

  var etats = [];
  var etatsParId = {};
  var voulu = {};

  function majEtiquettes() {
    var z = map.getZoom();
    var vue = map.getBounds().pad(0.15);
    etats.forEach(function (e) {
      var et = e.c.etiquette;
      if (!et || !e.etiquetables || !e.etiquetables.length) { return; }
      var actif = map.hasLayer(e.groupe) && dansPlage(z, e.c.zmin, e.c.zmax) && dansPlage(z, et.zmin, et.zmax);
      var dedans = [];
      if (actif) {
        e.etiquetables.forEach(function (l) {
          var ok = l.getLatLng ? vue.contains(l.getLatLng()) : vue.intersects(l.getBounds());
          if (ok) { dedans.push(l); } else { retirerEtiquette(l); }
        });
        if (dedans.length > MAX_ETIQUETTES) { actif = false; }
      }
      if (!actif) { e.etiquetables.forEach(retirerEtiquette); return; }
      dedans.forEach(function (l) {
        if (!l._etq.lie && l._map) { l.bindTooltip(l._etq.texte, l._etq.options); l._etq.lie = true; }
      });
    });
    planifierDesencombrement();
  }

  // Étiquettes qui se chevauchent : comme dans QGIS, on garde la première (couche du dessus,
  // puis ordre des entités) et on masque les suivantes, jusqu'au prochain zoom ou déplacement.
  var desencombrementPrevu = false;
  function planifierDesencombrement() {
    if (desencombrementPrevu) { return; }
    desencombrementPrevu = true;
    var raf = window.requestAnimationFrame || function (f) { return setTimeout(f, 16); };
    raf(function () { desencombrementPrevu = false; desencombrer(); });
  }
  function desencombrer() {
    var elements = [];
    etats.forEach(function (e) {
      (e.etiquetables || []).forEach(function (l) {
        if (!l._etq || !l._etq.lie || !l.getTooltip) { return; }
        var t = l.getTooltip();
        if (t && t._container && t._container.parentNode) { elements.push(t._container); }
      });
    });
    elements.forEach(function (el) { L.DomUtil.removeClass(el, 'etq-cachee'); });
    var boites = elements.map(function (el) { return el.getBoundingClientRect(); });
    var gardees = [];
    elements.forEach(function (el, i) {
      var r = boites[i];
      if (!r.width) { return; }
      var gene = false;
      for (var k = 0; k < gardees.length; k++) {
        var g = gardees[k];
        if (r.left < g.right + 2 && r.right > g.left - 2 && r.top < g.bottom && r.bottom > g.top) { gene = true; break; }
      }
      if (gene) { L.DomUtil.addClass(el, 'etq-cachee'); } else { gardees.push(r); }
    });
  }

  // Polygones inversés : un masque autour des entités
  function masqueInverse(c, data, pane, rendu) {
    var anneaux = [];
    var bornes = L.latLngBounds([]);
    function ajouter(poly) {
      if (!poly || !poly.length) { return; }
      var a = poly[0].map(function (xy) { return [xy[1], xy[0]]; });
      anneaux.push(a);
      bornes.extend(a);
    }
    (data.features || []).forEach(function (f) {
      var g = f.geometry;
      if (!g) { return; }
      if (g.type === 'Polygon') { ajouter(g.coordinates); }
      else if (g.type === 'MultiPolygon') { g.coordinates.forEach(ajouter); }
    });
    var monde = [[-89.9, -539.9], [-89.9, 539.9], [89.9, 539.9], [89.9, -539.9]];
    var p = L.polygon([monde].concat(anneaux), L.extend({ pane: pane, renderer: rendu, interactive: false }, c.styles[0] || {}));
    var g = L.featureGroup([p]);
    g._bornes = bornes;
    return g;
  }

  var n = couches.length;
  var panneau = null, legende = null, mini = null, graph = null;

  function construire(c, idx, data) {
    var rang = n - idx; // couche du haut = rang le plus élevé
    var pane = 'p_' + c.id, lpane = 'e_' + c.id;
    var pp = map.getPane(pane) || map.createPane(pane);
    pp.style.zIndex = String(400 + rang);
    if (c.opacite !== undefined && c.opacite < 1) { pp.style.opacity = String(c.opacite); }
    var lp = map.getPane(lpane) || map.createPane(lpane);
    lp.style.zIndex = String(620 + rang);
    lp.style.pointerEvents = 'none';

    var membres = [];
    var etiquetables = [];
    var rendu = c.canvas ? L.canvas({ pane: pane }) : undefined;
    var groupe;
    if (c.inverse) {
      groupe = masqueInverse(c, data, pane, rendu);
    } else {
      if (c.geom === 'line') {
        var nb = 1;
        c.styles.forEach(function (s) { if (s.traits && s.traits.length > nb) { nb = s.traits.length; } });
        for (var k = 0; k < nb; k++) {
          (function (k) {
            var dessus = (k === nb - 1);
            membres.push(L.geoJSON(data, {
              pane: pane,
              renderer: rendu,
              interactive: dessus,
              style: function (f) {
                var tr = styleDe(c, f).traits || [];
                var j = k - (nb - tr.length);
                if (j < 0 || !tr[j]) { return { stroke: false, opacity: 0, weight: 0, fill: false }; }
                return L.extend({ fill: false }, tr[j]);
              },
              onEachFeature: dessus ? lier(c, lpane, function () { return 0; }, etiquetables) : null
            }));
          })(k);
        }
      } else if (c.geom === 'polygon') {
        membres.push(L.geoJSON(data, {
          pane: pane,
          renderer: rendu,
          style: function (f) { return L.extend({}, styleDe(c, f)); },
          onEachFeature: lier(c, lpane, function () { return 0; }, etiquetables)
        }));
      } else {
        membres.push(L.geoJSON(data, {
          pane: pane,
          pointToLayer: function (f, latlng) {
            var s = styleDe(c, f);
            if (s.type === 'icone') {
              return L.marker(latlng, {
                pane: pane,
                icon: L.icon({
                  iconUrl: s.url,
                  iconSize: [s.w, s.h],
                  iconAnchor: [s.w / 2, s.h / 2],
                  popupAnchor: [0, -s.h / 4],
                  tooltipAnchor: [0, 0]
                })
              });
            }
            return L.circleMarker(latlng, L.extend({ pane: pane, renderer: rendu }, s));
          },
          onEachFeature: lier(c, lpane, function (f) {
            var s = styleDe(c, f);
            return (s.type === 'icone' ? s.w / 4 : (s.radius || 4)) + 2;
          }, etiquetables)
        }));
      }
      groupe = membres.length === 1 ? membres[0] : L.featureGroup(membres);
    }
    var ancien = etatsParId[c.id];
    var e = { type: 'vecteur', c: c, groupe: groupe, pane: pp, lpane: lp, etiquetables: etiquetables, idx: idx,
      data: ancien ? ancien.data : data };
    if (ancien) { etats[etats.indexOf(ancien)] = e; } else { etats.push(e); }
    etatsParId[c.id] = e;
    var vis = voulu.hasOwnProperty(c.id) ? voulu[c.id] : (c.visible !== false);
    if (vis) { groupe.addTo(map); }
    if (panneau) { panneau.pret(c.id); }
    if (graph) { graph.couchePrete(c.id); }
  }

  // Reconstruit une couche avec un sous-ensemble de ses entités (filtre)
  function reconstruire(id, features) {
    var e = etatsParId[id];
    if (!e || e.type !== 'vecteur') { return; }
    var vis = map.hasLayer(e.groupe);
    map.closePopup();
    map.removeLayer(e.groupe);
    entites[id] = [];
    index = index.filter(function (x) { return x.c.id !== id; });
    voulu[id] = vis;
    construire(e.c, e.idx, { type: 'FeatureCollection', features: features });
    majEtiquettes();
  }

  // Couches de tuiles XYZ du projet (sous les couches vectorielles)
  tuiles.forEach(function (t, i) {
    var o = { attribution: t.attribution || '', opacity: (t.opacite === undefined ? 1 : t.opacite), zIndex: 10 + i, maxZoom: 20 };
    if (t.zmax) { o.maxNativeZoom = t.zmax; }
    if (t.zmin) { o.minNativeZoom = t.zmin; }
    var tl = L.tileLayer(t.url, o);
    var id = 't' + i;
    t.id = id;
    var e = { type: 'tuile', c: t, groupe: tl };
    etatsParId[id] = e;
    if (t.visible !== false) { tl.addTo(map); }
  });

  function majZoom() {
    var z = map.getZoom();
    etats.forEach(function (e) {
      var ok = dansPlage(z, e.c.zmin, e.c.zmax);
      e.pane.style.display = ok ? '' : 'none';
    });
  }
  map.on('zoomend', majZoom);
  map.on('moveend overlayadd overlayremove', majEtiquettes);

  function basculer(id, afficher) {
    var e = etatsParId[id];
    voulu[id] = afficher;
    if (!e) { return; }
    if (afficher) { e.groupe.addTo(map); } else { map.removeLayer(e.groupe); }
    majEtiquettes();
    if (legende) { legende.maj(); }
  }

  function zoomerSur(id) {
    var e = etatsParId[id];
    if (!e || e.type !== 'vecteur') { return; }
    var b = e.groupe._bornes || (e.groupe.getBounds ? e.groupe.getBounds() : null);
    if (b && b.isValid()) { map.fitBounds(b, { padding: [20, 20], maxZoom: 17 }); }
  }

  function changerOpacite(id, v) {
    var e = etatsParId[id];
    if (!e) { return; }
    if (e.type === 'tuile') { e.groupe.setOpacity(v); return; }
    var base = (e.c.opacite === undefined ? 1 : e.c.opacite);
    e.pane.style.opacity = String(base * v);
  }

  function htmlLegende(c) {
    var lg = c.legende || [];
    var h = '';
    lg.forEach(function (it) {
      h += '<div class="leg-ligne"><img src="' + esc(it.img) + '" alt=""><span>' + esc(it.label || c.nom) + '</span></div>';
    });
    return h;
  }

  // ---------------------------------------------------- panneau des couches
  var Panneau = L.Control.extend({
    options: { position: mise.panneauPos || 'topright' },
    onAdd: function () {
      var d = L.DomUtil.create('div', 'panneau');
      this._div = d;
      var t = L.DomUtil.create('div', 'panneau-titre', d);
      t.innerHTML = 'Couches <span class="bascule">&#9662;</span>';
      var corps = L.DomUtil.create('div', 'panneau-corps', d);
      if (petitEcran || mise.panneauReplie) { L.DomUtil.addClass(d, 'replie'); }
      L.DomEvent.on(t, 'click', function () {
        if (L.DomUtil.hasClass(d, 'replie')) { L.DomUtil.removeClass(d, 'replie'); } else { L.DomUtil.addClass(d, 'replie'); }
      });
      L.DomEvent.disableClickPropagation(d);
      L.DomEvent.disableScrollPropagation(d);
      this._lignes = {};

      // Fonds
      if (fonds.length > 1) {
        var sf = L.DomUtil.create('details', 'grp grp-fonds', corps);
        if (!petitEcran) { sf.open = false; }
        var sm = L.DomUtil.create('summary', '', sf);
        sm.textContent = 'Fond de carte : ' + (fondActif ? fondActif.nom : '');
        this._resumeFond = sm;
        var self = this;
        fonds.forEach(function (f, i) {
          var lab = L.DomUtil.create('label', 'fond-ligne', sf);
          var r = L.DomUtil.create('input', '', lab);
          r.type = 'radio';
          r.name = 'fond';
          r.checked = (f === fondActif);
          lab.appendChild(document.createTextNode(' ' + f.nom));
          L.DomEvent.on(r, 'change', function () { choisirFond(i); self._resumeFond.textContent = 'Fond de carte : ' + f.nom; });
        });
      }

      // Arbre des groupes
      var racine = L.DomUtil.create('div', 'arbre', corps);
      var noeuds = { '': racine };
      var self2 = this;
      function noeud(chemin) {
        if (noeuds[chemin]) { return noeuds[chemin]; }
        var parties = chemin.split('/');
        var parent = noeud(parties.slice(0, -1).join('/'));
        var det = L.DomUtil.create('details', 'grp', parent);
        det.open = true;
        var sm = L.DomUtil.create('summary', '', det);
        var cb = L.DomUtil.create('input', 'grp-cb', sm);
        cb.type = 'checkbox';
        cb.checked = true;
        cb.title = 'Afficher ou masquer tout le groupe';
        L.DomEvent.on(cb, 'click', function (ev) { L.DomEvent.stopPropagation(ev); });
        L.DomEvent.on(cb, 'change', function () {
          var cases = det.querySelectorAll('.couche-ligne input.couche-cb');
          for (var i = 0; i < cases.length; i++) {
            if (cases[i].checked !== cb.checked) { cases[i].checked = cb.checked; basculer(cases[i].getAttribute('data-id'), cb.checked); }
          }
        });
        sm.appendChild(document.createTextNode(' ' + parties[parties.length - 1]));
        var contenu = L.DomUtil.create('div', 'grp-contenu', det);
        noeuds[chemin] = contenu;
        return contenu;
      }
      function ligne(c, type) {
        var parent = noeud(c.groupe || '');
        var row = L.DomUtil.create('div', 'couche-ligne' + (type === 'vecteur' ? ' en-attente' : ''), parent);
        var tete = L.DomUtil.create('div', 'couche-tete', row);
        var lab = L.DomUtil.create('label', 'couche-lab', tete);
        var cb = L.DomUtil.create('input', 'couche-cb', lab);
        cb.type = 'checkbox';
        cb.checked = c.visible !== false;
        cb.setAttribute('data-id', c.id);
        var nom = L.DomUtil.create('span', 'couche-nom', lab);
        nom.textContent = c.nom;
        L.DomEvent.on(cb, 'change', function () { basculer(c.id, cb.checked); });
        var btns = L.DomUtil.create('span', 'couche-btns', tete);
        if (type === 'vecteur') {
          var bz = L.DomUtil.create('button', 'mini-btn', btns);
          bz.type = 'button';
          bz.title = 'Zoomer sur la couche';
          bz.innerHTML = ico('scan-search', 15);
          L.DomEvent.on(bz, 'click', function () { zoomerSur(c.id); });
          if (outils.tableau) {
            var bt = L.DomUtil.create('button', 'mini-btn', btns);
            bt.type = 'button';
            bt.title = 'Table attributaire';
            bt.innerHTML = ico('table', 15);
            L.DomEvent.on(bt, 'click', function () { ouvrirTable(c.id); });
          }
        }
        var bo = L.DomUtil.create('button', 'mini-btn', btns);
        bo.type = 'button';
        bo.title = 'Transparence';
        bo.innerHTML = ico('blend', 15);
        var zo = L.DomUtil.create('div', 'couche-opacite', row);
        zo.style.display = 'none';
        var rg = L.DomUtil.create('input', '', zo);
        rg.type = 'range';
        rg.min = 0;
        rg.max = 100;
        rg.value = 100;
        L.DomEvent.on(bo, 'click', function () { zo.style.display = zo.style.display === 'none' ? '' : 'none'; });
        L.DomEvent.on(rg, 'input', function () { changerOpacite(c.id, rg.value / 100); });
        if (type === 'vecteur' && c.legende && c.legende.length === 1 && !c.legende[0].label && !(mise.legendeDansPanneau && opts.legende !== false)) {
          var img1 = document.createElement('img');
          img1.src = c.legende[0].img;
          img1.className = 'couche-symbole';
          img1.alt = '';
          lab.insertBefore(img1, nom);
        }
        if (type === 'vecteur' && mise.legendeDansPanneau && opts.legende !== false && c.legende && c.legende.length) {
          var lg = L.DomUtil.create('div', 'couche-legende', row);
          if (c.legende.length === 1 && !c.legende[0].label) {
            var img = document.createElement('img');
            img.src = c.legende[0].img;
            img.className = 'couche-symbole';
            lab.insertBefore(img, nom);
          } else {
            lg.innerHTML = htmlLegende(c);
            if (c.legende.length > 8) { L.DomUtil.addClass(row, 'leg-repliee'); }
            var bl = L.DomUtil.create('button', 'mini-btn', btns);
            bl.type = 'button';
            bl.title = 'Afficher ou masquer la légende';
            bl.innerHTML = ico('list', 15);
            L.DomEvent.on(bl, 'click', function () {
              if (L.DomUtil.hasClass(row, 'leg-repliee')) { L.DomUtil.removeClass(row, 'leg-repliee'); } else { L.DomUtil.addClass(row, 'leg-repliee'); }
            });
          }
        }
        self2._lignes[c.id] = row;
      }
      couches.forEach(function (c) { ligne(c, 'vecteur'); });
      tuiles.forEach(function (t) { ligne(t, 'tuile'); });
      return d;
    },
    pret: function (id) {
      var r = this._lignes[id];
      if (r) { L.DomUtil.removeClass(r, 'en-attente'); }
    },
    absent: function (id) {
      var r = this._lignes[id];
      if (r) { L.DomUtil.addClass(r, 'absente'); r.title = 'Données non chargées'; }
    }
  });

  // ------------------------------------------------------------ légende seule
  var Legende = L.Control.extend({
    options: { position: mise.legendePos || 'bottomright' },
    onAdd: function () {
      var d = L.DomUtil.create('div', 'legende');
      var t = L.DomUtil.create('div', 'legende-titre', d);
      t.innerHTML = 'Légende <span class="bascule">&#9662;</span>';
      this._corps = L.DomUtil.create('div', 'legende-corps', d);
      if (petitEcran || mise.legendeRepliee) { L.DomUtil.addClass(d, 'replie'); }
      L.DomEvent.on(t, 'click', function () {
        if (L.DomUtil.hasClass(d, 'replie')) { L.DomUtil.removeClass(d, 'replie'); } else { L.DomUtil.addClass(d, 'replie'); }
      });
      L.DomEvent.disableClickPropagation(d);
      L.DomEvent.disableScrollPropagation(d);
      this._fermees = {};
      var self = this;
      L.DomEvent.on(this._corps, 'click', function (ev) {
        var el = ev.target;
        while (el && el !== self._corps && !(el.getAttribute && el.getAttribute('data-id'))) { el = el.parentNode; }
        if (el && el !== self._corps && L.DomUtil.hasClass(el, 'leg-nom')) {
          var id = el.getAttribute('data-id');
          self._fermees[id] = !self._fermees[id];
          self.maj();
        }
      });
      this.maj();
      return d;
    },
    maj: function () {
      var h = '';
      var self = this;
      couches.forEach(function (c) {
        var e = etatsParId[c.id];
        if (!e || !map.hasLayer(e.groupe)) { return; }
        var lg = c.legende || [];
        if (!lg.length) { return; }
        if (lg.length === 1 && !lg[0].label) {
          h += '<div class="leg-ligne leg-seule"><img src="' + esc(lg[0].img) + '" alt=""><span>' + esc(c.nom) + '</span></div>';
          return;
        }
        var ferme = self._fermees.hasOwnProperty(c.id) ? self._fermees[c.id] : (lg.length > 10);
        self._fermees[c.id] = ferme;
        h += '<div class="leg-couche' + (ferme ? ' fermee' : '') + '"><div class="leg-nom" data-id="' + esc(c.id) + '">' +
          '<span class="fleche">' + (ferme ? '&#9656;' : '&#9662;') + '</span> ' + esc(c.nom) + '</div><div class="leg-items">' + htmlLegende(c) + '</div></div>';
      });
      this._corps.innerHTML = h || '<div class="leg-vide">Aucune couche affichée</div>';
    }
  });

  // ---------------------------------------------------------- contrôles
  // Panneau latéral à onglets (disposition par défaut) ou panneaux flottants
  var barre = null;
  var Barre = function () {
    var el = document.getElementById('barre');
    L.DomUtil.addClass(document.body, 'avec-barre');
    var rail = L.DomUtil.create('nav', 'barre-rail', el);
    rail.setAttribute('aria-label', 'Panneaux');
    var contenu = L.DomUtil.create('div', 'barre-contenu', el);
    var tete = L.DomUtil.create('div', 'barre-tete', contenu);
    var titre = L.DomUtil.create('div', 'barre-titre', tete);
    var fermer = L.DomUtil.create('button', 'barre-fermer', tete);
    fermer.type = 'button';
    fermer.title = 'Replier le panneau';
    fermer.innerHTML = ico('panel-left-close', 18);
    var corps = L.DomUtil.create('div', 'barre-corps', contenu);
    var onglets = {}, actif = null, ordre = [];
    var self = this;
    this.el = el;
    this.ajouter = function (id, nom, icone, noeud, aLOuverture) {
      var b = L.DomUtil.create('button', 'rail-btn', rail);
      b.type = 'button';
      b.title = nom;
      b.setAttribute('aria-label', nom);
      b.innerHTML = ico(icone, 20) + '<span>' + esc(nom) + '</span>';
      var pane = L.DomUtil.create('div', 'barre-onglet', corps);
      pane.appendChild(noeud);
      onglets[id] = { b: b, pane: pane, nom: nom, ouvert: aLOuverture };
      ordre.push(id);
      L.DomEvent.on(b, 'click', function () {
        if (actif === id && !L.DomUtil.hasClass(el, 'repliee')) { self.replier(true); } else { self.montrer(id); }
      });
    };
    this.montrer = function (id) {
      if (!onglets[id]) { return; }
      ordre.forEach(function (k) {
        onglets[k].pane.style.display = (k === id) ? '' : 'none';
        if (k === id) { L.DomUtil.addClass(onglets[k].b, 'actif'); } else { L.DomUtil.removeClass(onglets[k].b, 'actif'); }
      });
      titre.textContent = onglets[id].nom;
      actif = id;
      self.replier(false);
      if (id === 'graphiques' && graph) { setTimeout(function () { graph.dessiner(); if (graph._chart) { graph._chart.resize(); } }, 60); }
    };
    this.replier = function (oui) {
      if (oui) { L.DomUtil.addClass(el, 'repliee'); } else { L.DomUtil.removeClass(el, 'repliee'); }
      setTimeout(function () { map.invalidateSize(); }, 260);
    };
    L.DomEvent.on(fermer, 'click', function () { self.replier(true); });
    L.DomEvent.disableScrollPropagation(el);
    this.demarrer = function () {
      if (!ordre.length) { L.DomUtil.addClass(document.body, 'sans-barre'); return; }
      self.montrer(ordre[0]);
      if (petitEcran || mise.panneauReplie) { self.replier(true); }
    };
  };
  if (laterale) { barre = new Barre(); }
  else if (document.getElementById('barre')) { document.getElementById('barre').style.display = 'none'; }

  if (opts.controleCouches !== false) {
    panneau = new Panneau();
    if (barre) { var dp = panneau.onAdd(map); L.DomUtil.removeClass(dp, 'replie'); barre.ajouter('couches', 'Couches', 'layers', dp); }
    else { panneau.addTo(map); }
  }
  if (opts.legende !== false && !(mise.legendeDansPanneau && panneau)) {
    legende = new Legende();
    if (barre) { var dl = legende.onAdd(map); L.DomUtil.removeClass(dl, 'replie'); barre.ajouter('legende', 'Légende', 'list', dl); }
    else { legende.addTo(map); }
  }
  if (opts.echelle !== false) {
    L.control.scale({ imperial: false, position: 'bottomleft', maxWidth: 160 }).addTo(map);
  }

  // Bouton d'ouverture du panneau sur petit écran
  if (barre) {
    var BoutonBarre = L.Control.extend({
      options: { position: 'topright' },
      onAdd: function () {
        var d = L.DomUtil.create('div', 'leaflet-bar barre-outils bouton-barre');
        bouton(d, 'btn-outil', 'Afficher le panneau', ico('panel-left-open'), function () { barre.replier(!L.DomUtil.hasClass(barre.el, 'repliee')); });
        return d;
      }
    });
    new BoutonBarre().addTo(map);
  }

  var emprise = null;
  function fini(v) { return typeof v === 'number' && isFinite(v); }
  if (C.emprise && C.emprise.length === 2 && fini(C.emprise[0][0]) && fini(C.emprise[0][1]) &&
      fini(C.emprise[1][0]) && fini(C.emprise[1][1])) {
    emprise = L.latLngBounds(C.emprise);
  }
  function vueInitiale() {
    if (vueHash) { var vh = vueHash; vueHash = null; map.setView(vh.c, vh.z); return; }
    if (emprise && emprise.isValid()) { map.fitBounds(emprise, { padding: [10, 10] }); }
    else { map.setView([0, 0], 2); }
  }

  // Barre d'outils (sous le zoom)
  var Outils = L.Control.extend({
    options: { position: 'topleft' },
    onAdd: function () {
      var d = L.DomUtil.create('div', 'leaflet-bar barre-outils');
      if (opts.boutonEmprise !== false) { bouton(d, 'btn-outil', 'Emprise initiale', ico('house'), vueInitiale); }
      if (outils.pleinEcran) {
        bouton(d, 'btn-outil', 'Plein écran', ico('maximize'), function () {
          var el = document.documentElement;
          if (!document.fullscreenElement) { if (el.requestFullscreen) { el.requestFullscreen(); } }
          else if (document.exitFullscreen) { document.exitFullscreen(); }
        });
        document.addEventListener('fullscreenchange', function () { setTimeout(function () { map.invalidateSize(); }, 200); });
      }
      if (outils.localiser) {
        bouton(d, 'btn-outil', 'Ma position', ico('locate-fixed'), function () {
          map.locate({ setView: true, maxZoom: 16 });
        });
      }
      if (outils.imprimer) {
        bouton(d, 'btn-outil', 'Imprimer ou enregistrer en PDF', ico('printer'), function () { window.print(); });
      }
      if (outils.tableau) {
        bouton(d, 'btn-outil', 'Table attributaire', ico('table'), function () { ouvrirTable(); });
      }
      if (outils.partage) {
        bouton(d, 'btn-outil', 'Partager cette vue (lien)', ico('share-2'), partagerVue);
      }
      if (outils.theme) {
        bouton(d, 'btn-outil', 'Thème clair ou sombre', ico('moon'), function () {
          var t = L.DomUtil.hasClass(document.body, 'sombre') ? 'clair' : 'sombre';
          appliquerTheme(t);
          ecrireLocal('theme', t);
          if (graph && graph._chart) { graph._chart.destroy(); graph._chart = null; graph.dessiner(); }
        });
      }
      if (outils.aPropos && !barre) {
        bouton(d, 'btn-outil', 'À propos de cette carte', ico('info'), ouvrirAPropos);
      }
      L.DomEvent.disableClickPropagation(d);
      return d;
    }
  });
  new Outils().addTo(map);

  var posGps = null;
  map.on('locationfound', function (ev) {
    if (posGps) { map.removeLayer(posGps); }
    posGps = L.layerGroup([
      L.circle(ev.latlng, { radius: ev.accuracy, color: '#00619B', weight: 1, fillOpacity: 0.1 }),
      L.circleMarker(ev.latlng, { radius: 6, color: '#fff', weight: 2, fillColor: '#00619B', fillOpacity: 1 })
    ]).addTo(map);
  });
  map.on('locationerror', function () { afficherMessage('Position non disponible (autorisation refusée ou GPS absent).', true); });

  // ----------------------------------------------------------- mesure
  if (outils.mesure) {
    var mode = null, pts = [], dessin = L.layerGroup().addTo(map), btnD, btnS;
    var R = 6378137;
    function aire(latlngs) {
      if (latlngs.length < 3) { return 0; }
      var a = 0, rad = Math.PI / 180;
      for (var i = 0; i < latlngs.length; i++) {
        var p1 = latlngs[i], p2 = latlngs[(i + 1) % latlngs.length];
        a += (p2.lng - p1.lng) * rad * (2 + Math.sin(p1.lat * rad) + Math.sin(p2.lat * rad));
      }
      return Math.abs(a * R * R / 2);
    }
    function fDist(m) { return m >= 1000 ? (m / 1000).toLocaleString('fr-FR', { maximumFractionDigits: 2 }) + ' km' : Math.round(m) + ' m'; }
    function fAire(m2) {
      if (m2 >= 1e6) { return (m2 / 1e6).toLocaleString('fr-FR', { maximumFractionDigits: 2 }) + ' km² (' + Math.round(m2 / 1e4).toLocaleString('fr-FR') + ' ha)'; }
      if (m2 >= 1e4) { return (m2 / 1e4).toLocaleString('fr-FR', { maximumFractionDigits: 2 }) + ' ha'; }
      return Math.round(m2).toLocaleString('fr-FR') + ' m²';
    }
    function redessiner(fin) {
      dessin.clearLayers();
      if (!pts.length) { return; }
      var style = { color: '#D7263D', weight: 2.5, dashArray: '6 4', interactive: false };
      var forme = (mode === 's' && pts.length > 2) ? L.polygon(pts, L.extend({ fillOpacity: 0.15 }, style)) : L.polyline(pts, style);
      dessin.addLayer(forme);
      pts.forEach(function (p) { dessin.addLayer(L.circleMarker(p, { radius: 4, color: '#D7263D', fillColor: '#fff', fillOpacity: 1, weight: 2, interactive: false })); });
      var txt;
      if (mode === 's') { txt = 'Surface : ' + fAire(aire(pts)); }
      else {
        var t = 0;
        for (var i = 1; i < pts.length; i++) { t += pts[i - 1].distanceTo(pts[i]); }
        txt = 'Distance : ' + fDist(t);
      }
      if (!fin) { txt += '<br><small>Double-clic pour terminer</small>'; }
      var dern = pts[pts.length - 1];
      dessin.addLayer(L.marker(dern, { opacity: 0, interactive: false, icon: L.divIcon({ className: 'vide', iconSize: [1, 1] }) })
        .bindTooltip(txt, { permanent: true, direction: 'right', className: 'bulle-mesure', offset: [8, 0] }).openTooltip());
    }
    function demarrer(m) {
      var memeMode = (mode === m);
      terminer(true);
      if (memeMode) { return; }
      mode = m;
      pts = [];
      dessin.clearLayers();
      map.doubleClickZoom.disable();
      L.DomUtil.addClass(map.getContainer(), 'en-mesure');
      L.DomUtil.addClass(m === 'd' ? btnD : btnS, 'actif');
    }
    function terminer(effacer) {
      if (mode && !effacer) { redessiner(true); }
      mode = null;
      map.doubleClickZoom.enable();
      L.DomUtil.removeClass(map.getContainer(), 'en-mesure');
      if (btnD) { L.DomUtil.removeClass(btnD, 'actif'); L.DomUtil.removeClass(btnS, 'actif'); }
    }
    map.on('click', function (ev) { if (mode) { pts.push(ev.latlng); redessiner(false); } });
    map.on('dblclick', function () { if (mode) { terminer(false); } });
    var Mesure = L.Control.extend({
      options: { position: 'topleft' },
      onAdd: function () {
        var d = L.DomUtil.create('div', 'leaflet-bar barre-outils');
        btnD = bouton(d, 'btn-outil', 'Mesurer une distance', ico('ruler'), function () { demarrer('d'); });
        btnS = bouton(d, 'btn-outil', 'Mesurer une surface', ico('pentagon'), function () { demarrer('s'); });
        bouton(d, 'btn-outil', 'Effacer la mesure', ico('x'), function () { terminer(true); pts = []; dessin.clearLayers(); });
        L.DomEvent.disableClickPropagation(d);
        return d;
      }
    });
    new Mesure().addTo(map);
    document.addEventListener('keydown', function (ev) { if (ev.key === 'Escape' && mode) { terminer(false); } });
  }

  // ---------------------------------------------------------- recherche
  if (outils.recherche) {
    var Recherche = L.Control.extend({
      options: { position: mise.recherchePos || 'topright' },
      onAdd: function () {
        var d = L.DomUtil.create('div', 'recherche');
        var inp = L.DomUtil.create('input', '', d);
        inp.type = 'search';
        inp.placeholder = 'Rechercher...';
        inp.setAttribute('aria-label', 'Rechercher dans les données');
        var res = L.DomUtil.create('div', 'recherche-res', d);
        L.DomEvent.disableClickPropagation(d);
        L.DomEvent.disableScrollPropagation(d);
        function aller(r) {
          var l = r.l;
          if (l.getLatLng) { map.setView(l.getLatLng(), Math.max(map.getZoom(), 16)); }
          else if (l.getBounds) { map.fitBounds(l.getBounds(), { maxZoom: 17, padding: [30, 30] }); }
          var e = etatsParId[r.c.id];
          if (e && !map.hasLayer(e.groupe)) { basculer(r.c.id, true); if (panneau) { var cbx = panneau._div.querySelector('input[data-id="' + r.c.id + '"]'); if (cbx) { cbx.checked = true; } } }
          setTimeout(function () { if (l.openPopup && l.getPopup()) { l.openPopup(); } }, 350);
          res.innerHTML = '';
        }
        L.DomEvent.on(inp, 'input', function () {
          var q = sansAccents(inp.value.trim());
          res.innerHTML = '';
          if (q.length < 2) { return; }
          var trouves = [];
          for (var i = 0; i < index.length && trouves.length < 200; i++) {
            if (index[i].t.indexOf(q) !== -1) { trouves.push(index[i]); }
          }
          // d'abord les entités dont le nom commence par le mot cherché, puis celles qui le contiennent
          function rang(r) { var a = r.aff ? sansAccents(r.aff) : ''; return a.indexOf(q) === 0 ? 0 : (a.indexOf(q) !== -1 ? 1 : 2); }
          trouves = trouves.map(function (r, k) { return [rang(r), k, r]; })
            .sort(function (x, y) { return x[0] - y[0] || x[1] - y[1]; })
            .slice(0, 15).map(function (x) { return x[2]; });
          if (!trouves.length) { res.innerHTML = '<div class="recherche-vide">Aucun résultat</div>'; return; }
          trouves.forEach(function (r) {
            var it = L.DomUtil.create('div', 'recherche-item', res);
            // texte affiché : nom de l'entité, sinon la valeur qui contient le mot cherché
            var trouve = null;
            for (var k = 0; k < r.m.length && !trouve; k++) { if (sansAccents(r.m[k]).indexOf(q) !== -1) { trouve = r.m[k]; } }
            var aff = r.aff || trouve || r.m[0];
            if (aff.length > 80) { aff = aff.slice(0, 77) + '...'; }
            var detail = (r.aff && trouve && trouve !== r.aff) ? ' : ' + (trouve.length > 50 ? trouve.slice(0, 47) + '...' : trouve) : '';
            it.innerHTML = esc(aff) + '<span>' + esc(r.c.nom + detail) + '</span>';
            L.DomEvent.on(it, 'click', function () { aller(r); });
          });
        });
        setTimeout(function () { if (d.parentNode && d.parentNode.firstChild !== d) { d.parentNode.insertBefore(d, d.parentNode.firstChild); } }, 0);
        L.DomEvent.on(inp, 'keydown', function (ev) {
          if (ev.key === 'Enter') { var p = res.querySelector('.recherche-item'); if (p) { p.click(); } }
          if (ev.key === 'Escape') { inp.value = ''; res.innerHTML = ''; }
        });
        return d;
      }
    });
    new Recherche().addTo(map);
  }

  // ------------------------------------------------- coordonnées du curseur
  if (outils.coordonnees) {
    var Coord = L.Control.extend({
      options: { position: 'bottomleft' },
      onAdd: function () {
        var d = L.DomUtil.create('div', 'coordonnees');
        d.style.display = 'none';
        map.on('mousemove', function (ev) {
          d.style.display = '';
          var la = ev.latlng.lat, lo = L.Util.wrapNum(ev.latlng.lng, [-180, 180], true);
          d.textContent = Math.abs(la).toFixed(5) + '° ' + (la >= 0 ? 'N' : 'S') + '   ' + Math.abs(lo).toFixed(5) + '° ' + (lo >= 0 ? 'E' : 'O');
        });
        return d;
      }
    });
    new Coord().addTo(map);
  }

  // ---------------------------------------------------------- mini-carte
  if (outils.miniCarte && fonds.length && fonds.some(function (f) { return !!f.url; }) && !petitEcran) {
    var Mini = L.Control.extend({
      options: { position: mise.miniPos || 'bottomleft' },
      onAdd: function () {
        var d = L.DomUtil.create('div', 'mini-carte');
        L.DomEvent.disableClickPropagation(d);
        L.DomEvent.disableScrollPropagation(d);
        this._div = d;
        return d;
      },
      demarrer: function () {
        var m = L.map(this._div, { attributionControl: false, zoomControl: false, dragging: false, scrollWheelZoom: false,
          doubleClickZoom: false, boxZoom: false, keyboard: false, touchZoom: false });
        this._m = m;
        this.majFond();
        this._rect = L.rectangle(map.getBounds(), { color: '#D7263D', weight: 2, fillOpacity: 0.1, interactive: false }).addTo(m);
        var self = this;
        function suivre() {
          m.setView(map.getCenter(), Math.max(map.getZoom() - 5, 0), { animate: false });
          self._rect.setBounds(map.getBounds());
        }
        map.on('moveend', suivre);
        m.on('click', function (ev) { map.panTo(ev.latlng); });
        suivre();
      },
      majFond: function () {
        if (!this._m) { return; }
        if (this._fond) { this._m.removeLayer(this._fond); }
        var f = fondActif || fonds[0];
        if (!f.url) { this._fond = null; return; }
        this._fond = L.tileLayer(f.url, L.extend({}, f.o, { attribution: '' })).addTo(this._m);
      }
    });
    mini = new Mini();
    mini.addTo(map);
  }

  // ------------------------------------------------------------ graphiques
  var PALETTE = ['#007AC2', '#F28E2B', '#59A14F', '#E15759', '#76B7B2', '#EDC948', '#B07AA1', '#FF9DA7', '#9C755F', '#BAB0AC',
    '#4E79A7', '#A0CBE8', '#FFBE7D', '#8CD17D', '#B6992D', '#F1CE63', '#499894', '#86BCB6', '#D37295', '#FABFD2'];
  function couleurPrincipale() {
    try {
      var v = getComputedStyle(document.documentElement).getPropertyValue('--principale').trim();
      if (v) { return v; }
    } catch (e) { /* valeur par défaut */ }
    return PALETTE[0];
  }
  function nombre(v) {
    if (typeof v === 'number') { return isFinite(v) ? v : null; }
    if (typeof v === 'string' && v.trim() !== '') { var x = Number(v.replace(',', '.')); return isFinite(x) ? x : null; }
    return null;
  }
  function fNombre(v) {
    return (typeof v === 'number') ? v.toLocaleString('fr-FR', { maximumFractionDigits: 2 }) : String(v);
  }
  function couleurStyle(c, i) {
    var s = c.styles[i] || {};
    if (s.fillColor && s.fill !== false) { return s.fillColor; }
    if (s.traits && s.traits.length) { return s.traits[s.traits.length - 1].color; }
    return s.color || null;
  }
  var TYPES_CHART = { barres: 'bar', barresH: 'bar', secteurs: 'pie', anneau: 'doughnut' };
  function couleurTexte() {
    try { return getComputedStyle(document.body).getPropertyValue('--texte').trim() || '#1F2A30'; } catch (e) { return '#1F2A30'; }
  }
  function optionsChart(type, avecLegende) {
    var circ = (type === 'secteurs' || type === 'anneau');
    var ct = couleurTexte();
    var grille = L.DomUtil.hasClass(document.body, 'sombre') ? 'rgba(255,255,255,0.12)' : 'rgba(0,0,0,0.08)';
    var o = {
      color: ct,
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 250 },
      plugins: {
        legend: { display: circ && avecLegende, position: 'bottom', labels: { color: ct, boxWidth: 10, font: { size: 10.5 } } },
        tooltip: { callbacks: { label: function (ctx) {
          var v = ctx.parsed && typeof ctx.parsed === 'object' ? (type === 'barresH' ? ctx.parsed.x : ctx.parsed.y) : ctx.parsed;
          return ' ' + (ctx.label || '') + ' : ' + fNombre(v);
        } } }
      }
    };
    if (!circ) {
      o.indexAxis = (type === 'barresH') ? 'y' : 'x';
      o.scales = {
        x: { ticks: { color: ct, font: { size: 10.5 }, autoSkip: type !== 'barresH', maxRotation: 50 }, grid: { display: type === 'barresH', color: grille } },
        y: { ticks: { color: ct, font: { size: 10.5 } }, grid: { display: type !== 'barresH', color: grille }, beginAtZero: true }
      };
    }
    return o;
  }

  function calculer(g) {
    var c = null;
    for (var i = 0; i < couches.length; i++) { if (couches[i].id === g.couche) { c = couches[i]; } }
    var liste = entites[g.couche];
    if (!c || !liste) { return null; }
    var vue = g.emprise ? map.getBounds() : null;
    var groupes = {}, ordre = [];
    var multi = (c.styles || []).length > 1;
    liste.forEach(function (it) {
      if (vue) {
        var l = it.l;
        var ok = l.getLatLng ? vue.contains(l.getLatLng()) : (l.getBounds ? vue.intersects(l.getBounds()) : true);
        if (!ok) { return; }
      }
      var cle = g.categorie ? it.p[g.categorie] : (g.titre || c.nom);
      cle = vide(cle) ? '(non renseigné)' : String(cle);
      var gr = groupes[cle];
      if (!gr) {
        gr = groupes[cle] = { cle: cle, n: 0, somme: 0, nv: 0, couleur: multi ? couleurStyle(c, it.p.__s || 0) : null, couches: [] };
        ordre.push(gr);
      }
      gr.n++;
      gr.couches.push(it.l);
      if (g.agregat !== 'nombre') {
        var v = nombre(it.p[g.valeur]);
        if (v !== null) { gr.somme += v; gr.nv++; }
      }
    });
    ordre.forEach(function (gr) {
      gr.valeur = g.agregat === 'nombre' ? gr.n : (g.agregat === 'moyenne' ? (gr.nv ? gr.somme / gr.nv : 0) : gr.somme);
    });
    if (g.tri) { ordre.sort(function (a, b) { return b.valeur - a.valeur; }); }
    else {
      ordre.sort(function (a, b) {
        var na = Number(a.cle), nb = Number(b.cle);
        if (isFinite(na) && isFinite(nb)) { return na - nb; }
        return a.cle.localeCompare(b.cle, 'fr', { numeric: true });
      });
    }
    var max = g.max || 10;
    if (ordre.length > max) {
      var reste = ordre.slice(max - 1);
      var autre = { cle: 'Autres (' + reste.length + ')', n: 0, somme: 0, nv: 0, couleur: '#BAB0AC', couches: [] };
      reste.forEach(function (r) { autre.n += r.n; autre.somme += r.somme; autre.nv += r.nv; autre.couches = autre.couches.concat(r.couches); });
      autre.valeur = g.agregat === 'nombre' ? autre.n : (g.agregat === 'moyenne' ? (autre.nv ? autre.somme / autre.nv : 0) : autre.somme);
      ordre = ordre.slice(0, max - 1).concat([autre]);
    }
    var total = 0, nEnt = 0;
    ordre.forEach(function (gr) { total += gr.valeur; nEnt += gr.n; });
    return { groupes: ordre, total: total, n: nEnt, couche: c };
  }

  var Graphiques = L.Control.extend({
    options: { position: mise.graphiquesPos || 'bottomleft' },
    onAdd: function () {
      var d = L.DomUtil.create('div', 'graphiques');
      var t = L.DomUtil.create('div', 'graphiques-titre', d);
      t.innerHTML = 'Graphiques <span class="bascule">&#9662;</span>';
      if (petitEcran || mise.graphiquesReplies) { L.DomUtil.addClass(d, 'replie'); }
      var self = this;
      L.DomEvent.on(t, 'click', function () {
        if (L.DomUtil.hasClass(d, 'replie')) { L.DomUtil.removeClass(d, 'replie'); self.dessiner(); } else { L.DomUtil.addClass(d, 'replie'); }
      });
      var corps = L.DomUtil.create('div', 'graphiques-corps', d);
      this._div = d;
      if (C.graphiques.length > 1) {
        var sel = L.DomUtil.create('select', 'graphiques-choix', corps);
        C.graphiques.forEach(function (g, i) {
          var o = document.createElement('option');
          o.value = i;
          o.textContent = g.titre || ('Graphique ' + (i + 1));
          sel.appendChild(o);
        });
        L.DomEvent.on(sel, 'change', function () { self._i = Number(sel.value); self.dessiner(); });
      } else {
        var h = L.DomUtil.create('div', 'graphiques-nom', corps);
        h.textContent = C.graphiques[0].titre || '';
      }
      var zone = L.DomUtil.create('div', 'graphiques-zone', corps);
      this._canvas = L.DomUtil.create('canvas', '', zone);
      this._info = L.DomUtil.create('div', 'graphiques-info', corps);
      this._i = 0;
      L.DomEvent.disableClickPropagation(d);
      L.DomEvent.disableScrollPropagation(d);
      return d;
    },
    couchePrete: function (id) {
      var g = C.graphiques[this._i];
      if (g && g.couche === id) { this.dessiner(); }
    },
    dessiner: function () {
      if (L.DomUtil.hasClass(this._div, 'replie')) { return; }
      if (barre && this._div.offsetParent === null) { return; }
      var g = C.graphiques[this._i];
      var r = calculer(g);
      if (!r) { this._info.textContent = 'Chargement des données...'; return; }
      var type = g.type || 'barres';
      var principale = couleurPrincipale();
      var couleurs = r.groupes.map(function (gr, i) {
        if (gr.couleur) { return gr.couleur; }
        if (type === 'barres' || type === 'barresH') { return principale; }
        return PALETTE[i % PALETTE.length];
      });
      var donnees = {
        labels: r.groupes.map(function (gr) { return gr.cle; }),
        datasets: [{ data: r.groupes.map(function (gr) { return Math.round(gr.valeur * 100) / 100; }),
          backgroundColor: couleurs, borderColor: (type === 'secteurs' || type === 'anneau') ? '#fff' : couleurs, borderWidth: 1 }]
      };
      if (this._chart && this._type === type) {
        this._chart.data = donnees;
        this._chart.update();
      } else {
        if (this._chart) { this._chart.destroy(); }
        var self = this;
        var o = optionsChart(type, true);
        o.onClick = function (ev, el) {
          if (!el || !el.length) { return; }
          var gr = self._groupes[el[0].index];
          if (!gr || !gr.couches.length) { return; }
          var b = L.latLngBounds([]);
          gr.couches.forEach(function (l) { if (l.getLatLng) { b.extend(l.getLatLng()); } else if (l.getBounds) { b.extend(l.getBounds()); } });
          if (b.isValid()) { map.fitBounds(b, { padding: [30, 30], maxZoom: 16 }); }
        };
        this._chart = new window.Chart(this._canvas, { type: TYPES_CHART[type] || 'bar', data: donnees, options: o });
        this._type = type;
      }
      this._groupes = r.groupes;
      var lib = g.agregat === 'nombre' ? 'Entités' : (g.agregat === 'moyenne' ? 'Moyenne générale' : 'Total');
      var tot = g.agregat === 'moyenne' ? (r.n ? fNombre(r.groupes.reduce(function (a, gr) { return a + gr.somme; }, 0) /
        Math.max(1, r.groupes.reduce(function (a, gr) { return a + gr.nv; }, 0))) : '-') : fNombre(r.total);
      this._info.textContent = lib + ' : ' + tot + (g.emprise ? ' (emprise visible)' : '') + ' - cliquer sur une barre ou un secteur pour zoomer';
    }
  });

  if (C.graphiques && C.graphiques.length && window.Chart) {
    window.Chart.defaults.font.family = getComputedStyle(document.body).fontFamily || 'Roboto, Arial, sans-serif';
    window.Chart.defaults.color = '#1F2A30';
    graph = new Graphiques();
    if (barre) { var dg = graph.onAdd(map); L.DomUtil.removeClass(dg, 'replie'); barre.ajouter('graphiques', 'Graphiques', 'chart-pie', dg); }
    else { graph.addTo(map); }
    var minuteur = null;
    map.on('moveend', function () {
      var g = C.graphiques[graph._i];
      if (!g || !g.emprise) { return; }
      clearTimeout(minuteur);
      minuteur = setTimeout(function () { graph.dessiner(); }, 200);
    });
  } else if (C.graphiques && C.graphiques.length) {
    afficherMessage('La bibliothèque des graphiques (lib/chartjs) n\'a pas pu être chargée.', true);
  }

  // Graphique dans les popups
  var chartsPopup = [];
  map.on('popupopen', function (ev) {
    var src = ev.popup._source;
    var f = src && src.feature;
    if (!f || !window.Chart) { return; }
    var c = null;
    for (var i = 0; i < couches.length; i++) {
      var reg = entites[couches[i].id];
      if (reg && couches[i].graphPopup) {
        for (var j = 0; j < reg.length; j++) { if (reg[j].l === src) { c = couches[i]; break; } }
      }
      if (c) { break; }
    }
    if (!c) { return; }
    var cv = ev.popup.getElement().querySelector('.popup-graph canvas');
    if (!cv) { return; }
    var gp = c.graphPopup, p = f.properties || {};
    var labels = [], vals = [];
    gp.champs.forEach(function (ch) { var v = nombre(p[ch[0]]); if (v !== null) { labels.push(ch[1]); vals.push(v); } });
    if (!vals.length) { cv.parentNode.style.display = 'none'; return; }
    var type = gp.type || 'barres';
    var circ = (type === 'secteurs' || type === 'anneau');
    var principale = couleurPrincipale();
    var o = optionsChart(type, true);
    o.plugins.legend.display = circ;
    chartsPopup.push(new window.Chart(cv, {
      type: TYPES_CHART[type] || 'bar',
      data: { labels: labels, datasets: [{ data: vals, borderWidth: 1,
        backgroundColor: circ ? labels.map(function (x, k) { return PALETTE[k % PALETTE.length]; }) : principale,
        borderColor: circ ? '#fff' : principale }] },
      options: o
    }));
  });
  map.on('popupclose', function () {
    chartsPopup.forEach(function (ch) { ch.destroy(); });
    chartsPopup = [];
  });

  // Logo de l'extension Export Carte Web (conception : Mounkang Souloukna)
  var LOGO_ECW = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"> <path d="M17.10 14.56 L1.31 46.92 A70 70 0 0 0 62.69 46.92 L46.90 14.56 A34 34 0 0 1 17.10 14.56 Z" fill="#FFFFFF"/> <path d="M37.32 17.58 L40.13 35.36 A52 52 0 0 0 54.80 30.74 L46.90 14.56 A34 34 0 0 1 37.32 17.58 Z" fill="#1C8FCB"/> <g fill="none" stroke="#16324F" stroke-width="3" stroke-linecap="square" stroke-linejoin="miter"><line x1="17.10" y1="14.56" x2="1.31" y2="46.92"/><line x1="26.68" y1="17.58" x2="21.05" y2="53.14"/><line x1="37.32" y1="17.58" x2="42.95" y2="53.14"/><line x1="46.90" y1="14.56" x2="62.69" y2="46.92"/><path d="M17.10 14.56 A34 34 0 0 0 46.90 14.56"/><path d="M9.20 30.74 A52 52 0 0 0 54.80 30.74"/><path d="M1.31 46.92 A70 70 0 0 0 62.69 46.92"/></g> </svg>';

  // ------------------------------------------------------------ à propos
  function ouvrirAPropos() {
    var a = C.apropos || {};
    var fond = document.createElement('div');
    fond.className = 'apropos-fond';
    var b = document.createElement('div');
    b.className = 'apropos';
    var h = '<div class="apropos-titre">' + esc(C.titre || 'Carte') + '</div>';
    if (a.texte) { h += '<p>' + esc(a.texte).replace(/\n/g, '<br>') + '</p>'; }
    h += '<table class="popup-table">';
    if (a.auteur) { h += '<tr><th>Réalisation</th><td>' + esc(a.auteur) + '</td></tr>'; }
    if (a.organisation) { h += '<tr><th>Organisation</th><td>' + esc(a.organisation) + '</td></tr>'; }
    if (a.contact) { h += '<tr><th>Contact</th><td>' + esc(a.contact) + '</td></tr>'; }
    if (a.sources) { h += '<tr><th>Sources</th><td>' + esc(a.sources).replace(/\n/g, '<br>') + '</td></tr>'; }
    if (a.date) { h += '<tr><th>Date</th><td>' + esc(a.date) + '</td></tr>'; }
    h += '<tr><th>Couches</th><td>' + couches.length + '</td></tr>';
    h += '</table><p class="apropos-outil"><span class="logo-ecw">' + LOGO_ECW + '</span><span>Carte produite avec QGIS et l\'extension Export Carte Web, conçue par Mounkang Souloukna.</span></p>';
    b.innerHTML = h;
    var x = document.createElement('button');
    x.className = 'apropos-fermer';
    x.type = 'button';
    x.innerHTML = '&times;';
    x.title = 'Fermer';
    b.appendChild(x);
    fond.appendChild(b);
    document.body.appendChild(fond);
    function fermer() { if (fond.parentNode) { fond.parentNode.removeChild(fond); } }
    x.onclick = fermer;
    fond.onclick = function (ev) { if (ev.target === fond) { fermer(); } };
  }
  var lienAPropos = document.getElementById('lien-apropos');
  if (lienAPropos) {
    lienAPropos.onclick = function (ev) {
      ev.preventDefault();
      if (barre && outils.aPropos) { barre.montrer('apropos'); } else { ouvrirAPropos(); }
    };
  }

  // ------------------------------------------------------ table attributaire
  var table = null;
  function telecharger(nom, contenu, type) {
    var blob = new Blob([contenu], { type: type });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = nom;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.parentNode.removeChild(a); }, 500);
  }
  function nomFichier(s) {
    s = sansAccents(s || 'donnees').replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
    return s || 'donnees';
  }
  function Table() {
    var zone = document.getElementById('carte');
    var d = L.DomUtil.create('div', 'tableau-tiroir', zone);
    d.style.display = 'none';
    L.DomEvent.disableClickPropagation(d);
    L.DomEvent.disableScrollPropagation(d);
    var barreT = L.DomUtil.create('div', 'tableau-barre', d);
    var sel = L.DomUtil.create('select', 'tableau-couche', barreT);
    sel.setAttribute('aria-label', 'Couche');
    couches.forEach(function (c) {
      if (!(c.champs && c.champs.length)) { return; }
      var o = document.createElement('option');
      o.value = c.id;
      o.textContent = c.nom;
      sel.appendChild(o);
    });
    var rech = L.DomUtil.create('input', 'tableau-filtre', barreT);
    rech.type = 'search';
    rech.placeholder = 'Filtrer les lignes...';
    var champF = L.DomUtil.create('select', 'tableau-champ', barreT);
    champF.title = 'Champ filtré';
    var labVue = L.DomUtil.create('label', 'tableau-opt', barreT);
    var cbVue = L.DomUtil.create('input', '', labVue);
    cbVue.type = 'checkbox';
    labVue.appendChild(document.createTextNode(' Emprise visible'));
    var labCarte = L.DomUtil.create('label', 'tableau-opt', barreT);
    var cbCarte = L.DomUtil.create('input', '', labCarte);
    cbCarte.type = 'checkbox';
    labCarte.appendChild(document.createTextNode(' Filtrer la carte'));
    var compte = L.DomUtil.create('span', 'tableau-compte', barreT);
    var bCsv = L.DomUtil.create('button', 'tableau-btn', barreT);
    bCsv.type = 'button';
    bCsv.innerHTML = ico('download', 15) + ' CSV';
    bCsv.title = 'Télécharger les lignes filtrées (tableur)';
    var bGeo = L.DomUtil.create('button', 'tableau-btn', barreT);
    bGeo.type = 'button';
    bGeo.innerHTML = ico('download', 15) + ' GeoJSON';
    bGeo.title = 'Télécharger les entités filtrées (SIG)';
    var bFermer = L.DomUtil.create('button', 'tableau-btn tableau-fermer', barreT);
    bFermer.type = 'button';
    bFermer.innerHTML = ico('x', 16);
    bFermer.title = 'Fermer la table';
    var corps = L.DomUtil.create('div', 'tableau-corps', d);
    var tri = { k: null, sens: 1 };
    var lignes = [];
    var MAX_LIGNES = 500;
    var self = this;
    var filtreActif = {};

    function couche() { for (var i = 0; i < couches.length; i++) { if (couches[i].id === sel.value) { return couches[i]; } } return null; }
    function majChamps() {
      var c = couche();
      champF.innerHTML = '<option value="">Tous les champs</option>';
      if (!c) { return; }
      c.champs.forEach(function (ch) {
        var o = document.createElement('option');
        o.value = ch[0];
        o.textContent = ch[1];
        champF.appendChild(o);
      });
    }
    function correspond(c, p, q, champ) {
      if (!q) { return true; }
      var cles = champ ? [champ] : c.champs.map(function (ch) { return ch[0]; });
      for (var i = 0; i < cles.length; i++) {
        var v = p[cles[i]];
        if (!vide(v) && sansAccents(String(v)).indexOf(q) !== -1) { return true; }
      }
      return false;
    }
    function calculer() {
      var c = couche();
      lignes = [];
      if (!c) { return; }
      var e = etatsParId[c.id];
      if (!e) { corps.innerHTML = '<div class="tableau-vide">Données en cours de chargement...</div>'; return; }
      var q = sansAccents(rech.value.trim());
      var vue = cbVue.checked ? map.getBounds() : null;
      var reg = entites[c.id] || [];
      // Quand la carte est filtrée, la table part des données complètes
      var source = filtreActif[c.id] ? (e.data.features || []).map(function (f) { return { f: f, p: f.properties || {}, l: null }; }) : reg;
      source.forEach(function (it) {
        if (!correspond(c, it.p, q, champF.value)) { return; }
        if (vue && it.l) {
          var ok = it.l.getLatLng ? vue.contains(it.l.getLatLng()) : vue.intersects(it.l.getBounds());
          if (!ok) { return; }
        }
        lignes.push(it);
      });
      if (tri.k) {
        lignes.sort(function (a, b) {
          var x = a.p[tri.k], y = b.p[tri.k];
          if (vide(x)) { return 1; }
          if (vide(y)) { return -1; }
          if (typeof x === 'number' && typeof y === 'number') { return (x - y) * tri.sens; }
          return String(x).localeCompare(String(y), 'fr', { numeric: true }) * tri.sens;
        });
      }
    }
    function afficher() {
      var c = couche();
      if (!c) { corps.innerHTML = '<div class="tableau-vide">Aucune couche avec des champs.</div>'; return; }
      calculer();
      if (!etatsParId[c.id]) { return; }
      var total = (etatsParId[c.id].data.features || []).length;
      compte.textContent = lignes.length.toLocaleString('fr-FR') + ' / ' + total.toLocaleString('fr-FR') + ' entités';
      var h = '<table><thead><tr>';
      c.champs.forEach(function (ch) {
        var fl = tri.k === ch[0] ? (tri.sens > 0 ? ' &#9650;' : ' &#9660;') : '';
        h += '<th data-k="' + esc(ch[0]) + '">' + esc(ch[1]) + fl + '</th>';
      });
      h += '</tr></thead><tbody>';
      lignes.slice(0, MAX_LIGNES).forEach(function (it, i) {
        h += '<tr data-i="' + i + '">';
        c.champs.forEach(function (ch) {
          var v = it.p[ch[0]];
          h += '<td>' + (vide(v) ? '' : esc(typeof v === 'number' ? v.toLocaleString('fr-FR', { maximumFractionDigits: 6 }) : (typeof v === 'object' ? JSON.stringify(v) : v))) + '</td>';
        });
        h += '</tr>';
      });
      h += '</tbody></table>';
      if (lignes.length > MAX_LIGNES) {
        h += '<div class="tableau-vide">' + MAX_LIGNES + ' premières lignes affichées. Le téléchargement contient les ' + lignes.length.toLocaleString('fr-FR') + ' lignes.</div>';
      }
      if (!lignes.length) { h += '<div class="tableau-vide">Aucune entité ne correspond.</div>'; }
      corps.innerHTML = h;
    }
    function appliquerFiltreCarte() {
      var c = couche();
      if (!c) { return; }
      var e = etatsParId[c.id];
      if (!e) { return; }
      var q = sansAccents(rech.value.trim());
      if (cbCarte.checked && q) {
        var f = (e.data.features || []).filter(function (x) { return correspond(c, x.properties || {}, q, champF.value); });
        filtreActif[c.id] = true;
        reconstruire(c.id, f);
      } else if (filtreActif[c.id]) {
        filtreActif[c.id] = false;
        reconstruire(c.id, e.data.features || []);
      }
      if (graph) { graph.dessiner(); }
    }
    var minuteurT = null;
    function planifier(carteAussi) {
      clearTimeout(minuteurT);
      minuteurT = setTimeout(function () { if (carteAussi) { appliquerFiltreCarte(); } afficher(); }, 250);
    }
    L.DomEvent.on(sel, 'change', function () { tri.k = null; majChamps(); afficher(); });
    L.DomEvent.on(rech, 'input', function () { planifier(cbCarte.checked); });
    L.DomEvent.on(champF, 'change', function () { planifier(cbCarte.checked); });
    L.DomEvent.on(cbVue, 'change', function () { afficher(); });
    L.DomEvent.on(cbCarte, 'change', function () { planifier(true); });
    map.on('moveend', function () { if (d.style.display !== 'none' && cbVue.checked) { planifier(false); } });
    L.DomEvent.on(corps, 'click', function (ev) {
      var el = ev.target;
      if (el.tagName === 'TH') {
        var k = el.getAttribute('data-k');
        tri.sens = (tri.k === k) ? -tri.sens : 1;
        tri.k = k;
        afficher();
        return;
      }
      while (el && el !== corps && el.tagName !== 'TR') { el = el.parentNode; }
      if (!el || el === corps || !el.getAttribute('data-i')) { return; }
      var it = lignes[Number(el.getAttribute('data-i'))];
      var l = it && it.l;
      if (!l) {
        // ligne issue des données complètes : retrouver l'entité affichée
        (entites[sel.value] || []).forEach(function (x) { if (x.f === it.f || x.p === it.p) { l = x.l; } });
      }
      if (!l) { return; }
      var tr = corps.querySelectorAll('tr.choisie');
      for (var i = 0; i < tr.length; i++) { L.DomUtil.removeClass(tr[i], 'choisie'); }
      L.DomUtil.addClass(el, 'choisie');
      if (l.getLatLng) { map.setView(l.getLatLng(), Math.max(map.getZoom(), 16)); }
      else if (l.getBounds) { map.fitBounds(l.getBounds(), { maxZoom: 17, padding: [30, 30] }); }
      setTimeout(function () { if (l.getPopup && l.getPopup()) { l.openPopup(); } }, 350);
    });
    L.DomEvent.on(bCsv, 'click', function () {
      var c = couche();
      if (!c) { return; }
      function cel(v) {
        if (vide(v)) { return ''; }
        var s = typeof v === 'object' ? JSON.stringify(v) : String(v);
        return /[";\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
      }
      var out = [c.champs.map(function (ch) { return cel(ch[1]); }).join(';')];
      lignes.forEach(function (it) { out.push(c.champs.map(function (ch) { return cel(it.p[ch[0]]); }).join(';')); });
      telecharger(nomFichier(c.nom) + '.csv', '﻿' + out.join('\r\n'), 'text/csv;charset=utf-8');
    });
    L.DomEvent.on(bGeo, 'click', function () {
      var c = couche();
      if (!c) { return; }
      var feats = lignes.map(function (it) {
        var f = it.f || (it.l && it.l.feature) || { properties: it.p, geometry: null };
        var p = {};
        c.champs.forEach(function (ch) { p[ch[0]] = (f.properties || {})[ch[0]]; });
        return { type: 'Feature', properties: p, geometry: f.geometry };
      });
      telecharger(nomFichier(c.nom) + '.geojson', JSON.stringify({ type: 'FeatureCollection', features: feats }), 'application/geo+json');
    });
    L.DomEvent.on(bFermer, 'click', function () { self.fermer(); });
    this.ouvrir = function (id) {
      if (!sel.options.length) { afficherMessage('Aucune couche n\'a de champs à afficher dans la table.', true); return; }
      if (id) { sel.value = id; }
      majChamps();
      d.style.display = '';
      L.DomUtil.addClass(zone, 'avec-tableau');
      afficher();
      setTimeout(function () { map.invalidateSize(); }, 50);
    };
    this.fermer = function () {
      d.style.display = 'none';
      L.DomUtil.removeClass(zone, 'avec-tableau');
      setTimeout(function () { map.invalidateSize(); }, 50);
    };
    this.ouverte = function () { return d.style.display !== 'none'; };
    this.maj = function () { if (self.ouverte()) { afficher(); } };
  }
  function ouvrirTable(id) {
    if (!table) { table = new Table(); }
    if (table.ouverte() && !id) { table.fermer(); return; }
    table.ouvrir(id);
  }

  // ------------------------------------------- sélection et bouton Zoomer des popups
  var surligne = null;
  function effacerSurligne() {
    if (!surligne) { return; }
    var l = surligne;
    surligne = null;
    if (l.setStyle && l.feature && l._cw) {
      var st = styleDe(l._cw, l.feature);
      if (st.traits) { st = st.traits[st.traits.length - 1]; }
      l.setStyle(L.extend({}, st));
    } else if (l._icon) {
      L.DomUtil.removeClass(l._icon, 'icone-choisie');
    }
  }
  map.on('popupopen', function (ev) {
    var src = ev.popup._source;
    effacerSurligne();
    if (src) {
      if (src.setStyle && !(src._cw && src._cw.inverse)) {
        surligne = src;
        src.setStyle({ color: '#00E5FF', weight: (src.options.weight || 2) + 3, opacity: 1 });
        if (src.bringToFront && !(src._renderer instanceof L.Canvas)) { src.bringToFront(); }
      } else if (src._icon) {
        surligne = src;
        L.DomUtil.addClass(src._icon, 'icone-choisie');
      }
    }
    var b = ev.popup.getElement() && ev.popup.getElement().querySelector('.popup-zoom');
    if (b && src) {
      b.onclick = function () {
        if (src.getLatLng) { map.setView(src.getLatLng(), Math.max(map.getZoom(), 17)); }
        else if (src.getBounds) { map.fitBounds(src.getBounds(), { maxZoom: 18, padding: [40, 40] }); }
      };
    }
  });
  map.on('popupclose', effacerSurligne);

  // --------------------------------------------------------- partage de la vue
  function lienVue() {
    var c = map.getCenter();
    var h = '#vue=' + map.getZoom() + '/' + c.lat.toFixed(5) + '/' + c.lng.toFixed(5);
    return location.href.split('#')[0] + h;
  }
  function partagerVue() {
    var url = lienVue();
    function montrer() {
      var fond = document.createElement('div');
      fond.className = 'apropos-fond';
      fond.innerHTML = '<div class="apropos"><div class="apropos-titre">Lien vers cette vue</div>' +
        '<p>Ce lien rouvre la carte au même endroit et au même niveau de zoom. Il fonctionne une fois la carte ' +
        'publiée sur un site web, ou sur le même ordinateur.</p><input class="lien-vue" type="text" readonly value="' + esc(url) + '">' +
        '<button type="button" class="apropos-fermer" title="Fermer">&times;</button></div>';
      document.body.appendChild(fond);
      var inp = fond.querySelector('input');
      inp.focus();
      inp.select();
      fond.onclick = function (ev) { if (ev.target === fond || ev.target.className === 'apropos-fermer') { fond.parentNode.removeChild(fond); } };
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(function () { afficherMessage('Lien de la vue copié dans le presse-papiers.'); setTimeout(masquerInfo, 2500); }, montrer);
    } else { montrer(); }
  }
  var vueHash = null;
  (function () {
    var m = /vue=(\d+)\/(-?[\d.]+)\/(-?[\d.]+)/.exec(location.hash || '');
    if (m) { vueHash = { z: Number(m[1]), c: [Number(m[2]), Number(m[3])] }; }
  })();
  if (outils.partage && window.history && history.replaceState) {
    map.on('moveend', function () {
      try { history.replaceState(null, '', lienVue()); } catch (e) { /* adresse non modifiable */ }
    });
  }

  // ------------------------------------------------------------ signets
  if (barre && C.signets && C.signets.length && outils.signets !== false) {
    var ds = document.createElement('div');
    ds.className = 'signets';
    C.signets.forEach(function (sg) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'signet';
      b.innerHTML = ico('bookmark', 16) + '<span>' + esc(sg.nom) + '</span>';
      b.onclick = function () {
        map.fitBounds(sg.emprise, { padding: [10, 10] });
        if (petitEcran) { barre.replier(true); }
      };
      ds.appendChild(b);
    });
    barre.ajouter('signets', 'Signets', 'bookmark', ds);
  }

  // ------------------------------------------------- à propos dans le panneau
  function htmlAPropos() {
    var a = C.apropos || {};
    var h = '<div class="apropos-onglet"><h2>' + esc(C.titre || 'Carte') + '</h2>';
    if (C.sousTitre) { h += '<p class="apropos-st">' + esc(C.sousTitre) + '</p>'; }
    if (a.texte) { h += '<p>' + esc(a.texte).replace(/\n/g, '<br>') + '</p>'; }
    h += '<dl>';
    if (a.auteur) { h += '<dt>' + esc(a.libelle || 'Conception') + '</dt><dd>' + esc(a.auteur) + '</dd>'; }
    if (a.organisation) { h += '<dt>Organisation</dt><dd>' + esc(a.organisation) + '</dd>'; }
    if (a.contact) { h += '<dt>Contact</dt><dd>' + esc(a.contact) + '</dd>'; }
    if (a.sources) { h += '<dt>Sources</dt><dd>' + esc(a.sources).replace(/\n/g, '<br>') + '</dd>'; }
    if (a.date) { h += '<dt>Date</dt><dd>' + esc(a.date) + '</dd>'; }
    h += '<dt>Contenu</dt><dd>' + couches.length + ' couche' + (couches.length > 1 ? 's' : '') +
      (C.graphiques.length ? ', ' + C.graphiques.length + ' graphique' + (C.graphiques.length > 1 ? 's' : '') : '') + '</dd>';
    h += '</dl><p class="apropos-outil"><span class="logo-ecw">' + LOGO_ECW + '</span><span>Carte produite avec QGIS et l\'extension Export Carte Web, conçue par Mounkang Souloukna.</span></p></div>';
    return h;
  }
  if (barre && outils.aPropos) {
    var dap = document.createElement('div');
    dap.innerHTML = htmlAPropos();
    barre.ajouter('apropos', 'À propos', 'info', dap);
  }

  // ------------------------------------------------------------ accueil
  function ouvrirAccueil() {
    var a = C.apropos || {};
    var fond = document.createElement('div');
    fond.className = 'apropos-fond accueil-fond';
    var h = '<div class="accueil"><div class="accueil-bande"></div><div class="accueil-corps">' +
      '<h2>' + esc(C.titre || 'Carte') + '</h2>';
    if (C.sousTitre) { h += '<p class="accueil-st">' + esc(C.sousTitre) + '</p>'; }
    if (a.texte) { h += '<p>' + esc(a.texte).replace(/\n/g, '<br>') + '</p>'; }
    if (a.auteur) { h += '<p class="accueil-auteur">' + esc(a.libelle || 'Conception') + ' : <b>' + esc(a.auteur) + '</b>' + (a.organisation ? ', ' + esc(a.organisation) : '') + '</p>'; }
    h += '<p class="accueil-outil"><span class="logo-ecw">' + LOGO_ECW + '</span>Export Carte Web</p>';
    h += '<div class="accueil-pied"><label><input type="checkbox"> Ne plus afficher</label>' +
      '<button type="button" class="accueil-entrer">Explorer la carte</button></div></div></div>';
    fond.innerHTML = h;
    document.body.appendChild(fond);
    var cb = fond.querySelector('input');
    function fermer() {
      if (cb.checked) { ecrireLocal('accueil', 'non'); }
      if (fond.parentNode) { fond.parentNode.removeChild(fond); }
    }
    fond.querySelector('.accueil-entrer').onclick = fermer;
    fond.onclick = function (ev) { if (ev.target === fond) { fermer(); } };
  }
  if (C.accueil && lireLocal('accueil', 'oui') !== 'non') { ouvrirAccueil(); }

  if (barre) { barre.demarrer(); }

  vueInitiale();
  if (mini) { try { mini.demarrer(); } catch (e) { afficherMessage('Mini-carte : ' + e.message, true); } }

  // ------------------------------------------ chargement progressif des données
  // Les fichiers de données sont demandés tous ensemble (le navigateur les lit en parallèle),
  // puis les couches sont construites dans l'ordre, par lots de quelques dizaines de
  // millisecondes, pour que la carte reste fluide pendant le chargement.
  var recus = {}, attente = {};
  function recevoir(c, d) {
    recus[c.id] = { d: d };
    if (attente[c.id]) { var cb = attente[c.id]; delete attente[c.id]; cb(d); }
  }
  function demander(c) {
    var D = window.DONNEES || {};
    if (D[c.id]) { recevoir(c, D[c.id]); return; }
    var el = document.getElementById('donnees-' + c.id);
    if (el) { return; } // lu au moment de la construction (mode fichier unique)
    if (!c.fichier) { recevoir(c, null); return; }
    var sc = document.createElement('script');
    sc.src = c.fichier;
    sc.async = true;
    sc.onload = function () { recevoir(c, (window.DONNEES || {})[c.id] || null); };
    sc.onerror = function () {
      afficherMessage('Fichier de données introuvable : ' + c.fichier + ' (couche « ' + c.nom + ' »).', true);
      recevoir(c, null);
    };
    document.body.appendChild(sc);
  }
  function obtenir(c, cb) {
    if (recus[c.id]) { cb(recus[c.id].d); return; }
    var D = window.DONNEES || {};
    if (D[c.id]) { cb(D[c.id]); return; }
    var el = document.getElementById('donnees-' + c.id);
    if (el) {
      var d = null;
      try { d = JSON.parse(el.textContent); } catch (e) { afficherMessage('Données illisibles pour « ' + c.nom + ' » : ' + e.message, true); }
      el.parentNode.removeChild(el);
      cb(d);
      return;
    }
    attente[c.id] = cb;
  }

  var rangCharge = 0, derniereLegende = 0;
  function construireUne(c, idx, data) {
    if (data) {
      try { construire(c, idx, data); }
      catch (e) { afficherMessage('Couche « ' + c.nom + ' » non affichée : ' + e.message, true); if (panneau) { panneau.absent(c.id); } }
    } else if (panneau) {
      panneau.absent(c.id);
    }
  }
  function suivant() {
    var debut = Date.now();
    function boucle() {
      if (rangCharge >= couches.length) { terminerChargement(); return; }
      var idx = rangCharge, c = couches[idx];
      var pret = recus[c.id] || (window.DONNEES || {})[c.id] || document.getElementById('donnees-' + c.id);
      if (!pret) {
        // pas encore lu : on rend la main et on reprend dès réception
        afficherMessage('Chargement des données : ' + c.nom + ' (' + (rangCharge + 1) + '/' + couches.length + ')');
        obtenir(c, function () { setTimeout(suivant, 0); });
        return;
      }
      rangCharge++;
      obtenir(c, function (data) { construireUne(c, idx, data); });
      if (Date.now() - derniereLegende > 600) {
        derniereLegende = Date.now();
        try { if (legende) { legende.maj(); } } catch (e2) { /* légende mise à jour à la fin */ }
      }
      if (Date.now() - debut < 40) { boucle(); return; }
      afficherMessage('Chargement des données : ' + (rangCharge < couches.length ? couches[rangCharge].nom : c.nom) +
        ' (' + Math.min(rangCharge + 1, couches.length) + '/' + couches.length + ')');
      setTimeout(suivant, 0);
    }
    boucle();
  }
  function demarrerChargement() {
    couches.forEach(demander);
    setTimeout(suivant, 0);
  }
  function terminerChargement() {
    masquerInfo();
    var etapes = [majZoom, majEtiquettes, function () { if (legende) { legende.maj(); } }, function () { if (graph) { graph.dessiner(); } }, function () { if (table) { table.maj(); } }];
    etapes.forEach(function (f) {
      try { f(); } catch (e) { afficherMessage('Erreur en fin de chargement : ' + e.message, true); }
    });
    window.carteWebPrete = true;
  }
  window.carteWeb = map;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', demarrerChargement);
  } else {
    demarrerChargement();
  }
})();
