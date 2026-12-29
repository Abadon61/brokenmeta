"""Barrow Deeps strategy page (/wow-forever/raids/barrow-deeps/guide/), 2026-12-28. Rendered by wow_hyjal.page(lang, url, raid=wow_barrow).

Figures: data/wow_raids/barrow_strats.json, medians of 12 kills per boss read through the official Warcraft Logs API on 2026-12-28
(4 fastest, 8 spread over the ranking). No player data in it. Spell texts: Wowhead (Forever), same day. Same markup as wow_hyjal.py.
Deaths: a log death without a killing spell is not one (hunters' Feign Death; a priest's Spirit of Redemption ending 15 s after the real death). Recounted 2026-12-29.
"""
import json
from pathlib import Path
import wow_barrow_scenes as _S
from wow_hyjal_scenes import scene as _scene

PATH = "/wow-forever/raids/barrow-deeps/guide/"
RAID = "barrow-deeps"
SIZE = 10
HERO = "1312456.png"
SRC = "https://www.wowhead.com/forever/guide/raids/barrow-deeps-overview"
_D = json.loads((Path(__file__).resolve().parent.parent / "data" / "wow_raids" / "barrow_strats.json").read_text(encoding="utf-8"))
SPELLS = _D["spells"]
STATS = _D["bosses"]


def get_scene(boss, sid, lang, spells):
    return _scene(boss, sid, lang, spells, _S.SCENES, _S.TYPE)


