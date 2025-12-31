#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-system-SystemUpdates.15m.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Display the number of available system updates</xbar.desc>
# <xbar.title>System Updates</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false, UNIT=auto]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>900</swiftbar.refreshInterval>

import re
from dataclasses import dataclass
from typing import Tuple, cast

from swiftbar.params import Params
from swiftbar.plugin import Plugin
from swiftbar.util import system

plugin: Plugin = Plugin(debug=False)


@dataclass
class SystemUpdate:
    label: str = ""
    title: str = ""
    version: str = ""
    size: int = 0
    recommended: bool = False
    action: str = ""


def generate_update_data(entry: Tuple) -> SystemUpdate:
    size: int = 0
    items = re.split(r"\s*,\s*", entry[1].strip().rstrip(","))
    attributes = dict(re.split(r"\s*:\s*", pair) for pair in items)
    attributes = {k.lower(): v for k, v in attributes.items()}
    if "size" in attributes:
        match = re.search(r"(\d+)", attributes["size"])
        if match:
            size = cast(int, match.group(1))
    attributes["title"] = (
        attributes["title"].replace(attributes["version"], "", -1).strip()
    )

    return SystemUpdate(
        label=entry[0],
        title=attributes["title"],
        version=attributes["version"],
        size=size,
        recommended=(True if attributes["recommended"].lower() == "yes" else False),
        action=(attributes["action"].title() if "action" in attributes else "N/A"),
    )


def find_software_updates() -> tuple[list[SystemUpdate], None | str]:
    updates: list[SystemUpdate] = []
    rc, stdout_raw, stderr_raw = system.run_piped_command("softwareupdate --list")

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    stderr = stderr_raw if isinstance(stderr_raw, str) else ""
    if rc == 0 and stdout:
        pattern = r"\* Label:\s*(.*)\n\s*(.*)"
        matches = re.findall(pattern, stdout)
        if matches:
            for match in matches:
                if len(match) == 2:
                    update_data = generate_update_data(entry=match)
                    if type(update_data) is SystemUpdate:
                        updates.append(update_data)
        return updates, None
    else:
        return updates, stderr


def main() -> None:
    global plugin

    plugin.setup()

    updates, err = find_software_updates()
    if err:
        plugin.print_menu_title(text="Updates: Error", params=Params(dropdown=True))
        plugin.print_menu_item(text=err)
    else:
        longest: int = 0
        plugin.print_menu_title(
            text=f"Updates: {len(updates)}", params=Params(dropdown=True)
        )
        if len(updates) > 0:
            for update in updates:
                longest = len(update.title) if len(update.title) else longest
            for update in updates:
                plugin.print_menu_item(
                    text=f"{update.title.ljust(longest)}  {update.version}",
                    params=Params(
                        cmd=["softwareupdate", "--install", f'"{update.label}"'],
                        refresh=True,
                        sfimage="shippingbox",
                        terminal=True,
                        trim=False,
                    ),
                )
    plugin.render_footer()


if __name__ == "__main__":
    main()
