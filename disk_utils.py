import logging
import os
import psutil
from typing import NamedTuple

logger = logging.getLogger("backup.disk")


class DriveInfo(NamedTuple):
    letter: str          # e.g. "F:"
    label: str           # 卷标
    total_gb: float
    free_gb: float
    fs_type: str         # NTFS / exFAT / ...


def get_available_drives() -> list[DriveInfo]:
    """获取所有可用盘符信息（排除系统盘 C:）。"""
    drives: list[DriveInfo] = []
    for part in psutil.disk_partitions(all=False):
        letter = part.mountpoint.rstrip("\\")
        if letter.upper() == "C:":
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except (PermissionError, OSError):
            continue
        label = _get_volume_label(part.mountpoint)
        drives.append(DriveInfo(
            letter=letter,
            label=label,
            total_gb=round(usage.total / (1024 ** 3), 1),
            free_gb=round(usage.free / (1024 ** 3), 1),
            fs_type=part.fstype,
        ))
    logger.debug("检测到 %d 个可用磁盘: %s", len(drives), [d.letter for d in drives])
    return drives


def _get_volume_label(mount: str) -> str:
    """通过 Windows API 获取卷标。"""
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        buf = ctypes.create_unicode_buffer(1024)
        kernel32.GetVolumeInformationW(
            ctypes.c_wchar_p(mount), buf, 1024,
            None, None, None, None, 0,
        )
        return buf.value or ""
    except Exception:
        return ""


def format_drive_option(d: DriveInfo) -> str:
    """格式化盘符显示文本，用于下拉列表。"""
    label_part = f" [{d.label}]" if d.label else ""
    return f"{d.letter}{label_part}  ({d.free_gb} GB 可用 / {d.total_gb} GB)"


def get_free_space_bytes(drive_letter: str) -> int:
    """获取指定盘符的剩余空间（字节）。"""
    try:
        usage = psutil.disk_usage(drive_letter + "\\")
        return usage.free
    except (PermissionError, OSError):
        return 0


def validate_directory(path: str) -> tuple[bool, str]:
    """验证目录是否存在且可读。返回 (是否有效, 错误信息)。"""
    if not path or not path.strip():
        return False, "路径不能为空"
    normalized = os.path.normpath(path.strip())
    if not os.path.exists(normalized):
        return False, f"路径不存在: {normalized}"
    if not os.path.isdir(normalized):
        return False, f"不是目录: {normalized}"
    return True, ""


def validate_path(path: str) -> tuple[bool, str]:
    """验证路径（文件或目录）是否存在。返回 (是否有效, 错误信息)。"""
    if not path or not path.strip():
        return False, "路径不能为空"
    normalized = os.path.normpath(path.strip())
    if not os.path.exists(normalized):
        return False, f"路径不存在: {normalized}"
    return True, ""
