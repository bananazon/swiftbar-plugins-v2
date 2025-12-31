#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/master/bananazon-network-WifiSignal.30s.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Display the current WiFi signal strength</xbar.desc>
# <xbar.title>WiFi Signal</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.var>boolean(EXTENDED_DETAILS_ENABLED=true): Show extended information about the WiFi connection.</xbar.var>
# <xbar.var>string(INTERFACE=en0): The network interface to measure.</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false, EXTENDED_DETAILS_ENABLED=true, INTERFACE=en0]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>

import json
import re
from typing import OrderedDict, TypeAlias, cast

from dacite import Config, from_dict

from swiftbar import glyphs
from swiftbar.data import wifi_signal
from swiftbar.params import Params
from swiftbar.plugin import (
    Plugin,
    PluginOption,
    PluginSettingConfig,
)
from swiftbar.util import network, system

plugin: Plugin = Plugin(debug=False)

JSONValue: TypeAlias = (
    dict[str, "JSONValue"] | list["JSONValue"] | str | int | float | bool | None
)


class WifiSignal:
    global plugin

    def __init__(self, **kwargs) -> None:
        self.success: bool = False
        self.error: str | None = None
        self.interface = kwargs.get("interface")

        self.authenticated: bool = False
        self.band: int = 0
        self.channel: str | None = None
        self.channel_number: int = 0
        self.corewlan_version: str | None = None
        self.driver: str | None = None
        self.family_version: str | None = None
        self.icon: str | None = None
        self.kext_name: str | None = None
        self.kext_version: str | None = None
        self.level: str | None = None
        self.mode: str | None = None
        self.noise: int = 0
        self.quality: int = 0
        self.rating: str | None = None
        self.signal: int = 0
        self.snr: int = 0
        self.ssid: str | None = None
        self.width: int = 0

        if not self.interface:
            self.error = "Interface not specified"
            return

        if not network.interface_exists(interface=self.interface):
            self.error = "Interface doesn't exist"
            return

        if not network.interface_is_connected(interface=self.interface):
            self.error = "Interface disconnected"
            return

    def _determine_ssid(self) -> None:
        rc, stdout_raw, _ = system.run_piped_command(
            f"networksetup -listpreferredwirelessnetworks {self.interface} -json"
        )

        stdout = stdout_raw if isinstance(stdout_raw, str) else ""
        if rc == 0 and stdout:
            lines = re.split("\n", stdout)
            if (
                len(lines) > 1
                and lines[0] == f"Preferred networks on {self.interface}:"
            ):
                self.ssid = lines[1].strip()

    def _determine_wifi_band(self) -> None:
        if self.channel:
            pass
            # "48 (5GHz, 160MHz)"
            pattern = r"^(\d+)\s+\((\d+)GHz,\s+(\d+)MHz\)"
            match = re.search(pattern, self.channel)
            if match:
                self.channel_number = int(match.group(1))
                self.band = int(match.group(2))
                self.width = int(match.group(3))

    def _determine_wifi_level(self) -> None:
        if self.mode == "802.11n":
            self.level = "Wi-Fi 4"
        elif self.mode == "802.11ac":
            self.level = "Wi-Fi 5"
        elif self.mode == "802.11ax":
            self.level = "Wi-Fi 6"
            if self.band and self.band == 6:
                self.level = "Wi-Fi 6E"
        elif self.mode == "802.11be":
            self.level = "Wi-Fi 7"
        else:
            self.level = None

    def _determine_rating(self) -> None:
        if self.signal:
            if self.signal >= -30:
                self.rating = "Amazing"
            elif self.signal >= -50:
                self.rating = "Excellent"
            elif self.signal >= -60:
                self.rating = "Good"
            elif self.signal >= -70:
                self.rating = "Reliable"
            elif self.signal >= -80:
                self.rating = "Bad"
            elif self.signal >= -90:
                self.rating = "Unreliable"
            else:
                self.rating = "Unknown"

    def _determine_quality(self) -> None:
        if self.snr < 10:
            self.quality = 10
        elif self.snr < 15:
            self.quality = 30
        elif self.snr < 25:
            self.quality = 60
        elif self.snr < 35:
            self.quality = 85
        else:
            self.quality = 100

    def _determine_driver(self) -> None:
        drivers: list[dict[str, str]] = []
        rc, stdout_raw, _ = system.run_piped_command("/usr/bin/kmutil showloaded")

        stdout = stdout_raw if isinstance(stdout_raw, str) else ""
        if rc == 0 and stdout:
            lines = re.findall(
                r"^.*wlan.*$", stdout, flags=re.MULTILINE | re.IGNORECASE
            )
            if lines:
                driver_pattern = r"(com\.apple\.driver\.[^\s]+)\s+\(([^\)]+)\)"
                # driver_pattern = r"(com\.apple\.driver\.[^\s]+)"
                for line in lines:
                    driver_match = re.search(driver_pattern, line)
                    if driver_match:
                        # drivers.append(driver_match.group(1))
                        drivers.append(
                            {
                                "driver": driver_match.group(1),
                                "version": driver_match.group(2),
                            }
                        )

        if len(drivers) > 0:
            for driver in drivers:
                if "Core" in driver["driver"]:
                    self.kext_name = driver["driver"]
                    self.kext_version = driver["version"]
                    break

            if not self.kext_name:
                self.kext_name = drivers[0]["driver"]
                self.kext_version = drivers[0]["version"]

        if self.kext_name:
            if self.kext_version and self.corewlan_version and self.family_version:
                corewlan: str | None = None
                family: str | None = None

                core_match = re.search(r"^(\d+\.\d+)", self.corewlan_version)
                if core_match:
                    corewlan = core_match.group(1)

                family_match = re.search(r"\(([^\)]+)\)$", self.family_version)
                if family_match:
                    family = family_match.group(1)

                if corewlan and family:
                    self.driver = (
                        f"{self.kext_name} {corewlan}-{family}-{self.kext_version}"
                    )
        else:
            self.driver = self.kext_name

    def _get_signal_icon(self) -> None:
        if -50 <= self.signal <= -30:
            self.icon = glyphs.md_wifi_strength_4
        elif -67 <= self.signal < -50:
            self.icon = glyphs.md_wifi_strength_3
        elif -70 <= self.signal < -67:
            self.icon = glyphs.md_wifi_strength_2
        elif -80 < self.signal < -70:
            self.icon = glyphs.md_wifi_strength_1
        elif -90 < self.signal < -80:
            self.icon = glyphs.md_wifi_strength_outline
        else:  # signal_dbm <= -90
            self.icon = glyphs.md_wifi_strength_alert_outline

    def get_status(self) -> None:
        rc, stdout_raw, _ = system.run_piped_command(
            "system_profiler SPAirPortDataType -json -detailLevel full"
        )

        stdout = stdout_raw if isinstance(stdout_raw, str) else ""
        if rc == 0 and stdout:
            json_data = cast(dict[str, JSONValue], json.loads(stdout))
            airport_data_type = cast(
                list[dict[str, JSONValue]],
                json_data["SPAirPortDataType"],
            )

            root = airport_data_type[0]

            interfaces = cast(
                list[dict[str, JSONValue]],
                root["spairport_airport_interfaces"],
            )

            for interface in interfaces:
                if "_name" in interface:
                    interface["name"] = interface.pop("_name")

                if "spairport_airport_other_local_wireless_networks" in interface:
                    other_networks = cast(
                        list[dict[str, str]],
                        interface["spairport_airport_other_local_wireless_networks"],
                    )
                    for other_network in other_networks:
                        if "_name" in other_network:
                            other_network["name"] = other_network.pop("_name")

                if "spairport_current_network_information" in interface:
                    current_network_information = cast(
                        dict[str, int | str],
                        interface["spairport_current_network_information"],
                    )
                    if "_name" in current_network_information:
                        current_network_information["name"] = (
                            current_network_information.pop("_name")
                        )

            try:
                signal_information = from_dict(
                    data_class=wifi_signal.WifiSignal,
                    data=json_data,
                    config=Config(
                        cast=[int, str],
                    ),
                )
            except Exception as e:
                self.error = f"Failed to parse output: {e}"
                return

            for datatype in signal_information.SPAirPortDataType:
                if datatype.spairport_software_information:
                    if (
                        datatype.spairport_software_information.spairport_corewlan_version
                        and datatype.spairport_software_information.spairport_family_version
                    ):
                        self.corewlan_version = datatype.spairport_software_information.spairport_corewlan_version
                        self.family_version = datatype.spairport_software_information.spairport_family_version
                for interface in datatype.spairport_airport_interfaces:
                    if interface.name == self.interface:
                        if interface.spairport_current_network_information:
                            if interface.spairport_current_network_information.name:
                                self.channel = interface.spairport_current_network_information.spairport_network_channel
                            if interface.spairport_current_network_information.spairport_network_phymode:
                                self.mode = interface.spairport_current_network_information.spairport_network_phymode
                            if interface.spairport_current_network_information.spairport_signal_noise:
                                pattern = re.compile(r"(-[\d]+)")
                                result = pattern.findall(
                                    interface.spairport_current_network_information.spairport_signal_noise
                                )
                                if result:
                                    self.success = True
                                    self.signal = int(result[0])
                                    self.noise = int(result[1])
                                    self.snr = self.signal - self.noise

                        if (
                            (
                                interface.spairport_current_network_information.spairport_security_mode
                                and interface.spairport_current_network_information.spairport_security_mode
                                != "none"
                            )
                            and interface.spairport_status_information
                            == "spairport_status_connected"
                        ):
                            self.authenticated = True

                        self._determine_ssid()
                        self._determine_wifi_band()
                        self._determine_wifi_level()
                        self._determine_rating()
                        self._determine_quality()
                        self._determine_driver()
                        self._get_signal_icon()
                        break


