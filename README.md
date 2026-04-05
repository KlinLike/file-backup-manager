# File Backup Manager

一个简单的文件备份工具，支持配置多个源目录，一键备份到移动硬盘。基于 Python + NiceGUI 的本地 Web 界面。

## 功能

- **目录和文件备份**：支持添加目录、单个文件、甚至整个盘符（如 `B:\`）
- **目标硬盘选择**：自动检测可用磁盘（排除 C:），显示卷标和剩余空间
- **一键全量备份**：每次备份创建带时间戳的独立目录，不会覆盖历史
- **实时进度**：按字节数追踪进度，显示当前复制的文件
- **错误处理**：USB 断开等异常时弹出对话框，支持重试 / 跳过 / 取消
- **文件变动检测**：备份期间文件被修改时自动记录日志警告
- **取消备份**：随时中止，已复制的文件保留
- **备份历史**：记录每次备份的时间、文件数、大小、耗时
- **运行日志**：自动生成 log 文件，保留最近 3 次，方便排查问题

## 快速开始

### 环境要求

- Windows 10+
- Python 3.10+
- （推荐）conda 环境管理

### 安装

```bash
# 克隆仓库
git clone https://github.com/your-username/file-backup-manager.git
cd file-backup-manager

# 方式一：使用 conda（推荐）
conda create -n file-backup-manager python=3.11 -y
conda run -n file-backup-manager pip install -r requirements.txt

# 方式二：使用 pip
pip install -r requirements.txt
```

### 启动

**方式一**：双击 `run.bat`（自动读取 conda 环境配置）

**方式二**：命令行启动

```bash
# conda 环境
conda run -n file-backup-manager python main.py

# 或直接
python main.py
```

启动后浏览器会自动打开 `http://localhost:8080`。

## 配置说明

首次运行后会在项目目录下生成 `config.json`，可以手动编辑或通过界面操作：

```json
{
  "target_drive": "F:",
  "backup_folder_name": "file-backup-manager",
  "port": 8080,
  "conda_env": "file-backup-manager",
  "source_directories": [
    {
      "path": "E:\\MyFiles",
      "enabled": true,
      "alias": "我的文件"
    }
  ],
  "skip_patterns": [
    "*.tmp", "*.log", "__pycache__", ".git", "node_modules"
  ]
}
```

| 字段 | 说明 | 默认值 |
|------|------|--------|
| `target_drive` | 上次使用的目标盘符（自动记忆） | `""` |
| `backup_folder_name` | 目标硬盘上的备份根目录名 | `"file-backup-manager"` |
| `port` | Web 界面端口 | `8080` |
| `conda_env` | conda 环境名，为空则用当前 Python | `""` |
| `source_directories` | 要备份的目录和文件列表 | `[]` |
| `skip_patterns` | 跳过的文件/目录名模式（fnmatch） | 常见临时文件 |

## 备份目录结构

```
F:\file-backup-manager\
├── 2026-04-05_22-30\           # 按时间戳分目录
│   ├── MyFiles\                # 目录 E:\MyFiles
│   │   ├── doc.pdf
│   │   └── ...
│   ├── B\                      # 盘符根目录 B:\
│   │   └── ...
│   └── Work\                   # 单文件 D:\Work\report.pdf
│       └── report.pdf
├── 2026-03-05_10-00\
└── ...
```

> **备份期间文件变动**：采用「先扫描，再复制」模型。被删除的文件会触发错误对话框；被修改的文件会复制当时的内容并在日志中记录警告；扫描后新增的文件不会被包含。

## 项目结构

```
file-backup-manager/
├── main.py              # 程序入口 + NiceGUI 界面
├── backup_engine.py     # 备份引擎（扫描、复制、进度、错误回调）
├── config_manager.py    # 配置文件 + 备份历史读写
├── disk_utils.py        # 磁盘检测（盘符、卷标、空间）
├── log_utils.py         # 日志初始化（按次保留）
├── requirements.txt     # Python 依赖
├── run.bat              # Windows 一键启动脚本
└── README.md
```

## 技术栈

| 技术 | 用途 |
|------|------|
| [NiceGUI](https://nicegui.io/) | Web UI 框架 |
| [psutil](https://github.com/giampaolo/psutil) | 磁盘检测 |
| shutil / os | 文件复制 |
| asyncio | UI 异步更新 |

## License

MIT
