import asyncio
import logging
import os
import sys
import time
from datetime import datetime

from nicegui import context, run, ui

import backup_engine
import config_manager
import disk_utils
from log_utils import setup_logging

setup_logging()
logger = logging.getLogger("backup.ui")

config = config_manager.load_config()
logger.info("应用启动，端口: %s", config.get("port", 8080))


@ui.page("/")
def index():
    client = context.client

    state = {
        "cancel_requested": False,
        "progress": None,
    }

    ui.dark_mode(False)

    with ui.column().classes("w-full max-w-3xl mx-auto p-6 gap-4"):
        ui.label("文件备份工具").classes("text-2xl font-bold")

        # ── 环境信息 ──
        conda_env = config.get("conda_env", "")
        env_text = f"conda: {conda_env}" if conda_env else "system"
        py_ver = f"Python {sys.version.split()[0]}"
        with ui.row().classes("w-full items-center gap-4 text-xs text-gray-500"):
            ui.icon("info_outline").classes("text-sm")
            ui.label(f"{py_ver}  |  {env_text}  |  {sys.executable}")

        # ── 保存位置（备份到哪） ──
        with ui.card().classes("w-full"):
            ui.label("保存位置").classes("text-lg font-semibold")
            target_path_label = ui.label("").classes("text-xs text-gray-500 -mt-1")
            with ui.row().classes("w-full items-center gap-4"):
                drive_select = ui.select(
                    options={}, label="选择目标硬盘",
                    on_change=lambda: update_target_path(),
                ).classes("flex-grow")
                ui.button("刷新", icon="refresh", on_click=lambda: refresh_drives())

        # ── 要备份的目录和文件（从哪备份） ──
        with ui.card().classes("w-full"):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("要备份的目录和文件").classes("text-lg font-semibold")
                with ui.row().classes("gap-2"):
                    ui.button("添加目录", icon="folder", on_click=lambda: show_add_dialog())
                    ui.button("添加文件", icon="insert_drive_file", on_click=lambda: show_add_file_dialog())
            ui.label("以下内容将被完整复制到目标硬盘").classes("text-xs text-gray-500 -mt-1")
            dir_container = ui.column().classes("w-full gap-2")

        # ── 操作按钮 ──
        with ui.row().classes("w-full gap-4"):
            start_btn = ui.button("开始备份", icon="backup").props("color=primary size=lg")
            pause_btn = ui.button("暂停", icon="pause").props("color=warning size=lg outline")
            pause_btn.set_visibility(False)
            cancel_btn = ui.button("取消备份", icon="cancel").props(
                "color=negative size=lg outline",
            )
            cancel_btn.set_visibility(False)

        # ── 进度区域 ──
        with ui.card().classes("w-full"):
            ui.label("备份进度").classes("text-lg font-semibold")
            progress_bar = ui.linear_progress(value=0, show_value=False).classes("w-full")
            status_label = ui.label("就绪").classes("text-sm text-gray-600")

        # ── 日志区域 ──
        with ui.card().classes("w-full"):
            ui.label("运行日志").classes("text-lg font-semibold")
            log_area = ui.log(max_lines=200).classes("w-full h-48")

        # ── 备份历史 ──
        with ui.card().classes("w-full"):
            ui.label("备份历史").classes("text-lg font-semibold")
            history_container = ui.column().classes("w-full gap-1")

    # ────────────────── 目标路径预览 ──────────────────

    def update_target_path():
        drive = drive_select.value
        if drive:
            folder = config.get("backup_folder_name", "file-backup-manager")
            ts = datetime.now().strftime("%Y-%m-%d_%H-%M")
            target_path_label.text = f"备份将保存到：{drive}\\{folder}\\{ts}\\"
        else:
            target_path_label.text = "请选择目标硬盘"

    # ────────────────── 盘符 ──────────────────

    def refresh_drives():
        drives = disk_utils.get_available_drives()
        options = {d.letter: disk_utils.format_drive_option(d) for d in drives}
        drive_select.options = options
        drive_select.update()

        preferred = config.get("target_drive", "")
        if preferred in options:
            drive_select.value = preferred
        elif options:
            drive_select.value = next(iter(options))
        update_target_path()

    # ────────────────── 目录列表 ──────────────────

    def refresh_dir_list():
        dir_container.clear()
        dirs = config.get("source_directories", [])

        if not dirs:
            with dir_container:
                ui.label('暂无内容，请点击「添加目录」或「添加文件」').classes("text-gray-500 italic")
            return

        for d in dirs:
            path = d["path"]
            enabled = d.get("enabled", True)
            alias = d.get("alias", "")
            is_file = os.path.isfile(path)

            with dir_container:
                with ui.row().classes("w-full items-center gap-2"):
                    ui.checkbox(
                        text="",
                        value=enabled,
                        on_change=lambda e, p=path: _on_toggle(p, e.value),
                    )
                    icon_name = "insert_drive_file" if is_file else "folder"
                    ui.icon(icon_name).classes("text-lg text-gray-500")
                    label_text = f"{alias} — {path}" if alias else path
                    ui.label(label_text).classes(
                        "flex-grow" + ("" if enabled else " text-gray-400 line-through"),
                    )
                    ui.button(
                        icon="delete",
                        on_click=lambda _, p=path: _on_remove(p),
                    ).props("flat dense color=negative")

    def _on_toggle(path: str, enabled: bool):
        config_manager.toggle_directory(config, path, enabled)
        refresh_dir_list()

    def _on_remove(path: str):
        config_manager.remove_directory(config, path)
        refresh_dir_list()

    # ────────────────── 添加目录弹窗 ──────────────────

    def show_add_dialog():
        with ui.dialog() as dialog, ui.card().classes("w-96"):
            ui.label("添加要备份的目录").classes("text-lg font-semibold")
            path_input = ui.input(
                label="目录路径", placeholder=r"例如 E:\MyFiles",
            ).classes("w-full")
            alias_input = ui.input(
                label="别名（可选）", placeholder="例如 我的文件",
            ).classes("w-full")
            error_label = ui.label("").classes("text-red-500 text-sm")

            def on_confirm():
                valid, msg = disk_utils.validate_directory(path_input.value)
                if not valid:
                    error_label.text = msg
                    return
                added = config_manager.add_directory(config, path_input.value, alias_input.value)
                if not added:
                    error_label.text = "该目录已存在"
                    return
                dialog.close()
                refresh_dir_list()

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("取消", on_click=dialog.close).props("flat")
                ui.button("确定", on_click=on_confirm).props("color=primary")
        dialog.open()

    # ────────────────── 添加文件弹窗 ──────────────────

    def show_add_file_dialog():
        with ui.dialog() as dialog, ui.card().classes("w-96"):
            ui.label("添加要备份的文件").classes("text-lg font-semibold")
            path_input = ui.input(
                label="文件路径", placeholder=r"例如 E:\important.docx",
            ).classes("w-full")
            alias_input = ui.input(
                label="别名（可选）", placeholder="例如 重要文档",
            ).classes("w-full")
            error_label = ui.label("").classes("text-red-500 text-sm")

            def on_confirm():
                valid, msg = disk_utils.validate_path(path_input.value)
                if not valid:
                    error_label.text = msg
                    return
                if os.path.isdir(path_input.value.strip()):
                    error_label.text = "这是一个目录，请使用「添加目录」"
                    return
                added = config_manager.add_directory(config, path_input.value, alias_input.value)
                if not added:
                    error_label.text = "该文件已存在"
                    return
                dialog.close()
                refresh_dir_list()

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("取消", on_click=dialog.close).props("flat")
                ui.button("确定", on_click=on_confirm).props("color=primary")
        dialog.open()

    # ────────────────── 错误对话框（USB 断开等） ──────────────────

    async def _show_error_dialog(file_path: str, error_msg: str) -> str:
        """弹出错误对话框，返回用户选择: retry / skip / cancel。"""
        result_future: asyncio.Future[str] = asyncio.get_event_loop().create_future()

        def _resolve(action: str):
            if not result_future.done():
                result_future.set_result(action)
                dialog.close()

        with client:
            with ui.dialog() as dialog:
                dialog.props("persistent")
                with ui.card().classes("w-[480px]"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("error", color="red").classes("text-3xl")
                        ui.label("复制出错").classes("text-lg font-semibold text-red-600")
                    ui.separator()
                    ui.label(f"文件：{file_path}").classes("text-sm break-all")
                    ui.label(f"错误：{error_msg}").classes("text-sm text-red-500 break-all")
                    ui.label(
                        "可能原因：USB 连接断开、目标硬盘空间不足、文件被占用等。"
                        "请检查后选择操作："
                    ).classes("text-sm text-gray-600 mt-2")
                    ui.separator()
                    with ui.row().classes("w-full justify-end gap-2"):
                        ui.button("重试", icon="refresh",
                                  on_click=lambda: _resolve("retry")).props("color=primary")
                        ui.button("跳过此文件", icon="skip_next",
                                  on_click=lambda: _resolve("skip")).props("color=warning outline")
                        ui.button("取消备份", icon="cancel",
                                  on_click=lambda: _resolve("cancel")).props("color=negative outline")
            dialog.open()
        return await result_future

    # ────────────────── 备份执行 ──────────────────

    async def on_start_backup():
        target_drive = drive_select.value
        if not target_drive:
            ui.notify("请先选择目标硬盘", type="warning")
            return

        enabled_dirs = [d for d in config["source_directories"] if d.get("enabled", True)]
        if not enabled_dirs:
            ui.notify("没有启用的备份目录", type="warning")
            return

        free_bytes = disk_utils.get_free_space_bytes(target_drive)
        if free_bytes == 0:
            ui.notify("无法读取目标硬盘空间，请检查硬盘是否连接", type="negative")
            return

        config["target_drive"] = target_drive
        config_manager.save_config(config)
        logger.info("开始备份: 目标盘 %s, 启用目录 %d 个", target_drive, len(enabled_dirs))

        state["cancel_requested"] = False
        state["progress"] = None
        start_btn.disable()
        pause_btn.set_visibility(True)
        pause_btn.text = "暂停"
        pause_btn._props["icon"] = "pause"
        pause_btn.update()
        cancel_btn.set_visibility(True)
        progress_bar.value = 0
        status_label.text = "正在扫描文件..."
        log_area.clear()
        log_area.push("开始备份...")

        loop = asyncio.get_event_loop()

        def progress_callback(p: backup_engine.BackupProgress):
            state["progress"] = p
            if state["cancel_requested"]:
                p.cancelled = True

        def error_callback(file_path: str, error_msg: str) -> str:
            """从备份线程调用，跨线程调度 UI 对话框并阻塞等待结果。"""
            logger.error("复制出错，等待用户操作: %s -> %s", file_path, error_msg)
            future = asyncio.run_coroutine_threadsafe(
                _show_error_dialog(file_path, error_msg),
                loop,
            )
            return future.result()

        def do_backup():
            return backup_engine.run_backup(
                directories=enabled_dirs,
                target_drive=target_drive,
                backup_folder_name=config.get("backup_folder_name", "Backup"),
                skip_patterns=config.get("skip_patterns", []),
                callback=progress_callback,
                error_callback=error_callback,
            )

        poll_task = asyncio.create_task(poll_progress())
        try:
            result = await run.io_bound(do_backup)
        finally:
            state["progress"] = None
            poll_task.cancel()

        duration = time.time() - result.start_time
        progress_bar.value = 1.0

        if result.cancelled:
            status_label.text = "备份已取消"
            log_area.push("⚠ 备份被用户取消")
            logger.info("备份已取消")
            ui.notify("备份已取消", type="warning")
        else:
            summary = (
                f"备份完成！{result.copied_files} 个文件，"
                f"{format_size(result.copied_bytes)}，"
                f"耗时 {format_duration(duration)}"
            )
            status_label.text = summary
            log_area.push(f"✓ {summary}")
            logger.info(summary)
            if result.errors:
                log_area.push(f"⚠ {len(result.errors)} 个错误：")
                for err in result.errors[:20]:
                    log_area.push(f"  - {err}")
            ui.notify("备份完成！", type="positive")

        config_manager.add_history_entry(
            target_drive=target_drive,
            target_folder=os.path.join(
                target_drive + "\\", config.get("backup_folder_name", "Backup"),
            ),
            files_count=result.copied_files,
            total_size_bytes=result.copied_bytes,
            duration_seconds=duration,
            errors=result.errors[:50] if result.errors else [],
        )

        start_btn.enable()
        pause_btn.set_visibility(False)
        cancel_btn.set_visibility(False)
        refresh_history()

    async def poll_progress():
        last_file = ""
        try:
            while True:
                await asyncio.sleep(0.3)
                p = state["progress"]
                if p is None or p.finished:
                    break
                if p.total_bytes > 0:
                    progress_bar.value = p.copied_bytes / p.total_bytes
                pct = int(progress_bar.value * 100)
                paused_tag = " [已暂停]" if p.paused else ""
                status_label.text = (
                    f"{pct}%  ({p.copied_files}/{p.total_files} 文件)  "
                    f"{p.current_file}{paused_tag}"
                )
                if p.current_file and p.current_file != last_file:
                    log_area.push(p.current_file)
                    last_file = p.current_file
        except asyncio.CancelledError:
            pass

    def on_pause():
        p = state["progress"]
        if not p or p.finished:
            return
        p.paused = not p.paused
        if p.paused:
            pause_btn.text = "继续"
            pause_btn._props["icon"] = "play_arrow"
            logger.info("备份已暂停")
            log_area.push("⏸ 备份已暂停")
        else:
            pause_btn.text = "暂停"
            pause_btn._props["icon"] = "pause"
            logger.info("备份已恢复")
            log_area.push("▶ 备份已恢复")
        pause_btn.update()

    def on_cancel():
        state["cancel_requested"] = True
        p = state["progress"]
        if p and not p.finished:
            p.paused = False
            p.cancelled = True

    start_btn.on_click(on_start_backup)
    pause_btn.on_click(on_pause)
    cancel_btn.on_click(on_cancel)

    # ────────────────── 备份历史 ──────────────────

    def refresh_history():
        history_container.clear()
        history = config_manager.load_history()

        if not history:
            with history_container:
                ui.label("暂无备份记录").classes("text-gray-500 italic")
            return

        for entry in reversed(history[-10:]):
            with history_container:
                ts = entry.get("timestamp", "")
                files = entry.get("files_count", 0)
                size_mb = entry.get("total_size_mb", 0)
                dur = entry.get("duration_seconds", 0)
                errors = entry.get("errors", [])
                err_text = f"  ⚠ {len(errors)} 个错误" if errors else ""
                ui.label(
                    f"• {ts}  |  {files} 文件  |  "
                    f"{format_size(size_mb * 1024 * 1024)}  |  "
                    f"耗时 {format_duration(dur)}{err_text}"
                ).classes("text-sm")

    # ────────────────── 初始化 ──────────────────

    refresh_drives()
    refresh_dir_list()
    refresh_history()


# ────────────────────── 工具函数 ──────────────────────


def format_size(bytes_val: float) -> str:
    if bytes_val < 1024:
        return f"{bytes_val:.0f} B"
    if bytes_val < 1024 ** 2:
        return f"{bytes_val / 1024:.1f} KB"
    if bytes_val < 1024 ** 3:
        return f"{bytes_val / 1024 ** 2:.1f} MB"
    return f"{bytes_val / 1024 ** 3:.2f} GB"


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f} 秒"
    if seconds < 3600:
        return f"{seconds / 60:.1f} 分钟"
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    return f"{h} 小时 {m} 分钟"


# ────────────────────── 启动 ──────────────────────

ui.run(
    title="文件备份工具",
    port=config.get("port", 8080),
    reload=False,
    native=False,
)
