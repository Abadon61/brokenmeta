"""World of Warcraft: Forever section (/wow-forever/, FR + EN).

Everything here comes from the sources listed in SOURCES -- nothing is invented, and every claim that rests on a
single source or on a community wiki says so on the page. Facts checked 2026-09-20; update the constants below when
Blizzard publishes more. The launch instant is the one Blizzard states (2026-11-04 15:00 PST = 23:00 UTC).

Page model: PAGES[lang][slug] = {title, description, kicker, h1, intro, sections:[{h2, blocks}], sources:[keys], faq?}
Block types: p (text) / list (items) / table (head, rows) / facts (items: [(label, value)]) / note (text).
"""

LAUNCH_UTC = "2026-11-04T23:00:00Z"   # 15:00 PST, as stated by Blizzard
# The instant the pages switch to the after-launch wording (launched()). Set to 2026-10-30 on the owner's decision to publish the post-launch wording ahead of the
# release; it is separate from LAUNCH_UTC so the launch date and time shown on the site stay the ones Blizzard states. Put it back to LAUNCH_UTC to undo.
WORDING_SWITCH_UTC = "2026-10-30T00:00:00Z"


def launched():
    """True once the game is out: every build made at or after LAUNCH_UTC drops the beta wording (a static site, so it takes a rebuild
    and a deploy right after the launch). BM_FORCE_LAUNCHED=1 / 0 forces the answer, for a local preview of either side."""
    import os
    from datetime import datetime, timezone
    forced = os.environ.get("BM_FORCE_LAUNCHED")
    if forced in ("0", "1"):
        return forced == "1"
    return datetime.now(timezone.utc) >= datetime.fromisoformat(WORDING_SWITCH_UTC.replace("Z", "+00:00"))


# ---- spec guides after the launch (2026-10-25) ----
# The guides' texts live in several modules and quote the beta in a fixed set of phrases. Once the game is out the page is rewritten phrase by phrase
# (render() in build_site.py, guides only): the facts stay what they are (the data still comes from the client until the post-launch collection), only the
# word "beta" goes. Apostrophes arrive escaped (&#39;) in the HTML, hence the `A` group. leftover_beta() lists what the rules did not catch.
import re as _re

_A = r"(?:'|&#39;|&rsquo;|’)"
LAUNCH_RULES = {
    "fr": [
        (r"du client b[êe]ta", "du client du jeu"), (r"le client b[êe]ta", "le client du jeu"),
        (r"écrits pour la bêta niveau (\d+) et pour la montée en niveau", r"écrits avant la sortie, pour le niveau \1 et pour la montée en niveau"),
        (r"écrits pour la bêta niveau (\d+)", r"écrits avant la sortie, pour le niveau \1"),
        (r"Ces données évolueront avec la bêta et avec la sortie du jeu le \d+ \w+ \d{4}\.", "Ces données évolueront avec les correctifs du jeu."),
        (r"objets connus de la bêta", "objets connus à ce jour"), (r"dans les données de la bêta", "dans les données du client"),
        (r"avec les correctifs de la bêta", "avec les correctifs du jeu"), (r"objets de donjons et de métiers de la bêta", "objets de donjons et de métiers connus"),
        (r"n" + _A + r"est pas disponible dans la bêta", "n'est pas dans les données du client"), (r"Forever beta client data", "Forever client data"),
        # data-origin wording of the other data pages (ranking, tier list, races, glossary, talents, simulator)
        (r"client de la bêta", "client du jeu"), (r"données connues de la bêta", "données connues"), (r"équipement connu de la bêta", "équipement connu"),
        (r"le jeu est encore en bêta et les valeurs bougent", "les valeurs bougent"), (r"client b[êe]ta", "client du jeu"),
        (r"Forever beta client tables", "Forever client tables"), (r"données de la bêta", "données du client"), (r"donnée de la bêta", "donnée du client"),
        (r"tables de la bêta", "tables du client"),
    ],
    "en": [
        (r"the beta client", "the game client"),
        (r"written for the level-(\d+) beta and for leveling", r"written before launch, for level \1 and for leveling"),
        (r"written for the level-(\d+) beta", r"written before launch for level \1"),
        (r"will change with the beta and with the game" + _A + r"s launch on [A-Za-z]+ \d+, \d{4}\.", "will change with future patches."),
        (r"items known from the beta", "items known so far"), (r"The beta data has no", "The client data has no"),
        (r"move with beta patches", "move with patches"), (r"among the beta" + _A + r"s dungeon and profession items", "among the known dungeon and profession items"),
        (r"is not available in the beta", "is not in the client data"), (r"Forever beta client data", "Forever client data"),
        (r"the beta" + _A + r"s own client data", "the client data"), (r"known from the beta", "known so far"), (r"the game is still in beta and values move", "values move"),
        (r"Forever beta client tables", "Forever client tables"), (r"beta client", "game client"), (r"Beta client", "Game client"),
        (r"beta data", "client data"), (r"beta tables", "client tables"),
    ],
}
# Sentences that state a fact about the beta (2026-10-30): level cap 30, "no auction house", "to confirm in beta", access to the beta, "the beta is open". Each one is
# swapped for a sentence that only uses what the page already sourced: the beta becomes something that happened (17 September to 21 October, the dates the page gives),
# and a thing we do not know at launch ("no auction house prices", "partial loot") says "we do not have it yet", never "the game has none". Literal text: a quote
# mark in a pattern matches every escaped form of the apostrophe. Applied BEFORE LAUNCH_RULES, which then rename the data origin ("beta client" -> "game client").
# Nothing is invented: the facts that are not known (profession caps, auction house, raid loot) are NOT stated here, they wait for the post-launch collection.
def _lit(s):
    return _re.escape(s).replace("\\'", _A).replace("'", _A)


