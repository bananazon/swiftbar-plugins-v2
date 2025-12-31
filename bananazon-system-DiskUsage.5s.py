#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-system-DiskUsage.5s.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Show disk usage in the format used/total</xbar.desc>
# <xbar.title>Disk Usage</xbar.title>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.var>boolean(EXTENDED_DETAILS_ENABLED=true): Show extended information about the specified mountpoint</xbar.var>
# <xbar.var>string(MOUNTPOINT=/): A valid mountpoint</xbar.var>
# <xbar.var>string(UNIT=auto): The unit to use. [K, Ki, M, Mi, G, Gi, T, Ti, P, Pi, E, Ei, auto]</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false, EXTENDED_DETAILS_ENABLED=true, MOUNTPOINT=/, UNIT=auto]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>5</swiftbar.refreshInterval>

import json
import shutil
from collections import OrderedDict
from typing import cast

from dacite import Config, from_dict

from swiftbar import glyphs
from swiftbar.data import disk_usage as disk_usage
from swiftbar.params import Params
from swiftbar.plugin import Plugin, PluginOption, PluginSettingConfig
from swiftbar.util import conversion, misc, system

plugin: Plugin = Plugin(debug=False)


class DiskInfo:
    def __init__(self, **kwargs) -> None:
        self.success: bool = True
        self.error: str | None = None
        self.mountpoint = kwargs.get("mountpoint", None)
        self.partition: system.Mountpoint | None = None
        self.total: float = 0.0
        self.used: float = 0.0
        self.free: float = 0.0
        self.percent_used: float = 0.0
        self.percent_free: float = 0.0

        partition_list = system.find_partitions()

        if len(partition_list) <= 0:
            self.success = False
            self.error = "Failed to find the partition list"
            return

        if self.mountpoint:
            for p in partition_list:
                if p.mountpoint == self.mountpoint:
                    self.partition = p
        else:
            self.success = False
            self.error = "Mountpoint not specified"
            return

        if not self.partition:
            self.success = False
            self.error = f"Volume {self.mountpoint} not found"
            return

    def get_info(self):
        if self.mountpoint:
            self.total, self.used, self.free = shutil.disk_usage(self.mountpoint)
            if self.total and self.used and self.free:
                self.percent_used = (self.used / self.total) * 100
                self.percent_free = (self.free / self.total) * 100


class DiskStorageData:
    def __init__(self, **kwargs) -> None:
        self.success: bool = True
        self.error: str | None = None
        self.mountpoint = kwargs.get("mountpoint", None)
        self.data: disk_usage.SPStorageDataTypeItem | None = None

    def get_data(
        self,
    ) -> None:
        command = "system_profiler -json SPStorageDataType -detailLevel full"
        rc, stdout_raw, _ = system.run_piped_command(command)
        stdout = stdout_raw if isinstance(stdout_raw, str) else ""
        if rc == 0 and stdout != "":
            try:
                json_data = cast(dict[str, object], json.loads(stdout))
            except Exception:
                self.success = False
                self.error = "Failed to parse data"
                return

            storage_data = from_dict(
                data_class=disk_usage.SPStorageDataType,
                data=json_data,
                config=Config(cast=[int, str]),
            )
            for item in storage_data.SPStorageDataType:
                if item.mount_point == self.mountpoint:
                    self.data = item

        self.success = False
        self.error = f"Failed to excute {command}"


