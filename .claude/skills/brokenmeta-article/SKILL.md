---
name: brokenmeta-article
description: Write or rework a BrokenMeta.gg news article (WoW Forever, TFT, LoL) the way a professional games journalist would - inverted pyramid, short lede, "L'essentiel" box, original analysis from our own simulators and data, FR first then EN. Use when the user asks for an article, a brief, to rework articles, or to turn new patch notes / hotfixes / Wowhead news into site content.
---

# BrokenMeta article skill

Built 2026-12-05 from: journalism newswriting guides (inverted pyramid, summary lede, short paragraphs),
Google Search Central "Creating helpful, reliable, people-first content" (originality, value added over the
source, honest titles, E-E-A-T: trust first), and patch-notes article practice (group changes, player point of view,
scannable headings). Applies to `site_build/wow_articles*.py` (format documented at the top of `wow_articles.py`).

## 0. Before writing: is there a story, and what do WE add?
- One article = one news item the reader cares about (a class/item change, a raid date, a system rule).
  Class or item buff/nerf -> full `article`. Anything else important -> `brief` (needs `links`, else noindex).
- Google's test: "do you add original value, or just rewrite someone else's news?" Our value is
  numbers nobody else has: sim60 / WoWSims DPS and TPS before vs after, our tier list rank, our dungeon / raid
  data, our guides. If an article has no such added value, make it a brief that sends the reader to our tools.
- User rule, 2026-12-27: a brief is a real, detailed article too: intro, context, what changed, explanation, what to do, conclusion.
  It must teach the reader something. The conclusion gives the decision (who, what), it does not repeat the lede.
  Name every item, spell and quest with `{item:id|icon|Name}` / `{spell:..}` / `{quest:..}` (icon + Wowhead tooltip), specs with
  `{spec:mage-fire}`, and use a visual block (`duel`, `bars`, `cards`, `table`) as soon as there are figures.
- Read the primary source (Blizzard post, then Wowhead/MMO-Champion). Note the date each change goes live.
  Never invent a number. Anything not in the source or our simulators is flagged ("non chiffré", "ASSUMED").

## 1. Headline (title + h1)
- Factual, specific, no clickbait, no exaggeration (Google penalises shocking titles): who + what + the number.
  Ex: "Voleur buffé le 7 décembre dans WoW Forever : +16 % de DPS en Combat, simulé".
- `title` <= 60 characters (enforced by wow_articles.check()), main keyword first ("WoW Forever" + class/spec/system).
- `h1` may be a bit longer and friendlier than `title`; never the same clickbait.
- `description` (meta): 120-155 characters (enforced, max 155), the key fact + the number + why click (our simulation).

## 2. Lede (lede) - inverted pyramid
- 2-3 sentences, about 40-60 words. Answers WHAT changed, WHO is affected, WHEN it goes live, and the ONE
  number that matters. The reader who stops here must have the essential.
- Do not open with context or history ("Depuis le lancement...") - open with the news.

## 3. "L'essentiel" / "Key takeaways" box (`summary`)
- 3-4 bullets right under the lede, each one line, each with a verdict or a number
  (use {up}/{nerf}/{eq} and [up]..[/up] colouring). It is what scanners read.

## 4. Body - descending importance, scannable
Order of h2 sections for a tuning article:
1. The numbers (our simulation: `bars` + `table`) - the thing only we have, as high as possible.
2. All the changes, grouped by class/spec (`cards` for the 3-4 big ones, `list` for the full list).
3. "Ce que ça change pour toi" - concrete advice: build, talents, which spec to play, what to farm.
4. What we did not simulate and why (honesty = trust).
Rules:
- Paragraphs of 1-3 sentences. One idea per paragraph. Lists for anything enumerable.
- h2 = a question or statement a player would search ("Combien de DPS gagne le Voleur ?"), with keywords.
- Player point of view, second person "tu" (FR) / "you" (EN), active voice, present tense.
- Every number has its unit and its context (level 60, preset, 180 s fight, iterations).
- Spell names: French name then English in parentheses the first time (FR), English (EN).
- No filler, no conclusion that only repeats the lede, no word-count padding.

## 5. Trust (E-E-A-T)
- `sources`: Blizzard first, then Wowhead / MMO-Champion, with the date in the label.
- `note` with the method: engine (sim60 or WoWSims commit), preset, fight length, iterations, date.
- Say clearly what is announced vs live ("annoncé pour le 7 décembre", "en ligne depuis le 4").
- `updated` moves only when the content really changes.

## 6. FAQ and links
- 2-4 FAQ entries = the real questions players type ("Le Voleur est-il buff dans WoW Forever ?"), answered in
  1-2 sentences with the number.
- `links` to our own pages: guide of each spec touched, tier list, simulator, raid/dungeon page.

## 7. EN version
- Same structure and numbers, written natively (not word for word), English game names, "you".

## 8. Checklist before handing over
- [ ] lede answers what/who/when/how much in <= 60 words
- [ ] summary box present (3-4 lines)
- [ ] every number from a source or our simulator output (file + date noted)
- [ ] title honest, <= 60 chars, keyword first; description <= 155 chars
- [ ] h2s scannable; paragraphs <= 3 sentences
- [ ] sources + method note; announced vs live stated
- [ ] FR and EN both complete; links to our pages
- [ ] new articles `draft: True` unless the user asked to publish; build, check desktop + mobile, never commit/deploy unprompted
