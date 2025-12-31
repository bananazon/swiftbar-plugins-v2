from dataclasses import dataclass, field
from datetime import datetime

from swiftbar import glyphs


def get_icon(condition_code: int, is_day: bool) -> str:
    # https://www.weatherapi.com/docs/weather_conditions.json
    if condition_code == 1000:  # Sunny
        if is_day:
            return glyphs.weather_day_sunny
        else:
            return glyphs.md_weather_night

    elif condition_code == 1003:
        if is_day:  # Partly cloudy
            return glyphs.md_weather_partly_cloudy
        else:
            return glyphs.md_weather_night_partly_cloudy

    elif condition_code == 1006:  # Cloudy
        if is_day:
            return glyphs.md_weather_cloudy
        else:
            return glyphs.md_weather_cloudy

    elif condition_code == 1009:  # Overcast
        if is_day:
            return glyphs.weather_day_sunny_overcast
        else:
            return glyphs.weather_night_cloudy

    elif condition_code == 1030:  # Mist
        if is_day:
            return glyphs.md_weather_hazy
        else:
            return glyphs.md_weather_hazy

    elif condition_code == 1063:  # Patchy rain possible
        if is_day:
            return glyphs.md_weather_partly_rainy
        else:
            return glyphs.md_weather_partly_rainy

    elif condition_code == 1066:  # Patchy snow possible
        if is_day:
            return glyphs.md_weather_partly_snowy
        else:
            return glyphs.md_weather_partly_snowy

    elif condition_code == 1114:  # Blowing snow
        if is_day:
            return glyphs.weather_snow_wind
        else:
            return glyphs.weather_day_snow_wind

    elif condition_code == 1135:
        return glyphs.md_weather_fog

    elif condition_code == 1183:
        if is_day:
            return glyphs.weather_rain_mix
        else:
            return glyphs.weather_rain_mix

    elif condition_code in [
        1069,
        1204,
        1249,
    ]:  # Patchy sleet possible / Light sleet /Light sleet showers
        if is_day:
            return glyphs.weather_day_sleet
        else:
            return glyphs.weather_night_sleet

    elif condition_code in [
        1207,
        1252,
    ]:  # Moderate or heavy sleet / Moderate or heavy sleet showers
        if is_day:
            return glyphs.weather_day_sleet_storm
        else:
            return glyphs.weather_night_alt_sleet_storm

    elif (
        condition_code in [1210, 1213, 1216, 1219, 1222, 1225]
    ):  # Patchy light snow / Light snow / Patchy moderate snow / Moderate snow / Patchy heavy snow / Heavy snow
        if is_day:
            return glyphs.weather_day_snow
        else:
            return glyphs.weather_night_snow

    elif condition_code == 1240:  # Light rain shower
        if is_day:
            return glyphs.weather_day_rain
        else:
            return glyphs.weather_night_rain

    elif condition_code == 1243:  # Moderate or heavy rain shower
        if is_day:
            return glyphs.weather_day_showers
        else:
            return glyphs.weather_night_showers

    elif condition_code == 1246:  # Torrential rain shower
        if is_day:
            return glyphs.weather_day_storm_showers
        else:
            return glyphs.weather_night_storm_showers

    return glyphs.weather_day_sunny


@dataclass
class WeatherLocation:
    country: str = ""
    lat: str = ""
    localtime_epoch: int = 0
    localtime: datetime | None = None
    lon: str = ""
    name: str = ""
    region: str = ""
    tz_id: str = ""


# Condition
@dataclass
class WeatherCondition:
    code: int = 0
    icon: str | None = None
    text: str | None = None


@dataclass
class AirQualityItem:
    level: str = "Unknown"
    number: float = 0.0


@dataclass
class AirQuality:
    co: float = 0.0
    no2: float = 0.0
    o3: float = 0.0
    so2: float = 0.0
    pm2_5: float = 0.0
    pm10: float = 0.0
    us_epa_index: int = 0
    gb_defra_index: int = 0


@dataclass
class WeatherCurrent:
    air_quality: AirQuality = field(default_factory=AirQuality)
    cloud: int = 0
    condition: WeatherCondition = field(default_factory=WeatherCondition)
    dewpoint_c: float = 0.0
    dewpoint_f: float = 0.0
    feelslike_c: float = 0.0
    feelslike_f: float = 0.0
    gust_kph: float = 0.0
    gust_mph: float = 0.0
    heatindex_c: float = 0.0
    heatindex_f: float = 0.0
    humidity: int = 0
    is_day: int | bool = 0
    last_updated: datetime | None = None
    last_updated_epoch: int = 0
    precip_in: float = 0.0
    precip_mm: float = 0.0
    pressure_in: float = 0.0
    pressure_mb: float = 0.0
    temp_c: float = 0.0
    temp_f: float = 0.0
    uv: float = -1.0
    uv_index: str | None = None
    vis_km: float = 0.0
    vis_miles: float = 0.0
    wind_degree: int = 0
    wind_dir: str | None = None
    wind_kph: float = 0.0
    wind_mph: float = 0.0
    windchill_c: float = 0.0
    windchill_f: float = 0.0


