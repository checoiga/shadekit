"""Sun position from the NOAA solar calculator equations.

Accuracy is about 0.01 degrees between 1800 and 2100, enough for shading.
Times are local standard time (no daylight saving) with a fixed UTC offset.
Azimuth is measured clockwise from north (90 = east, 180 = south).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

DEG = math.pi / 180.0


@dataclass(frozen=True)
class SunPosition:
    elevation: float        # degrees above the horizon, refraction corrected
    azimuth: float          # degrees clockwise from north
    declination: float      # degrees
    equation_of_time: float # minutes

    @property
    def zenith(self) -> float:
        return 90.0 - self.elevation

    def vector(self) -> tuple[float, float, float]:
        """Unit vector toward the sun in (east, north, up)."""
        el, az = self.elevation * DEG, self.azimuth * DEG
        return (math.cos(el) * math.sin(az), math.cos(el) * math.cos(az), math.sin(el))


def julian_day(when: datetime, utc_offset_h: float) -> float:
    utc = when - timedelta(hours=utc_offset_h)
    y, m = utc.year, utc.month
    d = utc.day + (utc.hour + (utc.minute + utc.second / 60.0) / 60.0) / 24.0
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def _refraction(elev: float) -> float:
    """Atmospheric refraction correction in degrees (NOAA)."""
    if elev > 85.0:
        return 0.0
    te = math.tan(elev * DEG)
    if elev > 5.0:
        arc = 58.1 / te - 0.07 / te**3 + 0.000086 / te**5
    elif elev > -0.575:
        arc = 1735.0 + elev * (-518.2 + elev * (103.4 + elev * (-12.79 + elev * 0.711)))
    else:
        arc = -20.772 / te
    return arc / 3600.0


def position(when: datetime, latitude: float, longitude: float, utc_offset_h: float) -> SunPosition:
    """Sun position at a local standard time; longitude east positive."""
    jc = (julian_day(when, utc_offset_h) - 2451545.0) / 36525.0
    l0 = (280.46646 + jc * (36000.76983 + jc * 0.0003032)) % 360.0
    m = 357.52911 + jc * (35999.05029 - 0.0001537 * jc)
    e = 0.016708634 - jc * (0.000042037 + 0.0000001267 * jc)
    c = (math.sin(m * DEG) * (1.914602 - jc * (0.004817 + 0.000014 * jc))
         + math.sin(2 * m * DEG) * (0.019993 - 0.000101 * jc)
         + math.sin(3 * m * DEG) * 0.000289)
    true_long = l0 + c
    omega = 125.04 - 1934.136 * jc
    app_long = true_long - 0.00569 - 0.00478 * math.sin(omega * DEG)
    eps0 = 23.0 + (26.0 + (21.448 - jc * (46.815 + jc * (0.00059 - jc * 0.001813))) / 60.0) / 60.0
    eps = eps0 + 0.00256 * math.cos(omega * DEG)
    decl = math.asin(math.sin(eps * DEG) * math.sin(app_long * DEG)) / DEG

    yv = math.tan(eps / 2 * DEG) ** 2
    eot = 4.0 / DEG * (
        yv * math.sin(2 * l0 * DEG) - 2 * e * math.sin(m * DEG)
        + 4 * e * yv * math.sin(m * DEG) * math.cos(2 * l0 * DEG)
        - 0.5 * yv * yv * math.sin(4 * l0 * DEG) - 1.25 * e * e * math.sin(2 * m * DEG)
    )
    minutes = when.hour * 60 + when.minute + when.second / 60.0
    true_solar = (minutes + eot + 4.0 * longitude - 60.0 * utc_offset_h) % 1440.0
    hour_angle = true_solar / 4.0 - 180.0
    if hour_angle < -180.0:
        hour_angle += 360.0

    lat = latitude * DEG
    cos_z = (math.sin(lat) * math.sin(decl * DEG)
             + math.cos(lat) * math.cos(decl * DEG) * math.cos(hour_angle * DEG))
    zen = math.acos(max(-1.0, min(1.0, cos_z))) / DEG
    sin_z = math.sin(zen * DEG)
    if abs(sin_z) < 1e-9 or abs(math.cos(lat)) < 1e-9:
        az = 180.0
    else:
        x = (math.sin(lat) * math.cos(zen * DEG) - math.sin(decl * DEG)) / (math.cos(lat) * sin_z)
        x = max(-1.0, min(1.0, x))
        if hour_angle > 0:
            az = (math.acos(x) / DEG + 180.0) % 360.0
        else:
            az = (540.0 - math.acos(x) / DEG) % 360.0
    elev = 90.0 - zen
    return SunPosition(elev + _refraction(elev), az, decl, eot)
