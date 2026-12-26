.PHONY: test run
libgrove.so: grove.zig site.zig vendor/geometry/math.zig vendor/geometry/patch.zig
	zig build-lib -dynamic -O ReleaseSafe grove.zig

test: libgrove.so
	python3 -B -m unittest -v

run: libgrove.so
	python3 -B lab.py

wave.glb: examples/wave.stick
	python3 -B -c "from studio import export_glb; export_glb('$<', '$@')"
