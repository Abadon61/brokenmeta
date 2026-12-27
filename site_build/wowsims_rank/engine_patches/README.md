# Correctifs locaux du moteur WoWSims Forever

Base : wowsims/forever, commit 1d4cfda507c6490d556ca3ab71c25913f69166a2. Patch : `git apply --ignore-whitespace 2026-12-27_sim.patch` (il contient aussi le precedent, garde pour memoire).

Contenu : changements Mage locaux (sim/mage, sorts) et nerf du 22 decembre (Dragonbreath Chili, Shadow Oil, Frost Oil : coefficients retires).
Fichiers nouveaux, a copier sans le `.txt` : `tuning_dec22_bm.go.txt` dans `sim/mage/`, `dbpack_main.go.txt` vers `cmd/dbpack/main.go`.
Non inclus : assets/database (db.bin, db.json), regenere par patch_items.py. Les commandes bmbatch et bmstat sont dans `../bmbatch/`.

27 decembre : coefficients de puissance des sorts retires sur 23722 (Arcane Infused Gem), 14795, 23580 (Bloodfang) et 16599 (Shahram). 27635, 24251, 24254, 15536 et 15117 n'existent pas dans le moteur. Arcanum of Rapidity (2543) donne 1 % de hate des sorts : dans patch_items.py.
