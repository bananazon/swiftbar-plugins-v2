import argparse
import json
import logging
import os
import re
import shutil
import sys
import time
import typing
from collections import OrderedDict
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, TypedDict, cast

from swiftbar import glyphs
from swiftbar.params import Params
from swiftbar.util import conversion, system
from swiftbar.util import time as time_util

AllowedType = type[bool] | type[int] | type[float] | type[str] | type[list]


@dataclass
class PluginSettingConfig:
    default: bool | float | list | str | None = None
    flag: str = ""
    increment: int = 0
    title: str = ""


@dataclass
class PluginActionConfig:
    default: bool | float | list | str | None = None
    flag: str = ""
    title: str = ""


@dataclass
class PluginSettingMinMax:
    min: int = 10
    max: int = 100


@dataclass
class PluginOption:
    default_value: list[str] | bool | float | int | str | None = None
    hide: bool = False
    minmax: PluginSettingMinMax | None = None
    type: AllowedType | None = None
    valid_values: list[int | float | str] = field(default_factory=list)
    action_configuration: PluginActionConfig | None = None
    setting_configuration: PluginSettingConfig | None = None


class LevelPadFormatter(logging.Formatter):
    LEVEL_WIDTH = len("WARNING")

    def format(self, record):
        level = record.levelname
        pad = " " * (self.LEVEL_WIDTH - len(level))
        record.padded = f"[{level}]{pad}"
        record.unpadded = f"[{level}]"
        return super().format(record)


class Writer(typing.Protocol):
    def write(self, _: str, /) -> int: ...


