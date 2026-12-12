# capsule_naca0012_aoa5_xtr

Files: [`capsule_naca0012_aoa5_xtr/`](capsule_naca0012_aoa5_xtr/),
card [`capsule_naca0012_aoa5_xtr.card.json`](capsule_naca0012_aoa5_xtr.card.json)

The case of [`capsule_naca0012_aoa5`](capsule_naca0012_aoa5.md), NACA 0012 at
5 degrees, $Re_c = 10^6$, built again from its card by the public chain: the
adapter in [`adapters/starccm/`](../adapters/starccm/README.md) and
`tools/extract_capsule.py` at commit `654899c`, which declare SPEC 0.20. The
`_xtr` suffix is the one the chain gives the simulation it saves, and here it
also tells this capsule from the hand-built one of Part 2, which stays as it
was published.

The run is the one of Part 2, repeated in Simcenter STAR-CCM+ 2606: 2285
iterations, `cl` 0.528 and `cd` 0.0123. What changes is the capsule around it:
`viridis` instead of the grey scale of the card of Part 2, the layout of
SPEC 3.3 and a `manifest.json` that names the chain.

## Known issues

- One incidence only; the pair with 7 degrees exists only for the hand-built
  capsules.
