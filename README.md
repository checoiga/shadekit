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

## Roadmap

The hard part comes next:

1. **Shading engine**: for every hour and every cell, does the ray toward the
   sun hit an obstacle or another module row? Fast enough for 8,760 hours x
   hundreds of modules x 132 cells (spatial indexing), plus diffuse shading
   (sky view factor).
2. **Electrical model**: single-diode I-V curve per cell group, bypass diodes
   per substring, modules in series, strings in parallel per MPPT; curves with
   several maxima under partial shade.
3. **MPPT**: global maximum versus what a perturb-and-observe tracker finds;
   inverter limits (voltage window, current, clipping, efficiency).
4. **Studies**: losses split into shade, mismatch, temperature and clipping;
   compare stringing options and module-level electronics.

Checks planned at each stage: no obstacles gives the baseline; a pole's shadow
length against the closed form; one shaded cell drops about one third of a
module's power through its bypass diode; energy balance across the chain.

## License

Apache-2.0
