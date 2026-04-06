import fnmatch
import logging
import os
import shutil
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, Literal, Optional

logger = logging.getLogger("backup.engine")


def _win_long_path(path: str) -> str:
    """Windows: 使用 \\\\?\\ 扩展路径以突破 MAX_PATH（约 260 字符）限制。"""
    if os.name != "nt" or not path:
        return path
    p = path
    if p.startswith("\\\\?\\"):
        return p
    try:
        ap = os.path.abspath(p)
    except (OSError, ValueError):
        ap = os.path.normpath(p)
    if ap.startswith("\\\\?\\"):
        return ap
    if len(ap) < 248:
        return ap
    if ap.startswith("\\\\"):
        return "\\\\?\\UNC\\" + ap[2:]
    return "\\\\?\\" + ap


CHUNK_SIZE = 4 * 1024 * 1024  # 4 MB
LARGE_FILE_THRESHOLD = 64 * 1024 * 1024  # 64 MB — 超过此值按 chunk 复制以提供细粒度进度

ErrorAction = Literal["retry", "skip", "cancel"]
ProgressCallback = Callable[["BackupProgress"], None]
ErrorCallback = Callable[[str, str], ErrorAction]


@dataclass
class BackupProgress:
    total_bytes: int = 0
    copied_bytes: int = 0
    total_files: int = 0
    copied_files: int = 0
    current_file: str = ""
    errors: list[str] = field(default_factory=list)
    cancelled: bool = False
    paused: bool = False
    finished: bool = False
    start_time: float = 0.0


def _source_folder_name(src_root: str) -> str:
    """为源目录生成备份中的文件夹名。

    普通目录取目录名（如 E:\\MyFiles -> MyFiles），
    盘符根目录取盘符字母（如 B:\\ -> B）。
    """
    normalized = os.path.normpath(src_root)
    basename = os.path.basename(normalized)
    if basename:
        return basename
    drive = os.path.splitdrive(normalized)[0]
    return drive.rstrip(":")


def scan_directories(
    directories: list[dict],
    skip_patterns: list[str],
) -> tuple[list[tuple[str, str, int]], int]:
    """
    扫描所有启用的源目录，返回 (文件列表, 总字节数)。
    文件列表元素: (源文件绝对路径, 相对于源目录根的路径, 文件大小)
    """
    files: list[tuple[str, str, int]] = []
    total_bytes = 0

    for d in directories:
        if not d.get("enabled", True):
            continue
        src_root = d["path"]

        if os.path.isfile(src_root):
            try:
                size = os.path.getsize(_win_long_path(src_root))
            except OSError:
                continue
            parent = os.path.dirname(src_root)
            folder_name = _source_folder_name(parent)
            rel = os.path.join(folder_name, os.path.basename(src_root))
            files.append((src_root, rel, size))
            total_bytes += size
            continue

        if not os.path.isdir(src_root):
            continue
        folder_name = _source_folder_name(src_root)
        for dirpath, dirnames, filenames in os.walk(src_root):
            dirnames[:] = [
                dn for dn in dirnames
                if not _match_patterns(dn, skip_patterns)
            ]
            for fn in filenames:
                if _match_patterns(fn, skip_patterns):
                    continue
                full_path = os.path.join(dirpath, fn)
                try:
                    size = os.path.getsize(_win_long_path(full_path))
                except OSError:
                    continue
                rel = os.path.join(folder_name, os.path.relpath(full_path, src_root))
                files.append((full_path, rel, size))
                total_bytes += size

    return files, total_bytes


