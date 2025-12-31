from dataclasses import dataclass, field


@dataclass
class PhysicalDrive:
    device_name: str = ""
    is_internal_disk: str | bool = ""
    media_name: str = ""
    medium_type: str = ""
    partition_map_type: str = ""
    protocol: str = ""
    smart_status: str = ""


@dataclass
class SPStorageDataTypeItem:
    _name: str = ""
    bsd_name: str = ""
    file_system: str = ""
    free_space_in_bytes: int = 0
    ignore_ownership: str | bool = ""
    mount_point: str = ""
    physical_drive: PhysicalDrive = field(default_factory=PhysicalDrive)
    size_in_bytes: int = 0
    volume_uuid: str = ""
    writable: str | bool = ""


@dataclass
class SPStorageDataType:
    SPStorageDataType: list[SPStorageDataTypeItem] = field(default_factory=list)
