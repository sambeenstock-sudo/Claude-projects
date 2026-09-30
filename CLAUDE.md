# CLAUDE.md

Guidance for AI assistants and contributors working in this repository.

## Project overview

**Glowtones** is a mobile-first 3D sound toy delivered as a static website (Three.js + Tone.js,
no build step). Seven glowing shapes play pentatonic notes when tapped. Dragging draws a trail and
plays a gliding synth, and tilting the phone rotates the scene. The 3D models are generated
procedurally with Blender's Python API. See `README.md` for features and deploy steps.

## Repository structure

```
blender/build_assets.py   Procedural model generator (bpy) → public/models/*.glb + manifest.json
public/                   The deployable site (web root)
  index.html              Import map for three; loads vendor/tone/Tone.js then js/main.js
  css/style.css           Layout, overlay, theme button; page locked against scroll/zoom
  js/main.js              Boot, Start/theme UI, render loop, adaptive pixel ratio
  js/scene.js             Renderer, bloom, GLB loading, layout, strike animation, picking
  js/audio.js             Tone.js themes, pentatonic scale, glide synth
  js/effects.js           Particle bursts and finger-trail ribbons
  js/input.js             Pointer handling, tilt (deviceorientation) + iOS permission
  models/                 Generated assets; do not hand-edit, rerun the Blender script
  vendor/                 Vendored three r186 (subset of addons + Draco decoder) and Tone.js 15
.github/workflows/pages.yml   GitHub Pages deploy of /public
netlify.toml                  Netlify config (publish = public)
```

## Common commands

- Regenerate models: `pip install bpy && python blender/build_assets.py`
- Serve locally: `cd public && python3 -m http.server 8000`
- There is no build, lint or test tooling. Verify changes in a browser (phone-sized viewport).

## Conventions

- Plain ES modules, no bundler. `three` and `three/addons/` resolve through the import map in
  `index.html`. Tone.js is a classic script that exposes the global `Tone`.
- Keep every path relative: the site must work from a GitHub Pages subpath.
- No CDN dependencies. If you need another three.js addon, copy it (and its relative imports)
  from the `three` npm package at the same version into `public/vendor/three/addons/`.
- The object order in `blender/build_assets.py` `OBJECTS` determines note order (index 0 is the lowest
  note) and position (`LAYOUT` in `scene.js`, bottom to top). Keep `LAYOUT` and `SCALE_MIDI`
  (`audio.js`) the same length as `OBJECTS`.
- Performance budget: pixel ratio ≤ 1.5, models under ~2k triangles each, total `.glb` < 3 MB
  (the script enforces this).
- Commit messages: short imperative subject line and a body explaining what and why.
