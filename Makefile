.PHONY: test run
libgrove.so: grove.zig site.zig
	zig build-lib -dynamic -O ReleaseSafe grove.zig

test: libgrove.so
	python3 -B -m unittest -v

run: libgrove.so
	python3 -B lab.py
