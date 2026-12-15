/* Which pieces of the spec guides' 3D mannequin cannot be shown? Run it after a build whenever the guides' gear changes.
 *
 *   node check_guides.js [distDir] [outDir]
 *
 * Reads the mannequin data of every built guide (distDir/wow-forever/guides/<class>/<spec>/index.html, default ../dist) and checks each visible piece
 * against ../transmog_assets: catalogue row, packed appearance, models, textures (those named inside the models too).
 * With outDir: writes items.json (item ids to add) and textures.json (texture ids missing, over ALL baked models). To bake what is missing:
 *   py -3.11 ../../wow_transmog_catalog_build.py --add <outDir>/items.json      add the items to the catalogue
 *   node list_item_assets.js paths.json items.json   then  node fetch_files.js paths paths.json
 *   node list_item_files.js <dir> items.json         then  node fetch_files.js m2 <dir>/m2.json ; node fetch_files.js textures <dir>/textures.json
 *   node bake_models.js <dir>/m2.json skins.json embedded.json   ->  node fetch_files.js skin skins.json   ->  bake_models.js again
 *   node fetch_files.js textures embedded.json       then  py -3.11 recompress_textures.py <dir>/textures.json embedded.json
 *   node pack_item_meta.js ; copy data/wow_transmog_catalog.json to ../transmog_assets/catalog.json (bake_meta.js does it too, with the whole cache) */
'use strict';
const fs = require('fs'), path = require('path'), zlib = require('zlib');
const DIST = process.argv[2] || path.join(__dirname, '..', 'dist'), OUT = process.argv[3], A = path.join(__dirname, '..', 'transmog_assets');
const json = (f) => JSON.parse(fs.readFileSync(f, 'utf8'));
const cat = json(path.join(A, 'catalog.json')), byId = new Map(cat.items.map(r => [r[0], r]));
const ids = (d) => new Set(fs.readdirSync(path.join(A, d)).map(f => +f.split('.')[0]));
const textures = ids('textures'), models = ids('models'), packs = {}, inModel = {};
const pack = (k) => packs[k] || (packs[k] = json(path.join(A, 'items', k + '.json')));
function embedded(id) {                 // textures named inside a baked model
  if (inModel[id]) return inModel[id];
  const b = zlib.gunzipSync(fs.readFileSync(path.join(A, 'models', id + '.tmc.gz')));
  return (inModel[id] = JSON.parse(b.slice(4, 4 + b.readUInt32LE(0)).toString('utf8')).textures.filter(t => t[0] === 0 && t[1]).map(t => t[1]));
}
const ARMOR = { 'Tête': 1, 'Épaules': 3, 'Torse': 5, 'Taille': 6, 'Jambes': 7, 'Pieds': 8, 'Poignets': 9, 'Mains': 10, 'Dos': 16 }, HELD = ['Main droite', 'Main gauche', 'Distance'];
const G = path.join(DIST, 'wow-forever', 'guides'), toAdd = new Set(); let pages = 0, without = [], seen = 0, bad = 0;
for (const cl of fs.readdirSync(G)) for (const sp of fs.statSync(path.join(G, cl)).isDirectory() ? fs.readdirSync(path.join(G, cl)) : []) {
  const f = path.join(G, cl, sp, 'index.html'); if (!fs.existsSync(f)) continue;
  const m = fs.readFileSync(f, 'utf8').match(/id="axArmoryData">([\s\S]*?)<\/script>/);
  if (!m) { without.push(cl + '/' + sp); continue; }
  pages++; const out = []; let n = 0;
  for (const it of JSON.parse(m[1]).items) {
    const held = HELD.includes(it.slot); if (!held && !ARMOR[it.slot]) continue;
    n++; seen++;
    const r = byId.get(it.itemId), say = (t) => out.push(`   ${it.slot}: ${it.itemId} ${it.name}: ${t}`);
    if (!r) { say('not in the catalogue'); toAdd.add(it.itemId); continue; }
    const e = pack(held ? 'weapon' : 'armor-' + (it.slot === 'Torse' && r[5] === 20 ? 20 : ARMOR[it.slot]))[r[8]];
    if (!e) { say('appearance ' + r[8] + ' not packed'); toAdd.add(it.itemId); continue; }
    const miss = new Set(), tex = Object.values(e.Textures || {}).concat(...Object.values(e.TextureFiles || {}).map(l => l.map(x => x.FileDataId)));
    for (const x of [].concat(...Object.values(e.ModelFiles || {}))) { if (models.has(x.FileDataId)) tex.push(...embedded(x.FileDataId)); else { miss.add('model ' + x.FileDataId); toAdd.add(it.itemId); } }
    for (const t of tex) if (t && !textures.has(t)) miss.add('texture ' + t);
    if (miss.size) say('missing ' + [...miss].join(', '));
  }
  bad += out.length; console.log(`${cl}/${sp}: ${n - out.length}/${n}`); if (out.length) console.log(out.join('\n'));
}
const lost = new Set(); for (const id of models) for (const t of embedded(id)) if (!textures.has(t)) lost.add(t);
console.log(`\n${pages} guides with a mannequin (none: ${without.join(', ') || '-'}); ${seen - bad}/${seen} pieces complete; ${toAdd.size} items to add; ${lost.size} textures named inside the ${models.size} models are missing`);
if (OUT) { fs.mkdirSync(OUT, { recursive: true }); fs.writeFileSync(path.join(OUT, 'items.json'), JSON.stringify([...toAdd])); fs.writeFileSync(path.join(OUT, 'textures.json'), JSON.stringify([...lost])); }
