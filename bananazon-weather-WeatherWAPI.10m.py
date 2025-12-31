#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/xbar-plugins/blob/main/bananazon-weather-WeatherWAPI.10m.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Display the weather using weatherapi.com</xbar.desc>
# <xbar.title>Weather WeatherAPI</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.var>string(API_KEY=): The OpenWeatherMap API key</xbar.var>
# <xbar.var>string(LOCATION="Los Angeles, CA, US"): The location to use</xbar.var>
# <xbar.var>string(UNITS=F): The unit to use: (C)elsius or (F)ahrenheit</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[API_KEY=, DEBUG_ENABLED=false, LOCATION="Los Angeles, CA, US", UNITS=F]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>600</swiftbar.refreshInterval>

import json
import re
from datetime import datetime
from typing import OrderedDict, TypeAlias, cast

from dacite import Config, from_dict

from swiftbar import glyphs, http
from swiftbar.data import weather
from swiftbar.params import Params
from swiftbar.plugin import Plugin, PluginOption, PluginSettingConfig
from swiftbar.util import conversion, network, time

plugin: Plugin = Plugin(debug=False)

DEFAULT_LOCATIONS = ["San Diego, CA, US", "New York, NY, US"]

JSONValue: TypeAlias = (
    dict[str, "JSONValue"] | list["JSONValue"] | str | int | float | bool | None
)


class Weather:
    global plugin

    def __init__(self, **kwargs) -> None:
        self.success: bool = True
        self.error: str | None = None

        self.api_key = kwargs.get("api_key", None)
        self.location = kwargs.get("location", None)
        self.icon = glyphs.weather_day_sunny
        self.weather_data: weather.WeatherData = weather.WeatherData()

        if not self.api_key:
            self.success = False
            self.error = "Missing API key"
            return

        if not self.location:
            self.success = False
            self.error = "Missing locaton"
            return

    def _process_alert_description(self, desc: str) -> dict[str, str]:
        pattern = re.compile(
            r"""
            ^\s*\*\s*                 # leading *, with optional whitespace
            ([A-Z][A-Z\s]+?)          # section title (WHAT, ADDITIONAL DETAILS, etc.)
            \s*\.{3}\s*               # ellipsis with optional spaces
            (.*?)                     # section body (non-greedy)
            (?=^\s*\*\s*[A-Z][A-Z\s]+?\s*\.{3}|\Z)  # next section or EOF
            """,
            re.MULTILINE | re.DOTALL | re.VERBOSE,
        )

        output: OrderedDict = OrderedDict()

        for title, body in pattern.findall(desc):
            clean_title = title.strip().title()

            # Normalize whitespace inside body
            clean_body = re.sub(r"\s+", " ", body).strip()

            output[clean_title] = clean_body

        return output

    def _set_uv_index(self, uv_index: float = 0.0) -> None:
        # f"{weather.current.uv} of 11 ({get_uv_index(uv_index=weather.current.uv)})"
        uv = float(self.weather_data.current.uv)
        level: str = "Unknown"

        if uv >= 0 and uv < 6:
            level = "Moderate"
        elif uv >= 6 and uv < 8:
            level = "High"
        elif uv >= 8 and uv < 11:
            level = "Very High"
        elif uv > 11:
            level = "Extreme"

        self.weather_data.current.uv_index = (
            f"{self.weather_data.current.uv} of 11 ({level})"
        )

    def get_weather(self):
        plugin.logger.info(f"fetching weather for {self.location}")
        response = http.request(
            method="GET",
            url="https://api.weatherapi.com/v1/forecast.json",
            params={
                "key": self.api_key,
                "q": self.location,
                "days": 8,
                "aqi": "yes",
                "alerts": "yes",
            },
        )

        if response:
            if response.status == 200:
                plugin.logger.info(f"fetch for {self.location} successful")
                if response.body:
                    json_data = cast(dict[str, JSONValue], json.loads(response.body))

                    try:
                        self.weather_data = from_dict(
                            data_class=weather.WeatherData,
                            data=json_data,
                            config=Config(
                                cast=[int, str],
                                type_hooks={datetime: datetime.fromisoformat},
                            ),
                        )
                    except Exception as e:
                        self.success = False
                        self.error = str(e)
                        return

                    self.icon = weather.get_icon(
                        condition_code=self.weather_data.current.condition.code,
                        is_day=True if self.weather_data.current.is_day else False,
                    )
                    self._set_uv_index()
                else:
                    self.success = False
                    self.error = "Empty response body"
                    return
            else:
                self.success = False
                self.error = f"Received a non-200 ({response.status}) status code"
                return
        else:
            self.success = False
            self.error = "No response received"
            return


