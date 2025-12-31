#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-system-MemoryUsage.5s.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Show disk usage in the format used/total</xbar.desc>
# <xbar.title>Memory Usage</xbar.title>
# <xbar.var>boolean(CLICK_TO_KILL=false): Will clicking a member of the top offender list attempt to kill it?</xbar.var>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.var>boolean(EXTENDED_DETAILS_ENABLED=true): Show extended information about system memory</xbar.var>
# <xbar.var>boolean(TOP_CONSUMERS_ENABLED=false): Show top memory consumers</xbar.var>
# <xbar.var>numbe(MAX_CONSUMERS=30): Maximum number of offenders to display</xbar.var>
# <xbar.var>string(KILL_SIGNAL=SIGQUIT): The BSD kill signal to use when killing a process</xbar.var>
# <xbar.var>string(UNIT=auto): The unit to use. [K, Ki, M, Mi, G, Gi, T, Ti, P, Pi, E, Ei, auto]</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[CLICK_TO_KILL=false, DEBUG_ENABLED=false, EXTENDED_DETAILS_ENABLED=true, KILL_SIGNAL=SIGQUIT, MAX_CONSUMERS=30, TOP_CONSUMERS_ENABLED=false, UNIT=auto]</swiftbar.environment, UNIT=auto>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>5</swiftbar.refreshInterval>

import json
import re
from collections import OrderedDict
from typing import cast

from dacite import Config, from_dict

from swiftbar import glyphs
from swiftbar.data import memory_usage
from swiftbar.params import Params
from swiftbar.plugin import (
    Plugin,
    PluginOption,
    PluginSettingConfig,
    PluginSettingMinMax,
)
from swiftbar.util import conversion, misc, system

plugin: Plugin = Plugin(debug=False)


class MemoryInfo:
    global plugin

    def __init__(self, **kwargs) -> None:
        self.success: bool = True
        self.error: str | None = None
        self.memory_brand: str | None = None
        self.memory_type: str | None = None
        self.system_memory: memory_usage.SystemMemory | None = None

    def _get_memory_pressure_value(
        self, pagesize: int = 0, pattern: str = "", string: str = ""
    ) -> int | None:
        match = re.search(pattern, string)
        return int(match.group(1)) * pagesize if match else None

    def _get_memory_details(self) -> None:
        command = "system_profiler SPMemoryDataType -json"
        rc, stdout_raw, _ = system.run_piped_command(command)

        stdout = stdout_raw if isinstance(stdout_raw, str) else ""
        if rc == 0:
            try:
                json_data = json.loads(stdout)
                meminfo = json_data["SPMemoryDataType"][0]
                self.memory_brand = meminfo["dimm_manufacturer"]
                self.memory_type = meminfo["dimm_type"]
                return None
            except Exception:
                pass

    def _virtual_memory(self) -> None:
        # https://github.com/giampaolo/psutil/blob/master/psutil/_psosx.py
        total: int = 0
        pagesize: int = 0

        try:
            total_raw = system.get_sysctl(metric="hw.memsize")
            if total_raw:
                total = int(total_raw)
        except Exception:
            self.system_memory = None
            return

        try:
            pagesize_raw = system.get_sysctl(metric="hw.pagesize")
            if pagesize_raw:
                pagesize = int(pagesize_raw)
        except Exception:
            self.system_memory = None
            return

        round_ = 1

        rc, stdout_raw, _ = system.run_piped_command("vm_stat")

        stdout = stdout_raw if isinstance(stdout_raw, str) else ""
        if rc != 0:
            self.system_memory = None
            return

        matches = re.findall(r"(.+?)\s*:\s*(\d+)", stdout)
        if not matches:
            self.system_memory = None
            return

        vm_stat_dict: dict[str, int] = {}
        for match in matches:
            key = conversion.to_snake_case(match[0])
            value = int(match[1])
            vm_stat_dict[key] = value

        vm_stat = from_dict(
            data_class=memory_usage.VmStat, data=vm_stat_dict, config=Config(cast=[int])
        )

        # active = Currently in use by apps
        active = vm_stat.pages_active * pagesize  # pyright: ignore[reportAttributeAccessIssue]
        # compressed_occupied = Actually “used” by compressor overhead
        compressed_occupied = vm_stat.pages_occupied_by_compressor * pagesize  # pyright: ignore[reportAttributeAccessIssue]
        # compressed_stored = Compressed memory pages
        compressed_stored = vm_stat.pages_stored_in_compressor * pagesize  # pyright: ignore[reportAttributeAccessIssue]
        # free = Completely unused RAM
        free = vm_stat.pages_free * pagesize  # pyright: ignore[reportAttributeAccessIssue]
        # inactive = Previously used, can be reclaimed (cached)
        inactive = vm_stat.pages_inactive * pagesize  # pyright: ignore[reportAttributeAccessIssue]
        # speculative = Prefetch cache (reclaimable)
        speculative = vm_stat.pages_speculative * pagesize  # pyright: ignore[reportAttributeAccessIssue]

        # wired = Cannot be paged out (kernel + drivers)
        wired = vm_stat.pages_wired_down * pagesize  # pyright: ignore[reportAttributeAccessIssue]

        pct_total: float = 100.0
        pct_used: float = 0.0

        # This is how psutil does it
        free -= speculative
        available = inactive + free
        used = active + wired

        try:
            pct_used = (used / total) * 100
        except ZeroDivisionError:
            pct_used = 0.0
        else:
            if round is not None:
                pct_used = round(pct_used, round_)

        pct_free: float = pct_total - pct_used

        self.system_memory = memory_usage.SystemMemory(
            active=active,
            available=available,
            compressed_occupied=compressed_occupied,
            compressed_stored=compressed_stored,
            free=free,
            inactive=inactive,
            pct_free=pct_free,
            pct_total=pct_total,
            pct_used=pct_used,
            speculative=speculative,
            total=total,
            used=used,
            wired=wired,
        )

    def _get_memory_info(self):
        self._virtual_memory()

    def get_info(self):
        self._get_memory_details()
        self._get_memory_info()
        if not self.system_memory:
            self.success = False
            self.error = "Failed to calculate system memory"
        plugin.logger.debug(f"mem = {self.system_memory}")


