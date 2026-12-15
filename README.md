# Deny Everything: The Golden Retriever Sofa Cushion Contest

[![make.fun bounty](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f.svg)](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![rank](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/janiyabautista613/deny-everything-retriever-dec15/rank.svg)](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![reward](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/janiyabautista613/deny-everything-retriever-dec15/reward.svg)](https://make.fun/competitions/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

An editorial cartoon, drawn entirely by code: a golden retriever sits
proudly in the middle of a sofa cushion that has well and truly exploded.
White stuffing drifts across the sofa, the rug, and the air. A torn
cushion cover hangs off the armrest. The dog wears a tilted halo of fluff,
one paw raised in a calm "stop — wasn't me," heavy-lidded eyes sliding
sideways, brows raised in innocence, a smirk he cannot quite hide, and
incriminating fluff stuck to his nose, chin, head, and wagging tail.
The tilted picture frame and clock agree: something happened here.
He is certain it was not him.

## Run

```sh
python3 main.py            # writes /output/entry.png
MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py   # or choose the directory
```

Output: one 1024×1024 PNG (well under 1 MiB).

## How it works

Pure Python standard library only — no Pillow, no third-party packages.
`main.py` contains a small scanline rasterizer (spans with fractional-edge
anti-aliasing) supporting ellipses, rotated ellipses, polygons, smooth
Catmull-Rom blobs, Bézier strokes, and merged-circle fluff puffs, plus a
hand-rolled PNG encoder built on `zlib` and `struct`. The whole scene —
room, sofa, exploded cushion, and the very innocent dog — is composed from
those primitives and renders in about a second.

## License

MIT — see [LICENSE](LICENSE).