def main() -> None:
    global plugin

    default_location: str = ""
    valid_locations: list[str] = []

    # Special handling here
    if (
        "OPTIONS" in plugin.configuration
        and type(plugin.configuration["OPTIONS"]) is list
        and len(plugin.configuration["OPTIONS"]) > 0
    ):
        valid_locations = plugin.configuration["OPTIONS"]
    else:
        valid_locations = DEFAULT_LOCATIONS

    if "LOCATION" in plugin.configuration and plugin.configuration["LOCATION"]:
        default_location = plugin.configuration["LOCATION"]
    else:
        default_location = valid_locations[0]

    plugin.defaults = OrderedDict(
        [
            (
                "EXTENDED_DETAILS_ENABLED",
                PluginOption(
                    default_value=True,
                    valid_values=[True, False],
                    type=bool,
                    setting_configuration=PluginSettingConfig(
                        default=False,
                        flag="--extended-details",
                        title="extended weather details",
                    ),
                ),
            ),
            (
                "OPTIONS",
                PluginOption(
                    default_value=valid_locations,
                    type=str,
                ),
            ),
            (
                "LOCATION",
                PluginOption(
                    default_value=default_location,
                    valid_values=list(valid_locations),
                    type=str,
                    setting_configuration=PluginSettingConfig(
                        default=None,
                        flag="--location",
                        title="Location",
                    ),
                ),
            ),
            (
                "API_KEY",
                PluginOption(
                    default_value=None,
                    type=str,
                ),
            ),
            (
                "UNIT",
                PluginOption(
                    default_value="F",
                    valid_values=["C", "F"],
                    type=str,
                    setting_configuration=PluginSettingConfig(
                        default=None,
                        flag="--unit",
                        title="Unit",
                    ),
                ),
            ),
        ]
    )
    plugin.setup()

    api_key = plugin.configuration["API_KEY"]
    extended_details_enabled = plugin.configuration["EXTENDED_DETAILS_ENABLED"]
    location = plugin.configuration["LOCATION"]
    unit = plugin.configuration["UNIT"]

    if not network.network_is_reachable():
        plugin.print_menu_title(
            text=f"{glyphs.md_alert}{glyphs.icon_spacer}Weather failure",
            params=Params(color="gray"),
        )
        plugin.print_menu_item(text="The network is unreachable")
    else:
        w = Weather(api_key=api_key, location=location, unit=unit)
        w.get_weather()
        if w.success:
            plugin.logger.info(f"begin parsing results for {w.location}")

            # Massage some of the data
            w.weather_data.current.is_day = (
                True if w.weather_data.current.is_day == 1 else False
            )

            for day in w.weather_data.forecast.forecastday:
                if day.day:
                    day.day.daily_will_it_rain = (
                        True if day.day.daily_will_it_rain == 1 else False
                    )
                    day.day.daily_will_it_snow = (
                        True if day.day.daily_will_it_snow == 1 else False
                    )
                if day.hour:
                    for hour in day.hour:
                        hour.is_day = True if hour.is_day == 1 else False
                        hour.will_it_rain = True if hour.will_it_rain == 1 else False
                        hour.will_it_snow = True if hour.will_it_snow == 1 else False

            for idx, _ in enumerate(w.weather_data.forecast.forecastday):
                if w.weather_data.forecast.forecastday[idx].astro.moonrise:
                    w.weather_data.forecast.forecastday[
                        idx
                    ].astro.moonrise_unix = time.to_unix_time(
                        input=w.weather_data.forecast.forecastday[idx].astro.moonrise
                    )
                if w.weather_data.forecast.forecastday[idx].astro.moonset:
                    w.weather_data.forecast.forecastday[
                        idx
                    ].astro.moonset_unix = time.to_unix_time(
                        input=w.weather_data.forecast.forecastday[idx].astro.moonset
                    )
                if w.weather_data.forecast.forecastday[idx].astro.sunrise:
                    w.weather_data.forecast.forecastday[
                        idx
                    ].astro.sunrise_unix = time.to_unix_time(
                        input=w.weather_data.forecast.forecastday[idx].astro.sunrise
                    )
                if w.weather_data.forecast.forecastday[idx].astro.sunset:
                    w.weather_data.forecast.forecastday[
                        idx
                    ].astro.sunset_unix = time.to_unix_time(
                        input=w.weather_data.forecast.forecastday[idx].astro.sunset
                    )

            # from pprint import pprint

            # pprint(w.weather_data)
            # exit()
            if unit == "C":
                distance = "km"
                height = "mm"
                unit = "C"
                speed = "kph"
                current_temp = w.weather_data.current.temp_c
                dewpoint = w.weather_data.current.dewpoint_c
                feels_like = w.weather_data.current.feelslike_c
                max_temp = w.weather_data.forecast.forecastday[0].day.maxtemp_c
                min_temp = w.weather_data.forecast.forecastday[0].day.mintemp_c
                preciptation = w.weather_data.current.precip_mm
                pressure = w.weather_data.current.pressure_mb
                visibility = w.weather_data.current.vis_km
                wind_speed = w.weather_data.current.wind_kph
            else:
                distance = "miles"
                height = "in"
                unit = "F"
                speed = "mph"
                current_temp = w.weather_data.current.temp_f
                dewpoint = w.weather_data.current.dewpoint_f
                feels_like = w.weather_data.current.feelslike_f
                max_temp = w.weather_data.forecast.forecastday[0].day.maxtemp_f
                min_temp = w.weather_data.forecast.forecastday[0].day.mintemp_f
                preciptation = w.weather_data.current.precip_in
                pressure = w.weather_data.current.pressure_in
                visibility = w.weather_data.current.vis_miles
                wind_speed = w.weather_data.current.wind_mph

            sunrise_unix = w.weather_data.forecast.forecastday[0].astro.sunrise_unix
            sunset_unix = w.weather_data.forecast.forecastday[0].astro.sunset_unix
            moonrise_unix = w.weather_data.forecast.forecastday[0].astro.moonrise_unix
            moonset_unix = w.weather_data.forecast.forecastday[0].astro.moonset_unix
            moon_phase = w.weather_data.forecast.forecastday[0].astro.moon_phase
            plugin.logger.info(f"finished parsing results for {w.location}")

            plugin.print_menu_title(
                text=f"{w.icon}{glyphs.icon_spacer}{location} {round(current_temp)}°{unit}",
                params=Params(dropdown=True),
            )
            if extended_details_enabled:
                if w.weather_data.alerts.alert and len(w.weather_data.alerts.alert) > 0:
                    plugin.print_menu_item(text="Alerts")
                    for a in w.weather_data.alerts.alert:
                        areas: list[str] = []
                        if a.areas:
                            areas = sorted(re.split(r"\s*;\s*", a.areas))
                        alert: OrderedDict = OrderedDict()
                        alert_title: list[str] = []
                        if a.certainty:
                            alert_title.append(a.certainty)
                        if a.severity:
                            alert_title.append(a.severity)
                        if a.event:
                            alert_title.append(a.event)
                        else:
                            alert_title.append("alert")

                        title_text = " ".join(alert_title).capitalize()
                        if len(areas) > 0:
                            title_text += f" near {areas[0]}"
                        if len(areas) > 1:
                            title_text += f" (+{len(areas) - 1})"

                        plugin.print_menu_item(text=title_text, level=2)

                        if areas:
                            alert["Areas"] = areas
                        if a.desc:
                            alert["Description"] = w._process_alert_description(
                                desc=a.desc
                            )
                        if a.msgtype:
                            alert["Message Type"] = a.msgtype
                        if a.headline:
                            alert["Headline"] = a.headline.replace("\n", " ")
                        if a.category:
                            alert["Category"] = a.category
                        if a.note:
                            alert["Note"] = a.note.replace("\n", " ")
                        if a.certainty:
                            alert["Certainty"] = a.certainty
                        if a.severity:
                            alert["Severity"] = a.severity
                        if a.urgency:
                            alert["Urgency"] = a.urgency
                        if a.effective:
                            alert["Effective"] = a.effective.strftime(
                                format="%Y-%m-%d %H:%M"
                            )
                        if a.expires:
                            alert["Expires"] = a.expires.strftime(
                                format="%Y-%m-%d %H:%M"
                            )

                        plugin.print_ordered_dict(
                            data=alert,
                            level=3,
                            justify="left",
                            params=Params(trim=False),
                        )

                current: OrderedDict = OrderedDict()
                if w.weather_data.current.condition.text:
                    current["Condition"] = (
                        f"{w.weather_data.current.condition.text.title()} ({w.weather_data.current.condition.code})"
                    )
                if feels_like:
                    current["Feels Like"] = (
                        f"{round(feels_like)}°{plugin.configuration['UNIT']}"
                    )
                if max_temp and min_temp:
                    current["High / Low"] = (
                        f"{round(max_temp)}°{unit} / {round(min_temp)}°{unit}"
                    )

                if wind_speed and w.weather_data.current.wind_degree:
                    current["Wind"] = (
                        f"{wind_speed} {speed} @ {w.weather_data.current.wind_degree}°"
                    )

                if w.weather_data.current.cloud:
                    current["Cloud Cover"] = f"{w.weather_data.current.cloud}%"

                if w.weather_data.current.humidity:
                    current["Humidity"] = f"{w.weather_data.current.humidity}%"

                if w.weather_data.forecast.forecastday[0].day.daily_will_it_rain:
                    current["Chance of Rain"] = conversion.float_to_pct(
                        number=w.weather_data.forecast.forecastday[
                            0
                        ].day.daily_chance_of_rain
                    )

                if dewpoint:
                    current["Dew Point"] = f"{dewpoint}°{unit}"

                if w.weather_data.current.uv_index:
                    current["UV Index"] = w.weather_data.current.uv_index
                elif w.weather_data.current.uv and w.weather_data.current.uv > -1:
                    current["UV Index"] = f"{w.weather_data.current.uv} of 11"

                if visibility:
                    current["Visibility"] = f"{visibility} {distance}"

                if pressure:
                    current["Pressure"] = f"{pressure} {height}"

                if preciptation:
                    current["Precipitation"] = f"{preciptation} {height}"

                if sunrise_unix and sunset_unix:
                    sunrise = time.to_24hour_time(input=sunrise_unix)
                    sunset = time.to_24hour_time(input=sunset_unix)
                    if sunrise and sunset:
                        current["Sunrise"] = sunrise
                        current["Sunset"] = sunset

                if moonrise_unix and moonset_unix:
                    moonrise = time.to_24hour_time(input=moonrise_unix)
                    moonset = time.to_24hour_time(input=moonset_unix)
                    if moonrise and moonset:
                        current["Moonrise"] = moonrise
                        current["Moonset"] = moonset

                if moon_phase:
                    current["Moon Phase"] = moon_phase

                plugin.print_ordered_dict(data=current, justify="left")

                if w.weather_data.current.air_quality:
                    plugin.print_blank_line()
                    plugin.print_menu_item(text="Air Quality")
                    air_quality: OrderedDict = OrderedDict()
                    if w.weather_data.current.air_quality.co:
                        air_quality["Carbon Monoxide"] = (
                            f"{w.weather_data.current.air_quality.co} µg/m³"
                        )
                    if w.weather_data.current.air_quality.no2:
                        air_quality["Nitrogen Dioxide"] = (
                            f"{w.weather_data.current.air_quality.no2} µg/m³"
                        )
                    if w.weather_data.current.air_quality.o3:
                        air_quality["Ozone"] = (
                            f"{w.weather_data.current.air_quality.o3} µg/m³"
                        )
                    if w.weather_data.current.air_quality.so2:
                        air_quality["Sulfur Dioxide"] = (
                            f"{w.weather_data.current.air_quality.so2} µg/m³"
                        )
                    if w.weather_data.current.air_quality.pm2_5:
                        air_quality["Fine Particulate Matter"] = (
                            f"{w.weather_data.current.air_quality.pm2_5} µg/m³"
                        )
                    if w.weather_data.current.air_quality.pm10:
                        air_quality["Coarse Particulate Matter"] = (
                            f"{w.weather_data.current.air_quality.pm10} µg/m³"
                        )
                    plugin.print_ordered_dict(data=air_quality, justify="left")

    plugin.render_footer()


if __name__ == "__main__":
    main()
