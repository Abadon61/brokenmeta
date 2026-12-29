"""Hyjal Summit strategy page (/wow-forever/raids/hyjal-summit/guide/), 2026-12-28.

Figures: data/wow_raids/hyjal_strats.json, medians of 12 kills per boss read through the official Warcraft Logs API on 2026-12-28
(4 fastest, 8 spread over the ranking). No player data in it. Spell texts: Wowhead (Forever), same day.
Markup in texts: *bold*, {1250494} = spell name with the Wowhead tooltip, {1250494~text} = same link with our own words.
A mechanic: (spell id, spell id whose casts are shown, or None, or a (FR, EN) label, FR, EN). Its animated diagram is in wow_hyjal_scenes.py.
Deaths: a log death without a killing spell is not one (hunters' Feign Death; a priest's Spirit of Redemption ending 15 s after the real death). Recounted 2026-12-29.
"""
import json
import re
from pathlib import Path
from markupsafe import Markup, escape
from wow_hyjal_scenes import scene as get_scene

PATH = "/wow-forever/raids/hyjal-summit/guide/"
DATE = "2026-12-28"
RAID = "hyjal-summit"
SIZE = 20
HERO = "1300026.jpg"
SRC = "https://www.wowhead.com/forever/guide/raids/hyjal-summit-overview"
_D = json.loads((Path(__file__).resolve().parent.parent / "data" / "wow_raids" / "hyjal_strats.json").read_text(encoding="utf-8"))
SPELLS = _D["spells"]
STATS = _D["bosses"]


# placement label: key -> (FR, EN)
LAY = {"stack": ("Groupé", "Stacked"), "spread": ("Écarté", "Spread out"), "mixed": ("Groupé puis écarté", "Stacked, then spread"), "move": ("En mouvement", "On the move")}

