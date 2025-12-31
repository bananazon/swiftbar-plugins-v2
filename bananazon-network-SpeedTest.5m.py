#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-network-SpeedTest.5m.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Perform speedtest using speedtest.net</xbar.desc>
# <xbar.title>SpeedTest</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>300</swiftbar.refreshInterval>

import json
import logging
import os
import re
import socket
import subprocess
import sys
import time
from collections import OrderedDict
from datetime import datetime, timezone
from typing import cast

from dacite import Config, from_dict

from swiftbar import glyphs
from swiftbar.data import speedtest
from swiftbar.params import Params
from swiftbar.plugin import Plugin, PluginOption, PluginSettingConfig
from swiftbar.util import conversion, misc, network

# Force unbuffered output
sys.stdout.reconfigure(line_buffering=True)  # type: ignore
sys.stderr.reconfigure(line_buffering=True)  # type: ignore

plugin: Plugin = Plugin(debug=False, disable_brew=False)


class SpeedTest:
    global plugin

    def __init__(self, **kwargs) -> None:
        self.success: bool = True
        self.error: str | None = None

        self.avg_speed: int = 0

        self.results: speedtest.Results = speedtest.Results()

    def _parse_results(self):
        server_ip: str | None = None
        client_location: network.LocationData | None = None
        server_location: network.LocationData | None = None

        self.results.client.loggedin = (
            True if self.results.client.loggedin == "1" else False
        )
        if self.results.client.ispdlavg:
            self.results.client.ispdlavg = int(self.results.client.ispdlavg)

        if self.results.client.ispulavg:
            self.results.client.ispulavg = int(self.results.client.ispulavg)

        if self.results.client.isprating:
            self.results.client.isprating = float(self.results.client.isprating)

        if self.results.client.rating:
            self.results.client.rating = int(self.results.client.rating)

        if self.results.server.d:
            self.results.server.d = float(self.results.server.d)

        if self.results.server.id:
            self.results.server.id = int(self.results.server.id)

        if self.results.client.ip:
            client_location = network.ip_to_location(ip=self.results.client.ip)

        if self.results.server.host:
            hostname = self.results.server.host.split(":")[0]
            try:
                server_ip = socket.gethostbyname(hostname)
            except Exception:
                server_ip = None

        if server_ip:
            server_location = network.ip_to_location(ip=server_ip)
            self.results.server.ip = server_ip

        if client_location:
            self.results.client.city = client_location.city
            self.results.client.country = client_location.country
            self.results.client.region = client_location.region
            self.results.client.timezone = client_location.timezone
            if client_location.org:
                self.results.client.isp = client_location.org

        if server_location:
            self.results.server.city = (
                server_location.city
                if server_location.city
                else re.split(r"\s*,\s*", self.results.server.name)[0] or None
            )
            self.results.server.country = (
                server_location.country
                if server_location.country
                else self.results.server.country or None
            )
            self.results.server.region = (
                server_location.region
                if server_location.region
                else re.split(r"\s*,\s*", self.results.server.name)[1] or None
            )

            self.results.server.timezone = server_location.timezone

            self.results.speed_rx = round(self.results.download)
            self.results.speed_tx = round(self.results.upload)

            self.avg_speed = cast(
                int, (self.results.speed_rx + self.results.speed_tx) / 2
            )

            self._get_icon()
            self.results.success = True

    def _get_icon(self):
        if self.avg_speed < 100_000_000:
            self.results.icon = glyphs.md_speedometer_slow
        elif self.avg_speed < 500_000_000:
            self.results.icon = glyphs.md_speedometer_medium
        else:
            self.results.icon = glyphs.md_speedometer_fast

    def run_speedtest(self):
        stdout: str = ""
        stderr: str = ""

        command_list = ["speedtest-cli", "--secure", "--json"]
        command = " ".join(command_list)
        runtime = datetime.fromtimestamp(time.time(), tz=timezone.utc).isoformat()

        try:
            result = subprocess.run(
                command_list, capture_output=True, text=True, check=False
            )
            stdout = result.stdout.strip()
            stderr = result.stderr.strip()
            rc = result.returncode
        except Exception as e:
            return speedtest.Results(
                success=False,
                error=stderr or f'failed to execute "{command}": {e}',
                icon=glyphs.md_alert,
            )

        if rc == 0 and stdout != "":
            try:
                json_data = cast(dict[str, object], json.loads(stdout))
                # Speedtest timestamp (2025-12-30T16:44:17.640410+00:00Z) is
                # an invalid format so we fix it here
                if "timestamp" in json_data:
                    timestamp = cast(str, json_data["timestamp"])
                    plugin.logger.info(f"runtime = {runtime}")
                    plugin.logger.info(f"timstamp = {timestamp}")
                    match = re.search(
                        r"^(\d{4}\-\d{2}\-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(\+\d{2}:\d{2})?)",
                        timestamp,
                    )
                    json_data["timestamp"] = match.group(1) if match else runtime

                self.results = from_dict(
                    data_class=speedtest.Results,
                    data=json_data,
                    config=Config(
                        cast=[int, float, str],
                        type_hooks={datetime: datetime.fromisoformat},
                    ),
                )
            except Exception as e:
                self.success = False
                self.error = str(e)
                return

        self._parse_results()


