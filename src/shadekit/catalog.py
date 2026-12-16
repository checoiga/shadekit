"""Equipment catalog.

Modules: values from the public Connera BFC datasheet (STC, temperature
coefficients, dimensions, 132 half-cut cells). The cell grid (6 x 22) and the
three bypass substrings of two columns each are the usual half-cut layout,
simplified; the datasheet does not draw the internal wiring.

Inverters: only an invented example for now (marked EXAMPLE). Add real models
from public datasheets with attribution; never supplier prices.
"""

from __future__ import annotations

from dataclasses import dataclass

from .geometry import CellLayout


@dataclass(frozen=True)
class Module:
    name: str
    power_w: float
    vmp_v: float
    imp_a: float
    voc_v: float
    isc_a: float
    gamma_pmax_per_c: float
    beta_voc_per_c: float
    alpha_isc_per_c: float
    noct_c: float
    length_m: float
    width_m: float
    cells: CellLayout
    source: str


@dataclass(frozen=True)
class Inverter:
    name: str
    ac_power_w: float
    max_dc_voltage_v: float
    mppt_min_v: float
    mppt_max_v: float
    mppt_count: int
    max_input_current_a: float    # per MPPT
    efficiency: float             # weighted, flat for now
    source: str


HALF_CUT_132 = CellLayout(columns=6, rows=22, bypass_diodes=3)

MODULES = {
    "CONNERA-630BFC": Module("CONNERA-630BFC", 630.0, 41.02, 15.36, 49.48, 16.20,
                             -0.00290, -0.00250, 0.00045, 45.0, 2.382, 1.134,
                             HALF_CUT_132, "Connera BFC datasheet (public)"),
    "CONNERA-645BFC": Module("CONNERA-645BFC", 645.0, 40.96, 15.75, 49.25, 16.40,
                             -0.002482, -0.00259, 0.00035, 45.0, 2.382, 1.134,
                             HALF_CUT_132, "Connera BFC datasheet (public)"),
}

INVERTERS = {
    "EXAMPLE-5K-2MPPT": Inverter("EXAMPLE-5K-2MPPT", 5000.0, 600.0, 90.0, 520.0, 2, 16.0,
                                 0.97, "invented example, not a real product"),
    "EXAMPLE-10K-2MPPT": Inverter("EXAMPLE-10K-2MPPT", 10000.0, 1000.0, 160.0, 850.0, 2, 26.0,
                                  0.975, "invented example, not a real product"),
}


def module(name: str) -> Module:
    key = name.strip().upper()
    if key not in MODULES:
        raise ValueError(f"unknown module {name!r}; known: {', '.join(MODULES)}")
    return MODULES[key]


def inverter(name: str) -> Inverter:
    key = name.strip().upper()
    if key not in INVERTERS:
        raise ValueError(f"unknown inverter {name!r}; known: {', '.join(INVERTERS)}")
    return INVERTERS[key]
