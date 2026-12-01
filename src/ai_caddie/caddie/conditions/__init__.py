"""Weather and air for the caddie: air density and per-shot wind, from Open-Meteo."""
from .models import AirDensity, ShotWind, Weather
from .physics import air_density, effective_wind, pressure_at_elevation, shot_wind
from .weather import OpenMeteoWeather

__all__ = [
    "AirDensity", "OpenMeteoWeather", "ShotWind", "Weather",
    "air_density", "effective_wind", "pressure_at_elevation", "shot_wind",
]
