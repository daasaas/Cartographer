// Build a Magna Urbis V2 project (.muproj) of Midyekapı from our own layout, with Magna Urbis's own importer.
// Run from <magna-urbis>/web:  npx vite-node /home/user/midyekapi-map/mu/make_muproj.mjs -- <layout.json> <dem.bin> <out.muproj> [culture]
// Nothing upstream is modified: this calls importOsm (the code behind the app's OpenStreetMap dialog) with a
// hand-made OSM extract and our own relief (the mussel rock) instead of downloaded data, then writes the project
// the same way the repository's scripts/osm_probe.mjs does.
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import zlib from 'node:zlib';

const args = process.argv.slice(2).filter(a => a !== '--');
const [layoutPath, demPath, outPath, cultureArg] = args;
const WEB = process.cwd();
const { osmProjection } = await import(resolve(WEB, 'src/v2/osm/osmSources.ts'));
const { importOsm } = await import(resolve(WEB, 'src/v2/osm/osmImport.ts'));
const { V2_ENGINE_VERSION } = await import(resolve(WEB, 'src/v2/cache.ts'));
const validate = await import(resolve(WEB, 'src/v2/project.ts'));

const layout = JSON.parse(readFileSync(layoutPath, 'utf8'));
const demBytes = readFileSync(demPath);
const elevations = new Float32Array(demBytes.buffer.slice(demBytes.byteOffset, demBytes.byteOffset + demBytes.byteLength));
if (elevations.length !== layout.grid * layout.grid) throw new Error(`DEM has ${elevations.length} cells, expected ${layout.grid ** 2}`);

// A neutral, made-up anchor on Earth: only Magna Urbis's local projection uses it (our relief replaces any DEM).
const options = { lat: 10.0, lon: 60.0, size: layout.size, grid: layout.grid, zoom: 15, name: 'Midyekapı', culture: cultureArg || 'swahili-stone-town', importBuildings: true };
const { toLatLon } = osmProjection({ lat: options.lat, lon: options.lon, size: options.size });
const ll = ([x, y]) => {
  const p = toLatLon(x, y);
  return { lat: p.lat, lon: p.lon };
};
let id = 1;
const elements = [];
for (const f of layout.features) {
  if (f.type === 'node') elements.push({ type: 'node', id: id++, ...ll(f.coords[0]), tags: f.tags });
  else if (f.type === 'way') elements.push({ type: 'way', id: id++, tags: f.tags, geometry: f.coords.map(ll) });
  else if (f.type === 'relation')
    elements.push({
      type: 'relation',
      id: id++,
      tags: f.tags,
      members: [{ type: 'way', ref: id++, role: 'outer', geometry: f.outer.map(ll) }, ...f.inner.map(r => ({ type: 'way', ref: id++, role: 'inner', geometry: r.map(ll) }))],
    });
}
const osm = { elements, osm3s: { timestamp_osm_base: '2026-12-12T00:00:00Z' } };
const result = importOsm({ osm, elevations, options, cropToSquare: false });
const { settings, world, source, summary, log } = result;
for (const line of log) console.log(line);
validate.validateSettings(settings);
validate.validateWorld(world);
console.log('V2 validators: settings and world OK');
// ---------- what the importer leaves out, set on its result (data only; no Magna Urbis code is changed) ----------
// Walls: Magna Urbis draws a town's walls from the enclosures of its town layout, which the importer leaves empty, so
// the OSM walls were loaded but never drawn. Our walls go in as one enclosure (see export_osm.py).
const town = world.debug?.v2RustCities?.main;
if (layout.enclosure && town?.layouts?.[0]) {
  town.layouts[0].enclosures = [layout.enclosure];
  console.log(`walls: 1 enclosure, ${layout.enclosure.towers.length} towers, ${layout.enclosure.gatehouses.length} openings, ${layout.enclosure.outworks.length} works`);
}
// Population: canon (~16,000, half of them outside the walls), not the importer's 3.5 people per house.
if (layout.population) {
  const pop = layout.population;
  settings.options.population = pop;
  if (world.options) world.options.population = pop;
  for (const place of settings.region?.placement?.list ?? []) place.population = pop;
  for (const s of world.settlements ?? []) s.population = pop;
  if (world.urban) world.urban.population = pop;
}
// Place names: Magna Urbis shows 'quarter' names only in a narrow zoom band; ours are the map's landmarks and districts,
// so they stay visible at every zoom (overlapping ones are still dropped by the label placer).
// The town's own name too, placed first so it is never the one dropped.
for (const e of world.names?.entries ?? []) if (e.kind === 'quarter' || e.kind === 'town') e.forceVisible = true;
// Display biome: dry open ground with scattered dark trees (no grass, no leafy woods), closest to the brief.
settings.appearance = { ...settings.appearance, biome: 'steppe' };
// The importer's notice says OpenStreetMap + AWS; neither was used. 'osm.attribution' must stay set: it is what keeps
// our own (Turkish) names from being regenerated.
const honest = 'Midyekapı: hand-drawn layout (Cartographer), loaded through the OpenStreetMap importer. No OpenStreetMap or AWS data used.';
world.stats['v2.compositionNotice'] = honest;
world.stats['osm.attribution'] = 'Hand-drawn layout (Cartographer); no OpenStreetMap data';
world.stats['dem.attribution'] = 'Hand-made relief (mussel rock)';
world.stats['dem.source'] = 'Hand-made relief (Cartographer)';
validate.validateSettings(settings);
validate.validateWorld(world);
// Say where the data really comes from (the importer's notice assumes OpenStreetMap + AWS).
source.attribution = { osm: 'Hand-drawn layout (Cartographer project), imported through the OpenStreetMap importer', dem: 'Hand-made relief (mussel rock)' };

// ---------- .muproj writer (format of web/src/v2/projectBinary.ts, as in scripts/osm_probe.mjs) ----------
const projectFile = { format: 'magna-urbis-v2', version: 1, engine: V2_ENGINE_VERSION, settings, world, mods: [], source };
const blocks = [],
  indices = new Map();
const skeleton = Buffer.from(
  JSON.stringify(projectFile, (_key, value) => {
    if (ArrayBuffer.isView(value)) {
      let index = indices.get(value);
      if (index === undefined) {
        index = blocks.length;
        indices.set(value, index);
        blocks.push(value);
      }
      return { $mub: index, type: value.constructor.name, length: value.length };
    }
    if (typeof value === 'number' && !Number.isFinite(value)) return { $mu: 'number', value: String(value) };
    return value;
  }),
  'utf8',
);
const parts = [Buffer.alloc(4), skeleton];
parts[0].writeUInt32LE(skeleton.length, 0);
let offset = 4 + skeleton.length;
for (const block of blocks) {
  const start = Math.ceil(offset / 8) * 8;
  if (start > offset) parts.push(Buffer.alloc(start - offset));
  parts.push(Buffer.from(block.buffer, block.byteOffset, block.byteLength));
  offset = start + block.byteLength;
}
const MAGIC = Buffer.from([0x4d, 0x55, 0x50, 0x52, 0x4f, 0x4a, 0, 1]);
writeFileSync(outPath, Buffer.concat([MAGIC, zlib.gzipSync(Buffer.concat(parts), { level: 6 })]));
console.log(`Wrote ${outPath}\n  ${Object.entries(summary).map(([k, v]) => `${k} ${v}`).join(', ')}`);