BOSSES = [
 {"id": "chillhowl", "name": "Chillhowl", "shot": "1313494.jpg", "lay": "spread",
  "plan": ("Le tank tient Chillhowl presque sur place, les autres s'écartent autour de lui. Garde ta technique de déplacement pour sa bourrasque : il attire tout le monde, puis *frappe à 20 m autour de lui*.",
           "The tank holds Chillhowl almost still while the others spread around him. Save your movement ability for his squall: he pulls everyone in, then *hits everything within 20 yards*."),
  "mechs": [
   (1302882, 1302882, "Il t'aspire pendant 10 secondes, sous un {1311628} d'environ 525 points de dégâts toutes les 2 secondes. *Cours dans l'autre sens sans t'arrêter*. À la fin, son {1304936} inflige environ 2 400 points de dégâts à ceux qui sont restés à moins de 20 m.",
    "He pulls you in for 10 seconds, under a {1311628} that deals about 525 damage every 2 seconds. *Keep running the other way*. At the end his {1304936} deals about 2,400 damage to whoever is still within 20 yards."),
   (1302770, 1302770, "Une boule de neige géante vise l'endroit où se tient un joueur : environ 3 500 points de dégâts à 5 m autour. *Quitte la zone dès qu'elle est lancée.*",
    "A giant snowball aims at the spot where a player stands: about 3,500 damage within 5 yards. *Leave the spot as soon as it is cast.*"),
   (1302987, 1302987, "Des pics sortent du sol sous les joueurs, juste après chaque coup porté au tank : environ 1 200 à 1 400 points de dégâts à 5 m autour. Écartés, vous ne prenez chacun que le vôtre.",
    "Spikes burst from the ground under players, right after each big hit on the tank: about 1,200 to 1,400 damage within 5 yards. Spread out, each of you only takes your own."),
   (1302623, 1302623, "Gros coup sur le tank : environ 2 300 points de dégâts. Un soin doit partir en même temps.",
    "Big hit on the tank: about 2,300 damage. A heal should land with it."),
   (1305338, ("après la bourrasque", "after the squall"), "La neige retournée reste au sol et inflige environ 1 240 points de dégâts toutes les 2 secondes. Le tank déplace le boss à côté.",
    "The churned snow stays on the ground and deals about 1,240 damage every 2 seconds. The tank moves the boss next to it.")],
  "fact": ("2", "morts en 12 victoires, toutes les deux sous {1302770~la boule de neige}.", "deaths in 12 kills, both under {1302770~the snowball}."),
  "tip": ("Une deuxième bourrasque arrive vers 1:25. Dans 7 victoires sur 12, le boss était mort avant.", "A second squall comes at about 1:25. In 7 of our 12 kills the boss was dead before it.")},

 {"id": "khalith", "name": "Khalith the Dreadspinner", "shot": "1313495.png", "lay": "spread",
  "plan": ("Deux araignées à la fois. Le tank garde Broodweaver Arrax, et Khalith poursuit un joueur au hasard qui *la promène*. Faites-les mourir presque en même temps : la survivante s'enrage.",
           "Two spiders at once. The tank holds Broodweaver Arrax while Khalith chases a random player, who *leads her around*. Kill them almost together: the survivor enrages."),
  "mechs": [
   (1308207, 1308207, "Khalith fixe un joueur pendant 20 secondes, puis en choisit un autre. Il marche en cercle devant elle : dans nos victoires, il garde environ 17 m d'avance. *Ne la fais pas passer sur le groupe.*",
    "Khalith fixates one player for 20 seconds, then picks another. They walk in a circle ahead of her: in our kills they keep about 17 yards of distance. *Do not lead her through the group.*"),
   (1292328, 1292328, "Arrax frappe tout le raid pour environ 1 200 points de dégâts et laisse un poison de 15 secondes, environ 240 toutes les 3 secondes. *Druides, paladins et chamans le retirent* : 141 dissipations dans nos 12 victoires.",
    "Arrax hits the whole raid for about 1,200 and leaves a 15-second poison, about 240 every 3 seconds. *Druids, paladins and shamans remove it*: 141 dispels across our 12 kills."),
   (1292327, 1292327, "2 secondes d'incantation, puis environ 2 500 points de dégâts sur le tank. C'est là que servent ses techniques défensives.",
    "A 2-second cast, then about 2,500 damage on the tank. This is what defensive abilities are for."),
   (1308194, ("quand un joueur est rattrapé", "when a player gets caught"), "Khalith enferme sa cible dans une toile après 4 secondes d'incantation. Casse la toile pour la libérer. Vu dans 5 victoires sur 12 : si tu restes loin, elle ne lance pas ce sort.",
    "Khalith wraps her target in a web after a 4-second cast. Break the web to free them. Seen in 5 of our 12 kills: if you stay away, she does not cast it."),
   (1311115, ("quand l'autre araignée meurt", "when the other spider dies"), "Seule, l'araignée restante finit par s'enrager : +500 % de vitesse d'attaque. Nous l'avons vu une fois, 10 secondes après la mort de la première. *Équilibrez leur vie.*",
    "Left alone, the last spider ends up enraging: +500% attack speed. We saw it once, 10 seconds after the first one died. *Keep their health even.*")],
  "fact": ("17 m", "d'écart médian entre Khalith et le joueur qu'elle poursuit.", "median distance between Khalith and the player she chases.", "17 yd"),
  "tip": ("Tape Khalith quand elle passe près d'Arrax : dans nos victoires, les deux araignées sont à moins de 10 m l'une de l'autre la moitié du temps.", "Hit Khalith whenever she passes near Arrax: in our kills the two spiders are within 10 yards of each other half of the time.")},

 {"id": "amethrax", "name": "Amethrax", "shot": "1313499.jpg", "lay": "move",
  "plan": ("Le combat alterne deux temps : des vagues sur tout le raid, puis une phase de cristaux. Quand il s'accorde aux cristaux, *le tank l'emmène aussitôt une trentaine de mètres plus loin*.",
           "The fight alternates two phases: waves on the whole raid, then crystals. When he attunes to the crystals, *the tank immediately takes him about thirty yards away*."),
  "mechs": [
   (1305867, 1305867, "Environ 900 points de dégâts sur tout le monde, puis 125 par seconde pendant 5 secondes. Soin de groupe dès la fin de l'incantation.",
    "About 900 damage on everyone, then 125 per second for 5 seconds. Group heal as soon as the cast ends."),
   (1304518, 1304518, "3 secondes d'incantation. Cinq secondes plus tard, le sol devient dangereux autour de lui. Dans nos victoires, le boss a bougé d'environ 30 m entre-temps.",
    "A 3-second cast. Five seconds later the ground around him becomes dangerous. In our kills the boss has moved about 30 yards by then."),
   (1306262, ("5 s après chaque phase", "5 s after each phase"), "Les cristaux instables brûlent ceux qui restent à côté : environ 440 points de dégâts par seconde. La mêlée est presque la seule touchée. *Suis le tank, ne finis pas ton enchaînement.*",
    "Unstable crystals burn whoever stays next to them: about 440 damage per second. Melee are almost the only ones hit. *Follow the tank, do not finish your combo.*"),
   (1322304, 1322304, "Un coup en cône qui projette en arrière : environ 4 100 points de dégâts sur le tank. *Personne d'autre devant lui.* Le tank se place dos à un mur, loin des cristaux.",
    "A cone punch that knocks back: about 4,100 damage on the tank. *Nobody else in front of him.* The tank stands with their back to a wall, away from the crystals."),
   (1305127, 1305127, "Il relâche l'énergie des cristaux, et de nouvelles zones instables apparaissent. Deuxième déplacement, puis les vagues reprennent.",
    "He releases the crystal energy and new unstable areas appear. Move a second time, then the waves resume.")],
  "fact": ("48 %", "des dégâts du combat viennent de {1305867} : c'est un combat de soigneurs.", "of the damage in the fight comes from {1305867}: this is a healers' fight.", "48%"),
  "tip": ("Le cycle dure une minute. Les raids rapides tuent Amethrax avant le deuxième, vers 1:34.", "The cycle lasts one minute. Fast raids kill Amethrax before the second one, at about 1:34.")},

 {"id": "tangleclaw", "name": "Elder Tangleclaw", "shot": "1313500.jpg", "lay": "mixed",
  "plan": ("Tout se joue sur les totems. *Dès qu'un totem apparaît, tous les DPS le cassent*, puis reviennent au boss. À 30 % de sa vie, il pose tous les totems à la fois.",
           "It is all about the totems. *As soon as one appears, every damage dealer breaks it*, then returns to the boss. At 30% health he drops all the totems at once."),
  "mechs": [
   (1298801, 1298801, "Il pose deux totems à environ 8 m de lui, tirés parmi quatre : feu, terre, vent, eau. Dans nos victoires, ceux de feu et de terre tombent les premiers, en 10 secondes environ.",
    "He places two totems about 8 yards away, out of four kinds: fire, earth, wind, water. In our kills fire and earth die first, in about 10 seconds."),
   (1298920, ("totem de feu", "fire totem"), "Le totem frappe *tout le raid* pour environ 550 points de dégâts, encore et encore. C'est le premier à détruire.",
    "The totem hits *the whole raid* for about 550 damage, again and again. Break this one first."),
   (1299020, ("totem de terre", "earth totem"), "Quatre élémentaires sortent d'un coup, puis un de plus toutes les 5 secondes. Casse le totem, puis finis les élémentaires avec tes dégâts de zone.",
    "Four rumblers come out at once, then one more every 5 seconds. Break the totem, then finish the rumblers with area damage."),
   (1301177, ("totem d'eau", "water totem"), "Un joueur est enfermé dans une bulle et perd environ 500 points de vie toutes les 1,5 seconde. *Casse la bulle* : elle tient 4 secondes en général.",
    "A player is trapped in a bubble and loses about 500 health every 1.5 seconds. *Break the bubble*: it usually lasts 4 seconds."),
   (1298962, ("totem de vent", "wind totem"), "Chaque coup du boss accélère les suivants de 10 %. Détruire le totem remet le compteur à zéro. Le tank peut tenir un peu : c'est le moins pressé des quatre.",
    "Each hit from the boss speeds up the next ones by 10%. Breaking the totem resets it. The tank can hold for a while: it is the least urgent of the four."),
   (1302131, 1302131, "3 secondes d'incantation, puis un éclair d'environ 1 700 points de dégâts qui rebondit jusqu'à cinq joueurs proches. Distants et soigneurs restent écartés.",
    "A 3-second cast, then lightning for about 1,700 that jumps between up to five nearby players. Ranged and healers stay spread out."),
   (1302496, ("à 30 % de sa vie", "at 30% health"), "Il pose tous les totems qui manquent et soigne ceux qui restent. *Garde tes gros temps de recharge pour ce moment*, et commence par le feu.",
    "He drops every missing totem and heals the ones still standing. *Save your big cooldowns for this*, and start with fire.")],
  "fact": ("30 %", "de vie : le seuil des quatre totems, le même dans nos 12 victoires.", "health: the threshold for the four totems, the same in all 12 of our kills.", "30%"),
  "tip": ("Ne laisse aucun totem debout en approchant de 30 % : {1302496} leur rend toute leur vie.", "Leave no totem standing as you get close to 30%: {1302496} gives them all their health back.")},

 {"id": "well", "name": "Well of Sorrow", "shot": "1313501.png", "lay": "spread",
  "plan": ("Le puits ne bouge pas. Trois joueurs à la fois reçoivent une énergie qui les rend plus forts *et les ronge un peu plus toutes les 3 secondes*. Tuez vite les larmes : c'est près d'elles qu'on s'en débarrasse.",
           "The well does not move. Three players at a time receive an energy that makes them stronger *and eats at them a little more every 3 seconds*. Kill the tears quickly: they are how you get rid of it."),
  "mechs": [
   (1311134, 1311134, "Tes sorts ne coûtent plus rien et tu attaques plus vite. En échange, tu perds 28 points de vie toutes les 3 secondes, puis 56, puis 84… Environ 280 après 30 secondes, 840 après une minute et demie. *Il ne se dissipe pas.*",
    "Your abilities cost nothing and you attack faster. In exchange you lose 28 health every 3 seconds, then 56, then 84… About 280 after 30 seconds, 840 after a minute and a half. *It cannot be dispelled.*"),
   (1311670, ("larmes à 0:31, 1:12 et 1:52", "tears at 0:31, 1:12 and 1:52"), "Trois larmes corrompues sortent du puits. Quand l'une d'elles meurt, l'énergie quitte les joueurs qui sont tout près. *Va te placer à côté d'elle si tes charges font trop mal.*",
    "Three corrupted tears come out of the well. When one dies, the energy leaves the players standing right next to it. *Go and stand by it if your stacks hurt too much.*"),
   (1293569, 1293569, "2 secondes d'incantation, puis environ 1 250 points de dégâts sur tout le monde. Remontez d'abord la vie de ceux qui portent l'énergie.",
    "A 2-second cast, then about 1,250 damage on everyone. Top up the players carrying the energy first."),
   (1293599, 1293599, "Environ 2 700 points de dégâts sur le tank. Il doit rester au contact : le puits ne le suivra pas.",
    "About 2,700 damage on the tank. They must stay in melee range: the well will not follow them.")],
  "fact": ("8", "joueurs sur 10 portent l'énergie après 1 min 15. Plus le combat dure, plus les soins manquent.", "players out of 10 carry the energy after 1 min 15. The longer the fight, the thinner the healing."),
  "tip": ("Ne te débarrasse pas trop tôt de l'énergie : pendant les 30 premières secondes elle coûte peu, et tes sorts sont gratuits.", "Do not get rid of the energy too early: it costs little during the first 30 seconds, and your spells are free.")},

 {"id": "ravus", "name": "Ravus and Darlissa", "shot": "1313502.jpg", "lay": "spread",
  "plan": ("Les deux amants partagent la même barre de vie. *Tenez-les loin l'un de l'autre*, un tank chacun : trop proches, ils frappent 50 % plus vite jusqu'à la fin.",
           "The two lovers share one health bar. *Keep them far apart*, with one tank each: too close, they attack 50% faster until the end."),
  "mechs": [
   (1309016, ("s'ils sont côte à côte", "if they stand side by side"), "Ravus et Darlissa s'enragent d'amour dès qu'ils se touchent. Sept raids sur douze l'acceptent pour frapper les deux à la fois : plus rapide, mais *12 morts en 7 victoires, contre aucune en 5* pour les raids qui les séparent.",
    "Ravus and Darlissa go love crazed as soon as they touch. Seven raids out of twelve accept it to hit both at once: faster, but *12 deaths in 7 kills, against none in 5* for the raids that keep them apart."),
   (1292376, 1292376, "Deux joueurs sont attirés malgré eux, l'un vers Ravus, l'autre vers Darlissa, pendant 9 secondes environ. Tu marches sans pouvoir choisir ta direction : *reste loin des flaques avant qu'il arrive*, et les soigneurs te suivent.",
    "Two players are drawn against their will, one towards Ravus, one towards Darlissa, for about 9 seconds. You walk without choosing where: *stay away from pools before it comes*, and healers watch you."),
   (1292397, 1292397, "Deux joueurs explosent au bout de 6 secondes : environ 1 800 points de dégâts à *15 m*. Cours au bord de la salle. La flaque laissée derrière toi inflige environ 650 points de dégâts par seconde.",
    "Two players explode after 6 seconds: about 1,800 damage within *15 yards*. Run to the edge of the room. The pool you leave behind deals about 650 damage per second."),
   (1293180, 1293180, "Environ 950 points de dégâts à 30 m autour de chacun d'eux. C'est la première source de dégâts du combat. À plus de 30 m, un distant n'en prend pas.",
    "About 950 damage within 30 yards of each of them. It is the biggest source of damage in the fight. Beyond 30 yards, a ranged player takes none."),
   (1292465, 1292465, "Environ 2 500 points de dégâts sur le tank, après 2 secondes d'incantation. Avec un seul tank pour les deux, les coups s'additionnent.",
    "About 2,500 damage on the tank after a 2-second cast. With one tank on both, the hits add up.")],
  "fact": ("0 / 12", "morts quand ils sont séparés (5 victoires), quand ils sont ensemble (7 victoires).", "deaths with the lovers apart (5 kills), and with the lovers together (7 kills)."),
  "tip": ("Séparés, les raids les gardent à une distance de 35 à 60 m, et le combat dure environ 2 min 14 au lieu de 1 min 26.", "Raids that split them keep 35 to 60 yards between them, and the fight lasts about 2 min 14 instead of 1 min 26.")},

 {"id": "dellynar", "name": "Del'lynar Songwood", "shot": "1313503.jpg", "lay": "move",
  "plan": ("Le combat tient en une règle : *trois joueurs doivent se mettre sur le trajet de l'orbe*, à chaque fois. Des images d'arcane rendent le reste de la salle dangereux.",
           "One rule decides the fight: *three players must stand in the path of the orb*, every time. Arcane images make the rest of the room dangerous."),
  "mechs": [
   (1295752, 1295752, "L'orbe part du boss avec 4 charges et vole vers le tank. Chaque joueur traversé en retire une et prend environ 930 points de dégâts. À l'arrivée, elle frappe tout le raid *selon les charges restantes* : 1 340 si trois joueurs l'ont prise, 2 680 avec deux, 4 020 avec un seul.",
    "The orb leaves the boss with 4 charges and flies to the tank. Each player it passes through removes one and takes about 930 damage. On arrival it hits the whole raid *for each charge left*: 1,340 if three players took it, 2,680 with two, 4,020 with only one."),
   (1298674, ("30 s après l'orbe", "for 30 s after the orb"), "Ceux qui ont touché l'orbe subissent *+500 % de dégâts* de la suivante, qui arrive environ 20 secondes plus tard. Formez deux équipes de trois et alternez.",
    "Players who touched the orb take *+500% damage* from the next one, which comes about 20 seconds later. Make two teams of three and take turns."),
   (1296873, 1296873, "Une rune blesse les voisins d'un joueur à 5 m, pendant 12 secondes : environ 400 points de dégâts par coup. Il sort du groupe.",
    "A rune hurts everyone within 5 yards of a player for 12 seconds: about 400 damage per hit. They leave the group."),
   (1296945, 1296945, "Del'lynar et ses quatre images traversent la salle en ligne et frappent à *10 m* : environ 3 200 points de dégâts. Puis des flaques brûlent 6 secondes, environ 660 par demi-seconde. *Passe derrière eux dès que la ligne est passée*, sans marcher dans les flaques.",
    "Del'lynar and his four images cross the room in a line and hit within *10 yards*: about 3,200 damage. Pools then burn for 6 seconds, about 660 every half second. *Get behind the line once it has passed*, without stepping in the pools."),
   (1295641, ("en continu, près des images", "all fight long, near the images"), "Chaque image frappe à 8 m autour d'elle, environ 1 250 points de dégâts toutes les 2 secondes. Garde le combat loin des images.",
    "Each image hits within 8 yards, about 1,250 damage every 2 seconds. Keep the fight away from the images."),
   (1297966, ("à 10 % de sa vie", "at 10% health"), "Il fige tout le monde pendant 12 secondes, ouvre un portail et s'en va : *le combat est gagné*. Il lui reste alors environ 8 % de vie.",
    "He freezes everyone for 12 seconds, opens a portal and leaves: *the fight is won*. He still has about 8% health at that point.")],
  "fact": ("3", "joueurs sur le trajet de l'orbe : réussi 42 fois sur 47 dans nos victoires.", "players in the path of the orb: done 42 times out of 47 in our kills."),
  "tip": ("Le tank recule dès le début de l'incantation de l'orbe : plus le trajet est long, plus il est facile de s'y placer.", "The tank backs away as soon as the orb is being cast: the longer the path, the easier it is to stand in it.")},

 {"id": "sonya", "name": "Sonya Darkhallow", "shot": "1313504.jpg", "lay": "mixed",
  "plan": ("Trois passages dans l'ombre, à 75, 50 et 25 % de sa vie, puis un avatar à tuer. Entre les deux, des statues te regardent : *ne reste jamais entre une statue et sa cible*.",
           "Three trips into the shadows, at 75, 50 and 25% health, then an avatar to kill. In between, statues stare at you: *never stand between a statue and its target*."),
  "mechs": [
   (1292989, ("à 75, 50 et 25 % de sa vie", "at 75, 50 and 25% health"), "Sonya disparaît et l'ombre ronge tout le raid : environ 140 points de dégâts par seconde pendant 22 secondes. Soins de zone et sur la durée tout du long.",
    "Sonya vanishes and the shadows eat at the whole raid: about 140 damage per second for 22 seconds. Area heals and heals over time throughout."),
   (1305053, 1305053, "Pendant l'ombre, elle surgit trois fois, toutes les 6 secondes, là où se trouve un joueur. Tu as *3 secondes pour quitter l'endroit* : environ 3 500 points de dégâts, puis une flaque d'ombre reste au sol.",
    "During the shadows she appears three times, 6 seconds apart, where a player stands. You have *3 seconds to leave the spot*: about 3,500 damage, then a pool of shadow stays on the ground."),
   (1308915, 1308915, "Une statue fixe un joueur du regard pendant 15 secondes, deux statues à partir du deuxième passage. Le rayon fait environ 1 700 points de dégâts *par seconde* à ceux qui sont sur sa ligne. Le joueur visé s'éloigne des autres, et personne ne passe devant lui.",
    "A statue stares at a player for 15 seconds, two statues from the second time on. The beam deals about 1,700 damage *per second* to those on its line. The target moves away from the others, and nobody crosses in front of them."),
   (1292387, 1292387, "Après un coup de pied qui repousse le tank, une dague lui retire *95 % de son armure* pendant 14 secondes. Technique défensive obligatoire, ou un second tank provoque.",
    "After a kick that knocks the tank back, a dagger removes *95% of their armor* for 14 seconds. Use a defensive ability, or have a second tank taunt."),
   (1292396, 1292396, "Elle se téléporte sur un distant ou un soigneur et lance ses couteaux autour d'elle : environ 1 250 points de dégâts, puis un saignement de 15 secondes. Si elle est sur toi, *éloigne-toi des autres*.",
    "She teleports to a ranged player or healer and throws knives all around: about 1,250 damage, then a 15-second bleed. If she lands on you, *move away from the others*."),
   (1295565, ("sous 20 % de sa vie", "below 20% health"), "Sonya ne perd plus de vie tant que l'avatar est debout : *tout le monde sur l'avatar*. Des esprits arrivent toutes les 10 secondes et tirent sur le joueur le plus proche, environ 420 points de dégâts à chaque fois.",
    "Sonya loses no more health while the avatar stands: *everyone on the avatar*. Spirits arrive every 10 seconds and shoot the closest player, about 420 damage each time."),
   (1292832, ("à la mort de l'avatar", "when the avatar dies"), "Sonya est étourdie 10 secondes et subit 15 % de dégâts en plus. C'est le moment de tout lancer pour finir le combat.",
    "Sonya is stunned for 10 seconds and takes 15% more damage. Use everything you have to end the fight.")],
  "fact": ("46 s", "pour tuer l'avatar en médiane. Deux des huit morts viennent des tirs de ses esprits.", "median time to kill the avatar. Two of the eight deaths come from the shots of its spirits."),
  "tip": ("Garde ton plus gros temps de recharge pour l'avatar plutôt que pour le début : c'est la seule vraie course du combat.", "Keep your biggest cooldown for the avatar rather than the opener: it is the only real race in the fight.")},

 {"id": "umbrinoth", "name": "Umbrinoth", "shot": "1313319.png", "lay": "mixed",
  "plan": ("Le combat le plus long du raid, environ 8 minutes. Il faut *se grouper pour partager son entaille*, puis s'écarter pour la pluie et les marques. De nouveaux démons arrivent à 80, 60, 40 et 20 % de sa vie.",
           "The longest fight in the raid, about 8 minutes. You need to *stack to share his slash*, then spread for the rain and the marks. New demons come at 80, 60, 40 and 20% health."),
  "mechs": [
   (1295903, 1295903, "8 435 points de dégâts *partagés entre tous ceux qui sont devant lui* : environ 1 130 chacun à huit joueurs. Un tank seul peut prendre plus de 10 000. Regroupez-vous devant lui pendant les 1,5 seconde d'incantation.",
    "8,435 damage *split between everyone in front of him*: about 1,130 each with eight players. A lone tank can take more than 10,000. Stack in front of him during the 1.5-second cast."),
   (1295704, 1296016, "Une *malédiction* tue sa cible au bout de 10 secondes. Druide ou mage la retire, mais elle explose alors : la cible *s'éloigne d'abord de tout le monde*. Nos raids la retirent en 2,5 secondes.",
    "A *curse* kills its target after 10 seconds. A druid or mage removes it, but it then explodes: the target *moves away from everyone first*. Our raids remove it in 2.5 seconds."),
   (1295767, 1296016, "En même temps, un autre joueur laisse des flammes à chaque pas. Il court le long du bord, puis prêtre ou paladin dissipe. *Un infernal tombe là où l'effet se termine* : jamais au milieu du raid.",
    "At the same time another player leaves flames at every step. They run along the edge, then a priest or paladin dispels. *An infernal lands where the effect ends*: never in the middle of the raid."),
   (1295719, 1295719, "Des zones de feu pendant 6 secondes : la moitié des dégâts du combat. *Sors tout de suite*, même au milieu d'une incantation.",
    "Areas of fire for 6 seconds: half of all the damage in the fight. *Leave at once*, even in the middle of a cast."),
   (1295984, ("à 80 % de sa vie", "at 80% health"), "Un portail envoie douze diablotins, en deux vagues de six. Coupe leur {1296425} : environ 2 100 points de dégâts à 10 m. Dégâts de zone dès qu'ils sont groupés.",
    "A portal sends twelve imps, in two waves of six. Interrupt their {1296425}: about 2,100 damage within 10 yards. Use area damage as soon as they are grouped."),
   (1296468, ("à 60 puis 40 % de sa vie", "at 60 then 40% health"), "Un gangregarde enragé à 60 %, puis quatre chasseurs corrompus à 40 %. Le tank les ramasse, le raid les tue *avant* de revenir au boss.",
    "One enraged felguard at 60%, then four felhunters at 40%. The tank picks them up, and the raid kills them *before* going back to the boss."),
   (1301741, ("à 20 % de sa vie", "at 20% health"), "Diablotins, gangregarde et chasseurs corrompus reviennent tous à la fois, et le boss attaque 15 % plus vite. À 15 %, {1295983} étourdit le raid 2 secondes. *Garde tes techniques d'attaque et ta potion pour cette fin.*",
    "Imps, felguard and felhunters all return at once, and the boss attacks 15% faster. At 15%, {1295983} stuns the raid for 2 seconds. *Keep damage cooldowns and potions for this ending.*"),
   (1289125, ("vers 8:30", "at about 8:30"), "Passé ce délai, il frappe deux fois et demie plus vite. Deux de nos raids sont allés jusque-là : ils ont gagné une dizaine de secondes plus tard, avec 19 morts à eux deux.",
    "Past that point he attacks two and a half times as fast. Two of our raids got that far: they won about ten seconds later, with 19 deaths between them.")],
  "fact": ("26", "morts en 12 victoires, dont 19 dans les deux combats les plus lents.", "deaths in 12 kills, 19 of them in the two slowest fights."),
  "tip": ("À sa mort, {1308537} explose à 15 m autour de lui. Recule dès qu'il tombe.", "When he dies, {1308537} explodes within 15 yards of him. Step back as he falls.")},
]