LAUNCH_FACTS = {
    "fr": [
        # hub: the intro and the card of the beta page
        ("Le nouveau WoW de Blizzard sort le 4 novembre 2026 et sa bêta est ouverte. Cette section réunit ce qui est confirmé : dates, accès à la bêta, éditions,",
         "Le nouveau WoW de Blizzard est sorti le 4 novembre 2026, après une bêta du 17 septembre au 21 octobre. Cette section réunit ce qui est confirmé : dates, éditions,"),
        ("Comment y accéder, ce qu'on peut y faire et jusqu'à quel niveau.", "Les dates, l'accès et le niveau maximum de la bêta, terminée le 21 octobre."),
        # release: the packs
        ("et, pour certains, à la bêta.", "et, pour certains, ils ont donné accès à la bêta."),
        # editions
        ("et, pour deux d'entre eux, l'accès à la bêta.", "et, pour deux d'entre eux, l'accès à la bêta (du 17 septembre au 21 octobre)."),
        ("Accès à la bêta dès le 17 septembre", "Accès à la bêta (du 17 septembre au 21 octobre)"),
        ("plus l'accès à la bêta dès le 17 septembre,", "plus l'accès à la bêta (du 17 septembre au 21 octobre),"),
        ("Ils ne donnent pas accès à la bêta.", "Ils ne donnaient pas accès à la bêta."),
        # FAQ
        ("Comment accéder à la bêta ?", "Comment accédait-on à la bêta ?"), ("La bêta dure du 17 septembre au 21 octobre 2026.", "La bêta a duré du 17 septembre au 21 octobre 2026."),
        ("Jusqu'à quel niveau peut-on jouer en bêta ?", "Jusqu'à quel niveau pouvait-on jouer en bêta ?"),
        ("Niveau 20 la première semaine, puis niveau 30 (plafond actuel).", "Niveau 20 la première semaine, puis niveau 30. Le niveau maximum du jeu est 60."),
        ("Les personnages de la bêta sont-ils conservés ?", "Les personnages de la bêta ont-ils été conservés ?"),
        ("Blizzard demande de créer un nouveau personnage de test : les personnages existants ne sont pas repris. Les annonces consultées ne précisent pas ce qui est conservé au lancement.",
         "Blizzard demandait de créer un nouveau personnage de test : les personnages existants n'étaient pas repris. Les annonces consultées ne précisaient pas ce qui était conservé au lancement."),
        # progression
        ("La bêta plafonnait au niveau 20 la première semaine ; le plafond est désormais au niveau 30. Elle permet donc de tester Zephras Isle et les donjons de bas niveau, mais pas la montée jusqu'à 60.",
         "La bêta plafonnait au niveau 20 la première semaine, puis au niveau 30. Elle permettait de tester Zephras Isle et les donjons de bas niveau, mais pas la montée jusqu'à 60."),
        # classes
        ("ils pourront changer d'ici la sortie.", "ils pourront changer avec les correctifs du jeu."),
        # raids
        ("n'a probablement pas encore été terminé en bêta", "n'a probablement pas encore été terminé en jeu"),
        ("pas encore été terminé pendant cette bêta de bas niveau", "pas encore été terminé en jeu"),
        # professions: the beta had no auction house prices and a level cap of 30 (the asterisks and their notes are dropped by the template)
        ("qui n'existent pas encore en bêta.", "que nous n'avons pas encore relevés."),
        ("la bêta n'a pas de prix à l'hôtel des ventes", "nous n'avons pas encore de prix de l'hôtel des ventes"),
        ("Aucun prix de l'hôtel des ventes n'existe encore en bêta :", "Nous n'avons pas encore de prix de l'hôtel des ventes :"),
        ("(à confirmer en bêta)", "(à confirmer en jeu)"), ("à confirmer en bêta.", "à confirmer en jeu."),
        ("Les valeurs peuvent changer avec le jeu final, le 4 novembre 2026.", "Les valeurs peuvent changer avec les correctifs du jeu."),
        (", et les prix de la bêta bougent beaucoup", ", et les prix bougent beaucoup"), (", et la bêta a peu de vendeurs.", "."),
        ("Elle sera affinée à mesure que la bêta avance.", "Elle sera affinée avec les correctifs du jeu."),
        # pre-launch phrasing without the word beta (2026-10-30): the game is out, so "sort le" / "avant la sortie" / "à confirmer au lancement" are put in the past or in the present of the game
        ("sort le 4 novembre 2026", "est sorti le 4 novembre 2026"), ("tout savoir avant la sortie", "tout savoir sur la sortie"),
        ("Quand sort WoW: Forever ?", "Quand est sorti WoW: Forever ?"), ("Pour régler ton personnage avant la sortie.", "Pour régler ton personnage."),
        ("peu d'objets de raid sont connus avant la sortie.", "peu d'objets de raid sont connus à ce jour."),
        ("seront vérifiées au lancement.", "restent à vérifier en jeu."), ("C'est la question la plus posée avant le lancement.", "C'est la question la plus posée depuis le lancement."),
        ("à confirmer au lancement.", "à confirmer en jeu."), ("Version de travail avant le lancement du 4 novembre.", "Version de travail, écrite avant le lancement du 4 novembre."),
        ("Les données changeront avec la sortie du jeu le 4 novembre 2026.", "Les données changeront avec les correctifs du jeu."),
    ],
    "en": [
        ("Blizzard's new WoW launches on November 4, 2026 and its beta is open. This section gathers what is confirmed: dates, beta access, editions,",
         "Blizzard's new WoW launched on November 4, 2026, after a beta from September 17 to October 21. This section gathers what is confirmed: dates, editions,"),
        ("How to get in, what you can do and up to which level.", "Dates, access and level cap of the beta, which ended on October 21."),
        ("cosmetics and, for some, the beta.", "cosmetics and, for some, gave access to the beta."),
        ("and, for two of them, beta access.", "and, for two of them, beta access (September 17 to October 21)."),
        ("Beta access from September 17", "Beta access (September 17 to October 21)"),
        ("plus beta access from September 17,", "plus beta access (September 17 to October 21),"),
        ("They do not include beta access.", "They did not include beta access."),
        ("How do I get into the beta?", "How did you get into the beta?"), ("The beta runs from September 17 to October 21, 2026.", "The beta ran from September 17 to October 21, 2026."),
        ("Up to what level can I play in the beta?", "Up to what level could you play in the beta?"),
        ("Level 20 in the first week, then level 30 (current cap).", "Level 20 in the first week, then level 30. The game's level cap is 60."),
        ("Do beta characters carry over?", "Did beta characters carry over?"),
        ("Blizzard asks you to create a new test character: existing characters do not carry over. The announcements we consulted do not say what carries over at launch.",
         "Blizzard asked you to create a new test character: existing characters did not carry over. The announcements we consulted did not say what carries over at launch."),
        ("The beta capped at level 20 in the first week; the cap is now level 30. It lets you test Zephras Isle and the low-level dungeons, but not the climb to 60.",
         "The beta capped at level 20 in the first week, then at level 30. It let you test Zephras Isle and the low-level dungeons, but not the climb to 60."),
        ("they may change before launch.", "they may change with patches."),
        ("has likely not really been cleared during the beta yet", "has likely not really been cleared in the live game yet"),
        ("has likely not really been cleared during this low-level beta", "has likely not really been cleared in the live game"),
        ("which do not exist in the beta yet.", "which we have not collected yet."),
        ("since the beta has no auction house prices", "since we do not have auction house prices yet"),
        ("No auction house prices exist in the beta yet:", "We do not have auction house prices yet:"),
        ("(to confirm in beta)", "(to confirm in game)"), ("to confirm in beta.", "to confirm in game."),
        ("Values may change with the final game on November 4, 2026.", "Values may change with game patches."),
        (", and beta prices move a lot", ", and prices move a lot"), (", and the beta has few sellers.", "."),
        ("It will be refined as the beta progresses.", "It will be refined with game patches."),
        ("launches November 4, 2026", "launched November 4, 2026"), ("everything to know before launch", "everything to know about the launch"),
        ("When does WoW: Forever launch?", "When did WoW: Forever launch?"), ("To set up your character before launch.", "To set up your character."),
        ("few raid items are known before launch.", "few raid items are known so far."),
        ("will be checked at launch.", "remain to be checked in game."), ("It is the most asked question before the launch.", "It is the most asked question since the launch."),
        ("to be confirmed at launch.", "to be confirmed in game."),
        ("Work in progress before the November 4 launch.", "Work in progress, written before the November 4 launch."),
        ("The data will change when the game launches on November 4, 2026.", "The data will change with game patches."),
    ],
}
# Pages whose beta mentions only say where the data comes from: rewritten once launched. The other pages under /wow-forever/ (professions, raids, release, editions,
# FAQ, progression...) also get LAUNCH_FACTS. News articles and the beta page itself are history. What stays after both passes (leftover_beta) is meant to stay:
# source titles ("Blizzard: the beta now live"), the dates of the beta given as history, the _classic_beta_ folder of the addon (to check on launch day).
LAUNCH_REWRITE_PREFIXES = ("/wow-forever/guides/", "/wow-forever/tier-list/", "/wow-forever/simulateur-dps/", "/wow-forever/races/", "/wow-forever/glossaire/",
                           "/wow-forever/classement/", "/wow-forever/talents/")
LAUNCH_HISTORY_PREFIXES = ("/wow-forever/actualites/",)
_LAUNCH_RE = {lang: [(_re.compile(_lit(p)), r) for p, r in rules] for lang, rules in LAUNCH_FACTS.items()}
for _lang, _rules in LAUNCH_RULES.items():
    _LAUNCH_RE[_lang] += [(_re.compile(p), r) for p, r in _rules]


def launch_wording(html, lang):
    """The page with the beta phrases of LAUNCH_FACTS then LAUNCH_RULES rewritten (call it only once launched())."""
    for rx, repl in _LAUNCH_RE[lang]:
        html = rx.sub(repl, html)
    return html


