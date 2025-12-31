#!/usr/bin/env -S PATH=/opt/homebrew/bin:/opt/homebrew/sbin:/bin:/sbin:/usr/bin:/usr/sbin:/usr/local/bin:/usr/local/sbin python3

# <xbar.abouturl>https://github.com/bananazon/swiftbar-plugins/blob/main/bananazon-system-CpuUsage.5s.py</xbar.abouturl>
# <xbar.author.github>bananazon</xbar.author.github>
# <xbar.author>Cursed Bananazon</xbar.author>
# <xbar.dependencies>python</xbar.dependencies>
# <xbar.desc>Display CPU % for user, system, and idle</xbar.desc>
# <xbar.title>CPU Percent</xbar.title>
# <xbar.var>boolean(CLICK_TO_KILL=false): Will clicking a member of the top offender list attempt to kill it?</xbar.var>
# <xbar.var>boolean(DEBUG_ENABLED=false): Show debugging menu</xbar.var>
# <xbar.var>boolean(EXTENDED_DETAILS_ENABLED=true): Show extended information about the CPU and its cores</xbar.var>
# <xbar.var>number(MAX_CONSUMERS=30): Maximum number of offenders to display</xbar.var>
# <xbar.var>string(KILL_SIGNAL=SIGQUIT): The BSD kill signal to use when killing a process</xbar.var>
# <xbar.version>v0.1.0</xbar.version>

# <swiftbar.environment>[DEBUG_ENABLED=false, EXTENDED_DETAILS_ENABLED=true, CLICK_TO_KILL=false, KILL_SIGNAL=SIGQUIT, MAX_CONSUMERS=30]</swiftbar.environment>
# <swiftbar.hideAbout>true</swiftbar.hideAbout>
# <swiftbar.hideDisablePlugin>true</swiftbar.hideDisablePlugin>
# <swiftbar.hideLastUpdated>true</swiftbar.hideLastUpdated>
# <swiftbar.hideRunInTerminal>true</swiftbar.hideRunInTerminal>
# <swiftbar.hideSwiftBar>false</swiftbar.hideSwiftBar>
# <swiftbar.refreshInterval>5</swiftbar.refreshInterval>

import json
import re
import sys
import time
from collections import OrderedDict
from dataclasses import asdict
from importlib.metadata import distributions
from pprint import pprint
from typing import cast

from psutil import cpu_count, cpu_freq, cpu_stats, cpu_times_percent

from swiftbar import glyphs
from swiftbar.data import cpu_usage
from swiftbar.params import Params
from swiftbar.plugin import (
    Plugin,
    PluginOption,
    PluginSettingConfig,
    PluginSettingMinMax,
)
from swiftbar.util import conversion, system

# required = {"psutil"}
# installed = {dist.metadata["Name"].lower() for dist in distributions()}
# missing = required - installed
# if len(missing) == 0:
#     print("Error")

plugin: Plugin = Plugin(debug=False)


class CpuInfo:
    def __init__(self, **kwargs) -> None:
        self.cpu_count: int | None = 0
        self.cpu_model: str = "Unknown"
        self.cpu_load_combined: cpu_usage.CoreInfo | None = None
        self.cpu_load_individual: list[cpu_usage.CoreInfo] = []
        self.cpu_frequencies: cpu_usage.CpuFreq | None = None

        self.cpu_count = cpu_count(logical=True)
        self._determine_cpu_model()
        self._determine_cpu_frequencies()

    def _determine_cpu_model(self) -> None:
        brand_string = system.get_sysctl(metric="machdep.cpu.brand_string")
        if not brand_string:
            return

        self.cpu_model = brand_string

        hw_cpufamily = system.get_sysctl(metric="hw.cpufamily")
        cpu_family = (
            cpu_usage.get_cpu_family_strings(input=int(hw_cpufamily))
            if hw_cpufamily
            else "Unknown"
        )

        if cpu_family:
            self.cpu_model = self.cpu_model + f" ({cpu_family})"

    def _determine_cpu_frequencies(self):
        try:
            freqs = cpu_freq()
        except Exception:
            self.cpu_frequencies = None
            return

        self.cpu_frequencies = cpu_usage.CpuFreq(
            current=freqs.current,
            min=freqs.min,
            max=freqs.max,
        )

    def _combine_percentages(self) -> None:
        idle = 0.0
        nice = 0.0
        system = 0.0
        user = 0.0

        for cpu_time_stat in self.cpu_load_individual:
            idle += cpu_time_stat.percent_idle
            nice += cpu_time_stat.percent_nice
            system += cpu_time_stat.percent_sys
            user += cpu_time_stat.percent_user

        self.cpu_load_combined = cpu_usage.CoreInfo(
            cpu="all",
            cpu_type=self.cpu_model,
            percent_idle=(idle / len(self.cpu_load_individual)),
            percent_nice=(nice / len(self.cpu_load_individual)),
            percent_sys=(system / len(self.cpu_load_individual)),
            percent_user=(user / len(self.cpu_load_individual)),
        )

    def gather_percentages(self) -> None:
        individual_cpu_percent = cpu_times_percent(interval=1.0, percpu=True)
        for i, cpu_instance in enumerate(individual_cpu_percent):
            self.cpu_load_individual.append(
                cpu_usage.CoreInfo(
                    cpu=cast(str, i),
                    cpu_type=self.cpu_model or "Unknown",
                    percent_idle=cpu_instance.idle,
                    percent_nice=cpu_instance.nice,
                    percent_sys=cpu_instance.system,
                    percent_user=cpu_instance.user,
                )
            )

        self._combine_percentages()


