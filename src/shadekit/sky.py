"""Clear-sky irradiance and plane-of-array transposition.

- Extraterrestrial normal irradiance with the yearly eccentricity term.
- Global horizontal (GHI) from the Haurwitz clear-sky model.
- Direct normal (DNI) from Meinel's air-mass model (Kasten-Young air mass).
- Diffuse horizontal (DHI) = GHI - DNI cos(zenith), floored at a small share of GHI.
- A monthly clearness factor scales the clear sky down to typical weather.
- Plane of array (POA): beam + isotropic sky diffuse + ground reflection.

These are standard textbook models; they set the unshaded baseline that the
shading engine will be checked against.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .sun import DEG, SunPosition

SOLAR_CONSTANT = 1361.0


@dataclass(frozen=True)
class Irradiance:
    ghi: float
    dni: float
    dhi: float


@dataclass(frozen=True)
class PlaneIrradiance:
    beam: float
    sky_diffuse: float
    ground: float
    aoi: float           # angle of incidence, degrees

    @property
    def total(self) -> float:
        return self.beam + self.sky_diffuse + self.ground


def extraterrestrial(day_of_year: int) -> float:
    return SOLAR_CONSTANT * (1.0 + 0.033 * math.cos(2 * math.pi * day_of_year / 365.0))


def air_mass(zenith_deg: float) -> float:
    """Kasten-Young relative air mass."""
    if zenith_deg >= 90.0:
        return math.inf
    return 1.0 / (math.cos(zenith_deg * DEG) + 0.50572 * (96.07995 - zenith_deg) ** -1.6364)


def clear_sky(sun: SunPosition, day_of_year: int, clearness: float = 1.0) -> Irradiance:
    if sun.elevation <= 0.0:
        return Irradiance(0.0, 0.0, 0.0)
    cz = math.cos(sun.zenith * DEG)
    ghi = 1098.0 * cz * math.exp(-0.059 / cz)
    am = air_mass(sun.zenith)
    dni = extraterrestrial(day_of_year) * 0.7 ** (am ** 0.678)
    dhi = max(0.1 * ghi, ghi - dni * cz)
    dni = (ghi - dhi) / cz if cz > 0 else 0.0
    # cloudy weather: direct light drops more than diffuse
    k = max(0.0, min(1.0, clearness))
    dni_w = dni * k * k
    dhi_w = dhi * (1.0 + 0.6 * (1.0 - k)) * k ** 0.25
    return Irradiance(dni_w * cz + dhi_w, dni_w, dhi_w)


def angle_of_incidence(sun: SunPosition, tilt: float, azimuth: float) -> float:
    """Angle between the sun and the normal of a plane (tilt, azimuth in degrees)."""
    cos_aoi = (math.cos(sun.zenith * DEG) * math.cos(tilt * DEG)
               + math.sin(sun.zenith * DEG) * math.sin(tilt * DEG)
               * math.cos((sun.azimuth - azimuth) * DEG))
    return math.acos(max(-1.0, min(1.0, cos_aoi))) / DEG


def plane_of_array(sun: SunPosition, irr: Irradiance, tilt: float, azimuth: float,
                   albedo: float = 0.2) -> PlaneIrradiance:
    aoi = angle_of_incidence(sun, tilt, azimuth)
    beam = max(0.0, irr.dni * math.cos(aoi * DEG))
    sky = irr.dhi * (1.0 + math.cos(tilt * DEG)) / 2.0
    ground = irr.ghi * albedo * (1.0 - math.cos(tilt * DEG)) / 2.0
    return PlaneIrradiance(beam, sky, ground, aoi)
