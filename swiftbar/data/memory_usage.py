from dataclasses import dataclass


@dataclass
class VmStat:
    anonymous_pages: int = 0
    compressions: int = 0
    decompressions: int = 0
    file_backed_pages: int = 0
    pageins: int = 0
    pageouts: int = 0
    pages_active: int = 0
    pages_copy_on_write: int = 0
    pages_free: int = 0
    pages_inactive: int = 0
    pages_occupied_by_compressor: int = 0
    pages_purgeable: int = 0
    pages_purged: int = 0
    pages_reactivated: int = 0
    pages_speculative: int = 0
    pages_stored_in_compressor: int = 0
    pages_throttled: int = 0
    pages_wired_down: int = 0
    pages_zero_filled: int = 0
    swapins: int = 0
    swapouts: int = 0
    translation_faults: int = 0


@dataclass
class SystemMemory:
    active: int = 0
    available: int = 0
    compressed_occupied: int = 0
    compressed_stored: int = 0
    free: int = 0
    inactive: int = 0
    pct_free: float = 0.0
    pct_total: float = 100.0
    pct_used: float = 0.0
    speculative: int = 0
    total: int = 0
    used: int = 0
    wired: int = 0


@dataclass
class MemoryConsumer:
    Command: str = ""
    Bytes: int = 0
    Pid: int = 0
    User: str = ""