class Plugin:
    def __init__(self, **kwargs) -> None:
        self.args: argparse.Namespace
        self.config_dir = Path(os.path.join(Path.home())) / ".config" / "SwiftBar"
        self.configuration: dict = {}
        self.debug = kwargs.get("debug", False)
        self.defaults = kwargs.get("defaults", OrderedDict())
        self.disable_brew = kwargs.get("disable_brew", True)
        self.error_messages: list = []
        self.font_family = kwargs.get("font_family", "Hack Nerd Font")
        self.font_size = kwargs.get("font_size", 12)
        self.log_file: Path = Path()
        self.parser: argparse.ArgumentParser
        self.plugin_name = os.path.abspath(sys.argv[0])
        self.plugin_basename = os.path.basename(self.plugin_name)
        self.plugin_basename_no_suffix: str = ""
        self.theme = system.get_theme()
        self.title_font_family = kwargs.get("title_font_family", "Hack Nerd Font")
        self.title_font_size = kwargs.get("title_font_size", 12)
        self.vars_file: Path = Path()

        self._set_no_suffix_name()

        # Set the log filename without the .5m.py (or whatever)
        self.log_file = Path(self.config_dir) / f"{self.plugin_basename_no_suffix}.log"

        # Set the state filename without the .5m.py (or whatever)
        self.state_file = (
            Path(self.config_dir) / f"{self.plugin_basename_no_suffix}.state.json"
        )

        # Set the vars filename without the .5m.py (or whatever)
        self.vars_file = (
            Path(self.config_dir) / f"{self.plugin_basename_no_suffix}.vars.json"
        )

        self._create_config_dir()
        self._configure_logger()
        self._set_path()

        # Load whatever is on disk to look for OPTIONS - we'll improve later
        self._load_config()

    def _has_field(self, instance, field_name: str) -> bool:
        return field_name in {f.name for f in fields(instance)}

    def _set_no_suffix_name(self):
        pattern = r"^(.*)(?=\.\d+[s|m]\.py$)"
        match = re.search(pattern, self.plugin_basename)
        if match:
            self.plugin_basename_no_suffix = match.group(1)
        else:
            self.print_menu_title(text="Plugin name error")
            self.print_menu_item(
                text=f"Plugin {self.plugin_basename} doesn't match the SwiftBar naming scheme",
                params=Params(),
            )
            exit()

    def _configure_logger(self):
        level = logging.DEBUG if self.debug else logging.INFO

        self.logger = logging.getLogger(self.plugin_basename_no_suffix)
        self.logger.setLevel(level)

        # Logs go only to your file
        # No interference from pytest / SwiftBar / root handlers
        # First log line is written immediately
        self.logger.propagate = False

        # Do not add handlers twice
        if any(isinstance(h, logging.FileHandler) for h in self.logger.handlers):
            return

        handler = logging.FileHandler(self.log_file, mode="a", encoding="utf-8")
        handler.setLevel(level)
        formatter = LevelPadFormatter(
            # f"%(asctime)s %(padded)s {self.plugin_basename_no_suffix}.%(funcName)s - %(message)s"
            f"%(asctime)s %(unpadded)s {self.plugin_basename_no_suffix}.%(funcName)s - %(message)s"
        )
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)

    def _set_path(self):
        old_paths = os.environ.get("PATH", "").split(os.pathsep)

        # Normalize (absolute real paths)
        normalized = [os.path.abspath(p) for p in old_paths]

        brew_paths = [
            "/opt/homebrew/bin",
            "/opt/homebrew/sbin",
        ]

        # Remove brew paths if needed
        clean_paths = [p for p in normalized if p not in brew_paths]

        if not self.disable_brew:
            # Prepend brew (only if they exist)
            prepend = [p for p in brew_paths if os.path.isdir(p)]
            new_paths = prepend + clean_paths
        else:
            # Brew disabled → just use cleaned path list
            new_paths = clean_paths

        self.logger.debug(f"setting the PATH to {os.pathsep.join(new_paths)}")
        os.environ["PATH"] = os.pathsep.join(new_paths)

    def _load_config(self) -> None:
        """
        Load the existing config.
        """

        if self.vars_file.exists():
            self.logger.debug(f'loading the vars file "{self.vars_file}"')
            self.configuration = json.loads(self.vars_file.read_text(encoding="utf-8"))
        else:
            self.logger.debug(f'the vars file "{self.vars_file}" doesn\'t exist')

    def _prepend_debug_enabled(self):
        self.defaults.update(
            {
                "DEBUG_ENABLED": PluginOption(
                    default_value=False,
                    valid_values=[True, False],
                    type=bool,
                    setting_configuration=PluginSettingConfig(
                        default=False,
                        flag="--debug",
                        title='the "Debugging" menu',
                    ),
                )
            }
        )
        self.defaults.move_to_end("DEBUG_ENABLED", last=False)

    def _create_config_dir(self) -> None:
        """
        Create the configuration directory if it doesn't exist.
        """
        if not self.config_dir.exists():
            try:
                os.makedirs(self.config_dir)
            except Exception:
                pass

    def _write_config(self, contents: dict) -> None:
        # Let's make sure this is not duplicated
        """
        Write the JSON variables file.
        """
        self.logger.info(
            f'writing "{self.vars_file}", content = {json.dumps(contents, indent=4)}'
        )
        self.vars_file.write_text(json.dumps(contents, indent=4), encoding="utf-8")

    def _write_default_vars_file(self) -> None:
        """
        Write a new JSON variables file from the contents of the defaults OD.
        """
        config_data: dict[str, Any] = {}
        for key, value in self.defaults.items():
            config_data[key] = value.default_value
        self.configuration = config_data
        self.logger.info(
            f'creating "{self.vars_file}" from the default configuration, content = {json.dumps(config_data, indent=4)}'
        )
        self.vars_file.write_text(json.dumps(config_data, indent=4), encoding="utf-8")

    def _rewrite_vars_file(self) -> None:
        """
        Rewrite the JSON variables file from the contents of self.coniguration.
        """
        self.vars_file.write_text(
            json.dumps(self.configuration, indent=4), encoding="utf-8"
        )

    def _read_config(self):
        """
        Read and validate self.defaults.
        """
        if self.vars_file.exists():
            contents = json.loads(self.vars_file.read_text(encoding="utf-8"))
            for key, value in self.defaults.items():
                if key in contents:
                    if key == "OPTIONS":
                        self.configuration[key] = contents[key]
                    else:
                        if value.valid_values:
                            if contents[key] in value.valid_values:
                                self.configuration[key] = contents[key]
                            else:
                                self.configuration[key] = getattr(
                                    value, "default_value"
                                )
                        elif value.minmax:
                            if (
                                contents[key] >= value.minmax.min
                                and contents[key] <= value.minmax.max
                            ):
                                self.configuration[key] = contents[key]
                            else:
                                self.configuration[key] = getattr(
                                    value, "default_value"
                                )
                        else:
                            self.configuration[key] = contents[key]
                else:
                    self.configuration[key] = getattr(value, "default_value")
            if contents != self.configuration:
                self._rewrite_vars_file()
        else:
            self._write_default_vars_file()

        for key, value in self.configuration.items():
            value = "true" if value is True else "false"
            os.environ[key] = value

        self.debug = self.configuration["DEBUG_ENABLED"]

    def _generate_args(self) -> None:
        """
        Generate an argparser namespace from self.defaults.
        """
        self.logger.debug("generating plugin arguments from self.defaults")
        self.parser = argparse.ArgumentParser()
        for name, data in self.defaults.items():
            if data.setting_configuration:
                setting_default = data.setting_configuration.default
                setting_flag = data.setting_configuration.flag
                setting_type = data.type
                if setting_type is bool:
                    self.logger.debug(f'adding the argument "{setting_flag}"')
                    self.parser.add_argument(
                        setting_flag,
                        help=name,
                        required=False,
                        default=setting_default,
                        action="store_true",
                    )
                else:
                    self.logger.debug(f'adding the argument "{setting_flag}"')
                    self.parser.add_argument(
                        setting_flag,
                        help=name,
                        required=False,
                        default=setting_default,
                        type=setting_type,
                    )
            elif data.action_configuration:
                action_default = data.action_configuration.default
                action_flag = data.action_configuration.flag
                action_type = data.type
                if action_type is bool:
                    self.logger.debug(f'adding the argument "{action_flag}"')
                    self.parser.add_argument(
                        action_flag,
                        help=name,
                        required=False,
                        default=action_default,
                        action="store_true",
                    )
                else:
                    self.logger.debug(f'adding the argument "{action_flag}"')
                    self.parser.add_argument(
                        data.action_configuration.flag,
                        help=name,
                        required=False,
                        default=action_default,
                        type=data.type,
                    )

        self.logger.debug("parsing the arguments")
        self.args = self.parser.parse_args()

    def _update_setting(self, key: str, value: Any) -> None:
        """
        Update a given setting for a plugin and rewrite the JSON variables file.
        """
        if self.vars_file.exists():
            contents = json.loads(self.vars_file.read_text(encoding="utf-8"))
            if key in contents:
                self.logger.info(
                    f'updating the setting "{key}" with the value "{value}"'
                )
                contents[key] = value
                self._write_config(contents)
        self._read_config()

    def _update_json_from_args(self) -> None:
        """
        Parse self.args and look for changes, then update the JSON with the new setting.
        """
        if self.parser:
            for action in self.parser._actions:
                if type(action) is not argparse._HelpAction:
                    if action.help and action.default != getattr(
                        self.args, action.dest, None
                    ):
                        if getattr(self.defaults[action.help], "type") is bool:
                            new_value = (
                                True if not self.configuration[action.help] else False
                            )
                            self._update_setting(action.help, new_value)
                        else:
                            self._update_setting(
                                action.help, getattr(self.args, action.dest)
                            )

    def setup(self):
        """
        Set up the environment and update settings as needed.
        """
        self._prepend_debug_enabled()
        self._read_config()
        self._generate_args()
        self._update_json_from_args()

    def find_longest(self, input: list[str] | dict[str, Any]) -> int:
        """
        Find the longest item in a list or the longest key in a dict. Used for formatting lists.
        """
        if type(input) is list:
            return max(len(key) for key in input)
        elif type(input) is dict or type(input) is OrderedDict:
            return max(len(key) for key in input.keys())

        return 0

    def print_menu_item(
        self,
        text: str = "",
        *,
        out: Writer = sys.stdout,
        level: int = 0,
        pad: int = 0,
        params: Params = Params(),
    ) -> None:
        """
        Generic wrapper to print all non-title menu items.
        """
        indent_str = level * 2 * "-"
        pad_str = pad * " "

        # Set default font if one isn't configured
        if "font" not in params:
            params["font"] = self.font_family

        # Set default font size if one isn't configured
        if "size" not in params:
            params["size"] = self.font_size

        if "cmd" in params and type(params["cmd"]) is list and len(params["cmd"]) > 0:
            params["bash"] = f'"{params["cmd"][0]}"'
            for i, arg in enumerate(params["cmd"][1:]):
                params[f"param{i + 1}"] = f'"{arg}"'
            if "cmd" in params:
                params.pop("cmd")

        bits: list = []
        for k, v in params.items():
            if k == "font" and type(v) is str:
                bits.append(f"{k}='{v}'")
            else:
                bits.append(f"{k}={v}")
        params_str = " ".join(bits)

        print(f"{indent_str}{pad_str}{text} | {params_str}", file=out)

    def _print_update_time(self, *, dropdown: bool = True) -> None:
        """
        Print the updated time in human format.
        """
        timestamp = time_util.get_timestamp(
            timestamp=int(time.time()),
            format="%Y-%m-%d %H:%M:%S" if dropdown else "%Y-%m-%d %H:%M",
        )
        self.print_menu_separator()
        self.print_menu_item(
            text=f"Updated {timestamp}",
            params=Params(),
        )
        self.print_menu_separator()

    def print_ordered_dict(
        self,
        data: OrderedDict,
        justify: str = "right",
        delimiter: str = "",
        level: int = 0,
        pad: int = 0,
        *,
        out: Writer = sys.stdout,
        params: Params = Params(),
    ) -> None:
        """
        Render an instance of collections.OrderedDict().
        """

        # Level determines the submenu level, it will replace indent
        indent_str = level * 2 * "-"
        pad_str = pad * " "
        longest = self.find_longest(data)

        for k, v in data.items():
            if isinstance(v, list):
                if not k.endswith(":"):
                    k = f"{k}:"
                self.print_menu_item(
                    text=f"{indent_str}{pad_str}{k}", out=out, pad=pad, params=params
                )
                for element in v:
                    self.print_menu_item(
                        text=f"{indent_str}{pad_str}  {element}",
                        out=out,
                        pad=pad,
                        params=params,
                    )
            elif isinstance(v, dict):
                if not k.endswith(":"):
                    k = f"{k}:"
                self.print_menu_item(
                    text=f"{indent_str}{pad_str}{k}",
                    out=out,
                    pad=pad,
                    params=params,
                )
                dict_longest = self.find_longest(v)
                for key, value in v.items():
                    self.print_menu_item(
                        text=f"{indent_str}{pad_str}  {key.ljust(dict_longest)} {delimiter} {value}",
                        out=out,
                        pad=pad,
                        params=params,
                    )
            else:
                if justify == "left":
                    self.print_menu_item(
                        text=f"{indent_str}{pad_str}{k.ljust(longest)} {delimiter} {v}",
                        out=out,
                        pad=pad,
                        params=params,
                    )
                elif justify == "right":
                    self.print_menu_item(
                        text=f"{indent_str}{pad_str}{k.rjust(longest)} {delimiter} {v}",
                        out=out,
                        pad=pad,
                        params=params,
                    )

    def print_menu_title(
        self,
        text: str = "",
        display_update_time: bool = True,
        *,
        out: Writer = sys.stdout,
        params: Params = Params(),
    ) -> None:
        """
        Print the plugin title in the menu bar.
        """
        params_str: str = ""
        # timestamp = util.get_timestamp(int(time.time()))
        lines = text.split("\n")
        if len(lines) > 0:
            for line in lines:
                # Set default font if one isn't configured
                if "font" not in params:
                    params["font"] = self.title_font_family

                # Set default font size if one isn't configured
                if "size" not in params:
                    params["size"] = self.title_font_size

                # params_str = " ".join(f"{k}='{v}'" for k, v in params.items())
                bits: list = []
                for k, v in params.items():
                    if k == "font" and type(v) is str:
                        bits.append(f"{k}='{v}'")
                    else:
                        bits.append(f"{k}={v}")
                params_str = " ".join(bits)

                print(f"{line} | {params_str}", file=out)
        if display_update_time:
            self._print_update_time()
        else:
            self.print_menu_separator()

    # def print_menu_item2(
    #     self,
    #     text: str = "",
    #     *,
    #     out: Writer = sys.stdout,
    #     level: int = 0,
    #     pad: int = 0,
    #     params: Params = Params(),
    # ) -> None:
    #     """
    #     Generic wrapper to print all non-title menu items.
    #     """
    #     indent_str = level * 2 * "-"
    #     pad_str = pad * " "

    #     # Set default font if one isn't configured
    #     if "font" not in params:
    #         params["font"] = self.font_family

    #     # Set default font size if one isn't configured
    #     if "size" not in params:
    #         params["size"] = self.font_size

    #     if "cmd" in params and type(params["cmd"]) is list and len(params["cmd"]) > 0:
    #         params["bash"] = f'"{params["cmd"][0]}"'
    #         for i, arg in enumerate(params["cmd"][1:]):
    #             params[f"param{i + 1}"] = f'"{arg}"'
    #         if "cmd" in params:
    #             params.pop("cmd")

    #     bits: list = []
    #     for k, v in params.items():
    #         if k == "font" and type(v) is str:
    #             bits.append(f"{k}='{v}'")
    #         else:
    #             bits.append(f"{k}={v}")
    #     params_str = " ".join(bits)

    #     print(f"{indent_str}{pad_str}{text} | {params_str}", file=out)

    def print_blank_line(self):
        self.print_menu_item(text="")

    def print_menu_separator(self, *, out: Writer = sys.stdout) -> None:
        """
        Print a menu separator.
        """
        print("---", file=out)

    def _render_settings_menu(self):
        """
        Generate and display the Settings menu from self.defaults.
        """
        self.print_menu_item(text="Settings")
        for name, data in self.defaults.items():
            if not data.hide:
                # if name in self.configuration:
                menu_item_text: str = ""
                if data.setting_configuration:
                    setting_flag = data.setting_configuration.flag
                    setting_title = data.setting_configuration.title
                    setting_type = data.type
                    if setting_type is bool:
                        if self.configuration[name] is False:
                            menu_item_text = f"Enable {setting_title}"
                        elif self.configuration[name] is True:
                            menu_item_text = f"Disable {setting_title}"
                        self.print_menu_item(
                            text=menu_item_text,
                            level=1,
                            params=Params(
                                cmd=[self.plugin_name, setting_flag],
                                terminal=False,
                                refresh=True,
                            ),
                        )
                    elif setting_type is list:
                        if data.options:
                            for option in data.options:
                                text = option
                                self.print_menu_item(
                                    text=text,
                                    level=2,
                                    params=Params(
                                        cmd=[
                                            self.plugin_name,
                                            setting_flag,
                                            option,
                                        ],
                                        font=self.font_family,
                                        size=self.font_size,
                                        terminal=False,
                                        refresh=True,
                                    ),
                                )
                    else:
                        self.print_menu_item(text=setting_title, level=1)
                        if data.valid_values:
                            for valid_value in data.valid_values:
                                text = valid_value
                                if valid_value == self.configuration[name]:
                                    text += f"{glyphs.icon_spacer}{glyphs.md_check}"
                                self.print_menu_item(
                                    text=text,
                                    level=2,
                                    params=Params(
                                        cmd=[
                                            self.plugin_name,
                                            setting_flag,
                                            valid_value,
                                        ],
                                        font=self.font_family,
                                        size=self.font_size,
                                        terminal=False,
                                        refresh=True,
                                    ),
                                )
                        elif data.minmax:
                            increment = 10
                            if (
                                data.setting_configuration.increment
                                and type(data.setting_configuration.increment) is int
                            ):
                                increment = data.setting_configuration.increment
                            for number in range(
                                data.minmax.min, data.minmax.max + increment
                            ):
                                if number % increment == 0:
                                    # text = text = f"----{number}"
                                    text = str(number)
                                    if number == self.configuration[name]:
                                        text += f"{glyphs.icon_spacer}{glyphs.md_check}"
                                    self.print_menu_item(
                                        text=text,
                                        level=2,
                                        params=Params(
                                            cmd=[
                                                self.plugin_name,
                                                setting_flag,
                                                cast(str, number),
                                            ],
                                            refresh=True,
                                            terminal=False,
                                        ),
                                    )

    def _render_debugging_menu(self):
        """
        Create a menu item to display plugin debug information.
        """
        pv = sys.version_info
        os_version = system.get_macos_version()
        total_mem = system.get_sysctl("hw.memsize")

        self.print_menu_item(text="Debugging")
        debug_data = OrderedDict()
        if os_version:
            debug_data["OS version"] = os_version
        if total_mem:
            debug_data["Memory"] = conversion.byte_converter(int(total_mem))
        debug_data["Debug flag"] = "Enabled" if self.debug else "Disabled"
        debug_data["Brew enabled"] = False if self.disable_brew else True
        debug_data["Python"] = shutil.which("python3")
        debug_data["Python version"] = (
            f"{pv.major}.{pv.minor}.{pv.micro}-{pv.releaselevel}"
        )
        debug_data["Plugins directory"] = os.path.dirname(self.plugin_name)
        debug_data["Plugin path"] = self.plugin_name
        debug_data["Default font family"] = self.font_family
        debug_data["Default font size"] = self.font_size
        debug_data["Configuration directory"] = self.config_dir
        debug_data["Variables file"] = self.vars_file
        self.print_ordered_dict(debug_data, justify="left", level=1)
        self.print_menu_item(text="Variables", level=1)
        variables = OrderedDict()
        for key, value in self.configuration.items():
            variables[key] = value
        self.print_ordered_dict(variables, justify="right", level=2, delimiter="=")
        self.print_menu_item(text="Environment Variables", level=1)
        environment_variables = OrderedDict()
        for key in sorted(os.environ.keys()):
            environment_variables[key] = os.environ.get(key)
        self.print_ordered_dict(
            environment_variables,
            justify="right",
            level=2,
            delimiter="=",
            params=Params(length=125),
        )

    def render_footer(self):
        self.print_menu_separator()
        if self.defaults:
            self._render_settings_menu()
        if self.debug:
            self._render_debugging_menu()
        self.print_menu_item("Refresh", params=Params(refresh=True))
        # self.print_menu_item(
        #     "Disable me",
        #     params=Params(
        #         # echo "Enable My Plugin | bash='open' param1='swiftbar://enableplugin?name=myplugin.1m.sh' terminal=false refresh=true"
        #         terminal=False,
        #         refresh=True,
        #         cmd=["open", f"swiftbar://enableplugin?name={self.plugin_basename}"],
        #     ),
        # )
