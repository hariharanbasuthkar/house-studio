# house.json

Metres throughout. x runs right and y runs up on the drawing. Put 0,0 at the bottom-left corner of the main walls. Angles are degrees, anticlockwise.

The sample in `assets/example/house.json` is a complete two-storey house and the best place to see everything together.

## Top level
| Key | Meaning |
|---|---|
| `name`, `note` | Title and small print on the page |
| `north` | Degrees that true north is turned anticlockwise from the top of the drawing. 0 means north is up |
| `start` | `{"level", "at": [x, y], "look": degrees}`. 0 looks up the drawing |
| `levels` | Floors from the bottom up. Heights add up by themselves |
| `stairs` | See below |
| `style` | `materials`, `ground` (`garden` or `paving`), `skirting`, `lived` (`false` leaves out mugs, books and papers), `brightness` (`{"eve": 0.5}` is half a stop brighter) |

## A level
`id`, `name`, `height` (floor to ceiling), `slab` (thickness of the floor above, 0.25 by default).

- **rooms**: `name`, `poly` (corners in order), `area` (as printed), `stand` (a clear spot for "Walk to"), `floor` and `ceiling` materials, `outdoor: true` for terraces and balconies, `open_above: true` for double height, `spots: false` for no ceiling lights, `view: [[x, y], [x, y]]` to aim the preview. Draw rooms to the centre of the walls so that floors meet under doorways. For a mezzanine, split the lower room in two and mark one part `open_above`.
- **walls**: `id`, `a`, `b`, `t` (thickness), optional `height`, `material`, `outside`. Draw the centre line. Let one wall run through and others end on it. Repeat outer walls on each floor.
- **openings**: `wall`, `type`, `at` (metres from the wall's `a` end to the middle of the opening), `width`, `sill`, `head`. The top (`head`) is 2.1 m unless you set it. Types: `door`, `opening` (no frame), `window`, `slider` (tall glass standing half open, so people can walk through). For an all-glass partition, give the window `"posts": false` to leave out the dividing posts. Keep every `head` in a room the same, and let a glass panel start exactly where its door ends so they share one post.
- **guards**: `{"a", "b"}`, a glass guard with a rail.
- **items**: `type`, `at` (middle of the piece), `rot`, `size` ([width, depth, height]), `material`.

## Which way things face
With `rot` 0 the front faces down the drawing and the back is up. So a sofa against the top wall is `rot` 0, against the left wall 90, against the bottom wall 180, against the right wall 270. For a bed the back is the headboard. Place the middle of the piece half its depth plus half the wall thickness from the wall line.

## Pieces
sofa, armchair, coffee_table (`round`), side_table, rug, tv_unit (`tv: false`), dining_table, round_table, chair, stool, bench, bed (`head` material), bedside, wardrobe, desk, bookshelf, console, kitchen (`wall_units: false`), island, fridge, vanity (`floating: true` for a hung counter with a block basin, wall taps and light below), wc (`wall_hung: true` needs a panel or wall right behind it), shower (`side: left` moves the glass), bath, plant, pendant (`z`), cloud_pendant (layered paper chandelier), linear_pendant (long bar, `size` sets the length), tube_pendant (slim, good beside a bed), ceiling_light (round), floor_lamp, picture (`z`, `art`), mirror (`z`), curtain, office_chair (`arms: false` for a visitor chair, `coat: true` for a jacket over the back), planter (a box of greenery), block (a plain box, with `z` and `bevel`).
Counters and tables take `top` for the top material. For hanging lights, `z` is the height of the underside above the floor.

## Materials
Names: floor, wall, outside, ceiling, wood, darkwood, stone, fabric, accent, rug, metal, steel, brass, white, stair, leaf, pot, black, garden, paving, lamp, art. Anywhere a material is asked for you can also give a colour such as `"#335544"`.

Change one for the whole house in `style.materials`:
```json
"materials": {
  "wall": "#ece6db",
  "floor": {"kind": "wood", "color": "#b58a5a", "color2": "#8a6238"},
  "stone": {"texture": "textures/calacatta.jpg", "scale": 1.6}
}
```
`kind` is wood (furniture and panelling), planks (wooden floors; `turn: 90` runs them up the drawing), plaster, marble, travertine (level bands), fabric, tile, ground, metal, paint or paper (a glowing lampshade, with `power` for its strength). `scale` is the tile size, or how many metres one texture picture covers. Use only pictures the person has the right to use.

## Stairs
```json
{"from": "ground", "to": "first", "width": 1.0, "rail": "right",
 "line": [[3.6, 6.75, 0], [1.2, 6.75, 1.6], [0.65, 6.75, 1.6], [0.65, 7.75, 1.6], [1.2, 7.75, 1.6], [3.6, 7.75, 3.2]]}
```
`line` is the middle of the stairs from bottom to top as [x, y, height]. Points at the same height make a landing. End each flight before a turn, then go to the corner point, turn, and go on: corners must be flat, and half the stair width from the flight. The top height is the ground floor's `height` + `slab`.
`rail` is left, right, both or none, going up. `solid: false` leaves the underside open. The hole in the floor above is cut by itself; `void: [x0, y0, x1, y1]` sets it by hand. Guard its open edges with walls or `guards`.

Keep about 0.6 m clear on the floor at both ends, or people cannot get on.

## Pieces that are not in the library
Put `extra.py` in the project folder. It runs inside Blender after the house is built:
```python
k = Kit(Matrix.Translation((3.2, 1.0, 0)) @ Matrix.Rotation(math.radians(90), 4, 'Z'), 'l0')   # l0 is the lowest floor, l1 the next
k.box((-0.6, -0.3, 0), (0.6, 0.3, 0.4), 'wood', 0.01)      # low corner, high corner, material, edge rounding
k.soft((-0.6, -0.3, 0.4), (0.6, 0.3, 0.55), 'accent')      # cushion
k.rod((0, 0, 0.5), (0, 0, 1.4), 0.02, 'metal')             # bar between two points
k.turn([(0.2, 1.4), (0.3, 1.5), (0.1, 1.7)], 'lamp')       # turned shape from (radius, height)
lamp(Vector((3.2, 1.0, 1.5)), 20)                           # a light
```

A `picture` can show real artwork: `"image": "images/leaf.png"`, with `"frame": "black"` for the frame material. Give the picture the same proportions as the piece. Without an image it gets a placeholder pattern, so replace it before showing a client. Use only artwork the person owns, has licensed or had made for the project.

## Your own sky
Put `images/sky-day.exr`, `sky-gold.exr` or `sky-eve.exr` (360 degree, twice as wide as high) in the project folder to use it instead of the built-in sky. Its brightest point is treated as the sun.