class CpuStats:
    global plugin

    def __init__(self, **kwargs) -> None:
        self.state_file = plugin.state_file
        self.previous: cpu_usage.CpuStatsSnapshot | None = None
        self.current: cpu_usage.CpuStatsSnapshot | None = None
        self.time_delta: float = 0.0

    def _rate(self, current: int, previous: int) -> float:
        if self.time_delta <= 0:
            return 0.0
        delta = current - previous
        if delta < 0:
            return 0.0
        return delta / self.time_delta

    def _load_snapshot(self) -> None:
        try:
            if not self.state_file.exists():
                self.previous = None
                return
            data = json.loads(self.state_file.read_text())
            self.previous = cpu_usage.CpuStatsSnapshot(**data)
        except Exception:
            self.previous = None

    def _save_snapshot(self) -> None:
        if self.current:
            self.state_file.write_text(json.dumps(asdict(self.current), indent=4))

    def get_stats_rate(self) -> cpu_usage.CpuStatsRate:
        self._load_snapshot()

        curr = cpu_stats()
        now = time.time()

        self.current = cpu_usage.CpuStatsSnapshot(
            time=now,
            ctx_switches=curr.ctx_switches,
            interrupts=curr.interrupts,
            soft_interrupts=curr.soft_interrupts,
            syscalls=curr.syscalls,
        )

        self._save_snapshot()

        if self.previous is None:
            return cpu_usage.CpuStatsRate()

        self.time_delta = now - self.previous.time
        if self.time_delta <= 0:
            return cpu_usage.CpuStatsRate()

        return cpu_usage.CpuStatsRate(
            context_switches=self._rate(
                self.current.ctx_switches, self.previous.ctx_switches
            ),
            interrupts=self._rate(self.current.interrupts, self.previous.interrupts),
            soft_interrupts=self._rate(
                self.current.soft_interrupts, self.previous.soft_interrupts
            ),
            syscalls=self._rate(self.current.syscalls, self.previous.syscalls),
        )


