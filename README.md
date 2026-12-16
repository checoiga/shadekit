# shadekit

How much energy does a rooftop PV system really make when there are water
tanks, parapets, stair housings and a neighbour's wall around it?

shadekit models the roof and its obstacles in 3D, follows the sun hour by
hour through a typical year and, in the next stages, will trace shade down to
every cell and solve the electrical mismatch through bypass diodes, strings
and the inverter's MPPT. Python, standard library only.

All example houses, roofs and obstacles are invented. Module data come from a
public datasheet (Connera BFC); the inverters are invented examples until real
public datasheets are added. No prices.

## What is here (v0.1.0)

- **Sun** (`shadekit.sun`): NOAA solar position equations (declination,
  equation of time, refraction), local standard time with a fixed UTC offset.
- **Sky** (`shadekit.sky`): clear-sky GHI (Haurwitz), DNI (Meinel, Kasten-Young
  air mass), diffuse by difference, monthly clearness factors for typical
  weather, plane-of-array transposition (beam, isotropic sky, ground).
- **Geometry** (`shadekit.geometry`): roofs as tilted rectangles, obstacles as
  upright boxes and cylinders, modules placed flush or on racks, every module
  split into its cells and bypass substrings (132 half-cut cells, 6 x 22,
  3 substrings of two columns each; simplified wiring).
- **Project** (`shadekit.project`): TOML file with site, roofs, obstacles and
  arrays; layout checks (module out of the roof, module on top of an obstacle);
  an hourly **unshaded baseline** for a year with NOCT cell temperature: the
  upper bound that the shading engine must reproduce with no obstacles.

```bash
pip install -e ".[dev]"
shadekit layout examples/flat_roof_racks.toml --strict
shadekit baseline examples/flat_roof_racks.toml
shadekit sun --lat 25.42 --lon -101 --utc -6 --date 2025-06-21
pytest -q
```

## The hard problem

Real rooftops are partly shaded, and a PV string does not lose power in
proportion to the shaded area. One shaded cell can force its bypass diode to
conduct and drop a third of a module; a whole string's I-V curve then has
several maxima, and the inverter's tracker may settle on the wrong one. Getting
the yearly energy right means coupling three hard pieces, at scale:

1. **Shading engine.** For every hour of the year and every cell of every
   module, decide whether the ray toward the sun is blocked by an obstacle or
   by another row of modules, plus how much of the sky each cell sees (diffuse
   shading). Scale target: 8,760 hours x 100+ modules x 132 cells, which is over
   100 million ray tests per year, in pure Python. That needs a spatial index
   (grid or bounding-volume hierarchy) and reuse between neighbouring hours.
2. **Electrical mismatch.** A single-diode model per cell group, bypass diodes
   per substring, modules in series and strings in parallel on each MPPT input.
   Solving the combined, non-linear I-V curve every hour without losing the
   global maximum.
3. **Tracker behaviour.** Find the global maximum, and also what a real
   perturb-and-observe tracker would find, then apply the inverter's voltage
   window, current limit, clipping and efficiency.

## How success is checked

Each stage has a bar that a test can check:

| Stage | Check |
|---|---|
| Sun and sky (done) | Declination at the solstices within 0.05 deg; noon elevation within 0.15 deg; equation of time within 0.3 min of its known extremes |
| Shading engine | No obstacles gives exactly the unshaded baseline; a pole's shadow length and direction match the closed form within 1 cm; benchmarks at 10, 50 and 100+ modules for a full year |
| Electrical model | One fully shaded cell drops a module by about one third through its bypass diode; the string curve shows the expected number of maxima; power balance across the chain |
| Tracker and inverter | Global maximum never below the tracker result; clipping and voltage limits respected every hour |
| Studies | Losses split into shade, mismatch, temperature and clipping that add up to the difference from the baseline |

## Sessions

1. Shading engine, brute force first, used as the reference.
2. Spatial index and hour-to-hour reuse, matching the brute force exactly,
   with timing benchmarks.
3. Cell and substring I-V model with bypass diodes.
4. Strings, MPPT inputs and global versus local maxima.
5. Inverter limits and yearly loss breakdown.
6. Layout studies: stringing options, row spacing, module-level electronics.

## License

Apache-2.0
