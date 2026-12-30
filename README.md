# House Studio

Turns a floor plan into a realistic 3D house that a client can walk through in a browser.

Ask Claude something like: *"Here is the architect's plan for a client's villa. Make it a 3D walk-through."* Or type `/house-studio:plan-to-walkthrough`.

**The steps:** read the plan → agree on style images (Nano Banana in Google AI Studio) → check the redrawn plan → build and preview → bake the light → test the page → **ask a person** → publish.

## You need
- [Claude Code](https://claude.com/claude-code)
- [Blender](https://www.blender.org/download/) 4.2 or newer (free)
- Python 3, with `pip install pillow numpy`
- Ideally an NVIDIA, AMD or Apple graphics card

## Install
From a folder: `claude plugin marketplace add <path to this folder>`, then `claude plugin install house-studio@house-studio`.
From GitHub, use `owner/repo` in place of the path.

## How it gets realistic
Scans of real wood, cloth, plaster and stone, light from photographed skies, detailed sofas, chairs and lights, scanned plants, everyday items and a photographic finish. All of it comes with the plugin. `skills/plan-to-walkthrough/references/realism.md` explains it, and `assets/lib/SOURCES.md` lists where the scans come from.

## Asking before publishing
While the plugin is on, Claude Code asks you before it runs common website upload commands (Vercel, Netlify, Cloudflare, Firebase, Surge, GitHub Pages, S3), in every project. This needs `python3` or `python` to be available as a command. It cannot spot every way of publishing, so the workflow also tells Claude to ask you in the chat.

## Try it
`python skills/plan-to-walkthrough/scripts/make.py new my-house` copies a sample house.

## Credits
Skies, surface scans and the plant are from [Poly Haven](https://polyhaven.com), published under CC0. The page loads [three.js](https://threejs.org) (MIT) from a public CDN when it opens; it is not included here.

Concept models only. Not for construction.
