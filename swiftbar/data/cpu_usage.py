from dataclasses import dataclass, field


def get_cpu_family_strings(input: int) -> str:
    # We get this information from /Library/Developer/CommandLineTools/SDKs/MacOSX<version>.sdk/usr/include/mach/machine.h
    # Current: /Library/Developer/CommandLineTools/SDKs/MacOSX15.sdk/usr/include/mach/machine.h
    families = {
        0: "Unknown",
        0xCEE41549: "PowerPC G3",
        0x77C184AE: "PowerPC G4",
        0xED76D8AA: "PowerPC G5",
        0xAA33392B: "Intel 6_13",
        0x78EA4FBC: "Intel Penryn",
        0x6B5A4CD2: "Intel Nehalem",
        0x573B5EEC: "Intel Westmere",
        0x5490B78C: "Intel Sandybridge",
        0x1F65E835: "Intel Ivybridge",
        0x10B282DC: "Intel Haswell",
        0x582ED09C: "Intel Broadwell",
        0x37FC219F: "Intel Skylake",
        0x0F817246: "Intel Kabylake",
        0x38435547: "Intel Icelake",
        0x1CF8A03E: "Intel Cometlake",
        0xE73283AE: "ARM9",
        0x8FF620D8: "ARM11",
        0x53B005F5: "ARM XScale",
        0xBD1B0AE9: "ARM12",
        0x0CC90E64: "ARM13",
        0x96077EF1: "ARM14",
        0xA8511BCA: "ARM15",
        0x1E2D6381: "ARM Swift",
        0x37A09642: "ARM Cyclone",
        0x2C91A47E: "ARM Typhoon",
        0x92FB37C8: "ARM Twister",
        0x67CEEE93: "ARM Hurricane",
        0xE81E7EF6: "ARM Monsoon Mistral",
        0x07D34B9F: "ARM Vortex Tempest",
        0x462504D2: "ARM Lightning Thunder",
        0x1B588BB3: "ARM Firestorm Icestorm",
        0xDA33D83D: "ARM Blizzard Avalanche",
        0x8765EDEA: "ARM Everest Sawtooth",
        0xFA33415E: "ARM Ibiza",
        0x72015832: "ARM Palma",
        0x2876F5B5: "ARM Coll",
        0x5F4DEA93: "ARM Lobos",
        0x6F5129AC: "ARM Donan",
        0x75D4ACB9: "ARM Tahiti",
        0x204526D0: "ARM Tupai",
        0x1D5A87E8: "ARM Hidra",
        0xAB345F09: "ARM Thera",
        0x01D7A72B: "ARM Tilos",
    }

    return families[input] if input in families else families[0]


@dataclass
class CoreInfo:
    cpu: str = ""
    cpu_type: str = ""
    percent_idle: float = 0.0
    percent_nice: float = 0.0
    percent_sys: float = 0.0
    percent_user: float = 0.0
    timestamp: str | None = None


@dataclass
class CpuConsumer:
    Command: str = ""
    CpuUsage: float = 0.0
    Pid: int = 0
    User: str = ""


@dataclass
class CpuFreq:
    current: float = 0.0
    min: float = 0.0
    max: float = 0.0


@dataclass
class CpuStatsSnapshot:
    time: float = 0.0
    ctx_switches: int = 0
    interrupts: int = 0
    soft_interrupts: int = 0
    syscalls: int = 0


@dataclass
class CpuStatsRate:
    context_switches: float = 0.0
    interrupts: float = 0.0
    soft_interrupts: float = 0.0
    syscalls: float = 0.0


@dataclass
class Results:
    success: bool = False
    cores_logical: int | None = 0
    cores_physical: int | None = 0
    cpu_load_combined: CoreInfo = field(default_factory=CoreInfo)
    cpu_load_individual: list[CoreInfo] = field(default_factory=list)
    error: str | None = None
    model: str | None = None
    stats: CpuStatsRate = field(default_factory=CpuStatsRate)
