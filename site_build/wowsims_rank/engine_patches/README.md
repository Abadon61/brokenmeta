# Correctifs locaux du moteur WoWSims Forever

Base : wowsims/forever, commit 1d4cfda507c6490d556ca3ab71c25913f69166a2. Patch : `git apply --ignore-whitespace 2026-12-23_sim.patch`.

Contenu : changements Mage locaux (sim/mage, sorts) et nerf du 22 decembre (Dragonbreath Chili, Shadow Oil, Frost Oil : coefficients retires).
Fichiers nouveaux, a copier sans le `.txt` : `tuning_dec22_bm.go.txt` dans `sim/mage/`, `dbpack_main.go.txt` vers `cmd/dbpack/main.go`.
Non inclus : assets/database (db.bin, db.json), regenere par patch_items.py. Les commandes bmbatch et bmstat sont dans `../bmbatch/`.