class MemoryConsumers:
    global plugin

    def __init__(self, **kwargs) -> None:
        self.top_consumers: list[memory_usage.MemoryConsumer] = []

    def get_consumers(self) -> None:
        memory_info: list[memory_usage.MemoryConsumer] = []
        command = "ps -axm -o rss,pid,user,comm | tail -n+2"
        rc, stdout_raw, _ = system.run_piped_command(command)

        stdout = stdout_raw if isinstance(stdout_raw, str) else ""
        if rc == 0:
            lines = stdout.strip().split("\n")
            for line in lines:
                match = re.search(
                    r"^(\d+)\s+(\d+)\s+([A-Za-z0-9\-\.\_]+)\s+(.*)$", line
                )
                if match:
                    bytes = int(match.group(1)) * 1024
                    pid = cast(int, match.group(2))
                    user = match.group(3)
                    command_name = match.group(4)
                    if bytes > 0:
                        memory_info.append(
                            memory_usage.MemoryConsumer(
                                Command=command_name, Bytes=bytes, Pid=pid, User=user
                            )
                        )
        self.top_consumers = sorted(
            memory_info, key=lambda item: item.Bytes, reverse=True
        )


def main() -> None:
    global plugin

    hide_click_to_kill: bool = False
    hide_kill_signal: bool = False
    hide_max_consumers: bool = False

    if not plugin.configuration.get("TOP_CONSUMERS_ENABLED"):
        hide_click_to_kill = True
        hide_kill_signal = True
        hide_max_consumers = True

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
                "TOP_CONSUMERS_ENABLED",
                PluginOption(
                    default_value=True,
                    valid_values=[True, False],
                    type=bool,
                    setting_configuration=PluginSettingConfig(
                        default=False,
                        flag="--top-consumers",
                        title='the "Top memory Consumers" menu',
                    ),
                ),
            ),
            (
                "CLICK_TO_KILL",
                PluginOption(
                    default_value=True,
                    hide=hide_click_to_kill,
                    valid_values=[True, False],
                    type=bool,
                    setting_configuration=PluginSettingConfig(
                        default=False,
                        flag="--click-to-kill",
                        title='"Click to Kill" functionality',
                    ),
                ),
            ),
            (
                "KILL_SIGNAL",
                PluginOption(
                    default_value="SIGQUIT",
                    hide=hide_kill_signal,
                    valid_values=list(system.get_signal_map().keys()),
                    type=str,
                    setting_configuration=PluginSettingConfig(
                        default=None,
                        flag="--signal",
                        title="Kill Signal",
                    ),
                ),
            ),
            (
                "MAX_CONSUMERS",
                PluginOption(
                    default_value=30,
                    hide=hide_max_consumers,
                    minmax=PluginSettingMinMax(min=10, max=100),
                    type=int,
                    setting_configuration=PluginSettingConfig(
                        default=False,
                        flag="--max-consumers",
                        increment=10,
                        title="Maximum Number of Consumers",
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
                        increment=10,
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

    click_to_kill = plugin.configuration["CLICK_TO_KILL"]
    extended_details_enabled = plugin.configuration["EXTENDED_DETAILS_ENABLED"]
    kill_signal = plugin.configuration["KILL_SIGNAL"]
    max_consumers = plugin.configuration["MAX_CONSUMERS"]
    output_format = plugin.configuration["OUTPUT_FORMAT"]
    top_consumers_enabled = plugin.configuration["TOP_CONSUMERS_ENABLED"]
    unit = plugin.configuration["UNIT"]

    max_line_length = 125
    title_text: str = ""

    consumers: MemoryConsumers = MemoryConsumers()

    mem_info = MemoryInfo()
    mem_info.get_info()

    if top_consumers_enabled:
        consumers = MemoryConsumers()
        consumers.get_consumers()

    if mem_info.success and mem_info.system_memory:
        used = conversion.byte_converter(mem_info.system_memory.used, unit)
        total = conversion.byte_converter(mem_info.system_memory.total, unit)

        if output_format == "Used / Total":
            title_text = f"{used} / {total}"
        elif output_format == "% Used":
            title_text = (
                f"{conversion.pad_float(mem_info.system_memory.pct_used)}% used"
            )
        elif output_format == "% Free":
            title_text = (
                f"{conversion.pad_float(mem_info.system_memory.pct_free)}% free"
            )
        plugin.print_menu_title(
            text=f"{glyphs.fa_memory}{glyphs.icon_spacer}{title_text}",
            display_update_time=True,
            params=Params(),
        )

        if extended_details_enabled:
            extended_details = OrderedDict()
            if mem_info.memory_brand and mem_info.memory_type:
                extended_details["Memory"] = (
                    f"{mem_info.memory_brand} {mem_info.memory_type}"
                )
            if mem_info.system_memory.total:
                extended_details["Total"] = conversion.byte_converter(
                    mem_info.system_memory.total, unit
                )
            if mem_info.system_memory.active:
                extended_details["Active"] = conversion.byte_converter(
                    mem_info.system_memory.active, unit
                )
            if mem_info.system_memory.available:
                extended_details["Available"] = conversion.byte_converter(
                    mem_info.system_memory.available, unit
                )
            if mem_info.system_memory.used:
                extended_details["Used"] = conversion.byte_converter(
                    mem_info.system_memory.used, unit
                )
            if mem_info.system_memory.free:
                extended_details["Free"] = conversion.byte_converter(
                    mem_info.system_memory.free, unit
                )
            if mem_info.system_memory.inactive:
                extended_details["Inactive"] = conversion.byte_converter(
                    mem_info.system_memory.inactive, unit
                )
            if mem_info.system_memory.wired:
                extended_details["Wired"] = conversion.byte_converter(
                    mem_info.system_memory.wired, unit
                )
            if mem_info.system_memory.speculative:
                extended_details["Speculative"] = conversion.byte_converter(
                    mem_info.system_memory.speculative, unit
                )
            if mem_info.system_memory.pct_used and mem_info.system_memory.pct_free:
                extended_details["Used / Free"] = (
                    f"{conversion.pad_float(mem_info.system_memory.pct_used)}% / {conversion.pad_float(mem_info.system_memory.pct_free)}%"
                )
            plugin.print_ordered_dict(data=extended_details, justify="left")

        if top_consumers_enabled:
            if consumers.top_consumers and len(consumers.top_consumers) > 0:
                plugin.print_menu_separator()
                if len(consumers.top_consumers) > max_consumers:
                    consumers.top_consumers = consumers.top_consumers[0:max_consumers]
                plugin.print_menu_item(
                    text=f"Top {len(consumers.top_consumers)} Memory Consumers",
                    params=Params(),
                )
                consumer_total = 0
                for consumer in consumers.top_consumers:
                    consumer_total += consumer.Bytes
                    padding_width = 12
                    icon, color = system.get_process_icon(
                        plugin.theme,
                        consumer.User,
                        click_to_kill,
                    )
                    cmd = (
                        [
                            "kill",
                            f"-{system.get_signal_map()[kill_signal]}",
                            consumer.Pid,
                        ]
                        if click_to_kill
                        else []
                    )
                    plugin.print_menu_item(
                        text=f"--{icon}{conversion.byte_converter(consumer.Bytes).rjust(padding_width)} - {consumer.Command}",
                        params=Params(
                            color=color,
                            cmd=cmd,
                            emojize=True,
                            length=max_line_length,
                            refresh=True,
                            symbolize=False,
                            terminal=False,
                            trim=False,
                        ),
                    )
                plugin.print_menu_item(
                    text=f"--Total: {conversion.byte_converter(consumer_total)}",
                    params=Params(),
                )
    else:
        plugin.print_menu_title(
            text=f"{glyphs.fa_memory}{glyphs.icon_spacer}Error",
            params=Params(color="gray"),
        )
        plugin.print_menu_title(
            text=mem_info.error if mem_info.error else "Unknown error",
            params=Params(color="gray"),
        )

    plugin.render_footer()


if __name__ == "__main__":
    main()
