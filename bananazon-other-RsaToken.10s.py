#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-other-RsaToken.10s.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Fetches current RSA token, and allows you to copy your pin from keychain to your paste buffer</xbar.desc>
# <xbar.title>RSA Token</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false]</swiftbar.environment>
# <swiftbar.environment>[]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>10</swiftbar.refreshInterval>

# Credit to Marcus D'Camp for the original, which was a shell script.
# Requirements:
# Set up stoken with your sdtid XML file
# stoken import --file=<PATH_TO_YOUR_SDTID_FILE>
# more info: https://github.com/cernekee/stoken
#
# Use the password from above setup to populate "rsatoken" in your keychain
# security add-generic-password -U -a $USER -s rsatoken -w
#
# Repeat this process for your AD "snad", for LDAP we use what is stored for bssh

# "rsatoken" is the credential to decrypt from "stoken" stored in keychain
# Here we use it to fetch the current token and also get our pin from keychain
# x86_64 arch
# token=$(/usr/bin/security find-generic-password -w -s rsatoken 2>&1 | /usr/local/bin/stoken --stdin | tr -d '\n')

# arm64 aarch

from collections import OrderedDict

from swiftbar import glyphs
from swiftbar.params import Params
from swiftbar.plugin import Plugin, PluginActionConfig, PluginOption
from swiftbar.util import system

plugin: Plugin = Plugin(debug=False)


def process_actions(plugin: Plugin) -> None:
    for _, data in plugin.defaults.items():
        if data.action_configuration:
            setting_flag = data.action_configuration.flag
            setting_title = data.action_configuration.title
            plugin.print_menu_item(
                text=setting_title,
                params=Params(
                    cmd=[plugin.plugin_name, setting_flag],
                    terminal=False,
                    refresh=True,
                ),
            )
            plugin.print_menu_separator()


def get_item(key: str) -> tuple[str | None, str | None]:
    _, stdout_raw, stderr_raw = system.run_piped_command(
        f"security find-generic-password -w -s {key}"
    )

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    stderr = stderr_raw if isinstance(stderr_raw, str) else ""
    if stderr:
        return None, stderr
    return stdout, None


def get_data() -> tuple[dict[str, str], list[str]]:
    output: dict[str, str] = {}
    errors: list[str] = []

    for item in ["snad", "snc.bssh.ldap_pass"]:
        key, error = get_item(item)
        if key:
            output[item] = key
        elif error:
            errors.append(f'Failed to retrieve "{item}": {error}')
    return output, errors


def pbcopy(text: str) -> None:
    system.execute_command("pbcopy", input=text)


def main() -> None:
    global plugin

    plugin.defaults = OrderedDict(
        [
            (
                "COPY_SNAD",
                PluginOption(
                    default_value=False,
                    valid_values=[True, False],
                    type=bool,
                    action_configuration=PluginActionConfig(
                        default=False,
                        flag="--snad",
                        title="Copy AD password",
                    ),
                ),
            ),
            (
                "COPY_LDAP",
                PluginOption(
                    default_value=False,
                    valid_values=[True, False],
                    type=bool,
                    action_configuration=PluginActionConfig(
                        default=False,
                        flag="--ldap",
                        title="Copy LDAP password",
                    ),
                ),
            ),
        ]
    )
    plugin.setup()

    output, errors = get_data()
    icon = glyphs.surrogatepass("\uf43d")

    if len(errors) == 0:
        plugin.print_menu_title(
            text=f"{icon}{glyphs.icon_spacer}", params=Params(dropdown=True)
        )
        process_actions(plugin=plugin)
        if plugin.args.snad:
            pbcopy(output["snad"])
        elif plugin.args.ldap:
            pbcopy(output["snc.bssh.ldap_pass"])
    elif len(errors) > 0:
        plugin.print_menu_title(text="RSA Token Error", params=Params(dropdown=True))
        for error in errors:
            plugin.print_menu_item(text=error)

    plugin.render_footer()


if __name__ == "__main__":
    main()
