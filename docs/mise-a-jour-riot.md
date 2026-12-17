# Mettre à jour les données TFT et LoL (à la main)

Le site public n'appelle plus l'API Riot. Il est généré à partir des dernières données enregistrées dans
`data/output/`. La collecte est une étape à part, que tu lances toi-même quand tu disposes d'une clé
autorisée par Riot. Aucune tâche automatique ne la lance.

## Quand la lancer

Après un patch important ou au début d'un nouveau set. Les pages affichent la date et le patch des
données collectées : tant que tu ne relances rien, elles restent exactes, simplement datées.

## 1. Donner la clé à la session

La clé se lit dans la variable d'environnement `RIOT_API_KEY` (ou dans un fichier `.env` à la racine du
projet, jamais dans le code). Dans PowerShell, pour la session en cours seulement :

```powershell
$env:RIOT_API_KEY = "colle-ta-clé-ici"
```

## 2. Collecter (TFT)

Depuis la racine du projet (compter plusieurs heures, la limite de débit de Riot est globale) :

```powershell
py run.py --all-tiers --regions EUW,NA,BR,KR --matchups --by-region --by-rank-bracket
```

Le classement des joueurs (`--leaderboard`) n'est plus utilisé par le site tant que
`RIOT_LIVE_FEATURES = False` (voir `site_build/site_policy.py`) : inutile de le collecter.

Tant que Community Dragon ne publie pas le set en cours, reconstruis le supplément (noms, coûts,
familles) à partir des parties collectées :

```powershell
py -u tft_set_supplement_build.py --report
```

## 3. Collecter (LoL, facultatif)

```powershell
py lol_run.py
```

## 4. Générer le site (sans clé)

```powershell
Remove-Item Env:RIOT_API_KEY
cd site_build
py -u build_site.py
```

La génération ne lit que les fichiers de `data/output/`. Elle fonctionne sans clé.

## 5. Date et patch affichés

Chaque page TFT ou LoL qui montre des statistiques affiche « Données du [date], patch [X] ».

- La date vient des données : `observed_at` de `data/output/tierlist.json` (TFT), `generated_at` de
  `lol_champion_role_stats.json` (tier list et glossaire LoL), date d'écriture de
  `lol_champion_guide.json` (guides et combos LoL, ce fichier ne contient pas de date).
- Le patch ne figure pas dans les parties TFT renvoyées par Riot (champ `game_version` vide). Indique-le
  à la main après chaque collecte : `data_patch` dans `site_build/config/tft.json`, `data_patch` et
  `guides_data_patch` dans `site_build/config/lol.json`. Laissé vide, il n'est pas affiché.

## 6. Vérifier avant de publier

```powershell
cd site_build
py tests/check_dist.py
```

Le script signale : liens internes vers une 404 ou une 403, pages en `noindex` ou redirigées dans le
sitemap, publicité hors des pages prévues, compos manquantes en FR ou en EN, écarts FR/EN, hreflang
cassés, marqueurs de brouillon sur une page.

- Les pages TFT affichent la nouvelle date de collecte et le nouveau patch.
- `config/tft.json` : mets à jour `set_number` à un changement de set, et revois la liste
  `indexable_comps` (tier S ou A, au moins 300 parties).
- Textes des compos (`site_build/content/tft_comps/<slug>.json`) : relis ceux dont les chiffres ont
  changé. Une compo reste en `noindex` tant que son texte n'est pas marqué `"status": "validated"`
  dans la langue de la page. Un texte qui contient encore `[À VALIDER]` ou `[TO CHECK]` n'est jamais
  publié, même marqué validé. Pour relire les brouillons sur ta machine :
  `$env:BM_PREVIEW_DRAFTS = "1"` avant `py -u build_site.py` (ne publie jamais une génération faite
  avec ce réglage).

## Au prochain set

Dans `site_build/config/tft.json`, passe `redirect_comps_to_tft` à `true` : les adresses des compos de
l'ancien set listées dans `indexable_comps` répondent alors en 301 vers `/tft/` (fichier `.htaccess`
généré). Remplace ensuite la liste par les compos du nouveau set.

## Rallumer les pages qui ont besoin d'une clé

Si Riot valide ta clé de production : dans `site_build/site_policy.py`, passe `RIOT_LIVE_FEATURES` à
`True`. Le classement, MetaScope, les tendances, les changements de tier, le comparateur et la
recherche de profil reviennent, avec leurs liens. Il faudra aussi redéployer les workers Cloudflare
`metascope-worker` et `lol-worker`.

## Pages À propos et Mentions légales

Elles ne sont générées que lorsque `site_build/config/legal.json` est rempli (nom ou pseudo, texte de
présentation FR et EN, éditeur, hébergeur). La page Contact existe toujours.

## Avertissement `.env`

La génération affiche « python-dotenv could not parse statement starting at line 7 » : la ligne 7 de
ton fichier `.env` est mal formée. Ouvre-le toi-même pour la corriger (le site n'en a pas besoin pour
être généré).
