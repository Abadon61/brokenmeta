"""Onyxia strategy page (/wow-forever/raids/onyxias-lair/guide/), 2026-12-28.

Every figure comes from 49 kills read through the official Warcraft Logs API on 2026-12-28 (encounter 251084:
the 10 fastest, 19 spread over the top 1000, 20 slow ones). Raw logs stay out of git: no player or guild name here.
Clips: site_build/video/onyxia/*.mp4 (3D scenes made by social_content/reels/onyxia/, no text inside: both languages share them).
Markup in texts: *bold*, {key} = icon + name with the Wowhead tooltip, {key~text} = same link with our own words (no icon).
Deaths: a log death without a killing spell is not one (hunters' Feign Death; a priest's Spirit of Redemption ending 15 s after the real death). Recounted 2026-12-29.
"""
import re
from markupsafe import Markup, escape

PATH = "/wow-forever/raids/onyxias-lair/guide/"
DATE = "2026-12-28"
BREATHS = [(13, 238), (29, 228), (73, 49)]      # (deaths, Flame Breaths): phase 1, phase 3, phase 3 within 6 s of a fear
PACE = [("242", "540"), ("106", "237"), ("48", "84"), ("30", "69"), ("3", "7")]      # medians of the 10 fastest and the 20 slow kills

# key: (Wowhead type, id, icon, FR name, EN name); names read on Wowhead (Forever) on 2026-12-28
WH = {
 "fearward": ("spell", 6346, "spell_holy_excorcism", "Gardien de peur", "Fear Ward"),
 "berserk": ("spell", 18499, "spell_nature_ancestralguardian", "Rage berserker", "Berserker Rage"),
 "deathwish": ("spell", 12328, "spell_shadow_deathpact", "Souhait mortel", "Death Wish"),
 "reckless": ("spell", 1719, "ability_criticalstrike", "Témérité", "Recklessness"),
 "bubble": ("spell", 1020, "spell_holy_divineintervention", "Bouclier divin", "Divine Shield"),
 "tremor": ("spell", 8143, "spell_nature_tremortotem", "Totem de Séisme", "Tremor Totem"),
 "wotf": ("spell", 7744, "spell_shadow_raisedead", "Volonté des Réprouvés", "Will of the Forsaken"),
 "trinket": ("spell", 438273, "spell_holy_dispelmagic", "Bijou JcJ", "PvP Trinket"),
 "roar": ("spell", 22686, "spell_shadow_charm", "Rugissement puissant", "Bellowing Roar"),
 "flame": ("spell", 18435, "spell_fire_fire", "Souffle de flammes", "Flame Breath"),
 "deep": ("spell", 1297517, "spell_fire_fire", "Souffle profond", "Deep Breath"),
 "tail": ("spell", 15847, "inv_misc_monsterscales_05", "Coup de queue", "Tail Sweep"),
 "fireball": ("spell", 18392, "spell_fire_flamebolt", "Boule de feu", "Fireball"),
 "lava": ("spell", 1297431, "spell_fire_fire", "Éruption de lave", "Lava Eruption"),
 "amulet": ("item", 16309, "inv_jewelry_talisman_11", "Amulette drakefeu", "Drakefire Amulet"),
 "ony": ("npc", 10184, "", "Onyxia", "Onyxia"),
 "guard": ("npc", 267197, "", "gardes", "guards"),
 "whelp": ("npc", 11262, "", "dragonnets", "whelps"),
}