def main() -> None:
    global plugin

    partitions = system.find_partitions()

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
                        title="extended memory details",
                    ),
                ),
            ),
            (
                "MOUNTPOINT",
                PluginOption(
                    default_value="/",
                    valid_values=[partition.mountpoint for partition in partitions],
                    type=str,
                    setting_configuration=PluginSettingConfig(
                        default=None,
                        flag="--mountpoint",
                        title="Mountpoint",
                    ),
                ),
            ),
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
            (
                "OUTPUT_FORMAT",
                PluginOption(
                    default_value="Used / Total",
                    valid_values=[
                        "Used / Total",
                        "% Used",
                        "% Free",
                    ],
                    type=str,
                    setting_configuration=PluginSettingConfig(
                        default=None,
                        flag="--output-format",
                        title="Output format",
                    ),
                ),
            ),
        ]
    )
    plugin.setup()

    title_text: str = ""
    mountpoint = plugin.configuration["MOUNTPOINT"]
    output_format = plugin.configuration["OUTPUT_FORMAT"]
    extended_details_enabled = plugin.configuration["EXTENDED_DETAILS_ENABLED"]

    disk_info = DiskInfo(mountpoint=mountpoint)
    disk_info.get_info()

    storage_data = DiskStorageData(mountpoint=mountpoint)
    storage_data.get_data()

    if disk_info.success:
        percent_free: str = ""
        percent_used: str = ""
        total_str: str = ""
        used_str: str = ""

        if disk_info.total and disk_info.used and disk_info.free:
            total_str = (
                conversion.byte_converter(disk_info.total)
                if plugin.configuration["UNIT"] == "auto"
                else conversion.byte_converter(
                    disk_info.total, plugin.configuration["UNIT"]
                )
            )
            used_str = (
                conversion.byte_converter(disk_info.used)
                if plugin.configuration["UNIT"] == "auto"
                else conversion.byte_converter(
                    disk_info.used, plugin.configuration["UNIT"]
                )
            )
            percent_used = conversion.float_to_pct(disk_info.used / disk_info.total)
            percent_free = conversion.float_to_pct(disk_info.free / disk_info.total)

            if output_format == "Used / Total":
                title_text = f"{used_str} / {total_str}"
            elif output_format == "% Used":
                title_text = f"{percent_used} used"
            elif output_format == "% Free":
                title_text = f"{percent_free} free"

            plugin.print_menu_title(
                text=f"{glyphs.md_harddisk}{glyphs.icon_spacer}{mountpoint} {title_text}",
                params=Params(),
            )

            if extended_details_enabled:
                plugin.print_menu_separator()
                extended_details = OrderedDict()

                if storage_data.data:
                    if storage_data.data._name:
                        extended_details["name"] = storage_data.data._name
                    if storage_data.data.physical_drive.device_name:
                        extended_details["model"] = (
                            storage_data.data.physical_drive.device_name
                        )
                    if storage_data.data.physical_drive.smart_status:
                        extended_details["smart status"] = (
                            storage_data.data.physical_drive.smart_status
                        )
                    if storage_data.data.physical_drive.protocol:
                        extended_details["protocol"] = (
                            storage_data.data.physical_drive.protocol
                        )
                    if storage_data.data.volume_uuid:
                        extended_details["volume uuid"] = storage_data.data.volume_uuid

                if disk_info.partition:
                    extended_details["mountpoint"] = disk_info.partition.mountpoint
                    extended_details["device"] = disk_info.partition.device
                    extended_details["type"] = disk_info.partition.fstype
                    extended_details["options"] = ",".join(disk_info.partition.opts)

                if len(extended_details) > 0:
                    plugin.print_ordered_dict(
                        data=extended_details,
                        justify="left",
                        level=0,
                        params=Params(),
                    )
        else:
            plugin.print_menu_title(
                text=f"{glyphs.md_harddisk}{glyphs.icon_spacer}Disk error",
                params=Params(color="gray"),
            )
            plugin.print_menu_item(
                text=f"Failed to get disk info for {mountpoint}",
                params=Params(),
            )
    else:
        plugin.print_menu_title(
            text=f"{glyphs.md_harddisk}{glyphs.icon_spacer}Disk error",
            params=Params(color="gray"),
        )
        plugin.print_menu_item(
            text=disk_info.error if disk_info.error else "Unknown error",
            params=Params(),
        )

    # plugin.print_menu_title(
    #     text=f"{glyphs.md_harddisk}{glyphs.icon_spacer}{plugin.configuration['MOUNTPOINT']} {title_text}",
    #     params=Params(dropdown=False),
    # )
    # if plugin.configuration["EXTENDED_DETAILS_ENABLED"]:
    #     plugin.print_menu_separator()
    #     mountpoint_output = OrderedDict()
    #     if storage_item._name:
    #         mountpoint_output["name"] = storage_item._name
    #     if storage_item.physical_drive.device_name:
    #         mountpoint_output["model"] = (
    #             storage_item.physical_drive.device_name
    #         )
    #     if storage_item.physical_drive.smart_status:
    #         mountpoint_output["smart status"] = (
    #             storage_item.physical_drive.smart_status
    #         )
    #     if storage_item.physical_drive.protocol:
    #         mountpoint_output["protocol"] = (
    #             storage_item.physical_drive.protocol
    #         )
    #     if storage_item.volume_uuid:
    #         mountpoint_output["volume uuid"] = storage_item.volume_uuid
    #     mountpoint_output["mountpoint"] = partition.mountpoint
    #     mountpoint_output["device"] = partition.device
    #     mountpoint_output["type"] = partition.fstype
    #     mountpoint_output["options"] = ",".join(partition.opts)
    #     plugin.print_ordered_dict(
    #         data=mountpoint_output,
    #         justify="left",
    #         level=0,
    #         params=Params(),
    #     )

    plugin.render_footer()


if __name__ == "__main__":
    main()
