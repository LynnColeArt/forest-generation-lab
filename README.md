# Forest Generation Lab

Generate a small 3D grove in GTK, preview it through Stick Man's built-in
MCP server, then add it to a shared stage or save a new project. Every tree
and grass tuft becomes a separate editable group with a pivot at its root.

![Nine pines and oaks among grass tufts, rendered by Stick Man](examples/woodland.png)

[Open the example project](examples/woodland.stick.json) in
[Stick Man 0.6.0](https://github.com/LynnColeArt/stickman/releases/tag/v0.6.0)
to try it without building the lab. Scrub frames 1–97 to see the wind.
The scene contains five pines, four oaks and 64 tufts of grass, using
3,937 points and 3,864 branches.

## Animate the ground

![A traveling wave lifts the grove while grass tilts with the slope](examples/wave.gif)

[Open the editable wave project](examples/wave.stick) in
[Stick Man with surface animation](https://github.com/LynnColeArt/stickman/commit/3e411740809d710f39013882df5a188fc25cf763).
Use a source build that reads v9 projects. Scrub frames 1–97 or press Play.
The GIF uses every second frame of the native MCP preview.

Choose **Spline surface** with positive relief. Set **Wave (m)** to the
vertical amplitude of the control lattice. The smoothed surface moves a
little less. Enable **Align grass to slope** to tilt each tuft toward its
local surface normal. The trees stay upright and wind runs independently.
Both options default to off. The example uses Woodland, four trees, 52
tufts, 1 m relief, a 1.6 m wave, 3.5 m spacing, wind 0.5 and seed 42.

The lab sends 13 absolute lattices through `surface_key`. Stick Man blends
them between keys and samples the same surface for all 56 attachments.
Frames 1 and 97 match exactly. Keep the .stick project to edit the lattice.

### Export the loop

Use a Stick Man build with animated surface GLB export support. The earlier
v9 build linked above supports editing and playback only. Run `make wave.glb`
in this checkout to export the example through MCP. Remove the generated file
first to rebuild it. For your own grove, open the project in Stick Man and
choose **File → Export GLB**. The exporter uses the full keyed timeline by
default. Choose a shorter range on the timeline to trim the clip.

The exported grove uses 13 position and normal morph targets alongside
joint animation for tree roots, tilting grass and wind. The full example
is about 55 MiB. Viewers need support for sparse glTF morph targets and
skinning.

## Sculpt a planted surface

| [Original grove](examples/spline.stick) | [After raising a hill](examples/spline-raised.stick) |
| --- | --- |
| ![Original terrain](examples/spline.png) | ![Raised terrain](examples/spline-raised.png) |

These editable v8 examples require a surface-enabled Stick Man build
(tested with commit `255890e`). Open the original and choose **Surface →
Regular → Sculpt spline**. Raise the ground near U = 0.35 and V = 0.55.
Each tree and grass tuft follows its own UV coordinate. The groups translate
as units, keeping their orientation and wind keys. Individual root tips
can lose contact on steep slopes. Sculpting changes the rest pose.

To generate the first scene, choose Woodland, seed 42, nine trees, 64 tufts,
3.5 m spacing, 1.7 m relief, wind 0.5 and **Spline surface**. One 11 × 11
control lattice produces 8,192 triangles and uses one skeleton point.
The full scene uses 4,025 joints, including 87 groups.

## Spacing and terrain

![Nine trees rooted on raised ground](examples/hillside.png)

[Open the hillside project](examples/hillside.stick.json). This uses Woodland,
seed 42, nine trees, 64 tufts, 3.5 m minimum spacing, 1 m relief and wind 0.5.

- **Min. spacing** sets a horizontal trunk separation in meters. Wider
  crowns can require more space. The planner estimates a pine radius at
  24% of height and an oak radius at 38%. Individual branches can overlap.
  The first trunk is at the origin. Adding trees keeps existing trunks in
  place. Zero restores the old jittered grid.
- **Relief** controls hill height. Zero omits the terrain.
- **Auto terrain** chooses a spline when Stick Man advertises
  `surface_sample` over MCP. With Stick Man 0.6.0 it uses **Mounds**,
  the overlapping ellipsoids in the hillside example. Plants on mounds
  keep their initial positions when the ground changes.
- **Groups** let you edit a whole tree or grass tuft by its base.
  The Terrain group contains the ground. Larger scenes
  also have Planting parent groups created by Stick Man's project imports.

The [site planner](site.zig) runs in Zig. The editor starts with 3.5 m
spacing and 1 m relief. The Python API and benchmark default both controls
to zero to reproduce earlier scenes. For spline terrain in Python use
`Plot(continuous=True, relief=1.7)`.

## Choose a level of detail

- **Classic** keeps the original simplified crowns and rigid sway.
- **Woodland** is the GTK default. Trees grow exposed roots, tapered forks
  and upturned pine boughs. Selected branches bend independently in wind.
- **Close-up** fills in more foliage clusters and lateral sprays.
- **Specimen** adds fine terminal shoots and flattened leaf clusters.
  Start with two trees and 40 grass tufts.

[Open the animated specimen pair](examples/specimen.stick.json) or
[compare renders and benchmark results](PERFORMANCE.md).

![Specimen pine and oak](examples/specimen.png)

## Run the Linux prototype

Install Zig 0.16.0, Make, Python 3.12, GTK 4 and PyGObject. On Ubuntu 24.04
the GTK bindings are available as `python3-gi` and `gir1.2-gtk-4.0`.
Put `stick-man` on PATH or set `STICK_MAN` to the executable's absolute path.
Use the system Python with GTK bindings.

```sh
git clone https://github.com/LynnColeArt/forest-generation-lab.git
cd forest-generation-lab
make test
make run
```

The geometry tests run without Stick Man. The integration test skips when
the executable is missing. The editor needs Stick Man for previews and saves.

![GTK editor with the default four-tree preview](examples/lab.png)

## Plant a grove

1. Pick pine, oak or mixed. Set the tree count to zero to grow grass alone.
   Change the seed for a new layout. Heights are nominal values in meters.
2. Set wind to zero for static plants or choose a strength and preview frame.
   Click **Preview in Stick Man** after changing settings. The lab displays
   a still rendered by Stick Man. Detailed scenes can take several seconds.
3. Choose **Save new project** to write a uniquely named file in the launch
   directory. Open that file in Stick Man for further editing.

For a live stage, enable **File → Share Live with MCP** in Stick Man.
Click **Find shared stages**, select the intended live ID and preview.
**Add to stage** appends the reviewed planting in one edit batch. Save in
Stick Man to persist the change. If the document changes between preview
and apply, preview again. Undo the previous planting before replacing it.
Existing stage objects are not considered when spacing new plants.

## How it works

- [Zig geometry](grove.zig) places trees in jittered cells. Pines have a
  tapered leader and spreading whorls of side shoots. Oaks fork into
  irregular crowns with overlapping foliage clusters. Grass grows in
  five-blade tufts outside a 60 cm radius around each new trunk.
- [Scene construction](forest.py) assigns local point references, colors
  and groups. A traveling sine wave sets nine rotational keys per plant.
  A second, height-dependent wave drives branch bends in detailed modes.
- [MCP transport](studio.py) prepares native projects in a temporary
  workspace and preserves their animation on import. [GTK](lab.py)
  previews proposed operations in a worker thread. The app checks the
  revision before applying a live edit.

Stick Man 0.6.0 limits the animation skeleton to 4,096 joints.
For these plantings, count every point and every group, including import
parents. The editor conservatively uses the same rule for existing stage
objects, which can overestimate the cost of ungrouped geometry. The editor accepts up to 16 trees and 128 tufts
subject to that budget. These are stylized models with procedural wind.
Growth animation and procedural re-editing of previously planted groups
are future work.