class CpuConsumers:
    global plugin

    def __init__(self, **kwargs) -> None:
        self.top_consumers: list[cpu_usage.CpuConsumer] = []

    def get_consumers(self) -> None:
        cpu_info: list[cpu_usage.CpuConsumer] = []
        command = "ps -axm -o %cpu,pid,user,comm | tail -n+2"
        rc, stdout_raw, _ = system.run_piped_command(command)

        stdout = stdout_raw if isinstance(stdout_raw, str) else ""
        if rc == 0:
            lines = stdout.strip().split("\n")
            for line in lines:
                match = re.search(
                    r"^\s*(\d+\.\d+)\s+(\d+)\s+([A-Za-z0-9\-\.\_]+)\s+(.*)$", line
                )
                if match:
                    cpu_consumption = float(match.group(1))
                    pid = int(match.group(2))
                    user = match.group(3)
                    command_name = match.group(4)
                    if cpu_consumption > 0.0:
                        cpu_info.append(
                            cpu_usage.CpuConsumer(
                                Command=command_name,
                                CpuUsage=cpu_consumption,
                                Pid=pid,
                                User=user,
                            )
                        )
        self.top_consumers = sorted(
            cpu_info, key=lambda item: float(item.CpuUsage), reverse=True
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
                        title="extended CPU details",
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
                        title='the "Top CPU Consumers" menu',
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
                        title='"Click to Kill" functionality',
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
        ],
    )

    plugin.setup()

    max_line_length = 125
    click_to_kill = plugin.configuration["CLICK_TO_KILL"]
    extended_details_enabled = plugin.configuration["EXTENDED_DETAILS_ENABLED"]
    kill_signal = plugin.configuration["KILL_SIGNAL"]
    max_consumers = plugin.configuration["MAX_CONSUMERS"]
    top_consumers_enabled = plugin.configuration["TOP_CONSUMERS_ENABLED"]

    stats_rate: cpu_usage.CpuStatsRate = cpu_usage.CpuStatsRate()
    consumers: CpuConsumers = CpuConsumers()

    cpu_info = CpuInfo()
    cpu_info.gather_percentages()

    if extended_details_enabled:
        stats = CpuStats()
        stats_rate = stats.get_stats_rate()

    if top_consumers_enabled:
        consumers = CpuConsumers()
        consumers.get_consumers()

    if cpu_info.cpu_load_combined:
        plugin.print_menu_title(
            text=f"{glyphs.oct_cpu}{glyphs.icon_spacer}user {conversion.pad_float(number=cpu_info.cpu_load_combined.percent_user)}%, sys {conversion.pad_float(number=cpu_info.cpu_load_combined.percent_sys)}%, idle {conversion.pad_float(cpu_info.cpu_load_combined.percent_idle)}%",
            params=Params(dropdown=True),
        )
    else:
        plugin.print_menu_title(
            text=f"{glyphs.oct_cpu}{glyphs.icon_spacer}Failed to gather info",
            params=Params(),
        )
        sys.exit(1)

    if extended_details_enabled:
        # CPU count, model, and current frequency
        if cpu_info.cpu_model:
            cpu_line: list[str] = []
            if cpu_info.cpu_count:
                cpu_line.append(f"{cpu_info.cpu_count} x")
            cpu_line.append(cpu_info.cpu_model)
            if cpu_info.cpu_frequencies and cpu_info.cpu_frequencies.current:
                cpu_line.append(
                    f"@ {conversion.processor_speed(cpu_info.cpu_frequencies.current)}"
                )
            plugin.print_menu_item(" ".join(cpu_line))

        # CPU min and max frequencies
        if (
            cpu_info.cpu_frequencies
            and cpu_info.cpu_frequencies.min
            and cpu_info.cpu_frequencies.max
        ):
            plugin.print_menu_item(
                text=f"Frequency: {conversion.processor_speed(cpu_info.cpu_frequencies.min)} > {conversion.processor_speed(cpu_info.cpu_frequencies.max)}",
                params=Params(),
            )

        # CPU load by core
        if cpu_info.cpu_load_individual and len(cpu_info.cpu_load_individual) > 0:
            plugin.print_menu_item(text="CPU Load:")
            for cpu in cpu_info.cpu_load_individual:
                plugin.print_menu_item(
                    text=f"  core {int(cpu.cpu):02} user {conversion.pad_float(cpu.percent_user, False)}%, sys {conversion.pad_float(cpu.percent_sys, False)}%, idle {conversion.pad_float(cpu.percent_idle, False)}%",
                    params=Params(trim=False),
                )

        # CPU statistics
        if stats_rate:
            plugin.print_menu_item(text="CPU Stats:")
            stats_output = OrderedDict()
            if stats_rate.context_switches >= 0.0:
                stats_output["context switches/sec"] = int(stats_rate.context_switches)
            if stats_rate.interrupts >= 0.0:
                stats_output["interrupts/sec"] = int(stats_rate.interrupts)
            if stats_rate.soft_interrupts >= 0.0:
                stats_output["soft interrupts/sec"] = int(stats_rate.soft_interrupts)
            if stats_rate.syscalls >= 0.0:
                stats_output["syscalls/sec"] = int(stats_rate.syscalls)

            plugin.print_ordered_dict(
                data=stats_output, pad=1, justify="left", params=Params(trim=False)
            )

    # CPU top consumers
    if top_consumers_enabled:
        if consumers.top_consumers and len(consumers.top_consumers) > 0:
            plugin.print_menu_separator()
            if len(consumers.top_consumers) > max_consumers:
                consumers.top_consumers = consumers.top_consumers[0:max_consumers]
            plugin.print_menu_item(
                text=f"Top {len(consumers.top_consumers)} CPU Consumers",
                params=Params(),
            )
            for consumer in consumers.top_consumers:
                padding_width = 6
                icon, color = system.get_process_icon(
                    plugin.theme,
                    consumer.User,
                    click_to_kill,
                )
                cpu_data = f"{str(consumer.CpuUsage)}%"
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
                    text=f"--{icon}{cpu_data.rjust(padding_width)} - {consumer.Command}",
                    params=Params(
                        color=color,
                        cmd=cmd,
                        emojize=True,
                        length=max_line_length,
                        symbolize=False,
                        terminal=False,
                        trim=False,
                    ),
                )

    plugin.render_footer()


if __name__ == "__main__":
    main()
