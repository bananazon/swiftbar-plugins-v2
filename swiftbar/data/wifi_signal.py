from dataclasses import dataclass, field


@dataclass
class AirportOtherLocalWirelessNetworks:
    name: str | None = None
    spairport_network_channel: str | None = None
    spairport_network_phymode: str | None = None
    spairport_network_type: str | None = None
    spairport_security_mode: str | None = None


@dataclass
class AirportCurrentNetworkInformation:
    name: str | None = None
    spairport_network_channel: str | None = None
    spairport_network_country_code: str | None = None
    spairport_network_mcs: int = 0
    spairport_network_phymode: str | None = None
    spairport_network_rate: int = 0
    spairport_network_type: str | None = None
    spairport_security_mode: str | None = None
    spairport_signal_noise: str | None = None


@dataclass
class AirportInterface:
    name: str | None = None
    spairport_airport_other_local_wireless_networks: list[
        AirportOtherLocalWirelessNetworks
    ] = field(default_factory=list)
    spairport_caps_airdrop: str | None = None
    spairport_caps_autounlock: str | None = None
    spairport_caps_wow: str | None = None
    spairport_current_network_information: AirportCurrentNetworkInformation = field(
        default_factory=AirportCurrentNetworkInformation
    )
    spairport_status_information: str | None = None
    spairport_supported_channels: list[str] = field(default_factory=list)
    spairport_supported_phymodes: str | None = None
    spairport_wireless_card_type: str | None = None
    spairport_wireless_country_code: str | None = None
    spairport_wireless_firmware_version: str | None = None
    spairport_wireless_locale: str | None = None
    spairport_wireless_mac_address: str | None = None


@dataclass
class AirportSoftwareInformation:
    spairport_corewlan_version: str | None = None
    spairport_corewlankit_version: str | None = None
    spairport_diagnostics_version: str | None = None
    spairport_extra_version: str | None = None
    spairport_family_version: str | None = None
    spairport_profiler_version: str | None = None
    spairport_utility_version: str | None = None


@dataclass
class AirportInterfaces:
    spairport_airport_interfaces: list[AirportInterface] = field(default_factory=list)
    spairport_software_information: AirportSoftwareInformation = field(
        default_factory=AirportSoftwareInformation
    )


@dataclass
class WifiSignal:
    SPAirPortDataType: list[AirportInterfaces] = field(default_factory=list)