BOSSES = [
 {"id": "bandalar", "name": "Bandalar", "shot": "1312451.jpg", "lay": "mixed",
  "plan": ("Un tank tient Bandalar de dos au raid, l'autre ramasse les tréants. Le seul vrai danger arrive à 0:49 : les racines, puis l'explosion. *Écartez-vous avant*, car une fois enraciné tu ne bouges plus.",
           "One tank keeps Bandalar facing away from the raid, the other picks up the treants. The one real danger comes at 0:49: the roots, then the explosion. *Spread out before it*, because once rooted you cannot move."),
  "mechs": [
   (1250494, 1250494, "Un coup en cône d'une seconde d'incantation, autour de 3 900 points de dégâts. Le tank garde le boss *tourné vers l'extérieur*, tout le monde reste derrière.",
    "A cone with a one-second cast, for about 3,900 damage. The tank keeps the boss *facing outwards* and everybody else stays behind it."),
   (1250350, 1250316, "Une dizaine de tréants arrivent en flot continu pendant 10 secondes. Le second tank se place sur leur passage et les amène *sur le boss* : les dégâts de zone font le reste.",
    "About ten treants stream in for 10 seconds. The off-tank stands in their path and drags them *onto the boss*, where area damage finishes them."),
   (1250381, 1250381, "Tout le raid est enraciné jusqu'à 9 secondes. Paladins et prêtres libèrent en priorité le joueur visé par {1250387}.",
    "The raid is rooted for up to 9 seconds. Paladins and priests free the player targeted by {1250387} first."),
   (1250387, 1250387, "Le joueur visé explose après 5 secondes et touche tous ceux qui sont à moins de *10 m*. Dans un raid resté groupé, l'explosion a touché jusqu'à 16 joueurs.",
    "The marked player explodes after 5 seconds and hits everyone within *10 yards*. In a raid that stayed stacked, one explosion hit 16 players.")],
  "fact": ("16", "joueurs touchés d'un coup par l'explosion, faute de s'être écartés avant les racines.", "players hit at once by the explosion, because nobody spread out before the roots."),
  "tip": ("Ses {1330887~épines} renvoient environ 70 points de dégâts à chaque coup de mêlée : garde un soin de zone sur la mêlée.",
          "Its {1330887~thorns} send about 70 damage back on every melee hit: keep an area heal on the melee group.")},

 {"id": "gloomlurker", "name": "Old Gloomlurker", "shot": "1312459.jpg", "lay": "stack",
  "plan": ("Combat statique : *tout le raid derrière lui, soigné en bloc*. Dans les victoires les plus rapides, le boss ne bouge pas et personne ne touche aux horreurs qu'il invoque.",
           "A static fight: *the whole raid behind him, healed as one block*. In the fastest kills the boss never moves and nobody touches the horrors he summons."),
  "mechs": [
   (1271848, 1271848, "Un cri qui touche tout le monde à moins de 30 m, environ 950 points de dégâts. Impossible à éviter : prépare un soin de groupe juste après.",
    "A wail that hits everyone within 30 yards for about 950 damage. It cannot be avoided: have a group heal ready right after."),
   (1315307, 1315307, "Une horreur apparaît au hasard dans la salle et inflige environ 300 points de dégâts à tout le raid toutes les 2 à 3 secondes. Sa brume soigne le boss s'il est à côté : *éloigne-le si elle apparaît près de lui*.",
    "A horror appears at random in the room and deals about 300 damage to the whole raid every 2 to 3 seconds. Its fog heals the boss when he is next to it: *drag him away if it spawns close*."),
   (1306438, 1306438, "Le tank est repoussé et *perd toute sa menace*. Il joue dos à un mur, reprend le boss aussitôt avec une provocation, et les DPS lèvent le pied une seconde.",
    "The tank is knocked back and *loses all threat*. Tank with your back to a wall, taunt straight away, and damage dealers ease off for a second.")],
  "fact": ("0", "soin du boss relevé dans nos 12 victoires : ne pas le laisser près de la brume suffit.", "boss healing recorded in our 12 kills: keeping him away from the fog is enough."),
  "tip": None},

 {"id": "gharalis", "name": "Gharalis the Abyssal", "shot": None, "lay": "spread",
  "plan": ("Un combat en deux temps. Gharalis tombe, puis *Kathris sort de son corps* avec toute sa vie : il faut la descendre à environ 40 %. Elle s'enfuit alors dans sa salle, où tu la retrouveras à ce même niveau de vie.",
           "A fight in two parts. Gharalis falls, then *Kathris comes out of his body* at full health: bring her down to about 40%. She then flees to her own room, where you will find her at that same health."),
  "mechs": [
   (1263726, 1263726, "Il crache de l'acide sur plusieurs joueurs. Le crachat est bref, mais la flaque continue de brûler : *sors-en tout de suite*, sans la poser au milieu des autres.",
    "He spits acid at several players. The spit itself is short, but the puddle keeps burning: *leave it at once*, and do not drop it on the others."),
   (1298627, 1298627, "Tu es ralenti de 30 % et tu empoisonnes tes voisins. L'effet *se lave dans l'eau, au bord de la salle* : vas-y sans traverser le groupe.",
    "You are slowed by 30% and poison the players next to you. The effect *washes off in the water around the room*: go there without crossing the group."),
   (1263129, 1263129, "Une grosse morsure, puis un saignement de 20 secondes sur le tank. C'est lui que les soigneurs surveillent.",
    "A big bite followed by a 20-second bleed on the tank. He is the one healers should watch."),
   (1263086, 1263086, "Dégâts sur tout le raid, puis un saignement d'environ 30 secondes sur chacun. Les soins sur la durée sont faits pour ça.",
    "Raid-wide damage, then a bleed of about 30 seconds on everyone. Heals over time are made for this.")],
  "fact": ("4 / 12", "victoires où Kathris a repris le corps de Gharalis : il revient alors et subit {1287664~20 % de dégâts en plus}.", "kills in which Kathris took Gharalis's body back: he returns and takes {1287664~20% more damage}."),
  "tip": ("Garde tes temps de recharge pour l'arrivée de Kathris : à la fin, elle étourdit tout le raid pendant 8 secondes ({1287735}) et disparaît. Ce n'est pas un échec, le combat est gagné.",
          "Keep cooldowns for Kathris. At the end she stuns the whole raid for 8 seconds ({1287735}) and vanishes. That is not a wipe, the fight is won.")},

 {"id": "kathris", "name": "Kathris the Haunted", "shot": "1312461.png", "lay": "spread",
  "plan": ("Le combat le plus meurtrier de notre échantillon. Elle commence à *40 % de vie*. Tout se joue sur les âmes : *tue-les avant qu'elles ne l'atteignent*, et coupe son cri.",
           "The deadliest fight in our sample. She starts at *40% health*. It is all about the souls: *kill them before they reach her*, and interrupt her shriek."),
  "mechs": [
   (1270498, 1270498, "Elle marque des joueurs : 5 secondes plus tard, {1269555~une âme sort de chacun d'eux} et marche vers elle. Chaque âme qui arrive inflige 625 points de dégâts par seconde *à tout le raid* pendant 5 secondes. Ralentis-les et tue-les loin du boss.",
    "She marks players: 5 seconds later {1269555~a soul leaves each of them} and walks towards her. Each one that arrives deals 625 damage per second *to the whole raid* for 5 seconds. Slow them and kill them far from the boss."),
   (1269546, None, "Le premier part à 9 secondes. *À interrompre* : il a été coupé dans 10 victoires sur 12. Raté, il touche tout le raid pour environ 2 800 points de dégâts et bloque les sorts 6 secondes.",
    "The first comes at 9 seconds. *Interrupt it*: 10 of 12 raids did. If it goes through, it hits the raid for about 2,800 damage and locks spells for 6 seconds."),
   (1289435, 1289435, "Une malédiction sur plusieurs joueurs. Druides et mages la retirent *immédiatement*.",
    "A curse on several players. Druids and mages remove it *immediately*."),
   (1269404, 1269404, "Un trait qui éclabousse autour du tank et double les dégâts du suivant pendant 15 secondes. Le tank reste seul devant elle.",
    "A bolt that splashes around the tank and doubles the next one for 15 seconds. The tank stands alone in front of her.")],
  "fact": ("22 / 37", "morts causées par les âmes arrivées jusqu'à elle.", "deaths caused by souls that reached her."),
  "tip": ("Reste à distance de la mêlée si tu n'as rien à y faire : son {1294620~aura de peur} a effrayé presque uniquement des joueurs au corps à corps.",
          "Stay out of melee range if you have no business there: her {1294620~aura of fear} caught almost only melee players.")},

 {"id": "decay", "name": "Ancient of Decay", "shot": "1312463.jpg", "lay": "mixed",
  "plan": ("Le plus simple des treize : *aucune mort en 12 victoires*. Boss tourné vers l'extérieur, raid derrière, et on sort des champignons quand ils poussent, vers 0:27 puis 1:19.",
           "The easiest of the thirteen: *no deaths in 12 kills*. Boss facing outwards, raid behind, and step out of the mushrooms when they grow, around 0:27 and 1:19."),
  "mechs": [
   (1258572, 1258572, "Un souffle devant lui, environ 2 800 points de dégâts, et *25 % de soins reçus en moins* pendant 30 secondes. Seul le tank doit le prendre.",
    "A breath in front of him for about 2,800 damage, and *25% less healing taken* for 30 seconds. Only the tank should take it."),
   (1315458, 1315458, "Pendant 8 secondes, des champignons poussent *sous les pieds des joueurs*, trois à la fois, et explosent 5 secondes plus tard. Personne ne les tue : le groupe se décale ensemble.",
    "For 8 seconds mushrooms grow *under players' feet*, three at a time, and burst 5 seconds later. Nobody kills them: the group moves over together."),
   (1258747, 1258747, "Trois joueurs sont infectés : 165 points de dégâts par seconde, jusqu'à 5 minutes. La dissipation laisse une zone de spores au sol et {1258753~20 % de dégâts de Nature en plus} : *sors du groupe avant de te faire dissiper*. Paladins, prêtres et chamans peuvent le faire.",
    "Three players are infected: 165 damage per second for up to 5 minutes. The dispel leaves an area of spores on the floor and {1258753~20% more Nature damage taken}: *leave the group before you are dispelled*. Paladins, priests and shamans can do it.")],
  "fact": ("20 / 138", "infections dissipées dans nos 12 victoires. Les autres joueurs l'ont gardée jusqu'au bout, sur un combat court.", "infections dispelled in our 12 kills. The other players kept it to the end, in a short fight."),
  "tip": None},

 {"id": "battalion", "name": "Time-Lost Battalion", "shot": None, "lay": "move",
  "plan": ("Trois champions entrent l'un après l'autre : *Vaelorian, Basaltus, puis Astraea*. Les 12 raids les ont tués dans cet ordre, à deux tanks, en ramassant les renforts vers 0:22, 1:23 et 2:22.",
           "Three champions walk in one after the other: *Vaelorian, Basaltus, then Astraea*. All 12 raids killed them in that order, with two tanks, picking up reinforcements around 0:22, 1:23 and 2:22."),
  "mechs": [
   (1290793, 1290793, "Vaelorian brûle le tank pendant 8 secondes, et *le tank laisse du feu derrière lui*. Il recule en ligne le long du bord, le raid reste du côté propre.",
    "Vaelorian burns the tank for 8 seconds, and *the tank leaves fire behind*. Back away in a line along the edge while the raid stays on the clean side."),
   (1290729, 1290729, "Un feu magique saute sur des joueurs au hasard et brûle leurs voisins. *À dissiper* : prêtres et paladins en ont retiré une centaine dans nos 12 victoires.",
    "Magic fire jumps on random players and burns whoever stands next to them. *Dispel it*: priests and paladins removed about a hundred in our 12 kills."),
   (1291107, 1291107, "Basaltus soulève tout le raid, environ 650 points de dégâts. Pas d'esquive possible : sois soigné avant les 4 secondes d'incantation.",
    "Basaltus throws the whole raid into the air for about 650 damage. There is no dodging it: be healed before the 4-second cast ends."),
   (1291080, 1291080, "Un rocher part en ligne droite et repousse ceux qu'il touche, environ 2 000 points de dégâts. *Décale-toi de côté*.",
    "A boulder rolls in a straight line and knocks back whoever it hits, for about 2,000 damage. *Step sideways*."),
   (1291146, 1291146, "Chaque coup d'Astraea ajoute une charge au tank. Quand elles éclatent, tout le raid prend *environ 600 points de dégâts par charge* : 2 800 relevés à quatre charges. À partir de deux, échangez les tanks ou préparez un gros soin de groupe.",
    "Each of Astraea's hits adds a stack to the tank. When they burst, the whole raid takes *about 600 damage per stack*: we measured 2,800 at four stacks. From two stacks on, swap tanks or have a big group heal ready.")],
  "fact": ("3", "vagues de renforts. Le second tank les amène sur le champion du moment, là où tombent déjà les dégâts de zone.", "waves of reinforcements. The off-tank brings them onto the current champion, where area damage is already falling."),
  "tip": ("La {1313152~malédiction de Basaltus} enracine le tank : un druide la retire. L'{1313330~Arcane Bloom} d'Astraea se dissipe aussi ; un petit ennemi peut naître à côté du joueur quand elle disparaît.",
          "{1313152~Basaltus's curse} roots the tank: a druid removes it. Astraea's {1313330~Arcane Bloom} can be dispelled too; a small enemy can appear next to the player when it ends.")},

 {"id": "sylvestris", "name": "Sylvestris Dusksong", "shot": "1312464.png", "lay": "spread",
  "plan": ("Sylvestris et sa monture Stormwraith *partagent la même vie*. Tape celle des deux qui n'est pas protégée : elle jusqu'à 78 %, la monture jusqu'à 58 %, puis les deux ensemble.",
           "Sylvestris and her companion Stormwraith *share the same health*. Hit whichever is not protected: her down to 78%, the companion down to 58%, then both together."),
  "mechs": [
   (1272606, 1272606, "Des flèches tombent sur la position d'un joueur, 1 200 à 1 700 points de dégâts par seconde. C'est la première cause de mort : *bouge dès que la zone apparaît*.",
    "Arrows rain on a player's position for 1,200 to 1,700 damage per second. It is the top killer: *move as soon as the area appears*."),
   (1272771, 1272771, "Quatre secondes d'incantation, puis un tir de 7 800 points de dégâts avant armure sur le tank. *Garde une technique défensive* et un gros soin pour la fin de la barre.",
    "A four-second cast, then a shot on the tank for 7,800 damage before armor. *Keep a defensive ability* and a big heal for the end of the bar."),
   (1272962, 1272959, "Stormwraith bondit sur un joueur : environ 2 000 points de dégâts et un ralentissement à *10 m autour*. Les distants gardent leurs distances entre eux.",
    "Stormwraith leaps at a player: about 2,000 damage and a slow *within 10 yards*. Ranged players keep their distance from each other."),
   (1272973, 1272973, "Une malédiction qui fait *près de 9 000 points de dégâts au bout de 15 secondes*. Druides et mages la retirent : une seule est allée au bout sur plus de 200 posées.",
    "A curse that deals *about 9,000 damage after 15 seconds*. Druids and mages remove it: one went off out of more than 200 applied.")],
  "fact": ("99 %", "de dégâts en moins sur la cible protégée par {1272794}. Change de cible dès que le bouclier apparaît.", "less damage on the target protected by {1272794}. Switch as soon as the shield goes up."),
  "tip": ("{1272758} rebondit entre joueurs proches : écarte-toi, même en mêlée quand c'est possible.",
          "{1272758} bounces between nearby players: spread out, even in melee when you can.")},

 {"id": "anara", "name": "Anara Chillwind", "shot": "1312450.png", "lay": "move",
  "plan": ("Tout suit l'horloge. Jusqu'à 1:03, des étoiles à poser au bord de la salle ; puis un bouclier de 12 secondes ; à partir de 1:15, la version ombre, *avec des vides qui tuent au contact*. Les raids rapides gagnent avant.",
           "Everything runs on a clock. Until 1:03, stars to drop at the edge of the room; then a 12-second shield; from 1:15 the shadow version, *with voids that kill on touch*. Fast raids win before that."),
  "mechs": [
   (1271351, 1271351, "Trois joueurs marqués. Quand la marque disparaît, elle laisse une étoile qui blesse et ralentit. *Cours au bord, puis fais-toi dissiper* par un paladin ou un prêtre.",
    "Three players are marked. When the mark ends it leaves a star that hurts and slows. *Run to the edge, then get dispelled* by a paladin or a priest."),
   (1270650, 1270650, "Un feu magique sur le tank, qui explose en disparaissant à *10 m autour*. La mêlée s'écarte ou le tank sort avant la dissipation.",
    "Magic fire on the tank that explodes when it ends, *10 yards around*. Melee step away, or the tank moves out before the dispel."),
   (1286114, 1286114, "Des étoiles tombent sur des positions au hasard, avec 3 m de rayon. Reste à plus de 3 m de ton voisin et ne t'arrête pas longtemps.",
    "Stars fall on random positions with a 3-yard radius. Stay more than 3 yards from your neighbor and keep moving."),
   (1271352, 1271352, "À partir de 1:22, la marque laisse un *vide* : il attire à 20 m, et le toucher tue. Pose-le loin de tout le monde et repars aussitôt.",
    "From 1:22 the mark leaves a *void*: it pulls within 20 yards and touching it kills. Drop it far from everyone and leave straight away.")],
  "fact": ("1:15", "le début de la phase d'ombre. Les raids qui gagnent avant ne voient jamais les vides.", "when the shadow phase starts. Raids that win before it never see the voids."),
  "tip": ("{1271632~Son bouclier} consomme sa mana à la place de sa vie. Il tombe à 1:15 dans les victoires qui durent, quelle que soit sa vie.",
          "{1271632~Her shield} burns mana instead of health. In longer kills it drops at 1:15, whatever her health.")},

 {"id": "minderel", "name": "Elder Minderel", "shot": "1312462.jpg", "lay": "move",
  "plan": ("D'abord ses gardes, ensuite lui. Tue *Huntress Sylandris, puis Huntress Aelandra* (11 raids sur 12), regroupe les petits ennemis avec deux tanks, et garde tes temps de recharge pour les 10 secondes où Minderel est gelé.",
           "His guards first, then him. Kill *Huntress Sylandris, then Huntress Aelandra* (11 raids out of 12), gather the small enemies with two tanks, and keep your cooldowns for the 10 seconds when Minderel is frozen."),
  "mechs": [
   (1306794, 1306794, "Chaque chasseresse s'enrage une fois : 5 secondes d'incantation, puis environ 2 700 points de dégâts à *12 m autour d'elle*. La mêlée recule avant la fin de la barre.",
    "Each huntress rages once: a 5-second cast, then about 2,700 damage *within 12 yards*. Melee back away before the bar ends."),
   (1307848, None, "Les renforts gagnent 15 % de dégâts physiques et arcaniques quand un allié les renforce. Deux tanks les tiennent *groupés sur la cible principale*.",
    "Reinforcements gain 15% physical and Arcane damage when an ally empowers them. Two tanks hold them *stacked on the main target*."),
   (1293889, 1293889, "Minderel est *gelé 10 secondes et subit 25 % de dégâts de Feu en plus*, environ toutes les 41 secondes. C'est ta fenêtre de dégâts.",
    "Minderel is *frozen for 10 seconds and takes 25% more Fire damage*, about every 41 seconds. This is your damage window."),
   (1289916, 1289916, "Un cyclone part puis revient. Touché, tu es *étourdi 6 secondes avec 75 % de soins en moins*. Décale-toi à l'aller comme au retour.",
    "A cyclone goes out, then comes back. If it hits you, you are *stunned for 6 seconds with 75% less healing*. Dodge it both ways.")],
  "fact": ("41 s", "entre deux gels de Minderel. Une fenêtre à annoncer en vocal.", "between two freezes. A window worth calling out on voice."),
  "tip": ("{1286043} pose un poison, une malédiction et une maladie : partagez-vous les dissipations avant de commencer.",
          "{1286043} applies a poison, a curse and a disease: share out the dispels before the pull.")},

 {"id": "stillwind", "name": "Tracker Stillwind", "shot": "1312467.png", "lay": "spread",
  "plan": ("Il change d'arme à heure fixe : *acier jusqu'à 0:46, givre jusqu'à 1:32, puis feu*. Il s'enrage vers 13 % de vie. Dans les victoires rapides, le feu et l'enrage arrivent ensemble : garde de quoi finir.",
           "He changes weapons on a clock: *steel until 0:46, frost until 1:32, then fire*. He enrages at about 13% health. In fast kills fire and enrage come together: keep something for the finish."),
  "mechs": [
   (1293958, 1293958, "Une salve en cône pendant 4 secondes, vers un joueur. *Sors du cône par le côté*, ne recule pas dedans.",
    "A cone volley for 4 seconds, aimed at a player. *Leave the cone sideways*, do not back up inside it."),
   (1287976, 1287976, "Une flèche barbelée qui saigne pendant 15 secondes. Les joueurs touchés sont la priorité des soigneurs, surtout pendant la phase de feu.",
    "A barbed arrow that bleeds for 15 seconds. Players hit are the healers' priority, above all in the fire phase."),
   (1288850, 1288850, "Des pièges posés *sous les pieds des joueurs* s'arment après 3 secondes, puis *étourdissent 6 secondes* à 3 m autour. Ils restent en place : retiens où ils sont, surtout quand le vent pousse.",
    "Traps laid *under players' feet* arm after 3 seconds, then *stun for 6 seconds* within 3 yards. They stay there: remember where they are, above all when the wind pushes."),
   (1294269, 1294270, "Après 1:32, ses coups brûlent pour environ 2 900 points de dégâts et *éclaboussent à moins de 5 m du tank*, jusqu'à 10 joueurs d'un coup. C'est la première cause de mort : la mêlée passe derrière, le tank garde une technique défensive.",
    "After 1:32 his hits burn for about 2,900 damage and *splash within 5 yards of the tank*, up to 10 players at once. It is the top killer: melee stand behind him and the tank keeps a defensive ability.")],
  "fact": ("6 / 15", "morts sous ses coups de feu, toutes après 1:32.", "deaths to his fire hits, all after 1:32."),
  "tip": ("{1288908} retire 75 % de l'armure du tank pendant 15 secondes. S'il y a deux tanks, c'est le moment d'échanger.",
          "{1288908} strips 75% of the tank's armor for 15 seconds. With two tanks, this is when you swap.")},

 {"id": "council", "name": "Council of Thorns", "shot": None, "lay": "stack",
  "plan": ("Quatre druides, *une seule barre de vie*. Pas d'ordre de mort : rassemble-les au même endroit et tape en zone. La seule urgence est la Tranquillité de Mave, à interrompre.",
           "Four druids, *one health bar*. There is no kill order: gather them on one spot and use area damage. The one emergency is Mave's Tranquility, which must be interrupted."),
  "mechs": [
   (1280634, None, "Elle rend 18 000 points de vie toutes les 2 secondes aux quatre. *Coupe-la à chaque fois* : 77 interruptions dans nos 12 victoires.",
    "It heals all four for 18,000 every 2 seconds. *Interrupt every single one*: 77 interrupts in our 12 kills."),
   (1289144, 1289137, "Baelin alterne : félin, saignements ; ours, *coups à plus de 3 500 points de dégâts* toutes les 6 secondes. Les techniques défensives du tank vont sur l'ours.",
    "Baelin alternates: cat form with bleeds, then bear form with *hits above 3,500 damage* every 6 seconds. Tank cooldowns go on the bear."),
   (1280472, 1280472, "Lady Starsong incante 3 secondes puis frappe sa cible pour environ 4 400 points de dégâts. Prépare un soin sur celui qu'elle regarde.",
    "Lady Starsong casts for 3 seconds, then hits her target for about 4,400 damage. Have a heal ready for whoever she faces."),
   (1289133, 1289133, "Un essaim sur plusieurs joueurs, environ 6 700 points de dégâts en 21 secondes. Druides, paladins et chamans le retirent.",
    "A swarm on several players, about 6,700 damage over 21 seconds. Druids, paladins and shamans remove it.")],
  "fact": ("8 / 12", "victoires où Elder Sendariel n'a pas attaqué une seule fois. Les journaux de combat ne disent pas pourquoi.", "kills in which Elder Sendariel never attacked once. The combat logs do not show why."),
  "tip": ("Quand Sendariel se bat, il ajoute des tréants et un {1289129~ouragan} à 0:33, puis toutes les 48 secondes. Sors le groupe de la zone et confie les tréants à un second tank.",
          "When Sendariel does fight, he adds treants and a {1289129~hurricane} at 0:33, then every 48 seconds. Move the group out and give the treants to an off-tank.")},

 {"id": "nythus", "name": "Nythus", "shot": "1312460.png", "lay": "stack",
  "plan": ("Nythus ne bouge pas. Le tank se place *seul* devant lui, tout le raid reste groupé un peu plus loin. Le moment clé arrive à 1:25 : il s'effondre et *subit le double de dégâts pendant 10 secondes*. Garde tous tes temps de recharge pour ce moment.",
           "Nythus never moves. The tank stands *alone* in front of him while the raid stays stacked a little further away. The key moment comes at 1:25: he collapses and *takes double damage for 10 seconds*. Keep every cooldown for it."),
  "mechs": [
   (1270648, 1270648, "Trente secondes après {1270643}, il tombe, étourdi. Potions, temps de recharge et exécutions partent *à cet instant*, pas avant.",
    "Thirty seconds after {1270643} he drops, stunned. Potions and cooldowns go *right then*, not earlier."),
   (1271000, 1334278, "Une ronce pousse *sous cinq joueurs* et les emprisonne ; leurs voisins sont étourdis 3 secondes. Chaque captif perd environ 1 200 points de vie toutes les 2 à 3 secondes : *tue les ronces avant de revenir sur le boss*. C'est ce qui tue le plus ici.",
    "Brambles grow *under five players* and trap them; their neighbors are stunned for 3 seconds. Each captive loses about 1,200 health every 2 to 3 seconds: *kill the brambles before going back to the boss*. This is the top killer here."),
   (1315237, 1315237, "Trois secondes d'incantation, environ 4 200 points de dégâts, puis *60 % de dégâts de Nature en plus* pendant 30 secondes. Comme il revient toutes les 18 secondes environ, deux tanks alternent. Les raids les plus rapides se contentent d'un seul.",
    "A three-second cast for about 4,200 damage, then *60% more Nature damage taken* for 30 seconds. It comes back about every 18 seconds, so two tanks take turns. The fastest raids make do with one."),
   (1270262, 1296416, "Un éclair sur un joueur à distance ou un soigneur, environ 1 700 points de dégâts, qui peut rebondir. Le raid prend en plus des dégâts *en continu* ({1270257}) : les soins de zone ne s'arrêtent jamais.",
    "A bolt on a ranged player or a healer for about 1,700 damage, which can jump to others. The raid also takes damage *all fight long* ({1270257}), so area healing never stops.")],
  "fact": ("x1,9", "les dégâts habituels du raid pendant ces 10 secondes, dans les 4 combats les plus rapides. Dans les 8 autres : x1,4.", "the raid's usual damage during those 10 seconds in the 4 fastest kills. In the other 8: x1.4."),
  "tip": ("De 0:55 à 1:25, {1270643~le Rêve instable} t'aide : tout le raid gagne 15 % de hâte et récupère sa mana dix fois plus vite. Les soigneurs peuvent dépenser sans compter.",
          "From 0:55 to 1:25, {1270643~Unstable Dream} helps you: the whole raid gains 15% haste and mana comes back ten times faster. Healers can spend freely.")},

 {"id": "wildking", "name": "The Wild King", "shot": "1312448.jpg", "lay": "mixed",
  "plan": ("Valdrus Blackthorne change de forme vers 0:24, 1:00 et 1:45, *dans un ordre différent à chaque combat* : apprends ce que fait chaque forme. Le reste dépend de sa vie : {1269045} vers 85 %, les esprits vers 65 %, et toutes les formes à la fois à partir de 43 %.",
           "Valdrus Blackthorne changes form around 0:24, 1:00 and 1:45, *in a different order every time*: learn what each form does. The rest depends on his health: {1269045} at about 85%, the spirits at about 65%, and every form at once from 43%."),
  "mechs": [
   (1327369, ("dès 65 % de sa vie, puis toutes les 8 s", "from 65% health, then every 8 s"), "Chaque esprit choisit un joueur et marche vers lui. La cible *s'éloigne du raid*, les DPS à distance tuent l'esprit. S'il touche sa cible, il explose pour environ 3 400 points de dégâts sur tous ceux qui l'entourent.",
    "Each spirit picks a player and walks towards them. The target *moves away from the raid* while ranged players kill the spirit. If it reaches its target, it explodes for about 3,400 damage on everyone around."),
   (1269624, ("forme d'araignée", "spider form"), "{1268815} : dix secondes après la transformation, un poison d'environ 900 points de dégâts à chaque coup. Druides, paladins et chamans le retirent *tout de suite*. Puis cinq joueurs sont enfermés dans un cocon : *casse les cocons* pour les libérer.",
    "{1268815}: ten seconds after the change, a poison for about 900 damage per tick. Druids, paladins and shamans remove it *at once*. Then five players are wrapped in a cocoon: *break the cocoons* to free them."),
   (1269877, ("forme de lézard", "thunder lizard form"), "{1268826} : il charge un joueur, frappe à *15 m* autour et étourdit 4 secondes. Un raid écarté n'y perd qu'une ou deux personnes. {1269904} tombe aussi sur le tank : personne à côté de lui.",
    "{1268826}: he charges a player, hits everyone within *15 yards* and stuns for 4 seconds. A spread raid only loses one or two people to it. {1269904} also strikes the tank, so nobody stands next to them."),
   (1269603, ("forme de corbeau", "dread raven form"), "{1268774} : il fait saigner le tank et *divise par deux les soins reçus* pendant 30 secondes, donc les tanks alternent. Quinze secondes après la transformation, {1269585} fait fuir plusieurs joueurs : paladins et prêtres dissipent la peur.",
    "{1268774}: he makes the tank bleed and *halves the healing they receive* for 30 seconds, so the tanks take turns. Fifteen seconds after the change, {1269585} makes several players flee: paladins and priests dispel the fear."),
   (1269150, ("vers 43 % de sa vie", "at about 43% health"), "Quinze secondes d'incantation, puis *toutes ses formes à la fois*. En plus, une flaque d'Assimilation apparaît toutes les 10 secondes : elle inflige environ 1 700 points de dégâts et *rend cette vie au boss*. Sors-en aussitôt.",
    "A fifteen-second cast, then *all his forms at once*. On top of that a pool of Assimilation appears every 10 seconds: it deals about 1,700 damage and *gives that health to the boss*. Leave it at once.")],
  "fact": ("13", "joueurs touchés par les pires explosions d'esprit. Désigne ceux qui s'en occupent avant de commencer.", "players hit by the worst spirit explosions. Name the players who handle them before the pull."),
  "tip": ("Une fois lancé, {1269045} inflige environ 120 points de dégâts toutes les 2 secondes à tout le raid, jusqu'à la fin. C'est l'effet qui achève le plus de joueurs.",
          "Once it starts, {1269045} deals about 120 damage every 2 seconds to the whole raid until the end. It is what finishes off the most players.")},
]

