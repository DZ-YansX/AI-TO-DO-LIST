"""
file_handler.py — 文件读写工具
负责读取和写入 JSON 文件（课表、任务等）
"""
import json
import os


def load_json(path: str) -> list | dict:
    """读取 JSON 文件并返回 Python 对象"""
    if not os.path.exists(path):
        raise FileNotFoundError(f"文件不存在: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data: list | dict, indent: int = 2) -> None:
    """将 Python 对象写入 JSON 文件"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)
