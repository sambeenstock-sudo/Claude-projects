# Cozy Finds

A mobile-first "find the hidden objects" game set in a cozy 3D living room.
The room is built and lit procedurally in Blender (Python), its lighting is
baked with Cycles into a texture atlas, and the game is a static Three.js page
with no build step, ready for GitHub Pages.

![Preview](blender/previews/preview_entry.png)

## Playing

- **Left thumb:** drag anywhere on the left side to walk (a joystick appears under your thumb)
- **Right side:** drag to look around
- **Tap** an object to collect it: it sparkles, floats up and disappears
- **💡 Hint:** the nearest unfound object pulses for 2 seconds (and you're told which way to look if it's off screen)
- Find all 8 (key, coin, rubber duck, pocket watch, toy car, gem, cat figurine, paper crane) to see your time

On a computer: WASD / arrow keys to walk, drag with the mouse to look, click to collect.

## Repository layout

```
blender/
  build_room.py        # builds the whole scene, bakes, exports (rerun = regenerate everything)
  previews/            # Cycles preview renders written by the script
public/                # the deployable static site
  index.html, style.css
  game.js              # loading, renderer, first-person movement, joystick, collisions
  hunt.js              # hidden-object rules: picking, hint, timer, win screen
  fx.js                # sparkles, glow sprites, WebAudio chimes
  room.glb             # Draco-compressed room + 8 hidden_* objects (lightmap UVs only)
  room.jpg             # 2048x2048 baked lighting atlas for the room
  hidden.jpg           # 512x512 baked atlas for the hidden objects
  scene.json           # colliders, spawn point, hidden object labels, file sizes
  vendor/              # three.js r170 + Draco WASM decoder (no CDN needed)
.github/workflows/pages.yml   # deploys public/ to GitHub Pages
```

## Rebuilding the room

Requires Python 3.11 (the version the `bpy` wheel targets).

```bash
pip install bpy                         # Blender 5.0 as a Python module (~400 MB)
python3 blender/build_room.py           # build + bake + export + previews (~11 min on 4 CPU cores)
```

Useful flags:

| Flag | Effect |
| --- | --- |
| `--preview-only` | build the scene and render `blender/previews/*.png`, skip bake/export (~4 min) |
| `--no-preview` | skip the preview renders |
| `--samples N` | bake samples (default 64; everything is OIDN-denoised afterwards) |
| `--size N` / `--hidden-size N` | atlas sizes (default 2048 / 512) |

It also runs inside Blender: `blender -b -P blender/build_room.py -- --preview-only`.

What the script does:

1. Builds the room (walls with a window hole, wood floor, rug, couch and pillows,
   bookshelf with procedurally placed books, coffee table, floor lamp, side table,
   snake plant, curtains, picture frames, door) with procedural node materials, and
   8 small objects named `hidden_*` tucked around the furniture.
2. Lights it with a low warm sun through the window, a sky fill and the floor lamp.
3. Joins the static meshes, deletes faces nobody can see, and runs Smart UV Project
   into a second UV map (`lightmap`), then packs it.
4. Bakes on the CPU with Cycles: diffuse direct + indirect + emission (which carries the
   shadows) at 64 spp, an ambient occlusion pass multiplied on top, and an albedo pass
   used to guide the OIDN denoiser. The result is tone-mapped with AgX and saved as JPEG.
   The hidden objects are left out of the room bake (so they don't leave shadows behind
   once collected) and baked into their own small atlas.
5. Exports `room.glb` with Draco compression, plus `scene.json`.

The game uses only `MeshBasicMaterial` with the baked textures, with no real-time lights,
so it's cheap enough for phones: one draw call for the room, about 20k triangles in total.

## Running locally

ES modules and `fetch` don't work from `file://`, so use any static server:

```bash
cd public && python3 -m http.server 8000
# open http://localhost:8000 — or on your phone: http://<your-computer's-LAN-IP>:8000
```

Add `?debug` to the URL to expose `window.__debug` / `window.__hunt` for poking around in the console.

## Deploying to GitHub Pages

The included workflow publishes the `public/` folder.

1. Push this repository to GitHub.
2. In the repo, open **Settings → Pages** and set **Source** to **GitHub Actions**.
3. Get the code onto `main` (merge this branch, or create `main` from it), since the
   workflow runs on every push to `main`. You can also start it by hand from
   **Actions → Deploy to GitHub Pages → Run workflow** and pick any branch. If your
   default branch has another name, change `branches: [main]` in
   `.github/workflows/pages.yml`.
4. When the run finishes, the site is at `https://<user>.github.io/<repo>/`.
   All paths are relative, so it works from a project subpath.

Tip for iPhone: open the page in Safari → Share → **Add to Home Screen**. It then launches
full-screen with no browser bars.

### No-Actions alternative

**Settings → Pages → Deploy from a branch** only serves `/` or `/docs`. To use it instead,
copy `public/` to `docs/` and pick `/docs`.

## Mobile / iOS notes

- Pinch-zoom, double-tap zoom, scrolling, rubber-banding, text selection and the long-press
  callout are all disabled (viewport meta, `touch-action: none`, and `gesture*`/`touchmove`
  handlers, because Safari ignores `user-scalable=no`).
- The canvas size follows `innerWidth/innerHeight` and `visualViewport` instead of `100vh`,
  and the HUD respects the notch through `env(safe-area-inset-*)`.
- Audio is unlocked by the Start tap. The iPhone silent switch mutes it.
- Pixel ratio is capped at 2 to keep 60 FPS on high-DPI phones.
- The timer only runs while the page is visible.
