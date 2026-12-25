"""Measure a private preview and file-backed edit in a fresh Stick Man process."""
import argparse
from contextlib import nullcontext
import json
import resource
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from forest import Plot
from studio import Planting, preview, session


def run(plot, output, direct):
    start = perf_counter()
    ops = plot.operations()
    generation = perf_counter() - start
    with TemporaryDirectory() as folder:
        path = 'trial.stick.json'
        with session(folder) as call:
            call('model_new', path=path)
            start = perf_counter()
            planting = Planting(ops)
            with nullcontext(ops) if direct else planting.batch(call, folder) as batch:
                prepared = perf_counter()
                png, revision = preview(call, path, batch, 28, 1)
                middle = perf_counter()
            with nullcontext(ops) if direct else planting.batch(call, folder) as batch:
                call("model_edit", path=path, expected_revision=revision, operations=batch)
                end = perf_counter()
        data = (Path(folder) / path).read_bytes()
    model = json.loads(data)
    if output:
        Path(output + '.png').write_bytes(png)
        Path(output + '.stick.json').write_bytes(data)
    print(json.dumps(dict(points=len(model['points']), operations=len(ops),
                          generation_s=round(generation, 4), prepare_s=round(prepared-start,3), preview_s=round(middle-prepared, 3),
                          edit_s=round(end-middle, 3), project_bytes=len(data),
                          server_peak_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)),
          flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trees', type=int, default=9)
    parser.add_argument('--grass', type=int, default=64)
    parser.add_argument('--output')
    parser.add_argument("--detail", type=int, default=0)
    parser.add_argument("--direct", action="store_true")
    args = parser.parse_args()
    if args.output and any(Path(args.output + ext).exists() for ext in (".png", ".stick.json")):
        parser.error("choose an unused output stem")
    run(Plot(trees=args.trees, grass=args.grass, wind=.5, detail=args.detail), args.output, args.direct)