TX = {
"fr": {
 "title": "Hyjal Summit WoW Forever : stratégie des {n} boss",
 "desc": "Comment battre les {n} boss de Hyjal Summit dans WoW Forever : placement, sorts à couper, dissipations et rythme des combats, mesurés sur {k} victoires.",
 "h1": "Hyjal Summit : la stratégie de chaque boss", "crumb": "Stratégie",
 "kicker": "Guide de raid // 20 joueurs // {k} victoires analysées",
 "lede": "Où se placer, quoi couper, quoi dissiper, et à quelle seconde. Pour chaque boss, choisis une mécanique : le schéma la rejoue.",
 "back": "Butin et accès du raid", "loot": "Accéder au butin", "toc": "Boss", "pick": "Choisis ton boss", "u": "m",
 "play": "Lire", "pause": "Pause", "map": "Schéma du combat contre {b}, vu de dessus",
 "roles": [("tank", "Tanks"), ("melee", "Mêlée"), ("ranged", "Distants"), ("heal", "Soigneurs"), ("add", "Ennemis")],
 "types": [("magic", "Magie"), ("curse", "Malédiction"), ("poison", "Poison"), ("disease", "Maladie"), ("none", "Ne se dissipe pas")], "types_p": "La couleur du cadre autour de l'icône dit ce qu'il faut pour retirer l'effet. Le trait vert montre une dissipation.",
 "legend": "Le schéma place 20 joueurs à des distances proches de celles relevées dans les combats. Le trait rouge montre où regarde le boss.",
 "dur": "durée médiane", "deaths": "mort{s} par victoire", "tanks": "tank{s}", "lay": "placement",
 "first": "à {t}", "every": "à {t}, puis toutes les {e} s", "list": "à {l}", "and": " et ", "cont": "en continu",
 "tip": "Bon à savoir", "rank_h": "Quels boss tuent le plus ?", "rank_p": "Morts par victoire dans nos combats, tous rôles confondus. Les raids qui échouent n'y sont pas : la vraie difficulté est plus élevée.",
 "faq": [
  ("Dans quel ordre faire les boss de Hyjal Summit ?", "Bandalar d'abord, puis trois ailes dans l'ordre de ton choix : Old Gloomlurker, Gharalis et Kathris ; Ancient of Decay, Time-Lost Battalion et Sylvestris ; Anara, Elder Minderel et Tracker Stillwind. Le conseil, Nythus et The Wild King terminent le raid."),
  ("Quel est le boss le plus dur de Hyjal Summit ?", "Dans nos victoires, Kathris the Haunted est celle qui tue le plus : {kd} morts par victoire. La plupart viennent des âmes qui l'atteignent."),
  ("Quel est le boss le plus facile ?", "Ancient of Decay : aucune mort en 12 victoires, pour un combat d'environ 1 min 17."),
  ("Combien de tanks faut-il ?", "Deux suffisent pour tout le raid. Bandalar, Time-Lost Battalion, Elder Minderel, Nythus et The Wild King en demandent deux, les autres se jouent le plus souvent avec un seul."),
  ("Quelles dissipations prévoir ?", "Au moins un druide ou un mage pour les malédictions de Kathris et de Stormwraith, un paladin ou un prêtre pour la magie d'Anara et de Vaelorian, et un paladin, un prêtre ou un chaman pour les maladies d'Ancient of Decay. Contre le poison du Wild King, c'est un druide, un paladin ou un chaman.")],
 "method_h": "Méthode et limites",
 "method": ["12 victoires publiques par boss, lues le 28 décembre 2026 avec l'interface officielle de Warcraft Logs : les 4 plus rapides et 8 réparties dans le classement. Aucun nom de joueur ni de guilde n'est conservé.",
            "Les horaires sont des médianes. Ils se décalent quand un combat change de phase selon la vie du boss.",
            "Les schémas sont simplifiés : la forme de la salle n'est pas représentée, et la taille d'une zone sans rayon connu est indicative.",
            "Les noms de sorts restent en anglais quand le jeu n'a pas encore de traduction."],
 "src": "Données de combat : Warcraft Logs", "src2": "Textes des sorts et captures : Wowhead", "legal": "World of Warcraft est une marque de Blizzard Entertainment. Site non affilié."},
"en": {
 "title": "Hyjal Summit WoW Forever: strategy for all {n} bosses",
 "desc": "How to beat the {n} Hyjal Summit bosses in WoW Forever: positioning, interrupts, dispels and the timing of each fight, measured on {k} real kills.",
 "h1": "Hyjal Summit: a strategy for every boss", "crumb": "Strategy",
 "kicker": "Raid guide // 20 players // {k} kills analyzed",
 "lede": "Where to stand, what to interrupt, what to dispel, and at which second. For each boss, pick a mechanic and the diagram replays it.",
 "back": "Raid loot and access", "loot": "See the loot", "toc": "Bosses", "pick": "Pick your boss", "u": "yd",
 "play": "Play", "pause": "Pause", "map": "Top-down diagram of the {b} fight",
 "roles": [("tank", "Tanks"), ("melee", "Melee"), ("ranged", "Ranged"), ("heal", "Healers"), ("add", "Enemies")],
 "types": [("magic", "Magic"), ("curse", "Curse"), ("poison", "Poison"), ("disease", "Disease"), ("none", "Cannot be dispelled")], "types_p": "The color of the frame around the icon tells what removes the effect. A green line shows a dispel.",
 "legend": "The diagram places 20 players at distances close to those measured in the fights. The red pointer shows where the boss is facing.",
 "dur": "median length", "deaths": "death{s} per kill", "tanks": "tank{s}", "lay": "positioning",
 "first": "at {t}", "every": "at {t}, then every {e} s", "list": "at {l}", "and": " and ", "cont": "all fight long",
 "tip": "Good to know", "rank_h": "Which bosses kill the most?", "rank_p": "Deaths per kill in our fights, all roles together. Wipes are not included, so the real difficulty is higher.",
 "faq": [
  ("What is the boss order in Hyjal Summit?", "Bandalar first, then three wings in the order you like: Old Gloomlurker, Gharalis and Kathris; Ancient of Decay, Time-Lost Battalion and Sylvestris; Anara, Elder Minderel and Tracker Stillwind. The council, Nythus and The Wild King end the raid."),
  ("What is the hardest boss in Hyjal Summit?", "In our kills, Kathris the Haunted is the deadliest: {kd} deaths per kill. Most of them come from the souls that reach her."),
  ("What is the easiest boss?", "Ancient of Decay: no deaths in 12 kills, for a fight of about 1 min 17."),
  ("How many tanks do you need?", "Two are enough for the whole raid. Bandalar, Time-Lost Battalion, Elder Minderel, Nythus and The Wild King need both, the others are mostly done with one."),
  ("Which dispels should you bring?", "At least one druid or mage for the curses of Kathris and Stormwraith, a paladin or priest for the magic of Anara and Vaelorian, and a paladin, priest or shaman for Ancient of Decay's diseases. The Wild King's poison takes a druid, a paladin or a shaman.")],
 "method_h": "Method and limits",
 "method": ["12 public kills per boss, read on December 28, 2026 through the official Warcraft Logs API: the 4 fastest and 8 spread over the ranking. No player or guild name is kept.",
            "Timings are medians. They shift when a fight changes phase on the boss's health.",
            "Diagrams are simplified: the shape of the room is not drawn, and the size of an area without a known radius is indicative.",
            "Spell names come from the game client."],
 "src": "Combat data: Warcraft Logs", "src2": "Spell texts and screenshots: Wowhead", "legal": "World of Warcraft is a trademark of Blizzard Entertainment. This site is not affiliated."},
}


