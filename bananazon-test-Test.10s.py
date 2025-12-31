#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-testTest.5s.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>A plugin to test different things</xbar.desc>
# <xbar.title>Test</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false, UNIT=auto]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>5</swiftbar.refreshInterval>
# <swiftbar.type>streamable</swiftbar.type>

import re
from pprint import pprint
from venv import CORE_VENV_DEPS

from swiftbar.util import network, system


def main():
    # rc, stdout_raw, _ = system.run_piped_command("/usr/bin/kmutil showloaded")

    # stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    # if rc == 0 and stdout:
    #     lines = re.findall(r"^.*wlan.*$", stdout, flags=re.MULTILINE | re.IGNORECASE)
    #     if lines:
    #         drivers: list[str] = []
    #         # com.apple.driver.AppleBCMWLANCore (1.0.0)
    #         driver_pattern = r"(com\.apple\.driver\.[^\s]+)\s+\(([^\)]+)\)"
    #         for line in lines:
    #             print(line)
    #             driver_match = re.search(driver_pattern, line)
    #             if driver_match:
    #                 drivers.append(driver_match.group(1))
    #                 print(driver_match.group(2))
    #         pprint(drivers)

    # foo = network.sp_network_data_type()
    # pprint(foo)
    corewlan: str | None = None
    family: str | None = None

    kext_name = "com.apple.driver.AppleBCMWLANCore"
    kext_version = "1.0.0"
    corewlan_vesion = "16.0 (1657)"
    family_version = "12.0 (1200.13.1)"

    # Wi-Fi stack version: 16.0 - 1200.13.1 - 1.0
    core_match = re.search(r"^(\d+\.\d+)", corewlan_vesion)
    if core_match:
        corewlan = core_match.group(1)

    family_match = re.search(r"\(([^\)]+)\)$", family_version)
    if family_match:
        family = family_match.group(1)

    if kext_name and kext_version and corewlan and family:
        driver = f"{kext_name} {corewlan}-{family}-{kext_version}"
        print(driver)


if __name__ == "__main__":
    main()
