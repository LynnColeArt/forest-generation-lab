# What does a more detailed grove cost?

For nine trees and 64 tufts, Woodland adds 84% more points and 97 bend
tracks to Classic. Using the same transport, the median time for geometry,
preparation, preview and edit rose from 1.36 to 1.92 seconds. Peak server
memory rose by 60 MiB. The original Woodland project has 3,937 points plus 86 groups, leaving 73 joints free on an empty stage.

| Classic | Woodland |
| --- | --- |
| ![Original grove](examples/grove.png) | ![Detailed grove](examples/woodland.png) |

## Measurement

Three runs per row on Linux, Ryzen 5 5600X, Zig 0.16.0 ReleaseSafe,
Python 3.12 and Stick Man 0.6.0. Each run starts a fresh local MCP server
and uses seed 42, mixed planting, nominal height 5 m, grass 0.68 m, wind
0.5, frame 1, yaw 28°, pitch 17° and automatic camera fit. The camera
can reframe slightly as foliage changes the bounding box.

| Trees / tufts | Detail | Points | Generate ms | Prepare s | Preview s | Edit s | Total s | Peak MiB | File MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 9 / 64 | Classic, original transport | 2,137 | 12.2 | 0 | 5.968 | 5.034 | 10.94 | 404 | 1.22 |
| 9 / 64 | Classic | 2,137 | 11.2 | 0.225 | 0.990 | 0.121 | 1.36 | 397 | 1.23 |
| 9 / 64 | Woodland | 3,937 | 21.0 | 0.538 | 1.152 | 0.193 | 1.92 | 457 | 2.23 |
| 2 / 40 | Classic | 620 | 3.4 | 0.047 | 0.689 | 0.039 | 0.78 | 245 | 0.42 |
| 2 / 40 | Woodland | 1,030 | 5.5 | 0.132 | 0.621 | 0.052 | 0.83 | 254 | 0.64 |
| 2 / 40 | Close-up | 1,405 | 7.4 | 0.280 | 0.920 | 0.064 | 1.27 | 291 | 0.82 |
| 2 / 40 | Specimen | 3,655 | 17.8 | 4.655 | 2.021 | 0.151 | 6.83 | 455 | 1.83 |

Each column is a separate median. Generate includes Zig and Python operation
construction. Prepare builds small native projects through MCP. Preview
includes model inspection and inline PNG transfer. Edit includes restoring
cached projects and applying the batch to a file-backed document. Totals
exclude process startup, blank document creation, GTK and user interaction.
Peak is the child server's maximum resident set size. File is the resulting
uncompressed .stick.json project. These measurements do not predict
interactive viewport frame rates. [Raw trials](measurements.csv) use
tree count and detail index as case IDs. The original baseline is results-base.

## The cost of small branches

| Classic | Specimen |
| --- | --- |
| ![Classic pair](examples/pair.png) | ![Specimen pair](examples/specimen.png) |

The same two trees and 40 tufts use nearly six times as many points in
Specimen. Most of the extra time goes into preparing the two dense trees.
Each connected plant must stay intact for this batching method. The lab
keeps the native project bytes from the preview until the user applies
or changes the planting. The final edit remains a single guarded batch.
Imports add wrapper groups around the editable plants. The nine-tree
Classic preview was byte-identical before and after batching.

The initial high-detail grove exceeded the 4,096-joint skeleton limit in
Stick Man 0.6.0 and returned InvalidSkeletonSize. Woodland retains the
branch layout and omits selected terminal sprays. Choose Close-up or
Specimen for smaller plantings. The limit applies to the entire stage.

## Reproduce a single trial

Run after building the library and setting STICK_MAN if needed.

```sh
python3 bench.py --direct
python3 bench.py --detail 0
python3 bench.py --detail 1
python3 bench.py --trees 2 --grass 40 --detail 3 --output study
```

Detail indices 0 through 3 follow the table order. The direct option
replays the original unbatched transport. The output option writes
study.png and study.stick.json. Use a fresh stem for each run.

## Animated GLB export

The [wave project](examples/wave.stick) has 300,706 exported vertices,
including 4,225 terrain vertices. It uses 13 surface targets. Each run
starts a fresh local MCP server, loads the saved project and writes the
entire GLB. Measurements include startup and file output. These are
separate from the geometry and preview measurements above.

| Stick Man build | Peak RSS per run (KiB) | Wall time per run (s) | Median peak (MiB) |
| --- | --- | --- | ---: |
| 7bb0d81 | 2206328, 2206888, 2206636 | 2.69, 2.57, 2.66 | 2154.9 |
| eab5c0c | 195796, 195556, 195604 | 1.00, 0.93, 0.92 | 191.0 |

The optimized build retained only the terrain portion of each morph
and wrote mesh metadata directly from typed arrays. Median peak RSS fell
91.1%. Median wall time went from 2.66 s to 0.93 s. All six outputs
matched the reference GLB byte for byte (57,389,764 bytes, SHA-256
`47f4341cf8c5b43a018aed535c733d78bf1f08dbb75e2a04d203eeb007eec1b2`).