def main():
    global plugin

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
                        title="extended WiFi details",
                    ),
                ),
            ),
            (
                "INTERFACE",
                PluginOption(
                    default_value="en0",
                    valid_values=list(network.find_all_wifi_interfaces()),
                    type=str,
                    setting_configuration=PluginSettingConfig(
                        default=None,
                        flag="--interface",
                        title="Interface",
                    ),
                ),
            ),
        ]
    )
    plugin.setup()
    interface = plugin.configuration["INTERFACE"]
    extended_details_enabled = plugin.configuration["EXTENDED_DETAILS_ENABLED"]

    ws = WifiSignal(interface=interface)
    ws.get_status()
    if ws.success:
        if ws.ssid and ws.rating:
            plugin.print_menu_title(
                text=f"{ws.icon}{glyphs.icon_spacer}{ws.interface} {ws.signal} dBm"
            )
            if extended_details_enabled:
                extended_details: OrderedDict = OrderedDict()
                if ws.interface:
                    extended_details["Device"] = ws.interface
                if ws.driver:
                    extended_details["Driver"] = ws.driver

                extended_details["Authenticated"] = "Yes" if ws.authenticated else "No"

                if ws.channel:
                    extended_details["Channel"] = ws.channel
                if ws.mode:
                    extended_details["Mode"] = ws.mode
                    if ws.level:
                        extended_details["Mode"] += f" ({ws.level})"
                if ws.signal:
                    extended_details["Signal"] = f"{ws.signal} dBm ({ws.rating})"
                if ws.noise:
                    extended_details["Noise"] = f"{ws.noise} dBm"
                if ws.quality:
                    extended_details["Quality"] = f"{ws.quality}% ({ws.snr} dBm SNR)"

                if len(extended_details) > 0:
                    plugin.print_ordered_dict(
                        data=extended_details, pad=0, justify="left"
                    )
        else:
            plugin.print_menu_title(
                text=f"{ws.icon}{glyphs.icon_spacer}{ws.interface} Error",
                params=Params(color="gray"),
            )

    plugin.render_footer()


if __name__ == "__main__":
    main()
