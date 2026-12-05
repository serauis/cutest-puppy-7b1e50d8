# Strategy — u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8

Judge order: (1) cute at first glance, (2) craft — composition,
colour, detail, (3) originality, (4) theme fit. Selection followed
the ADDENDUM 2026-11-24 rule for judged non-one-shot contests:
16 candidates scored by LOW (worst-case pairwise outcome vs
realistic / watercolour / pixel / cartoon opponents) plus emotional
twist; see `CANDIDATES.md`. Winner: the paw-press portrait
(LOW 9, twist 10).

## How each criterion is served

1. **Cute at first glance** — the face fills ~70% of the frame, so it
   reads at thumbnail size. Huge glossy eyes (three highlights each)
   with direct eye contact, pleading raised-inner brows, a coherent
   head tilt applied as one transform, small muzzle, glossy nose,
   tiny tongue, blush, floppy caramel ears framing the head.
2. **Craft** — layered soft shading everywhere: feathered shapes,
   vertical/radial gradients, warm rim light, drop shadow, inner-ear
   pink, fur strands on the ears, cheek fluff, freckles, composed
   pastel background (gradient, glow, bokeh, hearts, paw prints,
   sparkles) kept clear of the face.
3. **Originality** — the emotional twist: one oversized paw pressed
   toward the viewer with pink toe beans, turning a portrait into an
   interaction ("pick me!"). Identity details: caramel patch over
   one eye, pink ear bow, gold heart tag.
4. **Theme fit** — unambiguously one puppy, nothing else competing
   for attention.

## Technical choices

- **Stdlib only**: grader environment is unknown, so no PIL. Own
  rasteriser + PNG encoder; deterministic (fixed seed), no network,
  writes only `entry.png`.
- **Output**: 1024×1024 (gate maximum), ~560 KB (gate 1 MiB) thanks
  to per-row PNG filter selection; honours `MAKEFUN_OUTPUT_DIR`,
  else `/output/entry.png`, else `./output/entry.png`.
- **Runtime**: ~18–25 s locally (pure-Python per-pixel blending),
  comfortably under a 60 s budget.
- **Iteration**: three render-and-view rounds. Round 1 fixed
  sprinkle-like fur strokes, hidden ears, a moustache-like mouth and
  a smile-like collar. Round 2 drooped the ears, removed stick-like
  creases/hatches, softened cheek/patch edges. Round 3 removed the
  floating collar, kept the heart tag, and sped up the encoder.
  Verified: dimensions, byte size, sha256, byte-identical rerun.
