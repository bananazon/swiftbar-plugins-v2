#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-network-MaestralStatus.5s.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Display the status of the Maestral Dropbox client</xbar.desc>
# <xbar.title>Maestral Status</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>5</swiftbar.refreshInterval>

import re
from collections import OrderedDict
from dataclasses import dataclass

from swiftbar import glyphs
from swiftbar.params import Params
from swiftbar.plugin import Plugin
from swiftbar.util import conversion, system

plugin: Plugin = Plugin(debug=False)


@dataclass
class MaestralStatus:
    success: bool = False
    error: str | None = None
    account: str | None = None
    bytes_total: int = 0
    bytes_used: int = 0
    bytes_free: int = 0
    pct_total: float = 0
    pct_used: float = 0
    pct_free: float = 0
    status: str | None = None
    sync_errors: int = 0


def get_maestral_status() -> MaestralStatus:
    multiplier_map = {
        "MB": 1e6,
        "GB": 1e9,
        "TB": 1e12,
        "PB": 1e15,
    }
    status_pattern = re.compile(
        r"(?:^\s*Account\s+(.*)$)?\s*"
        r"(?:^\s*Usage\s+(.*)$)?\s*"
        r"(?:^\s*Status\s+(.*)$)?\s*"
        r"(?:^\s*Sync errors\s+(.*)$)?",
        re.MULTILINE,
    )
    usage_pattern = r"([\d\.]+)%\s+of\s+([\d\.]+)\s+([M|G|T|P]B)\s+used"

    command = "maestral status"
    rc, stdout_raw, stderr_raw = system.run_piped_command(command)

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    stderr = stderr_raw if isinstance(stderr_raw, str) else ""
    if rc == 0:
        if stdout:
            match = re.search(status_pattern, stdout)
            if match:
                account = match.group(1)
                usage = match.group(2)
                status = match.group(3).lower().capitalize()
                sync_errors = int(match.group(4))
                match = re.search(usage_pattern, usage)
                if match:
                    multiplier = float(multiplier_map[match.group(3)])

                    pct_total = 100
                    pct_used = float(match.group(1))
                    pct_free = pct_total - pct_used

                    space_total = float(match.group(2))
                    bytes_total = int(space_total * multiplier)
                    bytes_used = int(bytes_total * (pct_used / 100))
                    bytes_free = bytes_total - bytes_used

                    return MaestralStatus(
                        success=True,
                        account=account,
                        bytes_total=bytes_total,
                        bytes_used=bytes_used,
                        bytes_free=bytes_free,
                        pct_total=100,
                        pct_used=pct_used,
                        pct_free=pct_free,
                        status=status,
                        sync_errors=sync_errors,
                    )
            return MaestralStatus(error="Failed to get Messtral status")
        return MaestralStatus(error="Empty status from Maestral")
    if stderr:
        return MaestralStatus(error=stderr)
    elif stdout:
        return MaestralStatus(error=stdout)
    else:
        return MaestralStatus(
            error=f"Failed to execute {command}",
        )


def main() -> None:
    global plugin

    plugin.setup()

    maestral_data = get_maestral_status()
    if maestral_data.success:
        dropbox_output: list[str] = []
        if maestral_data.account:
            dropbox_output.append(maestral_data.account)
            dropbox_output.append("")

        plugin.print_menu_title(
            text=f"{glyphs.md_dropbox}{glyphs.icon_spacer}{maestral_data.status}",
            params=Params(dropdown=True),
        )
        maestral_data_od: OrderedDict[str, str | int | float | None] = OrderedDict()
        if (
            maestral_data.bytes_total
            and maestral_data.bytes_used
            and maestral_data.bytes_free
        ):
            maestral_data_od["Total space"] = conversion.byte_converter(
                number=maestral_data.bytes_total, unit="auto"
            )
            maestral_data_od["Used space"] = conversion.byte_converter(
                number=maestral_data.bytes_used, unit="auto"
            )
            maestral_data_od["Free space"] = conversion.byte_converter(
                number=maestral_data.bytes_free, unit="auto"
            )

        max_key_length = 0
        for key in maestral_data_od.keys():
            max_key_length = len(key) if len(key) > max_key_length else max_key_length

        for key, value in maestral_data_od.items():
            dropbox_output.append(f"{key:{max_key_length}} : {value}")

        for line in dropbox_output:
            plugin.print_menu_item(
                text=line,
                params=Params(trim=False),
            )
    else:
        plugin.print_menu_title(
            text=f"{glyphs.md_dropbox}{glyphs.icon_spacer}{maestral_data.error}",
            params=Params(dropdown=True),
        )

    plugin.render_footer()


if __name__ == "__main__":
    main()
