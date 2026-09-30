# Glowtones

A mobile-first 3D sound toy that runs in the browser. Seven glowing shapes float in a dark scene with soft bloom.

- **Tap a shape** to play its note. The shape pulses, squishes and throws off a burst of sparks. The seven notes form a C major pentatonic scale (C D E G A C D, low at the bottom, high at the top), so any combination sounds good.
- **Drag anywhere** to draw a glowing trail and play a gliding synth. Pitch follows your finger's height, and horizontal position opens or closes the filter. Dragging across a shape strums it.
- **Tilt your phone** to slowly rotate the scene. On a desktop, the mouse gives a gentle parallax instead.
- **Theme button** (bottom right) cycles through three sounds: marimba, synth pad and bells.

It's plain HTML and JavaScript with [Three.js](https://threejs.org) for rendering and [Tone.js](https://tonejs.github.io) for audio. There's no build step, and both libraries are bundled in `public/vendor/`, so the site needs no CDN.

## Project layout

```
blender/build_assets.py   Procedural Blender script that generates the 7 models
public/                   The website (this folder is what gets deployed)
  index.html
  css/style.css
  js/main.js              Boot, Start button, theme button, render loop
  js/scene.js             Renderer, bloom, model loading, layout, picking
  js/audio.js             Tone.js themes, pentatonic notes, glide synth
  js/effects.js           Particle bursts and finger trails
  js/input.js             Touch/mouse handling and device-orientation tilt
  models/*.glb            Draco-compressed models (~37 KB total)
  models/manifest.json    Names, colors and triangle counts written by the script
  vendor/                 Three.js r186 (only the needed addons) and Tone.js 15
.github/workflows/pages.yml   GitHub Pages deploy
netlify.toml                  Netlify config
```

## Run locally

Browsers block ES modules and `fetch` on `file://` URLs, so serve the folder with any static server:

```bash
cd public
python3 -m http.server 8000
# open http://localhost:8000
```

To try it on your phone, open `http://<your-computer's-LAN-IP>:8000` on the same Wi-Fi network. Tilt needs HTTPS on iOS, so test tilt on the deployed site.

## Regenerating the 3D models

The models come from `blender/build_assets.py`. Each run clears the scene and rebuilds every shape, then exports Draco-compressed `.glb` files and `manifest.json` into `public/models/`.

```bash
pip install bpy                  # Blender as a Python module (needs the Python version bpy targets, 3.11 for bpy 5.x)
python blender/build_assets.py
# or with a full Blender install:
blender --background --python blender/build_assets.py
```

To tweak the shapes, edit the `OBJECTS` table at the bottom of the script (color, glow strength, builder function) or the builder functions themselves (segment counts, bevels, noise), then rerun the script. The script prints each model's triangle count and size, and it exits with an error if the total goes over 3 MB. The app reads names and colors from the manifest, so you only need to touch the web code if you change the number of objects. In that case, update `LAYOUT` in `public/js/scene.js` and `SCALE_MIDI` in `public/js/audio.js`.

## Deploy to GitHub Pages

The repo includes a workflow (`.github/workflows/pages.yml`) that publishes the `public/` folder whenever you push to `main`.

1. Push this repository to GitHub, and make sure the code is on the `main` branch.
2. On GitHub, open the repository and go to **Settings → Pages**.
3. Under **Build and deployment → Source**, choose **GitHub Actions**.
4. Push to `main`, or go to **Actions → Deploy to GitHub Pages → Run workflow**.
5. When the run finishes, the site is live at `https://<your-username>.github.io/<repo-name>/`. The URL is also shown on the workflow run and in Settings → Pages.

All paths in the app are relative, so it works from the `/<repo-name>/` subpath without any configuration. GitHub Pages serves over HTTPS, which iOS requires for the tilt permission prompt.

> Why a workflow instead of "Deploy from a branch"? Branch deploys can only serve the repo root or `/docs`, and the site lives in `/public`. The workflow uploads `/public` directly.

## Deploy to Netlify

`netlify.toml` already sets the publish directory to `public` with no build command.

- **Drag and drop:** go to <https://app.netlify.com/drop> and drop the `public` folder.
- **From Git:** in Netlify, choose **Add new site → Import an existing project**, pick this repo, and accept the defaults (publish directory `public`, empty build command).

## Performance notes

- Pixel ratio is capped at 1.5. If frames run slow for about 2 seconds, it steps down automatically, to a minimum of 0.75.
- Models are low poly (280 to 1,900 triangles each) and Draco-compressed. MSAA is off because bloom already softens edges.
- Particles are a single pooled `Points` object, and each finger trail is one small dynamic mesh.
- The page is locked against scrolling, pinch-zoom, double-tap zoom and long-press menus (`touch-action: none`, a non-scalable viewport, and `touchmove`/`gesturestart` prevention).

## Mobile audio notes

- Mobile browsers only allow audio after a user gesture. The **Start** button unlocks Tone.js, and on iOS the same tap requests motion-sensor permission.
- On iPhone, the app asks to play through the silent switch where Safari supports it (`navigator.audioSession`). If you hear nothing, check the ringer switch and volume.

## Licenses

Three.js (MIT) and Tone.js (MIT) are vendored with their license files in `public/vendor/`.