TX = {
"fr": {
 "title": "Onyxia WoW Forever : stratégie et placement du raid",
 "desc": "Comment tuer Onyxia dans WoW Forever : où placer les tanks et le raid, éviter le Souffle profond et survivre à la peur. Clips et 49 combats analysés.",
 "h1": "Comment tuer Onyxia dans WoW Forever", "crumb": "Stratégie",
 "kicker": "Guide de boss // 40 joueurs // 49 victoires analysées",
 "lede": "Trois phases, un seul placement, et deux Souffles qui font les morts. Nous avons rejoué 49 victoires, de 4 à plus de 14 minutes, pour montrer où chacun doit se tenir et ce qui tue les joueurs.",
 "play": "Lire", "pause": "Pause", "back": "Butin et accès du raid", "loot": "Accéder au butin", "toc": "Sommaire",
 "roles": [("tank", "Tanks"), ("melee", "Mêlée"), ("ranged", "Distants"), ("heal", "Soigneurs")],
 "legend": "Les anneaux de couleur montrent le rôle de chaque joueur. Le fond de la salle est en haut, l'entrée en bas.",
 "tb": {"label": "Table tactique de l'antre d'Onyxia", "alt": "L'antre d'Onyxia vu de haut, avec ses 8 points d'arrêt en vol", "modes": [("air", "En vol"), ("ground", "Au sol")], "who": "Ton rôle",
  "adv": {"air-all": "Clique dans la salle pour te placer, puis quitte la bande rouge avant la fin de l'incantation. Clique sur un numéro pour y envoyer Onyxia.",
          "air-tank": "Deux tanks arrêtent les {guard} près de l'entrée. Le tank principal attend le retour d'Onyxia au sol.",
          "air-melee": "Onyxia est hors de portée : tue les {guard}, puis les {whelp}, sans perdre de vue la ligne du {deep}.",
          "air-ranged": "Reste écarté des autres et continue sur Onyxia. Quand elle incante le {deep}, sors de la ligne par le côté.",
          "air-heal": "Écarte-toi comme les distants. Les {fireball~boules de feu} frappent tout au long de la phase.",
          "ground-all": "Clique dans la salle : tu verras si ta place est bonne. Devant, le {flame} ; derrière, le {tail}.",
          "ground-tank": "Dos au mur du fond, seul devant Onyxia. Demande {fearward} avant chaque {roar}.",
          "ground-melee": "Sur le flanc, au milieu du corps. Jamais devant la tête ni derrière la queue.",
          "ground-ranged": "Sur le même flanc que la mêlée, plus loin d'Onyxia.",
          "ground-heal": "Sur le flanc, avec le tank à portée. Prépare des soins pour la fuite après le {roar}."},
  "note": "Démonstration : Onyxia enchaîne ici les Souffles profonds. En combat, elle en lance beaucoup moins, et la largeur de la bande est indicative.",
  "js": {"dec": ",", "you": "TOI", "start": {"air": "Clique dans la salle pour te placer.", "ground": "Clique dans la salle pour tester une place."}, "cast": "Souffle profond dans {s} s", "go": "Onyxia va au point {a}. Elle visera le point {b}.", "line": "Du point {a}, elle vise le point {b}.",
         "ok": "Esquivé, à {d} mètres de l'axe. Esquives : {n} sur {t}.", "ko": "Touché, à {d} mètres de l'axe. Esquives : {n} sur {t}.", "okStill": "Bonne place : tu es à {d} mètres de l'axe.", "koStill": "Mauvaise place : tu es à {d} mètres de l'axe.",
         "zone": {"front": "Devant elle : le Souffle de flammes te touche.", "tail": "Derrière elle : le Coup de queue te repousse.", "side": "Bonne place : tu es sur le flanc.", "far": "Trop loin : rapproche-toi du flanc."}}},
 "hp": "Onyxia", "hpu": " %", "rec": "Reconstitution 3D",
 "key_h": "L'essentiel en quatre règles",
 "key": ["*Le tank se met dos au mur du fond.* Onyxia regarde le mur, jamais le raid.",
         "*Le raid reste sur les flancs.* Devant, c'est le {flame}. Derrière, c'est le {tail}.",
         "*En vol, quitte la ligne entre Onyxia et le point d'en face.* Tu as 5 secondes.",
         "*Après une peur, retourne tout de suite sur ton flanc.* C'est le {flame~Souffle de flammes} suivant qui tue."],
 "prep_h": "Avant d'entrer",
 "prep": ["*{amulet} :* chaque joueur doit l'avoir dans ses sacs, pas en banque.",
          "*Résistance au feu :* Blizzard conseille d'en monter. Le {flame} et les {fireball~boules de feu} sont des dégâts de feu.",
          "*{fearward} :* il était sur le tank principal dans 46 raids sur 49. Décidez avant le pull quel Prêtre s'en charge, et qui prend le relais (<a href=\"#ox-fear\">tous les outils contre la peur</a>).",
          "*Trois tanks désignés :* un pour Onyxia, deux pour les {guard} de la phase en vol."],
 "phases": [
  {"id": "phase-1", "tag": "Phase 1 // 100 % à 65 %", "h": "Au sol : amène-la contre le mur du fond", "clip": "placement",
   "alt": "Vue de dessus : le tank emmène Onyxia au fond de la salle, puis le raid se place sur son flanc gauche",
   "cap": "Le tank passe devant et se cale au mur. Le raid n'avance qu'une fois Onyxia en place. En rouge le {flame~Souffle de flammes}, en orange le {tail~Coup de queue}.",
   "steps": [("Le tank", "Il court droit jusqu'au mur du fond et s'y adosse. Il garde Onyxia seul jusqu'à la fin du combat."),
             ("La mêlée", "Elle frappe sur le flanc, au milieu du corps. Jamais devant la tête ni derrière la queue."),
             ("Distants et soigneurs", "Ils se tiennent sur le même flanc. Dans la plupart des raids, c'est le flanc gauche quand on arrive de l'entrée."),
             ("L'aggro", "Laisse au tank le temps de prendre l'aggro : si Onyxia se tourne vers toi, elle souffle sur tout le raid.")],
   "fact": ("48 / 49", "raids tiennent Onyxia au fond de la salle, tournée vers le mur.")},
  {"id": "phase-2", "tag": "Phase 2 // 65 % à 40 %", "h": "En vol : évite le Souffle profond", "clip": "souffle_profond",
   "alt": "Vue de dessus : Onyxia vole au point 2, incante, puis traverse la salle en flammes jusqu'au point 6",
   "cap": "Onyxia s'arrête toujours sur l'un de ces 8 points. Ici, elle part du point 2 et file vers le point 6.",
   "steps": [("Repère son point d'arrêt", "Elle commence presque toujours au point 1, au fond. Trois fois sur quatre, elle passe ensuite au point suivant."),
             ("Surveille l'incantation", "Le {deep} met 5 secondes à partir. Elle traverse ensuite la salle tout droit, vers le point opposé."),
             ("Écarte-toi sur le côté", "Ne recule pas le long de la ligne. À moins de 9 mètres de l'axe, 59 % des joueurs sont touchés ; à plus de 30 mètres, 4 %."),
             ("Reste écarté des autres", "Les {fireball~boules de feu} tuent aussi beaucoup dans cette phase : 73 morts dans nos 49 combats.")],
   "fact": ("28 / 28", "{deep~Souffles profonds} partent vers le point opposé, après 5 secondes d'incantation.")},
  {"id": "gardes", "tag": "Phase 2 // les gardes", "h": "Tanke les deux gardes près de l'entrée", "clip": "gardes",
   "alt": "Vue de dessus : deux gardes draconiques entrent, deux tanks les arrêtent près de l'entrée et la mêlée les rejoint",
   "cap": "Les gardes arrivent de l'entrée. La mêlée s'en occupe pendant que les distants continuent sur Onyxia.",
   "steps": [("Quand", "Les premiers {guard} arrivent environ 35 secondes après l'envol."),
             ("Les tanks", "Chacun en prend un et l'arrête près de l'entrée, loin des distants et des soigneurs."),
             ("La mêlée", "Onyxia est hors de portée : tue les {guard}, puis aide sur les {whelp}."),
             ("Les distants", "Ils restent sur Onyxia. Plus la phase est courte, moins il arrive de {deep~Souffles profonds} et de {whelp}.")],
   "fact": ("47 / 49", "raids tankent les gardes dans la moitié de salle côté entrée.")},
  {"id": "phase-3", "tag": "Phase 3 // 40 % à 0 %", "h": "Au sol : survis à la peur, puis au Souffle", "clip": None,
   "cap": "",
   "steps": [("Même placement", "Le tank la ramène au mur du fond et tout le monde reprend son flanc."),
             ("La peur", "Le {roar} fait fuir le raid. Des {lava~éruptions de lave} le suivent toujours, en moins de deux secondes."),
             ("Dès que tu reprends le contrôle", "Regarde où est sa tête, puis retourne sur ton flanc avant de reprendre tes sorts."),
             ("Prêtres et soigneurs", "Remets {fearward} sur le tank avant la peur suivante, et soigne le raid pendant la fuite.")],
   "fact": ("73 / 115", "morts au {flame~Souffle de flammes} arrivent moins de 6 secondes après une peur.")}],
 "vs": [{"clip": "peur_ratee", "h": "Raté", "alt": "Des joueurs apeurés finissent devant Onyxia et meurent dans le Souffle", "cap": "La peur a poussé des joueurs devant Onyxia. Le {flame~Souffle de flammes} les tue."},
        {"clip": "peur_reussie", "h": "Réussi", "alt": "Le tank protégé reste en place, le raid revient sur le flanc avant le Souffle", "cap": "Le tank est protégé et ne bouge pas. Le raid revient sur son flanc avant le {flame~Souffle de flammes}."}],
 "fear": {"h": "Tous les outils contre la peur",
  "p": "Le {roar} s'incante en 1,5 seconde et revient en général toutes les 15 à 37 secondes. Sans aide, la peur dure 4 secondes. Répartissez ces outils avant le pull : le tank d'abord, puis ceux qui courent le plus de risques.",
  "cols": ["Outil", "Qui", "Ce qu'il fait", "Dans nos 49 combats"],
  "groups": [("Empêcher la peur", "À lancer avant le Rugissement.", [
     ("{fearward}", "Prêtre", "Bloque la prochaine peur sur un allié. Dure 3 minutes, recharge de 3 minutes : il faut plusieurs Prêtres pour enchaîner.", "0 joueur protégé touché, sur 167"),
     ("{berserk}", "Guerrier, posture berserker", "Immunise 10 secondes, recharge de 30 secondes : trop longue pour couvrir chaque Rugissement, alternez entre Guerriers.", "0 touché sur 149"),
     ("{deathwish}", "Guerrier, talent", "Immunise 30 secondes, mais tu subis 5 % de dégâts en plus.", "0 touché sur 59"),
     ("{reckless}", "Guerrier, posture berserker", "Immunise 15 secondes, mais tu subis 20 % de dégâts en plus. Recharge de 30 minutes.", "0 touché sur 62"),
     ("{bubble}", "Paladin", "Protège 12 secondes de tous les dégâts et sorts, mais divise tes dégâts par deux.", "1 touché sur 7")]),
   ("Raccourcir la peur", "À poser avant, ou à lancer pendant la fuite.", [
     ("{tremor}", "Chaman, pour son groupe", "Retire la peur aux membres du groupe à moins de 30 mètres. Dure 5 minutes : pose-le dès que la phase 3 commence.", "Peur de 2,1 s pour le Chaman qui l'a posé", 2.1),
     ("{wotf}", "Mort-vivant", "Retire la peur aussitôt. Recharge de 2 minutes.", "Peur de 1,2 s, sur 333 utilisations", 1.2),
     ("{trinket}", "Tout joueur équipé du bijou", "Retire toute perte de contrôle. Recharge de 5 minutes.", "Peur de 1,5 s, sur 4 utilisations seulement", 1.5)])],
  "note": "Durées médianes ; la barre pleine vaut 4 secondes, la durée sans aide. Aucune dissipation de cette peur n'apparaît dans nos combats : ne compte pas dessus. Le tank Guerrier garde {berserk} en secours si {fearward} n'est pas prêt."},
 "num_h": "Ce que disent les combats", "chart_h": "Morts par Souffle de flammes",
 "chart_p": "Un {flame~Souffle de flammes} qui suit une peur tue environ 12 fois plus que les autres Souffles de la dernière phase.",
 "chart": ["Phase 1", "Phase 3, loin d'une peur", "Phase 3, juste après une peur"], "chart_u": "{d} morts pour {n} souffles",
 "pace_h": "Raids rapides et raids lents", "pace_p": "Le placement est le même. C'est la phase en vol qui s'allonge, et avec elle le nombre de morts.",
 "pace_cols": ["Valeur médiane", "10 plus rapides", "20 lents"],
 "pace": ["Durée du combat", "Phase en vol", "Temps pour tuer un garde", "Dragonnets tués", "Morts dans le raid"], "units": [" s", " s", " s", "", ""],
 "faq": [("Où faut-il tanker Onyxia dans WoW Forever ?", "Contre le mur du fond, le tank dos au mur. Onyxia regarde ainsi le mur et son {flame~Souffle de flammes} ne touche que le tank. 48 des 49 raids que nous avons analysés font ce choix."),
         ("Comment éviter le Souffle profond d'Onyxia ?", "Repère le point où elle s'arrête en vol. Elle incante le {deep} pendant 5 secondes, puis traverse la salle vers le point opposé : quitte cette ligne par le côté."),
         ("Onyxia lance-t-elle toujours un Souffle profond ?", "Non. Nous en avons vu au moins un dans 21 combats sur 49. Les raids qui raccourcissent la phase en vol en voient beaucoup moins : 1 raid sur 10 parmi les plus rapides, 14 sur 20 parmi les lents."),
         ("Comment contrer la peur d'Onyxia ?", "Mets {fearward} sur le tank principal. Les Guerriers utilisent {berserk}, les Chamans posent {tremor} et les Morts-vivants lancent {wotf}."),
         ("Quand Onyxia s'envole-t-elle ?", "À 65 % de ses points de vie. Elle revient au sol à 40 %.")],
 "method_h": "D'où viennent ces données",
 "method": ["49 victoires lues avec l'API officielle de Warcraft Logs le 28 décembre 2026 : les 10 plus rapides, 19 réparties dans les 1 000 premières et 20 lentes (plus de 400 secondes).",
            "Ce sont uniquement des victoires. Elles montrent ce qui tue des joueurs, pas ce qui fait échouer un raid entier.",
            "Warcraft Logs ne donne la position d'un joueur que lorsqu'il agit : les distances sont donc approchées.",
            "Les clips sont des reconstitutions en 3D avec le décor et les modèles du jeu. Les positions de départ viennent d'un vrai combat ; les déplacements entre deux positions sont simplifiés, et la largeur de la bande de feu est indicative."],
 "src": "Source des combats : Warcraft Logs", "src2": "Captures et données du raid sur Wowhead", "legal": "World of Warcraft est une marque de Blizzard Entertainment. BrokenMeta n'est pas affilié à Blizzard.",
},
"en": {
 "title": "Onyxia WoW Forever: Strategy and Raid Positioning",
 "desc": "How to kill Onyxia in WoW Forever: where tanks and raid stand, how to dodge Deep Breath and survive the fear. Clips and 49 analyzed kills.",
 "h1": "How to kill Onyxia in WoW Forever", "crumb": "Strategy",
 "kicker": "Boss guide // 40 players // 49 kills analyzed",
 "lede": "Three phases, a single setup, and two breaths that cause the deaths. We replayed 49 kills, from 4 to more than 14 minutes long, to show where everyone should stand and what kills players.",
 "play": "Play", "pause": "Pause", "back": "Raid loot and access", "loot": "See the loot", "toc": "Contents",
 "roles": [("tank", "Tanks"), ("melee", "Melee"), ("ranged", "Ranged"), ("heal", "Healers")],
 "legend": "The colored rings show each player's role. The back of the room is at the top, the entrance at the bottom.",
 "tb": {"label": "Tactical table of Onyxia's Lair", "alt": "Onyxia's Lair seen from above, with her 8 stopping points in the air", "modes": [("air", "In the air"), ("ground", "On the ground")], "who": "Your role",
  "adv": {"air-all": "Click in the room to place yourself, then leave the red strip before the cast ends. Click a number to send Onyxia there.",
          "air-tank": "Two tanks stop the {guard} near the entrance. The main tank waits for Onyxia to land.",
          "air-melee": "Onyxia is out of reach: kill the {guard}, then the {whelp}, and keep an eye on the {deep} line.",
          "air-ranged": "Stay spread out and keep hitting Onyxia. When she casts {deep}, step out of the line sideways.",
          "air-heal": "Spread out like the ranged. {fireball~Fireballs} hit throughout the phase.",
          "ground-all": "Click in the room to see if your spot is good. In front is {flame}, behind is {tail}.",
          "ground-tank": "Back to the far wall, alone in front of Onyxia. Ask for {fearward} before each {roar}.",
          "ground-melee": "On her side, at the middle of her body. Never in front of her head or behind her tail.",
          "ground-ranged": "On the same side as melee, further away from Onyxia.",
          "ground-heal": "On her side, with the tank in range. Have heals ready for the run after {roar}."},
  "note": "Demonstration: Onyxia chains Deep Breaths here. In a real fight she casts far fewer, and the width of the strip is indicative.",
  "js": {"dec": ".", "you": "YOU", "start": {"air": "Click in the room to place yourself.", "ground": "Click in the room to test a spot."}, "cast": "Deep Breath in {s} s", "go": "Onyxia goes to point {a}. She will aim at point {b}.", "line": "From point {a}, she aims at point {b}.",
         "ok": "Dodged, {d} yards from the line. Dodges: {n} of {t}.", "ko": "Hit, {d} yards from the line. Dodges: {n} of {t}.", "okStill": "Good spot: you are {d} yards from the line.", "koStill": "Bad spot: you are {d} yards from the line.",
         "zone": {"front": "In front of her: Flame Breath hits you.", "tail": "Behind her: Tail Sweep knocks you back.", "side": "Good spot: you are on her side.", "far": "Too far: move closer to her side."}}},
 "hp": "Onyxia", "hpu": "%", "rec": "3D reconstruction",
 "key_h": "The fight in four rules",
 "key": ["*The tank stands with their back to the far wall.* Onyxia faces the wall, never the raid.",
         "*The raid stays on her sides.* In front is {flame}. Behind is {tail}.",
         "*In the air phase, leave the line between Onyxia and the opposite point.* You have 5 seconds.",
         "*After a fear, go straight back to your side.* The next {flame~Flame Breath} is what kills."],
 "prep_h": "Before you go in",
 "prep": ["*{amulet}:* every player needs it in their bags, not in the bank.",
          "*Fire resistance:* Blizzard advises stacking it. {flame} and the {fireball~fireballs} deal fire damage.",
          "*{fearward}:* it was on the main tank in 46 of 49 raids. Decide before the pull which Priest handles it, and who backs them up (<a href=\"#ox-fear\">every tool against the fear</a>).",
          "*Three assigned tanks:* one for Onyxia, two for the {guard} of the air phase."],
 "phases": [
  {"id": "phase-1", "tag": "Phase 1 // 100% to 65%", "h": "On the ground: bring her to the far wall", "clip": "placement",
   "alt": "Top view: the tank takes Onyxia to the back of the room, then the raid sets up on her left side",
   "cap": "The tank runs past her and settles against the wall. The raid only moves in once Onyxia is in place. Red is {flame~Flame Breath}, orange is {tail~Tail Sweep}.",
   "steps": [("The tank", "Runs straight to the far wall and stands against it. They hold Onyxia alone until the end of the fight."),
             ("Melee", "Attack from the side, at the middle of her body. Never in front of her head or behind her tail."),
             ("Ranged and healers", "Stand on the same side. In most raids that is the left side as you come from the entrance."),
             ("Threat", "Give the tank time to build threat: if Onyxia turns to you, she breathes on the whole raid.")],
   "fact": ("48 / 49", "raids hold Onyxia at the back of the room, facing the wall.")},
  {"id": "phase-2", "tag": "Phase 2 // 65% to 40%", "h": "In the air: dodge Deep Breath", "clip": "souffle_profond",
   "alt": "Top view: Onyxia hovers at point 2, casts, then crosses the room in flames to point 6",
   "cap": "Onyxia always stops at one of these 8 points. Here she leaves point 2 and flies to point 6.",
   "steps": [("Spot where she stops", "She nearly always starts at point 1, at the back. Three times out of four, she then moves to the next point."),
             ("Watch the cast", "{deep} takes 5 seconds to cast. She then crosses the room in a straight line to the opposite point."),
             ("Step out sideways", "Do not back up along the line. Within 9 yards of it, 59% of players get hit; beyond 30 yards, 4%."),
             ("Stay spread out", "{fireball~Fireballs} kill a lot in this phase too: 73 deaths in our 49 fights.")],
   "fact": ("28 / 28", "{deep~Deep Breaths} go to the opposite point, after a 5-second cast.")},
  {"id": "gardes", "tag": "Phase 2 // the guards", "h": "Tank both guards near the entrance", "clip": "gardes",
   "alt": "Top view: two dragonkin guards come in, two tanks stop them near the entrance and melee join",
   "cap": "The guards come from the entrance. Melee deal with them while ranged stay on Onyxia.",
   "steps": [("When", "The first {guard} arrive about 35 seconds after take-off."),
             ("The tanks", "Each takes one and stops it near the entrance, away from ranged and healers."),
             ("Melee", "Onyxia is out of reach: kill the {guard}, then help with the {whelp}."),
             ("Ranged", "Stay on Onyxia. The shorter the phase, the fewer {deep~Deep Breaths} and {whelp} you face.")],
   "fact": ("47 / 49", "raids tank the guards in the half of the room near the entrance.")},
  {"id": "phase-3", "tag": "Phase 3 // 40% to 0%", "h": "On the ground: survive the fear, then the breath", "clip": None,
   "cap": "",
   "steps": [("Same setup", "The tank brings her back to the far wall and everyone returns to their side."),
             ("The fear", "{roar} sends the raid running. {lava~Lava eruptions} always follow within two seconds."),
             ("As soon as you regain control", "Look at where her head is, then go back to your side before you cast again."),
             ("Priests and healers", "Put {fearward} back on the tank before the next fear, and heal the raid while it runs.")],
   "fact": ("73 / 115", "{flame~Flame Breath} deaths happen less than 6 seconds after a fear.")}],
 "vs": [{"clip": "peur_ratee", "h": "Wrong", "alt": "Feared players end up in front of Onyxia and die in the breath", "cap": "The fear pushed players in front of Onyxia. {flame~Flame Breath} kills them."},
        {"clip": "peur_reussie", "h": "Right", "alt": "The warded tank holds still, the raid returns to her side before the breath", "cap": "The tank is warded and does not move. The raid is back on her side before {flame~Flame Breath}."}],
 "fear": {"h": "Every tool against the fear",
  "p": "{roar} has a 1.5-second cast and usually comes back every 15 to 37 seconds. Without help, the fear lasts 4 seconds. Assign these tools before the pull: the tank first, then whoever is most at risk.",
  "cols": ["Tool", "Who", "What it does", "In our 49 fights"],
  "groups": [("Prevent the fear", "Use before the roar.", [
     ("{fearward}", "Priest", "Blocks the next fear on an ally. Lasts 3 minutes, 3-minute cooldown: you need several Priests to chain it.", "0 warded players hit out of 167"),
     ("{berserk}", "Warrior, Berserker Stance", "Immune for 10 seconds, 30-second cooldown: too long to cover every roar, so Warriors should take turns.", "0 hit out of 149"),
     ("{deathwish}", "Warrior, talent", "Immune for 30 seconds, but you take 5% more damage.", "0 hit out of 59"),
     ("{reckless}", "Warrior, Berserker Stance", "Immune for 15 seconds, but you take 20% more damage. 30-minute cooldown.", "0 hit out of 62"),
     ("{bubble}", "Paladin", "Protects from all damage and spells for 12 seconds, but halves your damage.", "1 hit out of 7")]),
   ("Shorten the fear", "Place before, or use while you run.", [
     ("{tremor}", "Shaman, for their party", "Removes fear from party members within 30 yards. Lasts 5 minutes: drop it as soon as phase 3 starts.", "2.1 s fear for the Shaman who placed it", 2.1),
     ("{wotf}", "Undead", "Removes the fear at once. 2-minute cooldown.", "1.2 s fear over 333 uses", 1.2),
     ("{trinket}", "Anyone wearing the trinket", "Removes any loss of control. 5-minute cooldown.", "1.5 s fear, over only 4 uses", 1.5)])],
  "note": "Durations are medians; a full bar is 4 seconds, the length without help. No dispel of this fear shows up in our fights, so do not rely on one. A Warrior tank keeps {berserk} as a backup when {fearward} is not ready."},
 "num_h": "What the fights say", "chart_h": "Deaths per Flame Breath",
 "chart_p": "A {flame~Flame Breath} that follows a fear kills about 12 times more than the other breaths of the last phase.",
 "chart": ["Phase 1", "Phase 3, away from a fear", "Phase 3, right after a fear"], "chart_u": "{d} deaths for {n} breaths",
 "pace_h": "Fast raids and slow raids", "pace_p": "The setup is the same. The air phase is what gets longer, and deaths grow with it.",
 "pace_cols": ["Median value", "10 fastest", "20 slow"],
 "pace": ["Fight length", "Air phase", "Time to kill a guard", "Whelps killed", "Deaths in the raid"], "units": [" s", " s", " s", "", ""],
 "faq": [("Where do you tank Onyxia in WoW Forever?", "Against the far wall, with the tank's back to it. Onyxia then faces the wall and her {flame~Flame Breath} only hits the tank. 48 of the 49 raids we analyzed do this."),
         ("How do you dodge Onyxia's Deep Breath?", "Spot the point where she stops in the air. She casts {deep} for 5 seconds, then crosses the room to the opposite point: leave that line sideways."),
         ("Does Onyxia always cast Deep Breath?", "No. We saw at least one in 21 of 49 fights. Raids with a short air phase see far fewer: 1 raid in 10 among the fastest, 14 in 20 among the slow ones."),
         ("How do you counter Onyxia's fear?", "Keep {fearward} on the main tank. Warriors use {berserk}, Shamans drop {tremor} and Undead players use {wotf}."),
         ("When does Onyxia take off?", "At 65% health. She lands again at 40%.")],
 "method_h": "Where this data comes from",
 "method": ["49 kills read through the official Warcraft Logs API on December 28, 2026: the 10 fastest, 19 spread over the top 1,000 and 20 slow ones (over 400 seconds).",
            "These are kills only. They show what kills players, not what wipes a whole raid.",
            "Warcraft Logs only gives a player's position when they act, so distances are approximate.",
            "The clips are 3D reconstructions using the game's room and models. Starting positions come from a real fight; movement between two positions is simplified, and the width of the fire strip is indicative."],
 "src": "Fight data: Warcraft Logs", "src2": "Raid screenshots and data on Wowhead", "legal": "World of Warcraft is a trademark of Blizzard Entertainment. BrokenMeta is not affiliated with Blizzard.",
},
}
HP = {"phase-1": (100, 65), "phase-2": (65, 40), "gardes": (65, 40), "phase-3": (40, 0)}
CLIPS = ("placement", "souffle_profond", "gardes", "peur_ratee", "peur_reussie")


