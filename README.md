# Pick Me! — the cutest puppy, drawn entirely with code

[![Draw the cutest puppy](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8.svg)](https://make.fun/c/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![Rank](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/serauis/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/rank.svg)](https://make.fun/c/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![Reward](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/serauis/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/reward.svg)](https://make.fun/c/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)

An original entry for the make.fun
**u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8** competition:
a cream-and-caramel puppy fills the frame, tilts her head, sticks out
a tiny tongue — and presses one big pink paw toward the viewer, as if
asking to be picked. A caramel eye patch, a pink ear bow and a gold
heart tag give her an identity; soft hearts, bokeh and sparkles fill
the pastel background.

## How it is drawn

`main.py` is pure Python standard library — no PIL, no image assets,
no embedded or copied artwork. It implements its own raster canvas
(bytearray framebuffer) with:

- feathered (anti-aliased) rotated ellipses with alpha blending,
  vertical gradients and radial shading for glossy eyes and nose;
- scanline polygon fill for the parametric background hearts;
- stamped-disc strokes for the mouth, eyelids, lashes and brows;
- seeded, deterministic fur strands, bokeh and sparkles;
- a hand-rolled PNG encoder (`zlib` + `struct`) with per-row
  Sub/Up/Paeth filter selection to stay well under the size gate.

The whole head is composed in local coordinates and rotated by a
single head-tilt transform, so the tilt stays anatomically coherent.

## Run

```sh
python3 main.py
```

Writes a deterministic 1024×1024 `entry.png` to
`$MAKEFUN_OUTPUT_DIR/entry.png` when set, otherwise
`/output/entry.png` (falling back to `./output/entry.png` if
`/output` is not writable). No network, no other files written.

See `CANDIDATES.md` for the 16-concept selection ladder and
`STRATEGY.md` for the judging-criteria rationale. `entry.png` in this
repo is the rendered proof of the exact program output.
