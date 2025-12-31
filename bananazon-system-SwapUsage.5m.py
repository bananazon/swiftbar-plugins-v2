#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-system-SwapUsage.5m.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Show system swap usage in the format used/total</xbar.desc>
# <xbar.title>Swap Usage</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.var>string(UNIT=auto): The unit to use. [K, Ki, M, Mi, G, Gi, T, Ti, P, Pi, E, Ei, auto]</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false, UNIT=auto]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>300</swiftbar.refreshInterval>

import re
from dataclasses import dataclass
from typing import OrderedDict

from swiftbar import glyphs
from swiftbar.params import Params
from swiftbar.plugin import Plugin, PluginOption, PluginSettingConfig
from swiftbar.util import conversion, misc, system

plugin: Plugin = Plugin(debug=False)


@dataclass
class SwapUsage:
    total: int = 0
    free: int = 0
    used: int = 0


def get_swap_usage() -> SwapUsage | None:
    output = system.get_sysctl("vm.swapusage")
    if output:
        match = re.search(
            r"^total = (\d+\.\d+)M\s+used = (\d+\.\d+)M\s+free = (\d+\.\d+)M\s+", output
        )
        if match:
            total = int(float(match.group(1))) * 1024 * 1024
            used = int(float(match.group(2))) * 1024 * 1024
            free = int(float(match.group(3))) * 1024 * 1024
            return SwapUsage(total=total, free=free, used=used)
    return None


def main() -> None:
    global pluign

    plugin.defaults = OrderedDict(
        [
            (
                "UNIT",
                PluginOption(
                    default_value="auto",
                    valid_values=list(misc.valid_storage_units()),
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

    swap = get_swap_usage()
    if swap:
        used = (
            conversion.byte_converter(swap.used)
            if plugin.configuration["UNIT"] == "auto"
            else conversion.byte_converter(
                number=swap.used, unit=plugin.configuration["UNIT"], use_int=False
            )
        )
        total = (
            conversion.byte_converter(swap.total)
            if plugin.configuration["UNIT"] == "auto"
            else conversion.byte_converter(
                number=swap.total, unit=plugin.configuration["UNIT"], use_int=False
            )
        )
        plugin.print_menu_title(
            text=f"{glyphs.cod_arrow_swap}{glyphs.icon_spacer}{used} / {total}",
            params=Params(),
        )
    else:
        plugin.print_menu_title(
            text=f"{glyphs.cod_arrow_swap}{glyphs.icon_spacer}Failed",
            params=Params(color="gray"),
        )
        plugin.print_menu_item(text="Failed to gather swap information")
    plugin.render_footer()


if __name__ == "__main__":
    main()
