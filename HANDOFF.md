# HANDOFF: Midyekapı map project

Shared log for everyone working on this folder (owner, Claude, ChatGPT). Newest entries at the bottom of each section.

## Objective (from owner, 2026-12-12)
An editable, geographically consistent map of Midyekapı and its surrounding countryside, using Azgaar FMG and Magna Urbis.
- First priority: a working native Magna Urbis project (`.muproj`) that preserves canon and the reference map geometry, and exports an attractive 2D city map.
- Do not build a new procedural engine. Do not modify upstream code unless a specific limitation is demonstrated.
- Keep canon separate from generated suggestions. Never overwrite the owner's world files.
- Personal TTRPG use only.

## Canon vs. suggestions
- **Canon** lives in `Canon/`, `Worlds/` and `Settlements/` as the owner provides it. Agents read, never edit.
- **Suggestions** (generated or proposed) go in a separate `Proposals/` folder with a date in the file name, until the owner promotes them.

## Inventory (2026-12-12, Claude)
- `Settlements/Midyekapı/Daji 2026-12-12-21-38.map`: Azgaar FMG 1.162.0 world "Daji" (seed 874374781, 2560x1920, 50k points). Burg 16 = Midyekapı: state 2, culture 2, capital, port, river type, population 16.153 (FMG units, about 16,153 people), citadel, walls, plaza, temple, shanty town. Watabou link stored in the burg: `https://watabou.github.io/city-generator?size=32&seed=1380841392&name=Midyekapı&citadel=1&urban_castle=1&plaza=1&temple=1&walls=1&shantytown=1&coast=1&river=1&greens=0&gates=0&sea=1.1`
- `Settlements/Midyekapı/WhatsApp Image 2026-12-12 at 01.18.22.jpeg`: reference map. Watabou MFCG-style render with custom Turkish labels. Treated as **canon geometry** (see below).
- `Tools/magna-urbis-main`: Magna Urbis V2 source (AGPL-3.0). Source only, no built desktop app in the folder.
- `Tools/Fantasy-Map-Generator-master`: Azgaar FMG source.
- `Tools/TownGeneratorOS-master`: old open-source MFCG (Haxe/OpenFL). Its README says it lacks water bodies, so it cannot reproduce a coastal river city like the reference.
- `References/`: 9 city-building PDFs (not yet studied).
- `Canon/` subfolders (Cultures, Factions, History, Setting Bible) and `Worlds/Daji` are **empty**.
- **Missing:** `AGENTS.md`, `README.md`, and a written Midyekapı city specification do not exist in this folder. HANDOFF.md was created new by Claude.

