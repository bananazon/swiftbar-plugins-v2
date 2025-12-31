import json
import re
import socket
from dataclasses import dataclass, field
from typing import cast

from dacite import Config, from_dict

from swiftbar import glyphs, http
from swiftbar.data import util
from swiftbar.util import conversion, system


@dataclass
class LocationData:
    city: str | None = None
    country: str | None = None
    hostname: str | None = None
    ip: str | None = None
    loc: str | None = None
    org: str | None = None
    postal: str | None = None
    readme: str | None = None
    region: str | None = None
    timezone: str | None = None


@dataclass
class Interface:
    Connected: bool = False
    Device: str = ""
    Flags: list[str] = field(default_factory=list)
    Icon: str = glyphs.md_alert
    Inet: str | None = None
    Inet6: str | None = None
    Mac: str | None = None
    Media: str | None = None
    Options: list[str] = field(default_factory=list)
    Type: str = ""


def _find_all_network_interfaces() -> list[str]:
    """
    Find and return a list of all interfaces using ifconfig.
    """
    network_interfaces: list[str] = []
    rc, stdout_raw, _ = system.run_piped_command("ifconfig -l")

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc == 0:
        network_interfaces = [x for x in re.split(r"\s+", stdout) if x.startswith("en")]

    return sorted(network_interfaces)


def _interface_types() -> dict[str, str]:
    type_data: dict[str, str] = {}
    rc, stdout_raw, _ = system.run_piped_command(
        "/usr/sbin/networksetup -listallhardwareports"
    )

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc == 0 and stdout:
        pattern = r"Hardware Port:\s+(.*)\nDevice:\s+(.*)\nEthernet Address:\s+(.*)"
        results = re.findall(pattern, stdout)
        if results:
            for port, device, address in results:
                if port.lower() == "wi-fi":
                    port_type = "wireless"
                elif port.lower().startswith("ethernet"):
                    port_type = "wired"
                elif port.lower().startswith("thunderbolt"):
                    port_type = "thunderbolt"
                type_data[device] = port_type

    return type_data


def _ifconfig(
    interface: str,
) -> tuple[list[str], list[str], str | None, str | None, str | None, str | None, bool]:
    command = f"ifconfig {interface}"
    flags, options, mac, inet, inet6, media, connected = (
        [],
        [],
        None,
        None,
        None,
        None,
        False,
    )
    rc, stdout_raw, _ = system.run_piped_command(command)

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc == 0 and stdout:
        match = re.search(
            rf"{interface}: flags=\d+\s*\<([^\>]+)\>",
            stdout,
            re.MULTILINE,
        )
        if match:
            flags = re.split(r"\s*,\s*", match.group(1))

        match = re.search(r"options=\d+\s*\<([^\>]+)\>", stdout, re.MULTILINE)
        if match:
            options = re.split(r"\s*,\s*", match.group(1))
        else:
            print(222)
            print(stdout)

        match = re.findall(r"^\s+ether ([a-z0-9:]+)$", stdout, re.MULTILINE)
        if match:
            mac = match[0]

        match = re.findall(r"inet\s+(\d+\.\d+\.\d+\.\d+)", stdout, re.MULTILINE)
        if match:
            inet = match[0]

        match = re.findall(r"inet6\s+([a-z0-9:]+)", stdout, re.MULTILINE)
        if match:
            inet6 = match[0]

        match = re.findall(r"media:\s+(.*)", stdout, re.MULTILINE)
        if match:
            media = match[0]

        match = re.findall(r"status:\s*([^\s]+)", stdout, re.MULTILINE)
        if match:
            connected = True if match[0] == "active" else False

    return flags, options, mac, inet, inet6, media, connected


def _get_icon(port_type: str, port_connected: bool) -> str:
    if port_type == "wireless":
        return (
            glyphs.md_wifi_strength_4
            if port_connected
            else glyphs.md_wifi_strength_alert_outline
        )
    elif port_type == "wired":
        return glyphs.md_network if port_connected else glyphs.md_network_off
    elif port_type == "thunderbolt":
        return glyphs.md_network if port_connected else glyphs.md_network_off

    return glyphs.md_network if port_connected else glyphs.md_network_off


def sp_network_data_type() -> util.NetworkDataType | None:
    rc, stdout_raw, _ = system.run_piped_command(
        "/usr/sbin/system_profiler SPNetworkDataType -json -detailLevel full"
    )

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc == 0 and stdout:
        json_data = json.loads(stdout)
        # json_data = cast(dict[str, object], json.loads(stdout))
        for item in json_data["SPNetworkDataType"]:
            if isinstance(item, dict):
                if "_name" in item:
                    item["name"] = item.pop("_name")
            if "Ethernet" in item:
                if "MAC Address" in item["Ethernet"]:
                    item["Ethernet"]["MacAddress"] = item["Ethernet"].pop("MAC Address")

            network_data = from_dict(
                data_class=util.NetworkDataType,
                data=json_data,
                config=Config(cast=[int, str]),
            )
            return network_data


