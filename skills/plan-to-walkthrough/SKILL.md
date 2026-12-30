---
name: plan-to-walkthrough
description: Turn a house or flat floor plan into a realistic, walkable 3D web page for a client. Use this whenever someone has an architect's plan, PDF drawing, CAD export, sketch or room sizes and wants to see the building in 3D, walk through it, pitch it, or show a client a home that has not been built yet, even if they only say "make this plan 3D" or "show my client the house". Also covers making matching style images with Nano Banana in Google AI Studio, and designing a first concept from a brief when there is no plan yet.
---

# Floor plan to walk-through

The floor plan decides sizes and layout. Style images decide only materials, colours and mood. AI images routinely move windows and stretch rooms, so when an image and the plan disagree, follow the plan and say so.

You write one file, `house.json`. The scripts check it, build it in Blender, bake realistic light into pictures and produce a small web page that runs on phones.

## What is needed
- Blender 4.2 or newer. Python 3 with `pillow` and `numpy`. A graphics card makes the light far quicker.
- If something is missing, say what it is and ask before downloading or installing it.
- Keep each project in a short path, such as `C:/houses/rao-villa`. Windows has trouble with very long ones.

Run every step as `python <this skill's folder>/scripts/make.py <step> <project folder>`.

## Steps

### 1. Collect the inputs
Get the plan of every floor, and any elevations or sections. You also need one known dimension per drawing, the ceiling heights and the direction of north. If heights or north are missing, use 2.9 m and up-the-page, and tell the person you assumed it. If there is no plan at all, read `references/brief.md`.

Keep client drawings on this computer. Uploading them to an outside service, AI Studio included, needs the person's agreement first.

### 2. Get style images (optional)
Read `references/images.md`. It has the prompts for Nano Banana in Google AI Studio, and what to take from the results. If the person already has images, skip to reading them.

### 3. Write house.json
Read `references/house-json.md` first. Start with `make.py new <project>` to copy the sample house, then replace its contents.

Read dimensions from the drawing's printed numbers. Measuring pixels is a fallback, scaled from a printed dimension, because PDFs are often resized. Copy each printed room area into `area` so the checker can catch a misread wall.

### 4. Check the plan, with the person
Run `make.py check`, fix every WRONG line, and consider every CHECK line. Then put `out/plan-<level>.png` beside the architect's drawing and compare it wall by wall: room positions, door positions, stair direction, mirrored layouts. Show the person this drawing and get their OK before spending time on light. A wrong wall is a one-minute fix now and hours later.

### 5. Build and look
Read `references/realism.md` first. It lists what is built in, what needs your judgement, and what to look for.

`make.py model` builds it, then walks it to find rooms nobody can get into. `make.py preview` renders a picture of each room; use `--room Kitchen` for one room and `--hour day|gold|eve` for the light. Look at the pictures yourself. Check furniture facing the wrong way, pieces inside each other, blocked windows, and materials against the style images. Fix and repeat. Then show the person the best few pictures.

The furniture library is generic. When a client needs an exact piece, model it in `extra.py` (see `references/house-json.md`).

### 6. Light it
`make.py bake --quality draft` is quick and enough to test the page. Once the person likes the previews, run `--quality final` in the background. It takes minutes to hours depending on the graphics card, so time one hour of light (`--hours gold`) and give an estimate from that. Final quality needs about 10 GB of free disk space while it runs.

### 7. Make and test the page
`make.py site`, then `make.py serve`. Add `--hours gold` to `site` to show only the finished light, so nobody judges a draft by mistake. Open it in a browser at desktop and phone width. Choose every room in the "Walk to" list, go up and down each staircase, and switch every light. Say plainly if you have not tested a real phone.

The page adds realism on its own: scanned materials over the baked light, reflections, a working mirror, scuffs and dust, sunbeams at windows the sun reaches, and a photographic finish. Beams and sun patches depend on `north`, so take it from the drawing, or say that you assumed it.

For brochure pictures, `make.py photo --room NAME --hour gold` renders a still with camera blur and light haze (about 3 minutes each on a mid-range card). Camera blur is only for stills, because it would blur the room while people walk.

### 8. Ask, then publish
**Nothing goes on a public link until a person has said yes to that page.** This is a rule of the workflow, because these pages show a client's home and a link cannot be fully taken back.

1. Give them the local link and ask them to look.
2. Ask one plain question that names the page, the service and the address, and says that anyone with the link can open it.
3. Wait for a clear yes in the chat. An earlier yes covers only the version and address it was given for. A changed page, a new address or removing a login needs a new yes.
4. Publish only the `site` folder. Then check the link signed out.

The plugin also makes Claude Code ask before common upload commands. That is a safety net and does not replace the question above. Never work around it with another tool.

## What to tell the client
- It is a concept, not a construction drawing. A licensed architect and structural engineer must produce and sign the drawings used for building and approvals. Do not claim it meets building rules.
- List what you assumed or invented: missing heights, furniture, anything not on the drawing. Put a short version in `note`, which shows on the page.
- The page asks search engines not to list it. That does not make it private.
- Free hosting plans may not allow commercial use, so check the terms before using one for client work.
