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
| `walk.sh`, `render_walk.py` | The round as a video, to judge its pace |
| `render_samples.py` | One picture of each material, under the museum's light |
| `render_valve.py` | One valve, close up |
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

All of them are CC0, from [Poly Haven](https://polyhaven.com/license) and
[ambientCG](https://docs.ambientcg.com/license/). One that doesn't have the
SHA-256 in the list is deleted, not used.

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

Blender's settings, what is downloaded and the pictures stay out of the
repository.
