#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/xbar-plugins/blob/main/bananazon-system-Uptime.10s.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Show system uptime</xbar.desc>
# <xbar.title>Uptime</xbar.title>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>10</swiftbar.refreshInterval>

import datetime
import re
import time
from dataclasses import dataclass

from swiftbar.params import Params
from swiftbar.plugin import Plugin
from swiftbar.util import system

plugin: Plugin = Plugin(debug=False)


@dataclass
class Duration:
    days: int = 0
    hours: int = 0
    minutes: int = 0
    seconds: int = 0


def get_duration(seconds: int = 0) -> Duration:
    try:
        seconds = int(seconds)
        days = int(seconds / 86400)
        hours = int(((seconds - (days * 86400)) / 3600))
        minutes = int(((seconds - days * 86400 - hours * 3600) / 60))
        secs = int((seconds - (days * 86400) - (hours * 3600) - (minutes * 60)))
        return Duration(days=days, hours=hours, minutes=minutes, seconds=secs)
    except Exception:
        return Duration()


def get_boot_time() -> int | None:
    rc, stdout_raw, _ = system.run_piped_command("sysctl -n kern.boottime")

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc != 0:
        return None
    pattern = re.compile(r"sec = ([0-9]{10,13})")
    match = re.search(pattern, stdout)
    if match:
        timestamp = int(match.group(1))
        return timestamp
    return None


def get_duration_tuple() -> tuple[int, Duration] | tuple[None, None]:
    boot_time = get_boot_time()
    if boot_time:
        return boot_time, get_duration(int(time.time()) - boot_time)
    else:
        return None, None


def main() -> None:
    global plugin

    plugin.setup()
    boot_time, duration_tuple = get_duration_tuple()
    if not duration_tuple:
        plugin.print_menu_title(text="Uptime: N/A", params=Params(color="gray"))
        plugin.print_menu_item(text="Failed to determine boot time")
    else:
        uptime = []
        if duration_tuple.days > 0:
            uptime.append(
                f"{duration_tuple.days} {'day' if duration_tuple.days == 1 else 'days'}"
            )
        uptime.append(
            f"{str(duration_tuple.hours).zfill(2)}:{str(duration_tuple.minutes).zfill(2)}"
        )
        plugin.print_menu_title(
            text=f"up {' '.join(uptime)}",
            params=Params(),
            display_update_time=False,
        )
        if boot_time:
            plugin.print_menu_item(
                text=f"Last boot: {datetime.datetime.fromtimestamp(boot_time).strftime('%Y-%m-%d %H:%M:%S')}",
                params=Params(),
            )

    plugin.render_footer()


if __name__ == "__main__":
    main()
