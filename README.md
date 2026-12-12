# Cartographer

Personal TTRPG mapping for the Daji setting. Mirrors the layout of the local `E:\Cartographer` folder, minus third-party tools and reference books.

- `HANDOFF.md`: shared log of findings, decisions, assumptions and progress. Read it first.
- `Settlements/Midyekapı/`: the city. `Midyekapı city brief 2026-12-12.md` is the canon spec (LOCKED / EXTRAP / OPEN tags). `Harita/` holds the player and GM maps (layered SVG for Inkscape, plus PNG).
- `Tools/midyekapi-map/build_map.py`: rebuilds both maps (`pip install shapely cairosvg`, then `python build_map.py`).
- `Canon/`, `Worlds/`: owner's world files. Agents read them and never overwrite them.

Personal use only.