def _mss(s):
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def _name(i, lang, SPELLS):
    return SPELLS[str(i)][1 if lang == "fr" else 2]


def rich(text, lang, SPELLS):
    h = re.sub(r"(?<=\d) (?=\d{3}\b|%)", "\u00a0", str(escape(text)))      # 2 800, 20 % never broken over two lines
    h = re.sub(r" (?=[:;?!])", "\u00a0", h) if lang == "fr" else h

    def wh(m):
        ic = f'<img src="https://wow.zamimg.com/images/wow/icons/large/{SPELLS[m[1]][0]}.jpg" alt="" width="20" height="20" loading="lazy">' if not m[2] else ""
        return f'<a class="art-wh" href="https://www.wowhead.com/forever/{"fr/" if lang == "fr" else ""}spell={m[1]}" rel="noopener nofollow" target="_blank">{ic}{m[2] or escape(_name(m[1], lang, SPELLS))}</a>'
    h = re.sub(r"\{(\d+)(?:~([^{}]+))?\}", wh, h)
    return Markup(re.sub(r"\*(.+?)\*", r"<b>\1</b>", h))


def when(casts, t):
    """0:14, then every 19 s -- only when the rhythm is regular; the list of times otherwise."""
    if not casts:
        return t["cont"]
    gaps = sorted(b - a for a, b in zip(casts, casts[1:]))
    if len(gaps) >= 2 and gaps[-1] - gaps[0] <= max(6, gaps[0] * .35):
        return t["every"].format(t=_mss(casts[0]), e=gaps[len(gaps) // 2])
    if len(casts) == 1:
        return t["first"].format(t=_mss(casts[0]))
    l = [_mss(c) for c in casts[:4]]
    return t["list"].format(l=", ".join(l[:-1]) + t["and"] + l[-1])


def page(lang, base_url, raid=None):
    """raid: the module of another raid with the same names (wow_barrow.py)."""
    R = raid or __import__("sys").modules[__name__]
    BOSSES, STATS, SPELLS, TX = R.BOSSES, R.STATS, R.SPELLS, R.TX
    fr = lang == "fr"; k = 0 if fr else 1
    bs = [b for b in BOSSES if b["id"] in STATS]
    kills = sum(STATS[b["id"]]["n"] for b in bs); f1 = lambda v: f"{v:.1f}".replace(".", ",") if fr else f"{v:.1f}"
    worst = max(STATS.values(), key=lambda s: s["deaths"] / s["n"]); kd = f1(worst["deaths"] / worst["n"])
    t = {**globals()["TX"][lang], **TX[lang]}; fill = dict(n=len(bs), k=kills)
    for x in ("title", "desc", "kicker"):
        t[x] = t[x].format(**fill)
    t["faq"] = [(q, a.replace("{kd}", kd)) for q, a in t["faq"]]
    assert len(t["title"]) <= 60 and 120 <= len(t["desc"]) <= 155, (lang, len(t["title"]), len(t["desc"]))
    raids = json.loads((Path(__file__).resolve().parent.parent / "data" / "wow_raids" / "raids.json").read_text(encoding="utf-8"))["raids"]
    loot = {x["name"]["en"]: n for r in raids if r["id"] == R.RAID for n, x in enumerate(r["bosses"], 1)}      # #boss-<n> on the raid page
    out = []
    for i, b in enumerate(bs, 1):
        s = STATS[b["id"]]; dpk = s["deaths"] / s["n"]; ms = []; scenes = []
        for sid, cid, tf, te in b["mechs"]:
            c = [x for x in s["casts"].get(str(cid), []) if x < s["dur"]] if cid and not isinstance(cid, tuple) else []
            scenes.append(R.get_scene(b["id"], sid, lang, SPELLS))
            ms.append({"id": sid, "name": _name(sid, lang, SPELLS), "icon": SPELLS[str(sid)][0], "when": cid[k] if isinstance(cid, tuple) else when(c, t) if cid else "", "ticks": [round(100 * x / s["dur"], 1) for x in c], "text": te if k else tf})
        out.append({"i": i, "loot": next(n for x, n in loot.items() if x.startswith(b["name"])), "id": b["id"], "name": b["name"], "shot": b["shot"], "lay": b["lay"], "lay_n": LAY[b["lay"]][k], "plan": b["plan"][k], "mechs": ms, "scenes": scenes,
                    "dur": f"{s['dur'] // 60} min {s['dur'] % 60:02d}", "end": _mss(s["dur"]), "deaths": f1(dpk), "dpk": dpk, "d_s": "s" if dpk >= (2 if fr else 1.05) or (not fr and dpk < .95) else "", "tanks": s["tanks"],
                    "fact": (b["fact"][3 * k if len(b["fact"]) > 3 else 0], b["fact"][1 + k]), "tip": b["tip"][k] if b["tip"] else None})
    top = max(b["dpk"] for b in out)
    rank = [{"name": b["name"], "id": b["id"], "v": b["deaths"], "w": round(100 * b["dpk"] / top, 1)} for b in sorted(out, key=lambda b: -b["dpk"])]
    faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in t["faq"]]}
    return {"tx": t, "bosses": out, "rank": rank, "raid_id": R.RAID, "size": R.SIZE, "src_url": R.SRC, "rich": lambda s: rich(s, lang, SPELLS), "faq_schema": faq}