# Forecast
@dataclass
class WeatherAstro:
    in_sun_up: bool = False
    is_moon_up: bool = False
    moon_illumination: int = 0
    moon_phase: str | None = None
    moonrise: str | None = None
    moonrise_unix: int = 0
    moonset: str | None = None
    moonset_unix: int = 0
    sunrise: str | None = None
    sunrise_unix: int = 0
    sunset: str | None = None
    sunset_unix: int = 0


@dataclass
class WeatherDay:
    avghumidity: int = 0
    avgtemp_c: float = 0.0
    avgtemp_f: float = 0.0
    avgvis_km: float = 0.0
    avgvis_miles: float = 0.0
    condition: WeatherCondition = field(default_factory=WeatherCondition)
    daily_chance_of_rain: int | float = 0
    daily_chance_of_snow: int | float = 0
    daily_will_it_rain: int | float = 0
    daily_will_it_snow: int | float = 0
    maxtemp: float = 0.0
    maxtemp_c: float = 0.0
    maxtemp_f: float = 0.0
    maxwind_kph: float = 0.0
    maxwind_mph: float = 0.0
    mintemp_c: float = 0.0
    mintemp_f: float = 0.0
    totalprecip_in: float = 0.0
    totalprecip_mm: float = 0.0
    totalsnow_cm: float = 0.0
    uv: float = 0.0
    uv_index: str | None = None


@dataclass
class WeatherForecastHour:
    chance_of_rain: int = 0
    chance_of_snow: int = 0
    cloud: int = 0
    condition: WeatherCondition = field(default_factory=WeatherCondition)
    dewpoint_c: float = 0.0
    dewpoint_f: float = 0.0
    feelslike_c: float = 0.0
    feelslike_f: float = 0.0
    gust_kph: float = 0.0
    gust_mph: float = 0.0
    heatindex_c: float = 0.0
    heatindex_f: float = 0.0
    humidity: int = 0
    is_day: int | float = 0
    precip_in: float = 0.0
    precip_mm: float = 0.0
    pressure_in: float = 0.0
    pressure_mb: float = 0.0
    snow_cm: float = 0.0
    temp_c: float = 0.0
    temp_f: float = 0.0
    time_epoch: int = 0
    time: datetime | None = None
    uv: int = 0
    uv_index: str | None = None
    vis_km: float = 0.0
    vis_miles: float = 0.0
    will_it_rain: int = 0
    will_it_snow: int = 0
    wind_degree: int = 0
    wind_dir: str | None = None
    wind_kph: float = 0.0
    wind_mph: float = 0.0
    windchill_c: float = 0.0
    windchill_f: float = 0.0


@dataclass
class WeatherForecastDay:
    astro: WeatherAstro = field(default_factory=WeatherAstro)
    date: datetime | None = None
    date_epoch: int = 0
    day: WeatherDay = field(default_factory=WeatherDay)
    hour: list[WeatherForecastHour] = field(default_factory=list)


@dataclass
class WeatherForecast:
    forecastday: list[WeatherForecastDay] = field(default_factory=list)


@dataclass
class AlertDescription:
    What: str = ""
    Where: str = ""
    When: str = ""
    Impacts: str = ""
    AdditionalDetails: str = ""


@dataclass
class Alert:
    headline: str | None = None
    msgtype: str | None = None
    severity: str | None = None
    urgency: str | None = None
    areas: str | None = None
    category: str | None = None
    certainty: str | None = None
    event: str | None = None
    note: str | None = None
    effective: datetime | None = None
    expires: datetime | None = None
    desc: str | None = None
    instruction: str | None = None


@dataclass
class Alerts:
    alert: list[Alert] = field(default_factory=list)


@dataclass
class WeatherData:
    alerts: Alerts = field(default_factory=Alerts)
    location: WeatherLocation = field(default_factory=WeatherLocation)
    current: WeatherCurrent = field(default_factory=WeatherCurrent)
    forecast: WeatherForecast = field(default_factory=WeatherForecast)