TX = {
"fr": {
 "title": "Barrow Deeps WoW Forever : stratégie des {n} boss",
 "desc": "Comment battre les {n} boss de Barrow Deeps dans WoW Forever : placement, dissipations, totems et phases de chaque combat, mesurés sur {k} victoires.",
 "h1": "Barrow Deeps : la stratégie de chaque boss",
 "kicker": "Guide de raid // 10 joueurs // {k} victoires analysées",
 "lede": "Où se placer, quoi casser, quoi dissiper, et à quelle seconde. Pour chaque boss, choisis une mécanique : le schéma la rejoue.",
 "legend": "Le schéma place 10 joueurs à des distances proches de celles relevées dans les combats. Le trait rouge montre où regarde le boss.",
 "faq": [
  ("Dans quel ordre faire les boss de Barrow Deeps ?", "Cinq boss sont accessibles tout de suite : Chillhowl, Khalith, Amethrax, Elder Tangleclaw et Well of Sorrow. Chacun donne un fragment de la broche qui ouvre la porte du fond. Derrière attendent Ravus et Darlissa, Del'lynar Songwood, Sonya Darkhallow, puis Umbrinoth."),
  ("Quel est le boss le plus dur de Barrow Deeps ?", "Umbrinoth, le dernier : {kd} morts par victoire dans nos combats, et environ 8 minutes à tenir."),
  ("Quel est le boss le plus facile ?", "Khalith the Dreadspinner n'a tué personne en 12 victoires. Amethrax, Elder Tangleclaw et Del'lynar Songwood n'ont fait qu'une mort chacun. Chillhowl est le plus rapide, environ 1 min 26."),
  ("Combien de tanks faut-il ?", "Un seul tank suffit dans la plupart de nos victoires. Un second est utile contre Ravus et Darlissa, pour les tenir séparés, et confortable contre Del'lynar et Sonya."),
  ("Quelles dissipations prévoir ?", "Un druide, un paladin ou un chaman pour le poison de Khalith. Contre Umbrinoth, un druide ou un mage pour la malédiction, et un prêtre ou un paladin pour la magie. Un druide et un paladin couvrent donc tout le raid.")],
},
"en": {
 "title": "Barrow Deeps WoW Forever: strategy for all {n} bosses",
 "desc": "How to beat the {n} Barrow Deeps bosses in WoW Forever: positioning, dispels, totems and the phases of each fight, measured on {k} real kills.",
 "h1": "Barrow Deeps: a strategy for every boss",
 "kicker": "Raid guide // 10 players // {k} kills analyzed",
 "lede": "Where to stand, what to break, what to dispel, and at which second. For each boss, pick a mechanic and the diagram replays it.",
 "legend": "The diagram places 10 players at distances close to those measured in the fights. The red pointer shows where the boss is facing.",
 "faq": [
  ("What is the boss order in Barrow Deeps?", "Five bosses are open right away: Chillhowl, Khalith, Amethrax, Elder Tangleclaw and Well of Sorrow. Each gives a fragment of the brooch that opens the door at the back. Behind it wait Ravus and Darlissa, Del'lynar Songwood, Sonya Darkhallow, then Umbrinoth."),
  ("What is the hardest boss in Barrow Deeps?", "Umbrinoth, the last one: {kd} deaths per kill in our fights, and about 8 minutes to survive."),
  ("What is the easiest boss?", "Khalith the Dreadspinner killed nobody in 12 kills. Amethrax, Elder Tangleclaw and Del'lynar Songwood only caused one death each. Chillhowl is the fastest, about 1 min 26."),
  ("How many tanks do you need?", "One tank is enough in most of our kills. A second one helps against Ravus and Darlissa, to keep them apart, and makes Del'lynar and Sonya more comfortable."),
  ("Which dispels should you bring?", "A druid, paladin or shaman for Khalith's poison. Against Umbrinoth, a druid or mage for the curse, and a priest or paladin for the magic. One druid and one paladin therefore cover the whole raid.")],
},
}