def rich(text: str, lang: str) -> Markup:
    """*bold*, {key}, {key~text} and in-page links -> HTML."""
    h = str(escape(text))
    h = re.sub(r"&lt;a href=&#34;(#[a-z-]+)&#34;&gt;(.+?)&lt;/a&gt;", r'<a href="\1">\2</a>', h)

    def wh(m):
        kind, i, icon, fr, en = WH[m[1]]
        img = f'<img src="https://wow.zamimg.com/images/wow/icons/large/{icon}.jpg" alt="" width="20" height="20" loading="lazy">' if icon and not m[2] else ""
        return f'<a class="art-wh" href="https://www.wowhead.com/forever/{"fr/" if lang == "fr" else ""}{kind}={i}" rel="noopener nofollow" target="_blank">{img}{m[2] or (fr if lang == "fr" else en)}</a>'
    h = re.sub(r"\{([a-z]+)(?:~([^{}]+))?\}", wh, h)
    return Markup(re.sub(r"\*(.+?)\*", r"<b>\1</b>", h))


def plain(text: str, lang: str) -> str:
    """Same text without markup, for the structured data."""
    return re.sub(r"\{([a-z]+)(?:~([^{}]+))?\}", lambda m: m[2] or WH[m[1]][3 if lang == "fr" else 4], text).replace("*", "")


