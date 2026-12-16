# website

AlphaPrism user-facing website: user guides, automatically generated per-body support pages, and mod catalogue.

- **Maintainer:** `@Knallli` (Org owner: `@ivica00`)

## Architecture
- Consumes versioned releases from [`AlphaPrism-dev/devices`](https://github.com/AlphaPrism-dev/devices) and the mod index from [`AlphaPrism-dev/prism-mods`](https://github.com/AlphaPrism-dev/prism-mods).
- Per-body pages are generated from release data rather than maintained by hand.

## AlphaPrism Simulator

[Try the community demo](https://jebagu.github.io/alphaprism-simulator/) to explore the Mods tab on a simulated Sony α7 III. Open **Color → Recipe Lab** to see how the picker appears in live view. The simulator runs in the browser without connecting to a camera.

The [simulator directory](simulator/) contains the build instructions, tests and [license](simulator/LICENSE). Its static output can be served at a subpath such as `/simulator/`. The standalone workflow stays inactive in this directory.