Both binaries used Zig 0.16.0 ReleaseFast on Linux, Ryzen 5 5600X.
To reproduce, set `STICK_MAN` to each executable in turn and run the
following from the lab checkout with no existing `wave.glb`. Move the
file aside after each run so Make performs a fresh export.

```sh
/usr/bin/time -f '%e %M' make -s wave.glb
sha256sum wave.glb
```

### Streaming GLB to disk

We repeated the wave benchmark above with the same inputs and build
settings. Each run started a fresh MCP process. The table reports peak
resident memory from GNU time and elapsed time for the full Make target.

| Stick Man build | Peak RSS per run (KiB) | Wall time per run (s) | Median peak (MiB) |
| --- | --- | --- | ---: |
| eab5c0c | 195696, 195528, 195744 | 1.06, 0.98, 0.92 | 191.1 |
| 0e059ee | 94964, 95060, 94808 | 1.01, 1.18, 1.21 | 92.7 |

Streaming reduced median peak RSS by 51.5%. Median elapsed time rose
from 0.98 s to 1.18 s in this three-run sample. All six files matched
the 57,389,764-byte reference above byte for byte. The two builds also
produced matching SHA-256 digests for grove, spline, spline-raised and
woodland.

Scoundrill Geometry c401440 measures the JSON and binary layout, then
writes the GLB in order. Stick Man generates the mesh once and streams
through a 64 KiB buffer into a temporary file before publishing it.
Packing runs twice. Memory still scales with geometry, rig and animation
data, and the 128 MiB file limit remains in effect.

### Mesh generation and topology validation

The next comparison alternated the streaming build and the new generator
three times on the same wave scene. Each run used a fresh MCP process
and the Make command above with GNU time format `%e %U %S %M`. The scene
exports 300,706 vertices, 600,930 triangles and 13 morph targets.

| Stick Man build | Peak RSS (KiB) | Wall time (s) | User + system CPU (s) | Median peak (MiB) |
| --- | --- | --- | --- | ---: |
| 0e059ee | 94884, 94832, 94872 | 2.67, 2.33, 2.85 | 1.46, 1.46, 1.46 | 92.6 |
| e85ed82 | 78556, 78468, 78432 | 2.21, 2.53, 2.60 | 1.36, 1.38, 1.38 | 76.6 |

Median peak RSS fell 17.3%. All six files matched the reference above.
The machine was under load. Compare times within this table only. The
wall-time ranges overlap, so these runs give limited evidence about speed.

Separate CLI exports under GDB sampled Linux `/proc/PID/status` at the
return from closed-shell validation. The process high-water mark through
that point fell from 87,596 to 48,996 KiB (85.5 to 47.8 MiB). This includes
mesh generation and any retries. It does not measure the validator alone.
The later peak occurs during GLB packing, when the mesh, rig, animation
metadata and morph scratch coexist.

Stick Man checks the triangle budget before filling branch rings, frees
junction and field storage earlier, and validates paired edges using
sorted adjacency rows. It computes skin weights one vertex at a time.
Release file exports use Zig's SMP allocator. Scoundrill Geometry 9536899
remaps corners while writing and frees gathered positions and normals
before packing skin weights.

Single CLI runs also matched SHA-256 digests on all nine Stick Man example
projects at the top of its examples directory plus hillside and specimen.
Ten of these eleven runs used less peak memory. The small figure example
went from 13,156 to 13,496 KiB.
MCP exports of grove, spline, spline-raised and woodland also matched,
bringing the total to 16 distinct projects including wave.

### GLB packing

We alternated the same wave export three times per build, with a fresh
Stick Man MCP process each time. Both builds used Zig 0.16.0 ReleaseFast.
GNU time format `%e %U %S %M` recorded elapsed seconds, CPU seconds and
peak RSS for the Make target above.

| Stick Man build | Peak RSS (KiB) | Wall time (s) | User + system CPU (s) | Median peak (MiB) |
| --- | --- | --- | --- | ---: |
| e85ed82 | 78776, 78636, 78556 | 1.67, 2.10, 1.99 | 1.37, 1.37, 1.38 | 76.8 |
| db7735c | 65652, 65552, 65588 | 1.61, 2.30, 1.69 | 1.31, 1.33, 1.33 | 64.1 |

Median peak RSS fell 16.6%. Timing ranges overlap. All six outputs matched
the 57,389,764-byte reference. SHA-256 comparisons also matched for grove,
woodland and both spline scenes over MCP, and for hillside, specimen and
the nine top-level Stick Man examples via CLI.

Scoundrill Geometry 8f0b30a reads indexed attributes and sparse morphs in
export order, reuses one vertex column for positions and normals, keeps
joint transforms typed, and traverses linked influences separately for
joints and weights. Dense morphs still need a gathered column. In a
separate CLI run, Linux process high-water RSS was 56,772 KiB entering
the packer and 64,068 KiB during skin packing. Those samples are from
GDB breakpoints and exclude the MCP transport.
