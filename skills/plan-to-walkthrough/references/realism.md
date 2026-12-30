# What makes it look real

Read this before the first preview, and again when someone says "it looks like a game" or "the textures are fake". Most of it happens by itself. The rest is judgement.

## Built in
| Area | What the scripts and page do |
|---|---|
| Materials | Scans of real wood, cloth, plaster and stone are laid over the baked light at true size, so texture stays sharp close up. Baking texture and light into one picture blurs both |
| Shine | Every material has its own reflection strength and roughness |
| Glass | Reflections grow at a glancing angle, edges are faintly green, and there are light smears |
| Sky | Light comes from a photographed sky, turned so that its sun matches `north` and the hour |
| Upholstery | Sofas, armchairs and office chairs have rounded cushions, seams and piping |
| Edges | Outside wall corners have a small rounded bead. Floors and ceilings stop at the wall face, so no dark line shows |
| Lights | Shades, ribs, cable grips, ceiling plates and flexes are modelled |
| Greenery | Plants are scanned. With `ground: garden`, windows look onto grass, shrubs and trees |
| Signs of life | Mugs, books, papers, keyboards and monitor wires on tables and desks. Light scuffs and dust |
| Finish | Soft glow, film contrast, darker corners and fine grain. Add `?plain` to the page address to compare without it |

## Your part
1. **Keep the person's colours and style.** More realistic does not mean a different look. Do not swap a wood tone or restyle a room unless they ask.
2. **Model what people look at first.** The main sofa, the light over the table and the reception desk deserve `extra.py` when the client has chosen exact pieces. Generic furniture is the usual reason a good render still feels false.
3. **Line things up.** Tops of doors, windows and glass share one height unless the drawing says otherwise. `make.py check` lists the odd ones.
4. **Glass partitions:** use `"posts": false`, and let the panel start where the door ends so that they share one post.
5. **Use lived-in touches sparingly.** One jacket (`"coat": true` on an office chair) is enough for a room. Turn the small things off with `"lived": false`, on a piece or in `style`.
6. **Use the real view if you can.** Ask for photos from the windows. The garden is a placeholder, so say so.

## Look for these before showing anyone
Take pictures at eye level in every room, then close-ups. Check:
- chair and sofa edges, and where cushions meet
- wall corners, skirting, and the line between wall and ceiling
- black or white patches, which usually mean two surfaces share the same place. Move one by 3 mm
- lamps that have gone plain white. Lower the material's `power`
- wood grain that runs the wrong way, or planks with a repeating pattern
- outside: grass that meets the horizon, and no floating plants

Draft light looks smudged. Judge colour and layout from it, not surfaces. After a small change, `bake --parts l0a,l0c` lights only those parts again and keeps the same exposure. This is safe only when no pieces were added, removed or moved, because that can regroup the parts. Dim or brighten a lamp this way, but light everything again after moving furniture.

## Tell people honestly
It gets close to a photograph, but a careful eye can still tell. What helps most after this is exact furniture and the real view.