def main() -> None:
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
                        title="extended speedtest details",
                    ),
                ),
            ),
            (
                "UNIT",
                PluginOption(
                    default_value="M",
                    valid_values=["M", "KM"],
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

    extended_details_enabled = plugin.configuration["EXTENDED_DETAILS_ENABLED"]
    unit = plugin.configuration["UNIT"]

    if network.network_is_reachable():
        plugin.logger.info("executing the speedtest")
        for handler in plugin.logger.handlers:
            if isinstance(handler, logging.FileHandler):
                handler.flush()
                os.fsync(handler.stream.fileno())

        st = SpeedTest()
        st.run_speedtest()

        if st.success:
            plugin.logger.info(f"speedtest results = {st.results}")
            parts: list[str] = []

            if st.results.speed_rx:
                parts.append(
                    f"{glyphs.cod_arrow_small_down}{network.network_speed(number=st.results.speed_rx, bytes=False)}"
                )
            if st.results.speed_tx:
                parts.append(
                    f"{glyphs.cod_arrow_small_up}{network.network_speed(number=st.results.speed_tx, bytes=False)}"
                )

            if len(parts) == 2:
                plugin.print_menu_title(
                    text=f"{st.results.icon}{glyphs.icon_spacer}Speedtest {' '.join(parts)}",
                    params=Params(dropdown=True),
                )
                if extended_details_enabled:
                    test_details: OrderedDict = OrderedDict()
                    plugin.print_menu_item(text="Results:")
                    if st.results.server.d:
                        distance = (
                            f"{conversion.pad_float(number=float(st.results.server.d))} kilometers"
                            if unit == "KM"
                            else f"{conversion.km_to_m(number=float(st.results.server.d))} miles"
                        )
                        test_details["Client > Server Distance"] = distance
                    if st.results.server.latency:
                        test_details["Server Latency"] = (
                            f"{st.results.server.latency} ms"
                        )
                    elif st.results.ping:
                        test_details["Server Latency"] = f"{st.results.ping} ms"
                    if st.results.bytes_sent and st.results.bytes_received:
                        test_details["Bytes Sent"] = conversion.byte_converter(
                            number=st.results.bytes_sent
                        )
                        test_details["Bytes Received"] = conversion.byte_converter(
                            number=st.results.bytes_received
                        )

                    if st.results.speed_tx and st.results.speed_rx:
                        test_details["Upload Speed"] = network.network_speed(
                            number=st.results.speed_tx
                        )
                        test_details["Download Speed"] = network.network_speed(
                            number=st.results.speed_rx
                        )

                    plugin.print_ordered_dict(
                        data=test_details,
                        justify="left",
                        pad=1,
                        params=Params(trim=False),
                    )

                    if st.results.server:
                        plugin.print_blank_line()
                        plugin.print_menu_item(text="Server:")
                        server_details = OrderedDict()
                        if st.results.server.ip:
                            server_details["IP"] = st.results.server.ip

                        if (
                            st.results.server.city
                            and st.results.server.region
                            and st.results.server.country
                        ):
                            server_details["Location"] = (
                                f"{st.results.server.city}, {st.results.server.region}, {st.results.server.country}"
                            )

                        if st.results.server.host:
                            server_details["Hostname"] = st.results.server.host.split(
                                ":"
                            )[0]

                        if st.results.server.sponsor:
                            server_details["Sponsor"] = st.results.server.sponsor

                        plugin.print_ordered_dict(
                            data=server_details,
                            justify="left",
                            pad=1,
                            params=Params(trim=False),
                        )

                    if st.results.client:
                        plugin.print_blank_line()
                        plugin.print_menu_item(text="Client:")
                        client_details = OrderedDict()
                        if st.results.client.ip:
                            client_details["IP"] = st.results.client.ip

                        if (
                            st.results.client.city
                            and st.results.client.region
                            and st.results.client.country
                        ):
                            client_details["Location"] = (
                                f"{st.results.client.city}, {st.results.client.region}, {st.results.client.country}"
                            )

                        if st.results.client.isp:
                            client_details["ISP"] = st.results.client.isp

                        plugin.print_ordered_dict(
                            data=client_details,
                            justify="left",
                            pad=1,
                            params=Params(trim=False),
                        )

        else:
            plugin.logger.error(f"speedtest error: {st.error}")
            plugin.print_menu_title(
                text=f"{glyphs.md_alert}{glyphs.icon_spacer}speedtest error",
                params=Params(color="gray", dropdown=True),
            )
            if st.error:
                plugin.print_menu_item(text=st.error)
    else:
        plugin.logger.error("the network is unreachable")
        plugin.print_menu_title(
            text=f"{glyphs.md_alert}{glyphs.icon_spacer}the network is unreachable",
            params=Params(color="gray", dropdown=True),
        )
    plugin.render_footer()


if __name__ == "__main__":
    main()
