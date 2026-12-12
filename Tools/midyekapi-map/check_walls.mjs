// Run Magna Urbis's own wall builders (2D plan detail, 3D meshes) on our enclosure. cwd = <magna-urbis>/web.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
const file = process.argv[process.argv.length - 1];
const { wallDetail } = await import(resolve(process.cwd(), 'src/render/cityWalls.ts'));
const { city3dWalls } = await import(resolve(process.cwd(), 'src/render/city3d/walls.ts'));
const e = JSON.parse(readFileSync(file, 'utf8')).enclosure;
const d = wallDetail(e);
if (!d) throw new Error('no wall detail: Magna Urbis would draw the plain closed ring');
const len = pts => pts.reduce((s, p, i) => (i ? s + Math.hypot(p.x - pts[i - 1].x, p.y - pts[i - 1].y) : 0), 0);
console.log('2D curtain pieces:', d.pieces.map(p => `${Math.round(len(p.points))} m${p.water ? ' (water)' : ''}`).join(', '));
console.log('2D gate gaps:', d.gates.length, ' polys:', Object.entries(d.polys.reduce((m, p) => ((m[p.cat] = (m[p.cat] ?? 0) + 1), m), {})).map(([k, v]) => `${k} ${v}`).join(', '));
const meshes = city3dWalls([e], () => 5, 'w', 'swahili-stone-town');
console.log('3D wall meshes:', meshes.length, [...new Set(meshes.map(m => m.recipe_id ?? m.variant_id ?? m.id.split(':').slice(3, 4)[0]))].slice(0, 12).join(', '));