def page(lang: str, base_url: str) -> dict:
    """Template context (texts, chart, schemas)."""
    t = TX[lang]
    assert len(t["title"]) <= 60 and 120 <= len(t["desc"]) <= 155, (lang, len(t["title"]), len(t["desc"]))
    fmt = (lambda v: f"{v:.2f}".replace(".", ",")) if lang == "fr" else (lambda v: f"{v:.2f}")
    top = max(d / n for d, n in BREATHS)
    chart = [{"label": lb, "v": fmt(d / n), "w": round(100 * d / n / top, 1), "u": t["chart_u"].format(d=d, n=n)} for lb, (d, n) in zip(t["chart"], BREATHS)]
    pace = [{"label": lb, "a": (a if lang == "fr" else a.replace(",", ".")) + u, "b": (b if lang == "fr" else b.replace(",", ".")) + u} for lb, u, (a, b) in zip(t["pace"], t["units"], PACE)]
    caps = {p["clip"]: (p["h"], p["cap"]) for p in t["phases"] if p["clip"]} | {v["clip"]: (v["h"], v["cap"]) for v in t["vs"]}
    videos = [{"@context": "https://schema.org", "@type": "VideoObject", "name": f"Onyxia : {h}" if lang == "fr" else f"Onyxia: {h}", "description": plain(c, lang), "uploadDate": DATE + "T12:00:00+01:00",
               "thumbnailUrl": f"{base_url}assets/video/onyxia/{k}.jpg", "contentUrl": f"{base_url}assets/video/onyxia/{k}.mp4"} for k, (h, c) in caps.items()]
    faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a, lang)}} for q, a in t["faq"]]}
    return {"hp": HP, "tx": t, "rich": lambda s: rich(s, lang), "chart": chart, "pace": pace, "video_schemas": videos, "faq_schema": faq}
