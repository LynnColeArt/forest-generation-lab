# Forest Generation Lab

Generate a small 3D grove in GTK, preview it through Stick Man's built-in
MCP server, then add it to a shared stage or save a new project. Every tree
and grass tuft becomes a separate editable group with a pivot at its root.

![Nine pines and oaks among grass tufts, rendered by Stick Man](examples/grove.png)

[Open the example project](examples/grove.stick.json) in
[Stick Man 0.6.0](https://github.com/LynnColeArt/stickman/releases/tag/v0.6.0)
to try it without building the lab. Scrub frames 1–97 to see the wind.
The scene contains five pines, four oaks and 64 tufts of grass, using
2,137 points and 2,064 branches.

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
  Grass leans farther than trees. Each plant currently sways as a unit.
- [MCP transport](studio.py) runs the local executable over stdio.
  [GTK](lab.py) sends proposed operations to model_preview in a worker
  thread. A revision guard protects live edits.

This first version targets small scenes, up to 16 trees and 128 grass
tufts in the editor. Foliage is modeled in clusters. Individual leaf
geometry, branch flex, growth animation and procedural re-editing of
previously planted groups are future work.
