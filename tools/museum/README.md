# The museum's workshop

Scripts that build the scenes of the graphics test in [Blender](https://www.blender.org)
and render the pictures the real-time engine has to match. Blender is only
used here, to make things: Silux doesn't carry it or need it.

| File | What it is |
|---|---|
| `blender.sh` | Runs a script in Blender and leaves two threads and 3 GB of memory for everything else |
| `render_case.py` | The first display case: its cameras, its light and the render |
| `video.sh`, `render_video.py` | The video from shot A to shot B, which goes on from where it was cut |
| `plan.py` | The museum's floor plan in metres: rooms, walls and what is in each |
| `walk.py` | The guard's round: where the eyes, the look and the torch are at each moment. Run by itself, it checks the pace, the turns and that nothing is bumped into |
| `grey_museum.py` | The whole museum in grey boxes, with its light and what moves |
| `building.py`, `finishes.py` | The building finished: floors, walls, ceilings, windows, doors, radiators and the night outside |
| `sheets_to_engine.py` | The sheets its floors and walls repeat, from the scans or put together tile by tile, and the marks of hands and dust on the pieces |
| `walk.sh`, `render_walk.py` | The round as a video, to judge its pace |
| `to_engine.py`, `pack_engine.py` | The first case for the engine: its shapes, its light and its sheets |
| `museum_to_engine.py`, `pack_museum.py` | The same for the museum round it, with the guard's round and what one bumps into |
| `exposure.py` | How bright each moment of the round is seen, out of how much light there is in it |
| `flashes.py` | Checks that nothing in the round flashes more than it may |
| `courtyard.py` | The fountain in the middle of the courtyard, with the last valve on top, and what hangs round it |
| `fountain.py`, `chip_floor.py`, `logo.py` | The fountain block by block, the floor round it, laid out as a chip and its legs, and the S of Silux, checked against its logo |
| `corners.py` | What there is on the walls that were bare: the clock where one checks in, the poster of the room to come, the ladder of whoever is painting it |
| `overlaps.py` | Looks for floors, walls and ceilings that are in the same place as another one, and would flicker |
| `street.py`, `servers.py`, `stairs.py`, `baths.py`, `hall.py`, `gallery.py` | The rooms that aren't in the round, each with its `…_room.py`: what it has, how it is lit and from where it is looked at |
| `heap.py`, `placed.py`, `covered.py`, `parked_car.py` | What they are made with: faces that are only numbers, checked without Blender, and then put in their place |
| `room_picture.py`, `room_to_engine.py`, `apart.py`, `cut.py` | A picture of one of those rooms, its light, the file the engine opens when one goes in, and the hole one goes in by |
| `falls.py`, `sheeted.py` | Cloth left to fall over something until it lies still, and what waits under its dust sheet on the balcony, for each thing to be told by its shape |
| `dressed.py` | What hangs from the walls of the balcony and of the guard's room: framed plans, keys, a first-aid box, fuses, conduits |
| `worn.py` | Paint that has come off a floor, as pieces with ragged edges |
| `made_of.py` | What each material is made of, for the engine to draw its grain from near: `grain.glsl` |
| `punched.py` | A punched card with its holes, for the light to go through them |
| `tour.py` | A way through all of the rooms, to see another round before it is one |
| `render_dawn.py` | A picture of another way it could end: it dawns over the last case |
| `check_corners.py` | Checks that the corners of the pieces get to the engine as they were: which way they look and what of them is metal |
| `blocks.py` | Keeps the sheets in the blocks a card reads, a fourth of their size, unless it would show |
| `render_samples.py` | One picture of each material, under the museum's light |
| `render_valve.py` | One valve, close up |
| `pieces/` | What the display cases show, one piece to a file, and what several of them share: screws, gears, handwriting and the colours of what splits the light |
| `pieces/desk.py` | The guard's desk with its lamp, and what is on it: `radio.py`, `night_papers.py`, `watch_clock.py`, `keys.py` and `supper.py` |
| `pieces/chair.py` | His chair, and the jacket he left on it: Blender works out how it falls |
| `pieces/great_machine.py`, `pieces/great_tapes.py`, `pieces/last_valve.py` | What each room is about: the machine of valves with its operator's desk, the row of tape cabinets, and the valve with the S |
| `pieces/valves_things.py`, `pieces/tapes_things.py`, `pieces/traces.py` | Everything else on the floor and the walls of the rooms, and what people left in them |
| `passes.py` | Keeps each pass of the light as it is done, so that stopping halfway loses little |
| `before.py` | Which corners are as they were in another museum, for their light not to be worked out again |
| `under_ink.py` | The light of a printed page, without the shade its ink throws on it |
| `ordinary.py`, `details.py` | What every building has and nobody looks at: extinguishers, sockets, benches, the guards' coffee, the plants, and the door of the room that isn't open yet |
| `falling.py` | How a punched card falls: it turns over, slides on the air and bounces |
| `letters.py` | The letters the engine writes with, out of a font's own outlines |
| `guard_body.py`, `guard_stance.py`, `guard_face.py` | The guard, who is only seen in what reflects: his body, how he stands and holds the torch, and what his skin is like in each place |
| `guard_skin.py`, `guard_hands.py` | The skin of his head and of his hands, laid flat |
| `guard_cloth.py`, `guard_coat.py`, `guard_dress.py` | How cloth settles over him, his coat, and all the rest he wears, with the torch |
| `guard.py` | All of him in one file for the engine |
| `guard_pieces.py`, `guard_pieces.json` | What of him comes from MakeHuman, with its licence and its SHA-256 |
| `alive.py` | What the things in the cases do as the guard comes by |
| `moves.py` | The way of everything that moves by itself, and when sparks fly: worked out once, for every round to be the same |
| `moon.py` | The side of the moon that is seen from here, out of NASA's map, for the sky and the newspaper |
| `render_piece.py` | A picture of one of them in its case, or of the desk |
| `showcase.py`, `cards.py` | The pieces in the museum's cases, each with its card in Spanish and in English |
| `machine.py` | The machine in the case, made up from no real model |
| `valve.py` | A valve with everything a close look finds in one |
| `room.py` | The case and the room around it, at night |
| `surfaces.py` | The real materials: worn paint, brass, bakelite, wood, marble, used glass |
| `shapes.py` | The shapes, and the plain grey they are judged in first |
| `stage.py` | What every render shares: options, camera and quality |
| `materials.json` | Every scan used: where it comes from, who made it, its licence and its SHA-256 |
| `fetch_materials.py` | Downloads them and checks each one |

## Blender

5.2.6 LTS, unpacked in a folder of its own, next to the repository's: nothing
is installed, and it keeps its settings there too.

```bash
mkdir -p ../museo/blender && cd ../museo/blender
curl -fO https://download.blender.org/release/Blender5.2/blender-5.2.6-linux-x64.tar.xz
echo "cb46b4a3f2cb033e4a1813d024ca5b184bd8738194e5aca8e6d313cd8a4cde4e  blender-5.2.6-linux-x64.tar.xz" | sha256sum -c
tar -xf blender-5.2.6-linux-x64.tar.xz
```

`MUSEUM` says where it is, if it's somewhere else.

## Materials

```bash
python3 tools/museum/fetch_materials.py    # 660 MB, to ../museo/texturas
```

The moon's map is
[NASA's](https://science.nasa.gov/svs/cgi-moon-kit/), under its
[media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/):
whatever carries it has to say it is NASA's, and nothing in it may imply that
NASA endorses it. All the others are CC0, from
[Poly Haven](https://polyhaven.com/license) and
[ambientCG](https://docs.ambientcg.com/license/). One that doesn't have the
SHA-256 in the list is deleted, not used.

The guard starts from [MakeHuman](https://github.com/makehumancommunity/makehuman)'s
own mesh, bones and skin, which are CC0 too. They are put by hand in
`../museo/guardia/bajado`, and `guard_pieces.py` checks each one.

## Rendering

```bash
tools/museum/blender.sh tools/museum/render_case.py --shot A --out a.png                # on the processor
tools/museum/blender.sh tools/museum/render_case.py --shot A --out a.png --device HIP   # on a Radeon
tools/museum/blender.sh tools/museum/render_case.py --shot B --out b.png --crop 0.3 0.2 0.7 0.6   # a part of it
tools/museum/blender.sh tools/museum/render_case.py --shot A --out a.png --aged         # with the real materials
tools/museum/blender.sh tools/museum/render_case.py --shot A --out a.png --aged --width 2560 --samples 512 --noise 0.01   # to be judged
tools/museum/blender.sh tools/museum/render_samples.py --material brass --out brass.png
tools/museum/blender.sh tools/museum/render_valve.py --out valve.png --width 2560
```

With more `--noise` than 0.01, the dark and blurred parts of a big picture
are given up too soon, and the denoiser draws little worms in them.

A Radeon needs ROCm's HIP runtime from the system; without it, or on another
card, it renders on the processor. `THREADS` and `CAP` set how many threads
and how much memory it takes, and `--textures 1024` shows what a lighter pack
would look like.

The video is made to be left alone all night. Every picture is saved as it is
finished, and the same command goes on from where it was:

```bash
tools/museum/video.sh ../museo/video --device HIP --only 3   # three pictures, to know how long it takes
tools/museum/video.sh ../museo/video --device HIP            # all of them, and the video at the end
tools/museum/video.sh ../museo/video --join                  # the video with what there is so far
```

## For the engine

`native/silux_gpu` draws the case and the museum from two files made here. The
light that doesn't change is worked out in Blender. With `--samples 96` it is
enough to look at a change, and takes half a minute with a Radeon.

```bash
tools/museum/blender.sh tools/museum/sheets_to_engine.py --out ../museo/salas
tools/museum/blender.sh tools/museum/museum_to_engine.py --out ../museo/salas --device HIP --samples 1536
../museo/blender/blender-5.2.6-linux-x64/5.2/python/bin/python3.13 tools/museum/pack_museum.py ../museo/salas
# When little has changed, only the light of that: the rest comes from the museum there was.
tools/museum/blender.sh tools/museum/museum_to_engine.py --out ../museo/new --device HIP --samples 384 \
  --before ../museo/salas --again 27.7,32.8,2.0,9    # and round a lamp that is new: where, and how far
# The guard. The engine looks for him next to the museum; without him, it draws a plainer one.
python3 tools/museum/guard_skin.py ../museo/guardia/piel
python3 tools/museum/guard_hands.py ../museo/guardia/piel
python3 tools/museum/guard.py ../museo/guardia/piel ../museo/salas/silux-guard.bin
cd native/silux_gpu
cargo run --release -- --case ../../../museo/motor/case.bin --museum ../../../museo/salas/museum.bin
cargo run --release -- --case CASE --museum MUSEUM --round 0:120:60    # how long the card takes, room by room
```

The round goes round by itself. W, A, S and D leave it to walk free, with the
mouse to look and Shift to hurry; the space bar goes back to it.

Blender's settings, what is downloaded and the pictures stay out of the
repository.
