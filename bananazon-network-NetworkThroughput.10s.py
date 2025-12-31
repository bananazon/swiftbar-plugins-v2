#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/master/bananazon-network-NetworkThroughput.10s.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Show the current network throughput for a given interface</xbar.desc>
# <xbar.title>Network Throughput</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.var>boolean(VERBOSE=false): Show more verbose detail.</xbar.var>
# <xbar.var>string(INTERFACE=en0): The network interface to measure.</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false, INTERFACE=en0, VERBOSE=false]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>10</swiftbar.refreshInterval>

import re
import time
from collections import OrderedDict

from swiftbar import glyphs
from swiftbar.data import network_throughput
from swiftbar.params import Params
from swiftbar.plugin import (
    Plugin,
    PluginOption,
    PluginSettingConfig,
)
from swiftbar.util import conversion, network, system

plugin: Plugin = Plugin(debug=False)


def get_data(interface: str) -> network_throughput.IoCounters | None:
    rc, stdout_raw, _ = system.run_piped_command(f"netstat -bid -I {interface}")

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc == 0 and stdout:
        match = re.search(rf"^({interface}\s+.*)", stdout, re.MULTILINE)
        if match:
            bits = re.split(r"\s+", match.group(1))
            return network_throughput.IoCounters(
                interface=interface,
                bytes_sent=int(bits[9]),
                bytes_recv=int(bits[6]),
                packets_sent=int(bits[7]),
                packets_recv=int(bits[4]),
                errin=int(bits[5]),
                errout=int(bits[8]),
                collisions=int(bits[10]),
            )
        else:
            # We need to handle this here
            return None
    else:
        # DO SOMETHING HERE
        print("oops! interface not found!")
        exit(1)


def main() -> None:
    global plugin

    plugin.defaults = OrderedDict(
        [
            (
                "INTERFACE",
                PluginOption(
                    default_value="en0",
                    valid_values=list(network.find_all_network_interfaces()),
                    type=str,
                    setting_configuration=PluginSettingConfig(
                        default=None,
                        flag="--interface",
                        title="Interface",
                    ),
                ),
            ),
            (
                "EXTENDED_DETAILS_ENABLED",
                PluginOption(
                    default_value=True,
                    valid_values=[True, False],
                    type=bool,
                    setting_configuration=PluginSettingConfig(
                        default=False,
                        flag="--extended-details",
                        title="extended interface details",
                    ),
                ),
            ),
        ]
    )
    plugin.setup()
    extended_details_enabled = plugin.configuration["EXTENDED_DETAILS_ENABLED"]
    interface = plugin.configuration["INTERFACE"]

    interface_data = network.get_interface_data(interface)
    public_ip = network.get_public_ip()
    first_sample = get_data(interface=interface)
    time.sleep(1)
    second_sample = get_data(interface=interface)

    if interface_data and interface_data.Device:
        if interface_data.Connected:
            if first_sample and second_sample:
                io_counters = network_throughput.IoCounters(
                    interface=interface,
                    bytes_sent=second_sample.bytes_sent - first_sample.bytes_sent,
                    bytes_recv=second_sample.bytes_recv - first_sample.bytes_recv,
                    packets_sent=second_sample.packets_sent - first_sample.packets_sent,
                    packets_recv=second_sample.packets_recv - first_sample.packets_recv,
                    errin=second_sample.errin - first_sample.errin,
                    errout=second_sample.errout - first_sample.errout,
                    collisions=second_sample.collisions - first_sample.collisions,
                )
                plugin.print_menu_title(
                    text=f"{interface_data.Icon}{glyphs.icon_spacer}{interface_data.Device} {glyphs.cod_arrow_small_down}{conversion.process_bytes(io_counters.bytes_recv)} {glyphs.cod_arrow_small_up}{conversion.process_bytes(io_counters.bytes_sent)}",
                    params=Params(dropdown=True),
                )
                if extended_details_enabled:
                    extended_details = OrderedDict()
                    if interface_data.Mac:
                        extended_details["Hardware Address"] = interface_data.Mac
                    if interface_data.Inet:
                        extended_details["IPv4 Address"] = interface_data.Inet
                    if interface_data.Inet6:
                        extended_details["IPv6 Address"] = interface_data.Inet6
                    if interface_data.Media:
                        extended_details["Media Type"] = interface_data.Media
                    if public_ip:
                        extended_details["Public IP"] = public_ip
                    # # io_counters contains the second sample - the first sample (rate)
                    # if io_counters.errin is not None:
                    #     extended_details["Inbound Errors/sec"] = io_counters.errin
                    # if io_counters.errout is not None:
                    #     extended_details["Outbound Errors/sec"] = io_counters.errout
                    # if io_counters.collisions is not None:
                    #     extended_details["Collisions/sec"] = io_counters.collisions
                    # # second_sample is the number since boot time
                    # if second_sample.errin is not None:
                    #     extended_details["Inbound Errors (total)"] = second_sample.errin
                    # if second_sample.errout is not None:
                    #     extended_details["Outbound Errors (total)"] = (
                    #         second_sample.errout
                    #     )
                    # if second_sample.collisions is not None:
                    #     extended_details["Collisions (total)"] = (
                    #         second_sample.collisions
                    #     )

                    plugin.print_ordered_dict(data=extended_details, justify="left")

                    if interface_data.Flags and len(interface_data.Flags) > 0:
                        # plugin.print_blank_line()
                        plugin.print_menu_item(text="Flags:")
                        for flag in interface_data.Flags:
                            plugin.print_menu_item(
                                text=flag, pad=2, params=Params(trim=False)
                            )

                    if interface_data.Options and len(interface_data.Options) > 0:
                        # plugin.print_blank_line()
                        plugin.print_menu_item(text="Options:")
                        for option in interface_data.Options:
                            plugin.print_menu_item(
                                text=option, pad=2, params=Params(trim=False)
                            )

            else:
                plugin.print_menu_title(
                    text=f"{interface_data.Icon}{glyphs.icon_spacer}{interface} Error",
                    params=Params(color="gray"),
                )
                plugin.print_menu_item(text="Insufficient data")
        else:
            plugin.print_menu_title(
                text=f"{interface_data.Icon}{glyphs.icon_spacer}{interface} disconnected",
                params=Params(color="gray"),
            )
            plugin.print_menu_item(text=f"{interface} is disconnected")
    else:
        plugin.print_menu_title(
            text=f"{interface_data.Icon}{glyphs.icon_spacer}{interface} doesn't exist",
            params=Params(color="gray"),
        )
        plugin.print_menu_item(text=f"{interface} does not exist")

    plugin.render_footer()


if __name__ == "__main__":
    main()