def _match_patterns(name: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def _remove_partial(path: str) -> None:
    """清理复制中断产生的不完整文件。"""
    try:
        lp = _win_long_path(path)
        if os.path.exists(lp):
            os.remove(lp)
    except OSError:
        pass


def _wait_if_paused(progress: BackupProgress) -> None:
    """如果处于暂停状态，阻塞等待直到恢复或取消。"""
    while progress.paused and not progress.cancelled:
        time.sleep(0.2)


def _copy_file_with_progress(
    src: str,
    dst: str,
    progress: BackupProgress,
    callback: Optional[ProgressCallback],
) -> None:
    """复制单个文件，大文件按 chunk 复制并更新进度。"""
    src_lp = _win_long_path(src)
    dst_lp = _win_long_path(dst)
    dst_dir = os.path.dirname(dst_lp)
    os.makedirs(dst_dir, exist_ok=True)

    file_size = os.path.getsize(src_lp)

    if file_size <= LARGE_FILE_THRESHOLD:
        shutil.copy2(src_lp, dst_lp)
        progress.copied_bytes += file_size
    else:
        with open(src_lp, "rb") as fsrc, open(dst_lp, "wb") as fdst:
            while True:
                _wait_if_paused(progress)
                if progress.cancelled:
                    return
                chunk = fsrc.read(CHUNK_SIZE)
                if not chunk:
                    break
                fdst.write(chunk)
                progress.copied_bytes += len(chunk)
                if callback:
                    callback(progress)
        shutil.copystat(src_lp, dst_lp)


def run_backup(
    directories: list[dict],
    target_drive: str,
    backup_folder_name: str,
    skip_patterns: list[str],
    callback: Optional[ProgressCallback] = None,
    error_callback: Optional[ErrorCallback] = None,
) -> BackupProgress:
    """
    执行完整备份流程。

    error_callback(file_path, error_msg) 在复制出错时被调用，
    返回 "retry" / "skip" / "cancel"。
    若未提供则默认 skip（记录错误并继续）。
    """
    progress = BackupProgress()
    progress.start_time = time.time()

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
    backup_root = os.path.join(target_drive + "\\", backup_folder_name, timestamp)
    logger.info("备份开始 -> %s", backup_root)
    logger.info("源目录: %s", [d["path"] for d in directories if d.get("enabled", True)])

    if callback:
        progress.current_file = "正在扫描文件..."
        callback(progress)

    files, total_bytes = scan_directories(directories, skip_patterns)
    progress.total_bytes = total_bytes
    progress.total_files = len(files)
    logger.info("扫描完成: %d 个文件, 总计 %.1f MB", len(files), total_bytes / (1024 * 1024))

    if callback:
        progress.current_file = f"共 {len(files)} 个文件，准备开始复制..."
        callback(progress)

    for src_path, rel_path, file_size in files:
        _wait_if_paused(progress)
        if progress.cancelled:
            break

        progress.current_file = rel_path
        dst_path = os.path.join(backup_root, rel_path)
        bytes_before = progress.copied_bytes

        while True:
            try:
                _copy_file_with_progress(src_path, dst_path, progress, callback)
                progress.copied_files += 1

                try:
                    actual_dst_size = os.path.getsize(_win_long_path(dst_path))
                    if actual_dst_size != file_size:
                        logger.warning(
                            "文件大小不一致（可能在备份期间被修改）: %s "
                            "(扫描时 %d bytes, 实际复制 %d bytes)",
                            rel_path, file_size, actual_dst_size,
                        )
                        progress.copied_bytes = bytes_before + actual_dst_size
                except OSError:
                    pass

                logger.debug("复制成功: %s (%d bytes)", rel_path, file_size)
                break
            except OSError as e:
                logger.warning("复制失败: %s -> %s", rel_path, e)
                progress.copied_bytes = bytes_before
                _remove_partial(dst_path)

                if error_callback:
                    action = error_callback(rel_path, str(e))
                    logger.info("用户选择: %s (文件: %s)", action, rel_path)
                    if action == "retry":
                        continue
                    elif action == "cancel":
                        progress.cancelled = True
                        break
                    else:  # skip
                        progress.errors.append(f"{rel_path}: {e}")
                        progress.copied_bytes += file_size
                        break
                else:
                    progress.errors.append(f"{rel_path}: {e}")
                    progress.copied_bytes += file_size
                    break

        if progress.cancelled:
            break

        if callback:
            callback(progress)

    progress.finished = True
    progress.current_file = ""
    if callback:
        callback(progress)

    elapsed = time.time() - progress.start_time
    if progress.cancelled:
        logger.info("备份被取消: 已复制 %d/%d 文件, 耗时 %.1f 秒", progress.copied_files, progress.total_files, elapsed)
    else:
        logger.info("备份完成: %d 文件, %.1f MB, 耗时 %.1f 秒, %d 个错误",
                     progress.copied_files, progress.copied_bytes / (1024 * 1024), elapsed, len(progress.errors))
    if progress.errors:
        logger.warning("错误列表:\n  %s", "\n  ".join(progress.errors))

    return progress
