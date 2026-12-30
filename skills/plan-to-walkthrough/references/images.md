# Style images with Nano Banana in Google AI Studio

Use images to agree on a look before building. They are quick to change and clients react to them easily. They are not measurements.

## Where
Google AI Studio (aistudio.google.com) with the Nano Banana 3 model selected. If the person uses an architecture app or template inside AI Studio, use that instead; the rules below still apply. The person signs in to Google themselves. Running it by script needs their own Gemini API key and may cost money per image, so ask first and never put a key in a project file.

Uploading a plan sends it to Google. Ask before doing that with a client's drawing, and cover the client's name and address on it.

## Prompts
Attach the plan drawing. `out/plan-<level>.png` from `make.py check` works well because it is clean and carries no client details. Make one image per room.

First room:
> Use the attached floor plan as the fixed layout. Photorealistic interior photograph of the [ROOM], which is [W] by [D] metres with a [H] metre ceiling. Camera at eye level in the [bottom-left] corner looking towards the [top-right]. Keep every wall, door and window where the plan shows it: [list them, for example "a 3.6 m glass slider on the bottom wall"]. Style: [three or four words]. Materials: [floor], [walls], [wood], [fabric]. [Afternoon] light. No people, no text.

Next rooms: attach the first image too and add:
> Match the materials, colours and light of the second image exactly.

Outside:
> Photorealistic exterior photograph of this house from the [side], based on the attached plan and elevation. [Number] floors. Keep window positions as drawn. Materials: [list].

## What to take from the results
Write this down before touching house.json:
1. Colours for wall, floor, main wood, stone, main fabric and accent, as hex codes sampled from evenly lit areas. Shadows and warm light shift them.
2. Furniture types and rough shapes.
3. Kind of light: warm or cool, bright or moody.

Then list where the image and the plan disagree, such as an extra window or a wider room. Follow the plan and tell the person. If they like something the image invented, that is a change for the architect.

If the tool gives a 3D file instead of an image, treat it as a style reference in the same way unless its sizes match the plan.
