# CLAUDE.md

This file gives AI assistants (and future contributors) guidance for working in this repository.

## Status: empty repository

This repository currently has no commits, source files, or configuration beyond this file. There is
no existing codebase structure, build system, or convention set to document yet. This file is a
starter template — replace each placeholder section below as real content is added, rather than
leaving it as-is once the project has code.

## Project overview

- **Purpose:** TODO — describe what this project is/does.
- **Status:** newly initialized, pre-first-commit.

## Repository structure

```
/
├── cat-stretch/
│   └── index.html   # Self-contained canvas animation (no build step): a fluffy cat stretching on a bed
├── layla-bath/      # Photo-based WebGL animation of Layla in the sink (tap -> spray -> magic dry-off)
│   ├── index.html   # Page + WebGL mesh-warp rig, water/towel/dryer effects (loads assets/ relatively)
│   ├── assets/      # Generated: plate.jpg (decluttered sink), cat.webp (cutout), aux.png, shadow.png
│   ├── source/      # Original photo and BiRefNet matte used to generate assets/
│   └── tools/build_assets.py  # Regenerates assets/ from source/ (numpy, opencv, scipy, pillow)
└── CLAUDE.md
```

`layla-bath` must be served over HTTP (WebGL can't read images from `file://`), e.g.
`npx http-server layla-bath`. Regenerate assets with
`python3 layla-bath/tools/build_assets.py layla-bath/source/layla-sink.jpg layla-bath/source/layla-matte.png`.
The matte came from `rembg` with the `birefnet-general` model. Add `#wet` or `#dry` to the URL to
open mid-sequence.

`cat-stretch/index.html` is plain HTML/CSS/JS drawn procedurally on a `<canvas>`; open it in a browser
to run it. Append `#peak` to the URL to open at the peak of the stretch.

## Development setup

TODO — document how to get a working environment, e.g.:
- Language/runtime and version
- Install command (`npm install`, `pip install -r requirements.txt`, etc.)
- How to run the project locally

## Common commands

TODO — fill in once tooling exists:
- Build: `TODO`
- Test: `TODO`
- Lint / format: `TODO`

## Conventions

TODO — capture project-specific conventions as they're established:
- Code style / formatting rules
- Naming conventions
- Directory/module organization patterns
- Commit message or branching conventions

## Notes for AI assistants

- This repo has no established patterns yet — don't assume a framework, language, or structure;
  confirm with the user or infer from newly added files.
- Update this file as the codebase takes shape so it stays an accurate, comprehensive reference.