## Canon read from the reference image (to be confirmed by owner)
- Sea to the west. River **Solucan Nehri** enters from the north-east and flows west into the sea, splitting the city.
- North bank, walled: **İpekkemer** (citadel/castle with gardens near the harbour, Çamurayak Hanı marked with a crown), harbour **İnci Limanı** on the west shore.
- South bank, walled: **Karşıyaka**, with **Balıkçılar Çarşısı** (fish market) on the west shore.
- Bridge(s) across the river near **Yeşilkayık**; wall gates at the eastern ends of both walls.
- Outside the walls: **Surdibi** (NW), **Cereyan** (N along the wall), **Kervanlık** (NE, north bank, with hippodrome and animal market), **Kırkbahçe** (SE, south bank), **Çamurluk** (just outside Karşıyaka's east gate), **Dışyaka** (SW coast).
- Orchards and vineyards in the countryside north and south; forest at the map edges.
- Legend places: Çamurayak Hanı, Karakol, Liman, Banka, Tapınak, Loncalar, Yazıcılar, Cumhuriyet Elçiliği, Meydan, Balık Pazarı, Taverna, Dövüş Çukuru, Tiyatro, Hipodrom, Hayvan Pazarı, Meyve Bahçeleri.

## What unmodified Magna Urbis can do (from its docs, not yet tested here)
- Import: Azgaar `.map` region import (draw a square, uses burg names, populations, terrain) and single-burg import (export-script JSON, CSV row, or Watabou link) via **Open a code or link**. Watabou links carry only parameters (seed, flags); Magna Urbis regenerates with its own engine.
- Edit: town, quarter, block, parcel and building; parcel merge; rename places; move labels; edit roads and rivers; reroll one quarter; redraw town walls and gates on the 2D map (alpha 0.3.18).
- Save/export: `.muproj` project, share code, PNG, SVG (full or cropped), heightmaps. Map styles include parchment, atlas, topographic, cadastre, satellite, painted, minimal.
- Desktop builds (Windows x64) are on GitHub Releases; the web app at magna-urbis.org runs locally in the browser.

## Limitations found
1. **No geometry import from Watabou.** Importing the Watabou link will NOT reproduce the reference layout. Same name and flags, different streets, wall and river shape.
2. **No reference-image underlay** found in the docs or source search, so the reference cannot be traced inside Magna Urbis directly. Matching it means hand-editing walls, river, roads and labels by eye against the image.
3. FMG cells are kilometres wide, so the Azgaar map fixes the regional setting (coast, river, biome, culture) but not street-level geometry.
4. Codex was not consulted: Claude has no access to Codex or ChatGPT. Reviews have to be relayed by the owner.

## Import trials (2026-12-12, Claude, Magna Urbis desktop 0.3.17 portable at Tools/MagnaUrbis-0.3.17)
- Download verified against the release SHA-256 (b49df386...cd49c). Note: the 0.3.18 wall-redraw tool in the source notes is NOT in desktop 0.3.17.
- **Single-burg import** (raw burg JSON from the .map pasted into Azgaar FMG > Import a single burg): 16,153 inhabitants, harbour, sea to the west, attractive result. But **no river** (raw burg JSON carries no river data; the export-script JSON would). Culture defaulted to "European organic", placeholder English names.
- **Region import** (.map file, default 40 km square around Midyekapı): Magna Urbis upscales FMG's coarse heightmap. Result has straight-edged coasts and comb-like river artifacts, Roman culture and Latin names. Not usable as-is.
- **Geography conflict:** in the FMG world, Midyekapı sits on land north of a southern sea inlet. The reference image has the sea to the west and Solucan Nehri flowing east to west through the city. These cannot both be followed literally. Waiting for owner to decide which is canon.
- Nothing saved yet; no owner files modified.

## Decision and findings (2026-12-12)
- **Owner decision: the Azgaar world is canon for geography.**
- Good news: FMG and the reference image agree. FMG river 1 is named **Solucan** (discharge 791, 337 km long) and its mouth is Midyekapı's own cell. The burg's FMG coast angle (sea=1.1) points west, slightly south. Tributaries of Solucan: Matito (24) and Holmborden (37). Culture 2 "Republic" uses the roman name base, so Magna Urbis picks Roman styles by default.
- The FMG .map does not store pack cell coordinates or river paths (rivers layer hidden), so the exact FMG river course can't be pulled out offline. The full export script needs FMG running with the map loaded.
- Second single-burg import used a hand-built `fmg-burg-v1` JSON (river true, coast west 1.1, roman culture, watabou seed). Town generated (16,153 people, harbour, Roman style) but still **0 watercourses**: river flag alone does not create the river; the importer needs river points from the real export script.
- Next: run the export script inside FMG with the map loaded to get river and road geometry, or add the river by hand in Magna Urbis's editor.

## Map draft v1 (2026-12-12, Claude)
- **Owner decisions:** Azgaar coastline is canon for geography; the city follows `Settlements/Midyekapı/Midyekapı city brief 2026-12-12.md` (supersedes the old WhatsApp reference map and its legend). Owner chose a **hand-drawn layered SVG** over Magna Urbis, because Magna Urbis can't draw the mussel rock, two open walls with breakwaters, chains, the plant rules or a GM layer.
- Files: `Settlements/Midyekapı/Harita/midyekapi-oyuncu.svg|png` (player), `midyekapi-gm.svg|png` (GM). Generator: `Tools/midyekapi-map/build_map.py` (Python + shapely; re-run to rebuild). SVG uses Inkscape layers; GM layer and old-name placeholder layer are separate.
- Scale 1 unit = 1 m. Walled town ~1.2 km along the shore x ~0.8 km rock-to-sea (~70 ha inside walls). ~490 roofs inside the walls, plus ~335 empty surveyed plots.
- Orientation: sea at the bottom as in the brief; the compass shows true north from the Azgaar world (FMG puts the sea west-southwest of the town, so true north points left and slightly up).
- **Claude's own choices (not in the brief, change freely):** Turkish labels Kale, Nehir Kapısı, Deniz Kapısı, Batı/Doğu Kapısı, Paralı Köprü, Gösteriş Yakası / İşçi Yakası, Ölüm Tarlası, Çukur Evler, Konaklar, Kireç Ocakları, Otlak Bataklığı, Sikad Tarlaları, Yolcu İskelesi, Yük ve Balıkçı İskeleleri; river labelled "Solucan Nehri" (FMG name = working name "worm river"; real name still OPEN); Leydi Cellyn's burned manor placed among the western mansions; kobold refuge marked under the east half. Tapınak/Duvar left off (placement OPEN).

## Proposed path (pending owner approval; superseded by the Magna Urbis project below)
1. Owner installs the Magna Urbis desktop build (or uses the web app).
2. Import Midyekapı via the Azgaar export-script JSON (richest data: biome, river, coast side, culture).
3. Hand-edit to match the reference: river course, coastline, both wall circuits and gates, bridges, main roads, quarters; rename places to the canon names.
4. Save `Settlements/Midyekapı/Midyekapı.muproj`, export PNG/SVG to `Settlements/Midyekapı/exports/`.
5. Only if step 3 proves impractical: evaluate a small tracing aid (a reference-image underlay). That would be an upstream change and needs a demonstrated need first.

## Magna Urbis project (2026-12-12, Claude)
- **File:** `Settlements/Midyekapı/Magna Urbis/Midyekapi.muproj`. Opens in the desktop app 0.3.17 (Open > Choose File). It is built from the same geometry as map v1 (`build_map.py`), so the SVG maps and the Magna Urbis map agree. Previews: `Settlements/Midyekapı/Magna Urbis/previews/`.
- **How it is made (no Magna Urbis code changed):** `Tools/midyekapi-map/export_osm.py` writes our layout as an OpenStreetMap-style extract (`layout.json`) and a hand-made relief (`dem.bin`, which holds the mussel rock). `make_muproj.mjs` feeds both to Magna Urbis's own OpenStreetMap importer (`importOsm`, main branch 2f466dc, the first version with coastlines) and writes the .muproj. `check_tag.mjs` confirms 0.3.17's own parser opens it. `check_walls.mjs` runs Magna Urbis's wall builders on our walls.
- **Rebuild:** run `python3 export_osm.py` in `Tools/midyekapi-map` (needs shapely and numpy). Then, from `web/` of a magna-urbis main checkout (`npm ci --ignore-scripts`), run `npx vite-node <path>/make_muproj.mjs -- layout.json dem.bin Midyekapi.muproj`. The checkout also needs two stub files in `rust/pkg/wasm/`, because the importer never calls the Rust engine.
- **Data fixes applied to the importer's result:**
  - **Walls.** The importer stores OSM walls where 0.3.17 never draws them. Ours go in as one Magna Urbis enclosure: the west wall, a "shore" opening for the sea gate, the east wall, then a "shore" opening over the rock. The result is two open walls that never meet. They run out as breakwaters and end in sea-gate towers, with round gun platforms every 140 m and twin-tower land gates.
  - **Chains and killing ground.** Two "river-chain" works draw the sea-gate chain and the river-gate chain. The killing ground is a "glacis": cleared ground with no trees.
  - **Population.** Set to canon 16,000. The importer guesses 3.5 people per house, which gave 3,497.
  - **Ground.** Display biome set to "steppe": dry, open ground with scattered dark trees. Temperate gave dense leafy forest.
  - **Labels.** All Turkish place names are forced visible, including the town name. Magna Urbis normally shows district names only in a narrow zoom band.
  - **River.** The river line ends at the shore, so its label stays on land.
  - **Source note.** It says "hand-drawn layout". The small credit line "© OpenStreetMap contributors · AWS Terrain Tiles" still shows. That text is fixed in the app, and the setting behind it is what keeps our names from being regenerated. No OSM or AWS data was used.
- **Styles:** Satellite reads best. Painted map and Painted satellite draw round leafy trees, which the brief forbids. Parchment draws the walls very faint.
- **What Magna Urbis can't show:**
  - The carved eyes and cannon galleries, and the carved homes and refuges in the rock.
  - The rock's colours: blue-black backs and pearl-grey inner faces. It renders dark grey.
  - The exact plants (cycads, tree ferns, horsetails).
  - The ash-grey beach: it paints sand.
  - Dark walls in Satellite: walls take the town culture's stone colour.
  - The GM layer: the kobolds, powder vault and burned manor stay in the SVG GM map only. The burned manor is left out of the Magna Urbis world.
- **Orientation:** Magna Urbis treats map-up as north. The brief puts the sea at the bottom (EXTRAP), while Azgaar puts the sea west-southwest, so Azgaar's true north is roughly to the left.
- **Saving:** "Save map" and Export in the desktop app download to Windows' Downloads folder as `magna-urbis-<seed>.*`. A 4,096 px PNG of the town was exported there on 2026-12-12. Move edited saves back into `Settlements/Midyekapı/Magna Urbis/`.
- **Draft 2 (owner's schematic, 2026-12-12)** predates the bank swap. The build follows the brief wherever draft 2 conflicts with a LOCKED item:
  - showroom on the west, working bank on the east
  - keep on the west half of the rock
  - Navos at the east wall
  - mansions to the west; kilns and racing ground to the east
  - Turkish labels only
  - two walls that never meet

  Draft 2's Pantheon is not drawn, because its placement is OPEN in the brief.

## Watabou-look map (2026-12-12, Claude)
- **Why:** the owner found the Magna Urbis render "lifeless" with streets that "look like modern cities", and asked for the look of their old Watabou map. Owner's decision: keep the brief's planned grid (LOCKED, Handout 2) but make it old and crowded.
- **What:** our own renderer, `Tools/midyekapi-map/render_watabou.py`. It contains no Watabou code: the look was matched by eye and by sampling the old map's colours. It reuses the canon geometry from `build_map.py`. Outputs are in `Settlements/Midyekapı/Harita/`:
  - `midyekapi-watabou-oyuncu.svg/.png`: player version.
  - `midyekapi-watabou-gm.svg/.png`: GM version.
  - `midyekapi-watabou-sehir-oyuncu.png`: close-up of the walled town and harbour.
  - The full maps are 2 px per metre (4800 × 3400). The close-up is 2.5 px per metre.
  - The SVGs have Inkscape layers 01–14. Old district names are on a hidden placeholder layer. The GM layer is hidden in the player file.
  - The map v1 files are untouched.
- **How the town is filled:**
  - Every block is lined with street-front rows of attached white houses with hipped-look roofs. Yards with tree ferns and a few big compounds sit inside the blocks.
  - West (showroom): bigger courtyard houses, some with wind towers.
  - East (working): narrow row houses, barrel-vaulted workshops and the vaulted Boru halls.
  - The landing camp is crooked and packed.
  - The blocks by the rock are surveyed plots with only a few new houses.
  - In the older south, streets keep the grid but bend a little. The north stays ruler-straight.
- **Numbers:** about 1,850 houses inside the walls (about 2,300 roof pieces), and about 790 dugouts outside. The brief's EXTRAP figure is "fewer than ~1,000 roofs". The map is denser than that so it reads like the Watabou map. The density dial is `built_prob()` in the script.
- **Styling, not canon:**
  - boats moored on the river, and two river walkers drawn as bugs
  - two beast ribcages on the killing ground
  - pools in the mansion gardens
  - grove positions and how the fields are subdivided
  - "Gösteriş Yakası" and "İşçi Yakası": descriptive bank labels carried over from map v1, not district names
- **Roofs:** drawn hipped, like the Watabou map. The brief's flat and barrel roofs are EXTRAP: barrel vaults are used for workshops and the Boru halls. Flat roofs everywhere would need a roof-style switch in the script.
- **Fonts:** Alegreya (SIL Open Font License) is in `Tools/midyekapi-map/fonts/`. Install it to see the SVGs exactly like the PNGs. Without it, they fall back to Palatino Linotype.
- **Rebuild:** `python3 render_watabou.py --png --out <folder>`. It needs shapely, numpy and cairosvg. The output is deterministic (fixed seed).

## Open questions for owner
- Is the WhatsApp image the canon reference geometry? Is there a written spec somewhere else?
- Should Claude drive the Magna Urbis app on your PC (computer use) or will you do the hand-editing while Claude guides?

## Progress log
- 2026-12-12 Claude: inventoried folder, read Magna Urbis import/editing docs, extracted Midyekapı burg data, created this file.
- 2026-12-12 Claude: brief saved as canon spec; map draft v1 drawn (player + GM SVG/PNG in Settlements/Midyekapı/Harita); initial commit 0988714 pushed to github.com/daasaas/Cartographer (main). Repo mirrors this folder minus Tools/ third-party code and References/ PDFs.
- 2026-12-12 Claude: Magna Urbis project built through Magna Urbis's own OSM importer with no upstream changes. Walls, chains and killing ground added as a native enclosure. Opened and reviewed in desktop 0.3.17 on the owner's PC (2D and 3D). 4,096 px PNG exported to Downloads. Scripts in Tools/midyekapi-map.
- 2026-12-12 Claude: owner rejected the Magna Urbis look and asked for their old Watabou map's look. Drew it with our own renderer (render_watabou.py): player, GM and a town close-up in Settlements/Midyekapı/Harita. Grid kept, old and crowded, per the owner's choice.
