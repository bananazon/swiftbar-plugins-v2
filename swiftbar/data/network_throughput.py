from dataclasses import dataclass


@dataclass
class IoCounters:
    interface: str
    bytes_sent: int
    bytes_recv: int
    packets_sent: int
    packets_recv: int
    errin: int
    errout: int
    collisions: int


@dataclass
class InterfaceData:
    interface: str
    flags: str
    mac: str
    inet: str
    inet6: str
