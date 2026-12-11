# Portfolio data — Hugo Benguemalet

Site : https://hbenguemalet.github.io/

## Ce qui se met à jour tout seul
- **Collection d'albums** : lue en direct dans les CSV du dépôt `Excel_Melorata` (dossier `powerbi/`).
- **Bootcamp** : `bootcamp.json`, réécrit toutes les 3 h par `.github/workflows/bootcamp.yml` à partir de la base
  Notion « Tâches du bootcamp » (`scripts/bootcamp.py`). Cocher une tâche dans Notion suffit.
  Ce fichier est aussi lu par la page des alternances et par le dépôt `candidatures`.

## Réglage (une fois)
Settings → Secrets and variables → Actions → **New repository secret** : `NOTION_TOKEN` (le même jeton
d'intégration Notion que dans le dépôt `candidatures`). Puis onglet Actions → « Synchro bootcamp (Notion) » →
**Run workflow** pour tester.

## Liens
`#id-du-projet` ouvre directement la fiche d'un projet (ex. `#disco`, `#live`, `#suivi`, `#arta`).

## Fond et fluidité
Le fond est un canvas 2D (`BGFX` dans `index.html`) : matrice de points façon heatmap, glyphes de graphiques en parallaxe,
réaction à la souris, teinte bleue (data) ou orange (management). Il s'arrête quand l'onglet est caché et se fige si
« réduire les animations » est activé. Pendant le défilement, le code n'écrit que des `transform` et des classes (aucune
lecture de mise en page), ce qui garde le défilement à 60 images/s.


## Pourquoi ces fonctionnalités
Ce dépôt est le portfolio et sert aussi d'hébergeur à des mini-applications perso.
- **Portfolio data (`index.html`)** : montrer des projets réels (collection d'albums, bootcamp) plutôt qu'un CV statique ; la collection lit directement les CSV d'`Excel_Melorata`.
- **Avancée du bootcamp (`bootcamp.json`, Notion → Actions toutes les 3 h)** : preuve de progression toujours à jour ; lue aussi par `site-alternance` et `candidatures`.
- **`bench-pc/` (appli installable)** : préparer l'achat d'un PC 4K (paliers RTX 5070 Ti/5080/5090, RX 9070…), avec bench, goulot d'étranglement, « Ma config » et prix.
- **Relevé de prix toutes les heures + alertes (baisse de 3 %, retour en stock)** : acheter au bon moment ; offres allemandes ajoutées car souvent moins chères.
- **`manga/` (bibliothèque)** : suivre ses lectures et recevoir une notification (ntfy) à chaque nouveau chapitre (MangaDex + MangaUpdates).
- **Fond canvas optimisé** : effet « data » sans sacrifier la fluidité (60 images/s).

## Carte des dépôts
| Dépôt | Rôle | Pourquoi |
|---|---|---|
| `hbenguemalet.github.io` | Portfolio + mini-apps (`bench-pc`, `manga`) | Vitrine data et outils perso |
| `Excel_Melorata` | Notation d'albums (Excel + bot Python + Power BI) | Projet data phare, source de la collection du portfolio |
| `site-alternance` | Bot + site de suivi des alternances data | Recherche d'alternance 2027 |
| `site_stage` | Bot + site de suivi des stages (design, culture) + masters | Recherche de stage |
| `candidatures` (privé) | Générateur de CV/LM sur mesure | Candidater vite avec des documents adaptés |
| `cameroun-bons-plans` | Vols France → Cameroun les moins chers | Voyage famille |
| `reunion-bons-plans` | Vols France → La Réunion les moins chers | Voyage en amoureux |