def get_network_data() -> list[Interface]:
    interfaces: list[Interface] = []
    all_interfaces = _find_all_network_interfaces()
    type_data = _interface_types()
    for interface in all_interfaces:
        port_type = type_data[interface] if interface in type_data else "unknown"
        flags, options, mac, inet, inet6, media, connected = _ifconfig(
            interface=interface
        )
        port_icon = _get_icon(port_type=port_type, port_connected=connected)
        interfaces.append(
            Interface(
                Connected=connected,
                Device=interface,
                Flags=flags,
                Icon=port_icon,
                Inet6=inet6,
                Inet=inet,
                Mac=mac,
                Media=media,
                Options=options,
                Type=port_type,
            )
        )

    return interfaces


def get_interface_data(interface: str) -> Interface:
    network_data = get_network_data()
    for item in network_data:
        if interface == item.Device:
            return item

    return Interface()


def get_icon(interface: str) -> str:
    is_connected = interface_is_connected(interface=interface)
    if interface_type(interface=interface) == "wireless":
        return (
            glyphs.md_wifi_strength_4
            if is_connected
            else glyphs.md_wifi_strength_alert_outline
        )
    elif interface_type(interface=interface) == "wired":
        return glyphs.md_network if is_connected else glyphs.md_network_off
    elif interface_type(interface=interface) == "thunderbolt":
        return glyphs.fa_bolt if is_connected else glyphs.md_alert

    return glyphs.md_network if is_connected else glyphs.md_network_off


def get_public_ip() -> str | None:
    _, stdout_raw, _ = system.run_piped_command("curl https://ifconfig.io")

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    return stdout if stdout else None


def find_all_network_interfaces() -> list[str]:
    """
    Find and return a list of all interfaces using ifconfig.
    """
    network_interfaces: list[str] = []
    rc, stdout_raw, _ = system.run_piped_command("ifconfig -l")

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc == 0:
        network_interfaces = [x for x in re.split(r"\s+", stdout) if x.startswith("en")]

    return sorted(network_interfaces)


def find_all_wifi_interfaces() -> list[str]:
    """
    Find and return a list of all Wi-Fi interfaces.
    """
    wifi_interfaces: list[str] = []
    rc, stdout_raw, _ = system.run_piped_command(
        "/usr/sbin/networksetup -listallhardwareports"
    )

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc == 0 and stdout:
        pattern = r"Hardware Port:\s+(.*)\nDevice:\s+(.*)\nEthernet Address:\s+(.*)"
        results = re.findall(pattern, stdout)
        if results:
            for port, device, _ in results:
                if port.lower() == "wi-fi":
                    wifi_interfaces.append(device)

    return sorted(wifi_interfaces)


def interface_exists(interface: str) -> bool:
    return True if interface in (find_all_network_interfaces()) else False


def interface_type(interface: str) -> str:
    rc, stdout_raw, _ = system.run_piped_command(
        "/usr/sbin/networksetup -listallhardwareports"
    )

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc == 0 and stdout:
        pattern = r"Hardware Port:\s+(.*)\nDevice:\s+(.*)\nEthernet Address:\s+(.*)"
        results = re.findall(pattern, stdout)
        if results:
            for port, device, address in results:
                if interface == device:
                    if port.lower() == "wi-fi":
                        return "wireless"
                    elif port.lower().startswith("ethernet"):
                        return "wired"
                    elif port.lower().startswith("thunderbolt"):
                        return "thunderbolt"

    return "wired"


def interface_is_connected(interface: str) -> bool:
    rc, stdout_raw, _ = system.run_piped_command(f"/sbin/ifconfig {interface}")

    stdout = stdout_raw if isinstance(stdout_raw, str) else ""
    if rc == 0 and stdout:
        match = re.search(r"status:\s*([^\s]+)", stdout)
        if match:
            return True if match.group(1) == "active" else False

    return False


def network_speed(number: float = 0.0, bytes: bool = False) -> str | None:
    """
    Intelligently determine network speed
    """
    # test this with dummy numbers
    suffix = "iB/s" if bytes else "bit/s"

    for unit in ["", "K", "M", "G", "T", "P"]:
        if abs(number) < 1024.0:
            if bytes:
                return f"{conversion.pad_float(number=number / 8, round_int=False)} {unit}{suffix}"
            return (
                f"{conversion.pad_float(number=number, round_int=False)} {unit}{suffix}"
            )
        number = number / 1024


def network_is_reachable():
    host = "8.8.8.8"
    port = 53
    timeout = 3
    try:
        socket.setdefaulttimeout(timeout)
        with socket.create_connection((host, port)):
            return True
    except OSError:
        return False


def ip_to_location(ip: str) -> LocationData | None:
    location_data: LocationData = LocationData()
    response = http.request(
        method="GET",
        url=f"https://ipinfo.io/{ip}/json",
    )

    if response and response.status == 200 and response.body:
        json_data = cast(dict[str, str], json.loads(response.body))
        location_data = from_dict(
            data_class=LocationData, data=json_data, config=Config(cast=[str])
        )
        return location_data
    return None
