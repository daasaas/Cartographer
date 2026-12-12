// Parse a .muproj with the parser of whatever Magna Urbis checkout this runs in (cwd = <repo>/web).
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
const file = process.argv[process.argv.length - 1];
const { parseProjectBinary } = await import(resolve(process.cwd(), 'src/v2/projectBinary.ts'));
const buf = readFileSync(file);
const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
try {
  const project = await parseProjectBinary(ab);
  const w = project.world;
  console.log('PARSE OK. engine', project.settings?.engineVersion ?? project.engineVersion, 'world keys:', w ? Object.keys(w).length : 'none');
} catch (e) {
  console.log('PARSE FAILED:', e?.message ?? e);
}