def launch_text(obj, lang):
    """Copy of a page model (dicts, lists, tuples, strings) with the same rewriting on every string: the FAQ markup is built from the model, not from the HTML."""
    if isinstance(obj, str):
        return launch_wording(obj, lang)
    if isinstance(obj, dict):
        return {k: launch_text(v, lang) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return type(obj)(launch_text(v, lang) for v in obj)
    return obj


def leftover_beta(html):
    """Short contexts of the word beta still in the visible text of the page (menu, header and footer left out, they are handled by their own switch)."""
    body = _re.sub(r"<script.*?</script>|<style.*?</style>|<nav.*?</nav>|<header.*?</header>|<footer.*?</footer>", " ", html, flags=_re.S)
    txt = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", body))
    return [txt[max(0, m.start() - 40):m.end() + 40] for m in _re.finditer(r"(?i)(?<!Loyal )(?<!Loyauté de )b[êe]ta", txt)]      # "Loyal Beta" / "Loyauté de bêta" is a spell of the glossary


SOURCES = {
    "blizz_pre": ("Blizzard — Pre-Purchase World of Warcraft: Forever Upgrades",
                  "https://news.blizzard.com/en-us/article/24301508/pre-purchase-world-of-warcraft-forever-upgrades-and-begin-your-next-journey-in-azeroth"),
    "wikipedia": ("Wikipedia — World of Warcraft: Forever", "https://en.wikipedia.org/wiki/World_of_Warcraft:_Forever"),
    "warcraftwiki": ("Warcraft Wiki — World of Warcraft: Forever (community wiki)", "https://warcraft.wiki.gg/wiki/World_of_Warcraft:_Forever"),
    "icyveins": ("Icy Veins — Warcraft Forever release date and schedule (news)",
                 "https://www.icy-veins.com/wow-forever/news/warcraft-forever-releases-november-4-beta-starts-september-17/"),
    "wowhead": ("Wowhead — World of Warcraft: Forever Overview (zones, raids)",
                "https://www.wowhead.com/forever/guide/overview-features-zones-raids"),
    "wowhead_raids": ("Wowhead — Conqueror of the Deeps / Conqueror of the Wilds (raid encounters)",
                      "https://www.wowhead.com/forever/achievement=62035/conqueror-of-the-deeps"),
    "pcgamer": ("PC Gamer — World of Warcraft: Forever editions and prices",
                "https://www.pcgamer.com/games/world-of-warcraft/world-of-warcraft-forever-beta-launch-times-how-to-sign-up-and-play-blizzards-twist-on-wow-classic/"),
    "icy_talents": ("Icy Veins — WoW Forever Talent Calculator", "https://www.icy-veins.com/wow-forever/talent-calculator"),
    "official": ("Blizzard — World of Warcraft: Forever (official page)", "http://worldofwarcraft.blizzard.com/en-us/forever"),
}

# slug -> (nav label FR, nav label EN); "" is the hub. Order = menu order.
NAV = [
    ("", "Aperçu", "Overview"),
    ("sortie", "Sortie", "Release"),
    ("editions", "Éditions et prix", "Editions & prices"),
    ("classes", "Classes et races", "Classes & races"),
    ("progression", "Progression 1-60", "Leveling 1-60"),
    ("faq", "FAQ", "FAQ"),
]

DISCLAIMER = {
    "fr": "World of Warcraft, Warcraft et Blizzard Entertainment sont des marques de Blizzard Entertainment, Inc. BrokenMeta.gg est un site indépendant : il n'est ni affilié à Blizzard, ni approuvé ou sponsorisé par elle.",
    "en": "World of Warcraft, Warcraft and Blizzard Entertainment are trademarks of Blizzard Entertainment, Inc. BrokenMeta.gg is an independent site: it is not affiliated with, endorsed or sponsored by Blizzard.",
}

# ---------------------------------------------------------------------------------------------------- FRENCH
FR_DATES = [
    ["12 septembre 2026", "Annonce du jeu lors de la BlizzCon 2026", "Wikipedia"],
    ["20 octobre 2026", "Envoi par e-mail des codes Invite-A-Friend (heure du Pacifique)", "Blizzard"],
    ["27 octobre - 3 novembre 2026", "Réservation anticipée des noms (3 personnages maximum) avec le Skyborne Heroic Pack", "Blizzard"],
    ["4 novembre 2026, 15 h (heure du Pacifique)", "Sortie mondiale", "Blizzard"],
    ["4 - 11 novembre 2026", "Période de validité des codes Invite-A-Friend", "Blizzard"],
    ["9 décembre 2026", "Déblocage annoncé des raids (source unique)", "Icy Veins"],
    ["11 janvier 2027", "Fin de la disponibilité du Warcraft Forever Collection (offre limitée)", "Blizzard"],
]

FR_DUNGEONS = [
    ["Hall of Thanes", "Forgefer (Ironforge)", "13-18", "Blizzard"],
    ["Ruins of Lordaeron", "Fossoyeuse (Undercity)", "15-20", "Blizzard"],
    ["Wetlands Dig Site", "Les Paluns (Wetlands)", "26-32", "Warcraft Wiki"],
    ["Dalaran", "Montagnes d'Alterac", "28-34", "Warcraft Wiki"],
    ["The Drowned City", "Vallée de Strangleronce", "35-42", "Warcraft Wiki"],
    ["Krol'dok Stronghold", "Riverglades", "40-45", "Warcraft Wiki"],
    ["Alcaz Prison", "Marécage d'Âprefange (Dustwallow Marsh)", "48-53", "Warcraft Wiki"],
    ["Blackmaw Hold", "Azshara", "55-60", "Warcraft Wiki"],
    ["Shaper's Terrace", "Cratère d'Un'Goro", "58-60", "Warcraft Wiki"],
]

PAGES_FR = {
    "": {
        "title": "WoW: Forever : sortie, éditions, classes | BrokenMeta.gg",
        "description": "World of Warcraft: Forever sort le 4 novembre 2026. Éditions, classes, donjons, raids et calendrier, avec les sources officielles citées.",
        "kicker": "World of Warcraft: Forever",
        "h1": "World of Warcraft: Forever : tout savoir avant la sortie",
        "intro": "Le nouveau WoW de Blizzard est sorti le 4 novembre 2026. Cette section réunit ce qui est confirmé : dates, éditions, classes, donjons et calendrier. Chaque information renvoie à sa source, et ce qui vient d'un wiki communautaire ou d'une source unique est signalé comme tel.",
        "sections": [
            {"h2": "L'essentiel en quelques lignes", "blocks": [
                {"type": "facts", "items": [
                    ("Sortie", "4 novembre 2026, 15 h (heure du Pacifique)"),
                    ("Niveau maximum", "60"),
                    ("Contenu annoncé", "plus de 1 000 quêtes, neuf donjons, deux raids"),
                    ("Nouvelle race", "les Skyborne"),
                    ("Accès", "inclus avec un abonnement ou du temps de jeu WoW"),
                ]},
                {"type": "p", "text": "World of Warcraft: Forever est une branche distincte du jeu, qui vit à côté de WoW moderne et de WoW Classic. Elle se déroule pendant la première année de WoW, dans une continuité séparée de la version moderne, et garde le niveau maximum à 60. Là où Classic recrée le jeu d'origine, Forever développe l'Azeroth d'origine avec du contenu nouveau (source : Wikipedia)."},
            ]},
            {"h2": "Les dates clés", "blocks": [
                {"type": "table", "head": ["Date", "Événement", "Source"], "rows": FR_DATES},
                {"type": "note", "text": "Les dates de sortie viennent des annonces de Blizzard ; le calendrier des raids vient d'Icy Veins."},
            ]},
            {"h2": "Ce qui est annoncé", "blocks": [
                {"type": "list", "items": [
                    "Une nouvelle race, les Skyborne, avec la zone de départ Zephras Isle (Blizzard).",
                    "Trois nouvelles zones : Mount Hyjal, Zephras Isle et Riverglades (Icy Veins, Wikipedia).",
                    "Plus de 1 000 nouvelles quêtes, neuf donjons et deux raids (Wikipedia).",
                    "De nouvelles combinaisons race-classe, dont des Paladins Réprouvés et des Chamans Nains (Wikipedia).",
                    "Un champ de bataille inédit, les Darkspear Islands (Icy Veins, Warcraft Wiki).",
                    "Un système de transmogrification optionnel et une bascule d'affichage des modèles de personnages SD/HD (Icy Veins).",
                ]},
            ]},
            {"h2": "Aller plus loin", "blocks": [
                {"type": "cards", "items": [
                    ("sortie", "Date de sortie", "Le jour et l'heure du lancement, avec la conversion en heure de Paris."),
                    ("editions", "Éditions et prix", "Le contenu de chaque pack, et ce qui est inclus dans l'abonnement."),
                    ("classes", "Classes et races", "Les classes, les races et les nouvelles combinaisons."),
                    ("progression", "Progression 1-60", "Les donjons par tranche de niveau, les zones et les raids."),
                    ("actualites/lancement-wow-forever-heure-noms-serveurs", "Lancement : heure, noms, serveurs", "L'heure de sortie par fuseau, la réservation des noms, les serveurs et la FAQ du jour J."),
                    ("tier-list", "Tier list niveau 60", "Les spécialisations classées par DPS simulé, avec la méthode."),
                    ("races", "Quelle race choisir", "Les racials du client et l'écart de DPS, classe par classe."),
                    ("leveling", "Guide de leveling 1-60", "Les zones, les donjons et les rangs de métiers par tranche de niveau."),
                    ("faq", "FAQ", "Les réponses aux questions les plus fréquentes."),
                ]},
            ]},
        ],
        "sources": ["blizz_pre", "wikipedia", "icyveins", "warcraftwiki"],
    },
    "sortie": {
        "title": "Date de sortie de WoW: Forever : 4 novembre 2026",
        "description": "WoW: Forever sort le 4 novembre 2026 à 15 h (heure du Pacifique), soit minuit à Paris. Heure du lancement, accès anticipé et calendrier.",
        "kicker": "World of Warcraft: Forever · Sortie",
        "h1": "Date de sortie de WoW: Forever",
        "intro": "Blizzard a fixé la sortie mondiale de World of Warcraft: Forever au 4 novembre 2026 à 15 h, heure du Pacifique.",
        "sections": [
            {"h2": "Heure du lancement chez vous", "blocks": [
                {"type": "table", "head": ["Fuseau", "Date et heure de sortie"], "rows": [
                    ["Heure du Pacifique (PST, États-Unis)", "mercredi 4 novembre 2026, 15 h 00 (donnée Blizzard)"],
                    ["UTC / heure de Londres", "mercredi 4 novembre 2026, 23 h 00"],
                    ["Heure de Paris (CET)", "jeudi 5 novembre 2026, 0 h 00 (dans la nuit du 4 au 5)"],
                ]},
                {"type": "note", "text": "Seule l'heure du Pacifique vient de Blizzard. Les deux autres lignes sont notre conversion : le passage à l'heure d'hiver a lieu le 25 octobre en France et le 1er novembre aux États-Unis, donc l'écart entre Paris et la côte ouest est de 9 heures à cette date."},
            ]},
            {"h2": "Faut-il acheter le jeu ?", "blocks": [
                {"type": "p", "text": "Non. Selon Blizzard, World of Warcraft: Forever est accessible avec un abonnement WoW ou du temps de jeu existant, sans achat séparé. Les packs Skyborne sont des achats optionnels : ils donnent accès à la nouvelle race, à des cosmétiques et, pour certains, des avantages en jeu. Le détail est sur la page Éditions et prix."},
            ]},
            {"h2": "Avant la sortie", "blocks": [
                {"type": "list", "items": [
                    "Du 27 octobre au 3 novembre : réservation anticipée des noms de personnages (3 maximum) pour les détenteurs du Skyborne Heroic Pack ou d'un pack supérieur.",
                    "À partir du 20 octobre : envoi par e-mail des codes Invite-A-Friend, valables du 4 au 11 novembre.",
                ]},
            ]},
            {"h2": "Après la sortie : le calendrier annoncé", "blocks": [
                {"type": "list", "items": [
                    "9 décembre 2026 : déblocage des raids Barrow Deeps (10 joueurs), Hyjal Summit (20 joueurs) et Onyxia's Lair (40 joueurs).",
                    "Printemps 2027 : deux raids supplémentaires, l'un à 10 et l'autre à 20 joueurs.",
                    "Été 2027 : un raid emblématique remanié et un nouveau raid.",
                    "Le mode Hardcore est annoncé pour « entre 2026 et 2027 », sans date précise.",
                ]},
                {"type": "note", "text": "Ce calendrier ne provient que d'Icy Veins. Blizzard ne l'a pas repris dans les annonces que nous avons consultées : à considérer comme provisoire."},
            ]},
        ],
        "sources": ["blizz_pre", "icyveins", "wikipedia"],
    },
    "editions": {
        "title": "Éditions et prix de WoW: Forever : packs Skyborne",
        "description": "Skyborne Heroic Pack, Epic Pack et Warcraft Forever Collection : contenu de chaque édition, prix relevés par la presse et offre limitée.",
        "kicker": "World of Warcraft: Forever · Éditions",
        "h1": "Éditions et prix de WoW: Forever",
        "intro": "Le jeu est inclus dans l'abonnement WoW. Trois packs optionnels ajoutent la race Skyborne, des cosmétiques et, pour deux d'entre eux, 30 jours de temps de jeu.",
        "sections": [
            {"h2": "Le jeu de base", "blocks": [
                {"type": "p", "text": "World of Warcraft: Forever est accessible avec un abonnement WoW ou du temps de jeu existant, sans achat séparé (Blizzard). Les packs ci-dessous sont optionnels."},
            ]},
            {"h2": "Comparer les trois packs", "blocks": [
                {"type": "table", "head": ["", "Skyborne Heroic Pack", "Skyborne Epic Pack", "Warcraft Forever Collection"], "rows": [
                    ["Race Skyborne et départ à Zephras Isle", "Oui", "Oui", "Oui"],
                    ["30 jours de temps de jeu à partir du 4 novembre", "Non", "Oui", "Oui"],
                    ["Réservation anticipée des noms (27 oct. - 3 nov.)", "Oui, 3 personnages", "Oui", "Oui"],
                    ["Codes Invite-A-Friend", "1", "3", "3"],
                    ["Warcraft III: Reforged et campagne Forsaken Kingdom", "Non", "Non", "Oui"],
                    ["Prix relevé par la presse (États-Unis)", "non relevé", "59,99 $", "79,99 $"],
                ]},
                {"type": "note", "text": "Les prix ne figurent pas dans les annonces de Blizzard que nous avons consultées, qui renvoient à la boutique Battle.net. Les montants en dollars viennent de la presse (PC Gamer) : vérifiez-les dans la boutique avant d'acheter. Les prix en euros ne sont pas connus ici."},
            ]},
            {"h2": "Ce que contient le Skyborne Heroic Pack", "blocks": [
                {"type": "list", "items": [
                    "L'accès à la race Skyborne et à son expérience de départ à Zephras Isle.",
                    "La réservation anticipée des noms, pour 3 personnages, du 27 octobre au 3 novembre.",
                    "Une monture terrestre, la Cerulean Prideclaw.",
                    "Un cosmétique, le Shen'dorei Skyseer's Garb, un sac à dos Veteran Adventurer's Rucksack et un jouet Shen'dorei Windwell.",
                    "Des éléments de décor de logement Skyborne.",
                    "Un code Invite-A-Friend pour le lancement.",
                ]},
            ]},
            {"h2": "Ce que les packs supérieurs ajoutent", "blocks": [
                {"type": "list", "items": [
                    "Skyborne Epic Pack : tout le Heroic Pack, plus 30 jours de temps de jeu ajoutés à partir du 4 novembre, d'autres cosmétiques, des tabards et des mascottes, et deux codes Invite-A-Friend en plus (3 au total).",
                    "Warcraft Forever Collection : tout l'Epic Pack, plus Warcraft III: Reforged, la campagne Warcraft III Reforged: Forsaken Kingdom et une figurine de décor Réprouvés et Humains. Offre limitée dans le temps, disponible jusqu'au 11 janvier 2027.",
                ]},
                {"type": "p", "text": "Les codes Invite-A-Friend sont envoyés par e-mail à partir du 20 octobre 2026 et valables du 4 au 11 novembre."},
            ]},
        ],
        "sources": ["blizz_pre", "pcgamer"],
    },
    "classes": {
        "title": "Classes et races de WoW: Forever : icônes et factions",
        "description": "Les neuf classes et les races de WoW: Forever avec leurs icônes : Alliance, Horde et les Skyborne, deux versions selon la faction. Sources citées.",
        "kicker": "World of Warcraft: Forever · Classes et races",
        "h1": "Classes et races de WoW: Forever",
        "intro": "Les neuf classes et les races jouables de World of Warcraft: Forever, avec leurs icônes. Chaque classe renvoie vers son calculateur de talents.",
        "sections": [
            {"h2": "Les neuf classes", "blocks": [
                {"type": "p", "text": "Le jeu compte neuf classes : Druide, Chasseur, Mage, Paladin, Prêtre, Voleur, Chaman, Démoniste et Guerrier (données du client du jeu, confirmées par la Warcraft Wiki). Les talents des classes sont rééquilibrés pour que davantage de choix soient viables (Warcraft Wiki)."},
                {"type": "classcards"},
                {"type": "note", "text": "Aucune source officielle ne détaille les classes une à une : nous n'écrivons donc pas de guide de spécialisation à ce stade. Le calculateur de talents, lui, affiche les arbres réels de chaque classe, lus dans les données du client du jeu."},
            ]},
            {"h2": "Les races jouables", "blocks": [
                {"type": "p", "text": "Le client du jeu liste les huit races d'origine de WoW et les Skyborne, la nouvelle race annoncée par Blizzard, qui accompagne les packs Skyborne. Les Skyborne existent en deux versions, une par faction."},
                {"type": "racecards"},
                {"type": "note", "text": "La faction et le nom complet des deux versions des Skyborne viennent des données du client du jeu, et non d'une annonce de Blizzard : ils pourront changer avec les correctifs."},
            ]},
            {"h2": "Les nouvelles combinaisons race-classe", "blocks": [
                {"type": "p", "text": "Wikipedia cite des Paladins Réprouvés et des Chamans Nains, deux combinaisons absentes du jeu d'origine. La Warcraft Wiki en liste davantage, mais sa liste mélange des combinaisons déjà présentes dans WoW Classic : nous ne la reprenons pas tant qu'elle n'est pas confirmée."},
            ]},
        ],
        "sources": ["wikipedia", "warcraftwiki", "icyveins", "blizz_pre"],
    },
    "progression": {
        "title": "Progression 1-60 dans WoW: Forever : donjons et zones",
        "description": "Les donjons de WoW: Forever par tranche de niveau, les nouvelles zones, les raids et le calendrier. Ce qui est sourcé pour monter de 1 à 60.",
        "kicker": "World of Warcraft: Forever · Progression",
        "h1": "Monter de 1 à 60 dans WoW: Forever",
        "intro": "Le niveau maximum reste 60. Cette page rassemble ce qui est connu pour planifier la montée en niveau : donjons par tranche de niveau, nouvelles zones et raids. Un itinéraire de quêtes complet viendra après la sortie, quand il sera possible de le vérifier.",
        "sections": [
            {"h2": "Les neuf donjons, par niveau", "blocks": [
                {"type": "table", "head": ["Donjon", "Lieu", "Niveaux", "Source"], "rows": FR_DUNGEONS},
                {"type": "note", "text": "Blizzard confirme les deux premiers donjons et leurs niveaux. Les sept autres viennent de la Warcraft Wiki (source communautaire) : les noms de lieux sont ceux d'origine ou de la wiki, à confirmer au lancement."},
            ]},
            {"h2": "Les nouvelles zones", "blocks": [
                {"type": "list", "items": [
                    "Zephras Isle : la zone de départ des Skyborne, jouable dès le lancement (Blizzard).",
                    "Mount Hyjal et Riverglades : deux autres nouvelles zones annoncées (Icy Veins, Wikipedia).",
                ]},
            ]},
            {"h2": "Les raids", "blocks": [
                {"type": "list", "items": [
                    "The Barrow Deeps : raid à 10 joueurs, 8 rencontres, sous Mount Hyjal, avec des entrées reliées à Mount Hyjal, Winterspring et Blackmaw Hold (Blizzard, Wowhead).",
                    "Hyjal Summit : raid à 20 joueurs, 13 rencontres, au sommet de Mount Hyjal près de Nordrassil ; plusieurs chemins possibles après le premier boss (Blizzard, Wowhead).",
                    "Onyxia's Lair : raid à 40 joueurs dans le Marécage d'Âprefange. Il faut le Drakefire Amulet (harmonisation par chaîne de quêtes, différente pour l'Alliance et la Horde) et de la résistance au feu (Blizzard, Wowhead).",
                ]},
                {"type": "p", "text": "Réinitialisation hebdomadaire, à la même heure pour les trois raids d'une région : Europe le mercredi à 04:00 GMT, Amérique du Nord le mardi à 07:00 PST, Corée le jeudi à 08:00 KST, Taïwan le jeudi à 07:00 CST (Blizzard, 4 décembre 2026). Ouverture le 9 décembre 2026 à 23:00 PST, soit le 10 décembre au matin en Europe."},
                {"type": "list", "items": [
                    "Barrow Deeps : les trois derniers boss sont derrière une porte dont la clé se fabrique avec une réputation. Blizzard s'attend à ce qu'il faille plus d'une semaine pour l'ouvrir : la première semaine, cinq boss sur huit (podcast WoW: Forever, relayé par Wowhead).",
                    "Onyxia n'est pas une copie exacte de 2004 : le combat est relevé pour Forever et des mécaniques comme le Souffle profond sont retouchées. Blizzard conseille de venir à 40 au début (podcast WoW: Forever, relayé par Wowhead).",
                ]},
                {"type": "p", "text": "Les trois raids sont ouverts depuis le 9 décembre 2026. Rencontres listées par les succès « Conqueror of the Deeps » et « Conqueror of the Wilds » de la base Wowhead Forever (ordre de la liste, pas un ordre de combat confirmé)."},
                {"type": "table", "head": ["Raid", "Rencontres"], "rows": [
                    ["The Barrow Deeps (10 joueurs)", "Chillhowl, Khalith the Dreadspinner, Amethrax, Ravus and Darlissa, Elder Tangleclaw, Well of Sorrow, Del'lynar Songwood, Sonya Darkhallow"],
                    ["Hyjal Summit (20 joueurs)", "Bandalar, Time-Lost Battalion, Old Gloomlurker, Kathris the Haunted, Elder Minderel, Council of Thorns, The Wild King, Ancient of Decay, Sylvestris Dusksong, Gharalis the Abyssal, Anara Chillwind, Tracker Stillwind, Nythus the Dreambound"],
                ]},
                {"type": "note", "text": "Le butin par boss des trois raids, avec stats, niveau d'objet et taux de drop, est sur les pages Raids (rubrique Raids du menu WoW: Forever)."},
                {"type": "p", "text": "Le calendrier des raids suivants, du printemps et de l'été 2027, est sur la page Sortie."},
            ]},
        ],
        "sources": ["warcraftwiki", "icyveins", "wikipedia", "wowhead", "wowhead_raids"],
    },
    "faq": {
        "title": "FAQ WoW: Forever : sortie, prix, différences",
        "description": "Réponses aux questions sur WoW: Forever : date de sortie, achat, niveau maximum, différences avec WoW Classic. Sources citées.",
        "kicker": "World of Warcraft: Forever · FAQ",
        "h1": "FAQ : World of Warcraft: Forever",
        "intro": "Les questions les plus fréquentes sur World of Warcraft: Forever, avec des réponses basées sur les annonces officielles et des sources citées.",
        "faq": [
            ("Qu'est-ce que World of Warcraft: Forever ?",
             "Une branche distincte de World of Warcraft, qui vit à côté de WoW moderne et de WoW Classic. Elle se déroule pendant la première année du jeu, dans une continuité séparée, et développe l'Azeroth d'origine avec du contenu nouveau, en gardant le niveau maximum à 60."),
            ("Quand sort WoW: Forever ?",
             "Le 4 novembre 2026 à 15 h, heure du Pacifique, selon Blizzard. Cela correspond à minuit à Paris, dans la nuit du 4 au 5 novembre."),
            ("Faut-il acheter le jeu ?",
             "Non. Il est accessible avec un abonnement WoW ou du temps de jeu existant. Les packs Skyborne sont optionnels."),
            ("Quel est le niveau maximum ?",
             "60, maintenu de façon durable : la progression passe par de nouvelles activités, histoires, capacités et systèmes plutôt que par des niveaux supplémentaires."),
            ("Quelle différence avec WoW Classic ?",
             "Classic recrée le jeu d'origine. Forever le prolonge : plus de 1 000 nouvelles quêtes, neuf donjons, deux raids, une nouvelle race et de nouvelles combinaisons race-classe."),
            ("Le mode Hardcore est-il prévu ?",
             "Icy Veins l'annonce « entre 2026 et 2027 », sans date précise."),
            ("BrokenMeta.gg est-il affilié à Blizzard ?",
             "Non. C'est un site indépendant, qui cite ses sources et signale ce qui n'est pas confirmé."),
        ],
        "sections": [],
        "sources": ["blizz_pre", "wikipedia", "icyveins", "pcgamer"],
    },
}

# ---------------------------------------------------------------------------------------------------- ENGLISH
EN_DATES = [
    ["September 12, 2026", "Game announced at BlizzCon 2026", "Wikipedia"],
    ["October 20, 2026", "Invite-A-Friend codes emailed (Pacific time)", "Blizzard"],
    ["October 27 - November 3, 2026", "Early name reservation (up to 3 characters) with the Skyborne Heroic Pack", "Blizzard"],
    ["November 4, 2026, 3:00 p.m. (Pacific time)", "Worldwide launch", "Blizzard"],
    ["November 4 - 11, 2026", "Invite-A-Friend codes valid", "Blizzard"],
    ["December 9, 2026", "Announced raid unlock (single source)", "Icy Veins"],
    ["January 11, 2027", "Warcraft Forever Collection availability ends (limited-time bundle)", "Blizzard"],
]

EN_DUNGEONS = [
    ["Hall of Thanes", "Ironforge", "13-18", "Blizzard"],
    ["Ruins of Lordaeron", "Undercity", "15-20", "Blizzard"],
    ["Wetlands Dig Site", "Wetlands", "26-32", "Warcraft Wiki"],
    ["Dalaran", "Alterac Mountains", "28-34", "Warcraft Wiki"],
    ["The Drowned City", "Stranglethorn Vale", "35-42", "Warcraft Wiki"],
    ["Krol'dok Stronghold", "Riverglades", "40-45", "Warcraft Wiki"],
    ["Alcaz Prison", "Dustwallow Marsh", "48-53", "Warcraft Wiki"],
    ["Blackmaw Hold", "Azshara", "55-60", "Warcraft Wiki"],
    ["Shaper's Terrace", "Un'Goro Crater", "58-60", "Warcraft Wiki"],
]

PAGES_EN = {
    "": {
        "title": "WoW: Forever: release, editions, classes | BrokenMeta.gg",
        "description": "World of Warcraft: Forever launches November 4, 2026. Editions, classes, dungeons, raids and schedule, with official sources cited.",
        "kicker": "World of Warcraft: Forever",
        "h1": "World of Warcraft: Forever: everything to know before launch",
        "intro": "Blizzard's new WoW launched on November 4, 2026. This section gathers what is confirmed: dates, editions, classes, dungeons and schedule. Every fact points to its source, and anything from a community wiki or a single source is flagged as such.",
        "sections": [
            {"h2": "The essentials", "blocks": [
                {"type": "facts", "items": [
                    ("Launch", "November 4, 2026, 3:00 p.m. (Pacific time)"),
                    ("Level cap", "60"),
                    ("Announced content", "over 1,000 quests, nine dungeons, two raids"),
                    ("New race", "the Skyborne"),
                    ("Access", "included with a WoW subscription or game time"),
                ]},
                {"type": "p", "text": "World of Warcraft: Forever is a separate branch of the game that runs alongside modern WoW and WoW Classic. It is set during WoW's first year, in a continuity separate from the modern version, and keeps the level cap at 60. Where Classic recreates the original game, Forever expands the original Azeroth with new content (source: Wikipedia)."},
            ]},
            {"h2": "Key dates", "blocks": [
                {"type": "table", "head": ["Date", "Event", "Source"], "rows": EN_DATES},
                {"type": "note", "text": "The launch dates come from Blizzard's announcements; the raid schedule comes from Icy Veins."},
            ]},
            {"h2": "What has been announced", "blocks": [
                {"type": "list", "items": [
                    "A new race, the Skyborne, with the Zephras Isle starting zone (Blizzard).",
                    "Three new zones: Mount Hyjal, Zephras Isle and Riverglades (Icy Veins, Wikipedia).",
                    "Over 1,000 new quests, nine dungeons and two raids (Wikipedia).",
                    "New race-class combinations, including Forsaken Paladins and Dwarf Shamans (Wikipedia).",
                    "A new battleground, the Darkspear Islands (Icy Veins, Warcraft Wiki).",
                    "An opt-in transmog system and an SD/HD character-model toggle (Icy Veins).",
                ]},
            ]},
            {"h2": "Go further", "blocks": [
                {"type": "cards", "items": [
                    ("sortie", "Release date", "Launch day and time, converted to your time zone."),
                    ("editions", "Editions & prices", "What each pack contains, and what the subscription includes."),
                    ("classes", "Classes & races", "Classes, races and the new combinations."),
                    ("progression", "Leveling 1-60", "Dungeons by level range, zones and raids."),
                    ("actualites/lancement-wow-forever-heure-noms-serveurs", "Launch: time, names, realms", "The launch time by time zone, name reservation, realms and the launch-day FAQ."),
                    ("tier-list", "Level 60 tier list", "Specs ranked by simulated DPS, with the method."),
                    ("races", "Which race to pick", "The client's racials and the DPS gap, class by class."),
                    ("leveling", "1-60 leveling guide", "Zones, dungeons and profession ranks by level band."),
                    ("faq", "FAQ", "Answers to the most common questions."),
                ]},
            ]},
        ],
        "sources": ["blizz_pre", "wikipedia", "icyveins", "warcraftwiki"],
    },
    "sortie": {
        "title": "WoW: Forever release date: November 4, 2026",
        "description": "WoW: Forever launches November 4, 2026 at 3 p.m. Pacific time, midnight in Paris. Launch time, early access and announced schedule.",
        "kicker": "World of Warcraft: Forever · Release",
        "h1": "WoW: Forever release date",
        "intro": "Blizzard has set the worldwide launch of World of Warcraft: Forever for November 4, 2026 at 3:00 p.m. Pacific time.",
        "sections": [
            {"h2": "Launch time in your time zone", "blocks": [
                {"type": "table", "head": ["Time zone", "Launch date and time"], "rows": [
                    ["Pacific time (PST, US)", "Wednesday, November 4, 2026, 3:00 p.m. (Blizzard's figure)"],
                    ["UTC / London time", "Wednesday, November 4, 2026, 11:00 p.m."],
                    ["Paris time (CET)", "Thursday, November 5, 2026, 12:00 a.m. (overnight from the 4th to the 5th)"],
                ]},
                {"type": "note", "text": "Only the Pacific time comes from Blizzard. The other two rows are our conversion: daylight saving ends on October 25 in France and November 1 in the US, so Paris is 9 hours ahead of the US west coast on that date."},
            ]},
            {"h2": "Do you need to buy the game?", "blocks": [
                {"type": "p", "text": "No. According to Blizzard, World of Warcraft: Forever is available with an existing WoW subscription or game time, with no separate purchase. The Skyborne packs are optional: they unlock the new race, cosmetics and, for some, in-game perks. Details are on the Editions & prices page."},
            ]},
            {"h2": "Before launch", "blocks": [
                {"type": "list", "items": [
                    "October 27 to November 3: early character name reservation (up to 3) for holders of the Skyborne Heroic Pack or higher.",
                    "From October 20: Invite-A-Friend codes emailed, valid November 4 to 11.",
                ]},
            ]},
            {"h2": "After launch: the announced schedule", "blocks": [
                {"type": "list", "items": [
                    "December 9, 2026: raid unlock for Barrow Deeps (10-player), Hyjal Summit (20-player) and Onyxia's Lair (40-player).",
                    "Spring 2027: two more raids, one 10-player and one 20-player.",
                    "Summer 2027: a revamped iconic raid and a new raid.",
                    "Hardcore mode is announced for \"sometime between 2026 and 2027\", with no exact date.",
                ]},
                {"type": "note", "text": "This schedule comes only from Icy Veins. Blizzard did not repeat it in the announcements we consulted: treat it as provisional."},
            ]},
        ],
        "sources": ["blizz_pre", "icyveins", "wikipedia"],
    },
    "editions": {
        "title": "WoW: Forever editions and prices: Skyborne packs",
        "description": "Skyborne Heroic Pack, Epic Pack and Warcraft Forever Collection: what each edition contains, prices reported by the press, limited offer.",
        "kicker": "World of Warcraft: Forever · Editions",
        "h1": "WoW: Forever editions and prices",
        "intro": "The game is included with a WoW subscription. Three optional packs add the Skyborne race, cosmetics and, for two of them, 30 days of game time.",
        "sections": [
            {"h2": "The base game", "blocks": [
                {"type": "p", "text": "World of Warcraft: Forever is available with an existing WoW subscription or game time, with no separate purchase (Blizzard). The packs below are optional."},
            ]},
            {"h2": "Comparing the three packs", "blocks": [
                {"type": "table", "head": ["", "Skyborne Heroic Pack", "Skyborne Epic Pack", "Warcraft Forever Collection"], "rows": [
                    ["Skyborne race and Zephras Isle start", "Yes", "Yes", "Yes"],
                    ["30 days of game time from November 4", "No", "Yes", "Yes"],
                    ["Early name reservation (Oct 27 - Nov 3)", "Yes, 3 characters", "Yes", "Yes"],
                    ["Invite-A-Friend codes", "1", "3", "3"],
                    ["Warcraft III: Reforged and Forsaken Kingdom campaign", "No", "No", "Yes"],
                    ["Price reported by the press (US)", "not reported", "$59.99", "$79.99"],
                ]},
                {"type": "note", "text": "Prices do not appear in the Blizzard announcements we consulted, which point to the Battle.net shop. The dollar amounts come from the press (PC Gamer): check them in the shop before buying. Euro prices are not known here."},
            ]},
            {"h2": "What the Skyborne Heroic Pack contains", "blocks": [
                {"type": "list", "items": [
                    "Access to the Skyborne race and its Zephras Isle starting experience.",
                    "Early name reservation for 3 characters, October 27 to November 3.",
                    "A ground mount, the Cerulean Prideclaw.",
                    "A cosmetic, the Shen'dorei Skyseer's Garb, a Veteran Adventurer's Rucksack and a Shen'dorei Windwell toy.",
                    "Skyborne housing decor items.",
                    "One Invite-A-Friend launch code.",
                ]},
            ]},
            {"h2": "What the higher packs add", "blocks": [
                {"type": "list", "items": [
                    "Skyborne Epic Pack: everything in the Heroic Pack, plus 30 days of game time added from November 4, more cosmetics, tabards and pets, and two more Invite-A-Friend codes (3 in total).",
                    "Warcraft Forever Collection: everything in the Epic Pack, plus Warcraft III: Reforged, the Warcraft III Reforged: Forsaken Kingdom campaign and a Forsaken and Human figurine decor item. A limited-time bundle, available through January 11, 2027.",
                ]},
                {"type": "p", "text": "Invite-A-Friend codes are emailed from October 20, 2026 and are valid from November 4 to 11."},
            ]},
        ],
        "sources": ["blizz_pre", "pcgamer"],
    },
    "classes": {
        "title": "WoW: Forever classes and races: icons and factions",
        "description": "The nine classes and the races of WoW: Forever with their icons: Alliance, Horde and the Skyborne, two versions by faction. Sources cited.",
        "kicker": "World of Warcraft: Forever · Classes & races",
        "h1": "WoW: Forever classes and races",
        "intro": "The nine classes and the playable races of World of Warcraft: Forever, with their icons. Each class links to its talent calculator.",
        "sections": [
            {"h2": "The nine classes", "blocks": [
                {"type": "p", "text": "The game has nine classes: Druid, Hunter, Mage, Paladin, Priest, Rogue, Shaman, Warlock and Warrior (game client data, matched by the Warcraft Wiki). Class talents are rebalanced so that more choices are viable (Warcraft Wiki)."},
                {"type": "classcards"},
                {"type": "note", "text": "No official source details the classes one by one, so we are not writing specialization guides at this stage. The talent calculator, however, shows each class's real trees, read from the game client data."},
            ]},
            {"h2": "The playable races", "blocks": [
                {"type": "p", "text": "The game client lists the eight original WoW races and the Skyborne, the new race announced by Blizzard that comes with the Skyborne packs. The Skyborne exist in two versions, one per faction."},
                {"type": "racecards"},
                {"type": "note", "text": "The faction and full name of the two Skyborne versions come from the game client data, not from a Blizzard announcement: they may change with patches."},
            ]},
            {"h2": "New race-class combinations", "blocks": [
                {"type": "p", "text": "Wikipedia cites Forsaken Paladins and Dwarf Shamans, two combinations absent from the original game. The Warcraft Wiki lists more, but its list mixes in combinations already present in WoW Classic, so we are not repeating it until it is confirmed."},
            ]},
        ],
        "sources": ["wikipedia", "warcraftwiki", "icyveins", "blizz_pre"],
    },
    "progression": {
        "title": "Leveling 1-60 in WoW: Forever: dungeons and zones",
        "description": "WoW: Forever dungeons by level range, the new zones, raids and schedule. What is sourced for leveling from 1 to 60.",
        "kicker": "World of Warcraft: Forever · Leveling",
        "h1": "Leveling from 1 to 60 in WoW: Forever",
        "intro": "The level cap stays at 60. This page gathers what is known to plan your leveling: dungeons by level range, new zones and raids. A full quest route will follow after launch, once it can be verified.",
        "sections": [
            {"h2": "The nine dungeons, by level", "blocks": [
                {"type": "table", "head": ["Dungeon", "Location", "Levels", "Source"], "rows": EN_DUNGEONS},
                {"type": "note", "text": "Blizzard confirms the first two dungeons and their levels. The other seven come from the Warcraft Wiki (a community source): to be confirmed at launch."},
            ]},
            {"h2": "The new zones", "blocks": [
                {"type": "list", "items": [
                    "Zephras Isle: the Skyborne starting zone, playable from launch (Blizzard).",
                    "Mount Hyjal and Riverglades: two more announced new zones (Icy Veins, Wikipedia).",
                ]},
            ]},
            {"h2": "The raids", "blocks": [
                {"type": "list", "items": [
                    "The Barrow Deeps: a 10-player raid, 8 encounters, beneath Mount Hyjal, with entrances connected to Mount Hyjal, Winterspring and Blackmaw Hold (Blizzard, Wowhead).",
                    "Hyjal Summit: a 20-player raid, 13 encounters, at the summit of Mount Hyjal near Nordrassil; several paths open after the first boss (Blizzard, Wowhead).",
                    "Onyxia's Lair: a 40-player raid in Dustwallow Marsh. Every player needs the Drakefire Amulet (a faction-specific attunement quest chain) and some fire resistance (Blizzard, Wowhead).",
                ]},
                {"type": "p", "text": "Weekly lockout, all raids of a region resetting together: Europe on Wednesdays at 04:00 GMT, North America on Tuesdays at 07:00 PST, Korea on Thursdays at 08:00 KST, Taiwan on Thursdays at 07:00 CST (Blizzard, December 4, 2026). The raids open on December 9, 2026 at 23:00 PST."},
                {"type": "list", "items": [
                    "Barrow Deeps: the last three bosses sit behind a door whose key is crafted with a reputation. Blizzard expects it to take more than a week to open, so five of the eight bosses in the first week (WoW: Forever podcast, via Wowhead).",
                    "Onyxia is not a 1:1 copy of 2004: the fight is tuned up for Forever and mechanics such as Deep Breath were cleaned up. Blizzard advises bringing a full 40 early on (WoW: Forever podcast, via Wowhead).",
                ]},
                {"type": "p", "text": "All three raids have been open since December 9, 2026. Encounters are listed by the \"Conqueror of the Deeps\" and \"Conqueror of the Wilds\" achievements in the Wowhead Forever database (list order, not a confirmed fight order)."},
                {"type": "table", "head": ["Raid", "Encounters"], "rows": [
                    ["The Barrow Deeps (10-player)", "Chillhowl, Khalith the Dreadspinner, Amethrax, Ravus and Darlissa, Elder Tangleclaw, Well of Sorrow, Del'lynar Songwood, Sonya Darkhallow"],
                    ["Hyjal Summit (20-player)", "Bandalar, Time-Lost Battalion, Old Gloomlurker, Kathris the Haunted, Elder Minderel, Council of Thorns, The Wild King, Ancient of Decay, Sylvestris Dusksong, Gharalis the Abyssal, Anara Chillwind, Tracker Stillwind, Nythus the Dreambound"],
                ]},
                {"type": "note", "text": "Loot per boss for all three raids, with stats, item level and drop rate, is on the Raids pages (Raids in the WoW: Forever menu)."},
                {"type": "p", "text": "The schedule for the later raids, in spring and summer 2027, is on the Release page."},
            ]},
        ],
        "sources": ["warcraftwiki", "icyveins", "wikipedia", "wowhead", "wowhead_raids"],
    },
    "faq": {
        "title": "WoW: Forever FAQ: release, price, differences",
        "description": "Answers about WoW: Forever: release date, buying, level cap, differences from WoW Classic. Sources cited.",
        "kicker": "World of Warcraft: Forever · FAQ",
        "h1": "FAQ: World of Warcraft: Forever",
        "intro": "The most common questions about World of Warcraft: Forever, answered from official announcements and cited sources.",
        "faq": [
            ("What is World of Warcraft: Forever?",
             "A separate branch of World of Warcraft that runs alongside modern WoW and WoW Classic. It is set during the game's first year, in a separate continuity, and expands the original Azeroth with new content while keeping the level cap at 60."),
            ("When does WoW: Forever launch?",
             "On November 4, 2026 at 3:00 p.m. Pacific time, according to Blizzard. That is midnight in Paris, overnight from November 4 to 5."),
            ("Do I need to buy the game?",
             "No. It is available with an existing WoW subscription or game time. The Skyborne packs are optional."),
            ("What is the level cap?",
             "60, kept long-term: progression comes through new activities, stories, abilities and systems rather than extra levels."),
            ("How does it differ from WoW Classic?",
             "Classic recreates the original game. Forever extends it: over 1,000 new quests, nine dungeons, two raids, a new race and new race-class combinations."),
            ("Is Hardcore mode planned?",
             "Icy Veins announces it \"sometime between 2026 and 2027\", with no exact date."),
            ("Is BrokenMeta.gg affiliated with Blizzard?",
             "No. It is an independent site that cites its sources and flags what is not confirmed."),
        ],
        "sections": [],
        "sources": ["blizz_pre", "wikipedia", "icyveins", "pcgamer"],
    },
}

PAGES = {"fr": PAGES_FR, "en": PAGES_EN}

UI = {
    "fr": {"sources": "Sources", "sources_note": "Informations vérifiées le 20 septembre 2026. Les points qui ne viennent que d'un wiki communautaire ou d'une seule source sont signalés dans le texte.",
           "countdown": "Sortie dans", "days": "jours", "hours": "heures", "minutes": "minutes", "seconds": "secondes", "live": "Le jeu est sorti !",
           "launch_line": "Lancement le 4 novembre 2026, 15 h (heure du Pacifique) — minuit à Paris",
           "breadcrumb_home": "Accueil", "section": "World of Warcraft: Forever",
           "cta_calc": "Calculateur de talents", "pick_spec": "Choisir sa spécialisation", "talents_n": "talents", "specs_word": "Spécialisations", "new_race": "Nouvelle race",
           "share_hook": "Aide-nous à améliorer la précision de nos données en partageant les tiennes !",
           "share_sub": "Notre addon gratuit BrokenMeta affiche la valeur en DPS de chaque objet, repère tes améliorations, trouve les artisans connectés et relève les vraies valeurs de WoW: Forever et les prix de l'hôtel des ventes. Envoi anonyme, en deux clics.",
           "share_cta": "Partager mes données",
           "addon_cta": "Télécharger l'addon sur CurseForge", "addon_more": "Découvrir l'addon",
           "ranking_h2": "Classement DPS niveau 60", "ranking_wip_tag": "Simulation",
           "ranking_intro": "Chaque spécialisation est simulée par notre simulateur de niveau 60 : un boss immobile, 180 secondes, les buffs et consommables de raid de sa famille, et le meilleur équipement que l'optimiseur trouve parmi les objets connus de la bêta, avec leurs effets (bijoux, procs, panoplies). La couleur est celle de la classe. Ce sont des résultats de simulation, pas de vrais logs : le moteur reprend les mécaniques de Classic partout où WoW: Forever n'a pas encore livré ses valeurs (elles sont signalées « hypothèse » dans le simulateur), et le classement bougera avec le jeu.",
           "ranking_note": "Le détail de chaque spécialisation, ses talents et son équipement se règlent dans le simulateur DPS. Enchantements et raids non encore pris en compte : peu d'objets de raid sont connus avant la sortie. Les stats de base du niveau 60 sont des estimations signalées dans le simulateur.",
           "ranking_tank_h2": "Tanks : menace par seconde (TPS)", "ranking_tank_tag": "Tank"},
    "en": {"sources": "Sources", "sources_note": "Information checked on September 20, 2026. Points that only come from a community wiki or a single source are flagged in the text.",
           "countdown": "Launch in", "days": "days", "hours": "hours", "minutes": "minutes", "seconds": "seconds", "live": "The game is out!",
           "launch_line": "Launching November 4, 2026, 3:00 p.m. Pacific time — midnight in Paris",
           "breadcrumb_home": "Home", "section": "World of Warcraft: Forever",
           "cta_calc": "Talent calculator", "pick_spec": "Pick a specialization", "talents_n": "talents", "specs_word": "Specializations", "new_race": "New race",
           "share_hook": "Help us make our data more accurate by sharing yours!",
           "share_sub": "Our free BrokenMeta addon shows every item's DPS value, spots your upgrades, finds online crafters and records WoW: Forever's real values and auction house prices. Anonymous, sent in two clicks.",
           "share_cta": "Share my data",
           "addon_cta": "Get the addon on CurseForge", "addon_more": "About the addon",
           "ranking_h2": "Level 60 DPS ranking", "ranking_wip_tag": "Simulation",
           "ranking_intro": "Every specialization is run through our level-60 simulator: a stationary boss, 180 seconds, the raid buffs and consumables of its family, and the best gear the optimizer finds among the items known from the beta, with their effects (trinkets, procs, set bonuses). The color is the class color. These are simulation results, not real logs: the engine uses Classic mechanics wherever WoW: Forever has not shipped its values yet (they are flagged as assumptions in the simulator), and the ranking will move with the game.",
           "ranking_note": "Each specialization's details, talents and gear can be set in the DPS simulator. Enchants and raids are not factored in yet: few raid items are known before launch. Level-60 base stats are estimates, flagged in the simulator.",
           "ranking_tank_h2": "Tanks: threat per second (TPS)", "ranking_tank_tag": "Tank"},
}


def check() -> None:
    """Fail loudly on SEO length limits and structural slips (run by the build)."""
    for lang, pages in PAGES.items():
        assert set(pages) == {slug for slug, _, _ in NAV}, lang
        for slug, p in pages.items():
            assert len(p["title"]) <= 60, (lang, slug, len(p["title"]))
            assert len(p["description"]) <= 155, (lang, slug, len(p["description"]))
            for key in p["sources"]:
                assert key in SOURCES, key
            for sec in p["sections"]:
                for b in sec["blocks"]:
                    assert b["type"] in {"p", "list", "table", "facts", "note", "cards", "classcards", "racecards"}, b["type"]
    assert len(PAGES["fr"]["faq"]["faq"]) == len(PAGES["en"]["faq"]["faq"])


# Raid page questions seen in Search Console (2026-11-27: "is molten core in wow forever"). Source: Wowhead's Forever overview, "New Raids" section
# (read 2026-11-27): December 9, 2026 = The Barrow Deeps (10), Hyjal Summit (20), Onyxia's Lair (40); Molten Core is in the game data but not announced.
# Update the answers when Blizzard announces a date. {loc}, {quest}, {lvl} come from data/wow_raids/raids.json.
RAID_FAQ = {
    "barrow-deeps": {
        "fr": [
            ("Quand ouvre The Barrow Deeps dans WoW Forever ?", "Le raid est ouvert depuis le 9 décembre 2026 (23:00 GMT en Europe, 15:00 PST en Amérique du Nord), avec un verrouillage hebdomadaire : réinitialisation le mercredi à 04:00 GMT en Europe."),
            ("Combien de joueurs et de boss dans The Barrow Deeps ?", "10 joueurs, niveau 60, 8 boss. Les 3 derniers (Well of Sorrow, Del'lynar Songwood, Sonya Darkhallow) sont derrière une porte verrouillée."),
            ("Comment ouvrir la porte des 3 derniers boss ?", "Avec la Brooch of the Wardens : chacun des 5 premiers boss donne un fragment, et la broche ne se fabrique qu'avec assez de réputation auprès de The Watchers. Blizzard s'attend à ce qu'il faille plus d'une semaine pour y arriver."),
            ("Où est l'entrée de The Barrow Deeps ?", "{loc}."),
        ],
        "en": [
            ("When does The Barrow Deeps open in WoW Forever?", "The raid has been open since December 9, 2026 (23:00 GMT in Europe, 15:00 PST in North America), with a weekly lockout: it resets on Wednesday at 04:00 GMT in Europe and Tuesday at 07:00 PST in North America."),
            ("How many players and bosses in The Barrow Deeps?", "10 players, level 60, 8 bosses. The last 3 (Well of Sorrow, Del'lynar Songwood, Sonya Darkhallow) are behind a locked door."),
            ("How do you open the door to the last 3 bosses?", "With the Brooch of the Wardens: each of the first 5 bosses drops a fragment, and the brooch can only be made with enough reputation with The Watchers. Blizzard expects it to take more than a week."),
            ("Where is the entrance to The Barrow Deeps?", "{loc}."),
        ],
    },
    "hyjal-summit": {
        "fr": [
            ("Quand ouvre Hyjal Summit dans WoW Forever ?", "Le raid est ouvert depuis le 9 décembre 2026, avec un verrouillage hebdomadaire : réinitialisation le mercredi à 04:00 GMT en Europe."),
            ("Combien de joueurs et de boss dans Hyjal Summit ?", "20 joueurs, niveau 60, 13 boss. Après le premier boss, plusieurs chemins sont possibles ; le raid finit sur The Wild King."),
            ("Faut-il une quête d'accès pour Hyjal Summit ?", "Non, aucune harmonisation. L'entrée est au sommet du mont Hyjal : {loc}."),
            ("Quel légendaire tombe dans Hyjal Summit ?", "Taldramir, the Whispering Wood, un bâton légendaire pour les soigneurs, obtenu par un effort de groupe. Les étapes pour l'obtenir ne sont pas encore connues."),
        ],
        "en": [
            ("When does Hyjal Summit open in WoW Forever?", "The raid has been open since December 9, 2026, with a weekly lockout: it resets on Wednesday at 04:00 GMT in Europe and Tuesday at 07:00 PST in North America."),
            ("How many players and bosses in Hyjal Summit?", "20 players, level 60, 13 bosses. After the first boss several paths are possible; the raid ends on The Wild King."),
            ("Do you need an attunement for Hyjal Summit?", "No attunement. The entrance is at the top of Mount Hyjal: {loc}."),
            ("Which legendary drops in Hyjal Summit?", "Taldramir, the Whispering Wood, a legendary staff for healers, earned through a group effort. The steps to get it are not known yet."),
        ],
    },
    "onyxias-lair": {
        "fr": [
            ("Quand ouvre le Repaire d'Onyxia dans WoW Forever ?", "Le raid est ouvert depuis le 9 décembre 2026. Contrairement au verrouillage de 5 jours de Classic, Onyxia ne se tue plus qu'une fois par semaine (réinitialisation le mercredi à 04:00 GMT en Europe)."),
            ("Faut-il une harmonisation pour Onyxia ?", "Oui : chaque joueur doit avoir le Drakefire Amulet dans ses sacs (pas en banque). Elle conclut une chaîne de quêtes propre à chaque faction, qui passe par le pic Rochenoire et finit sur le général Drakkisath."),
            ("Combien de joueurs pour Onyxia ?", "40 joueurs, niveau 60, un seul boss en trois phases : au sol de 100 à 65 %, en vol de 65 à 40 %, puis au sol avec peur et éruptions de lave jusqu'à la fin. Blizzard conseille de monter sa résistance au feu."),
            ("Où est l'entrée du Repaire d'Onyxia ?", "{loc}."),
        ],
        "en": [
            ("When does Onyxia's Lair open in WoW Forever?", "The raid has been open since December 9, 2026. Unlike Classic's 5-day lockout, Onyxia can now only be killed once a week (reset on Wednesday at 04:00 GMT in Europe, Tuesday at 07:00 PST in North America)."),
            ("Do you need an attunement for Onyxia?", "Yes: every player needs the Drakefire Amulet in their bags (not the bank). It ends a faction-specific quest chain through Blackrock Spire that finishes on General Drakkisath."),
            ("How many players for Onyxia?", "40 players, level 60, a single boss in three phases: on the ground from 100 to 65 %, in the air from 65 to 40 %, then on the ground with fear and lava eruptions to the end. Blizzard advises stacking fire resistance."),
            ("Where is the entrance to Onyxia's Lair?", "{loc}."),
        ],
    },
    "molten-core": {
        "fr": [
            ("Le Cœur du Magma est-il dans WoW Forever ?", "Le Cœur du Magma est dans les données du jeu : Wowhead Forever liste la zone, ses boss et son butin, et c'est de là que vient cette page. En revanche, Blizzard ne l'a pas annoncé parmi les raids de lancement : le 9 décembre 2026 ouvrent The Barrow Deeps (10 joueurs), Hyjal Summit (20 joueurs) et le Repaire d'Onyxia (40 joueurs)."),
            ("Quand ouvre le Cœur du Magma dans WoW Forever ?", "Aucune date n'est annoncée à ce jour (vérifié le 27 novembre 2026). Cette page sera mise à jour dès que Blizzard en donnera une."),
            ("Comment accéder au Cœur du Magma ?", "Entrée, d'après les données du jeu : {loc}. L'accès demande la quête « {quest} » (niveau {lvl} requis)."),
        ],
        "en": [
            ("Is Molten Core in WoW Forever?", "Molten Core is in the game data: Wowhead Forever lists the zone, its bosses and its loot, which is where this page comes from. Blizzard has not announced it among the launch raids, though: on December 9, 2026 The Barrow Deeps (10 players), Hyjal Summit (20 players) and Onyxia's Lair (40 players) open."),
            ("When does Molten Core open in WoW Forever?", "No date has been announced so far (checked on November 27, 2026). This page will be updated as soon as Blizzard gives one."),
            ("How do you get into Molten Core?", "Entrance, according to the game data: {loc}. Access requires the quest \"{quest}\" (level {lvl} required)."),
        ],
    },
}

