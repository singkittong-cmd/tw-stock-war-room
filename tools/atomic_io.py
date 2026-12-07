# -*- coding: utf-8 -*-
"""🧱 原子寫檔：母目錄必建、每次用獨立暫存檔名（多連線／多執行緒同時寫同一檔也不互踩），失敗時清掉殘留暫存檔。

Streamlit Cloud 多個連線同時啟動時，若暫存檔名固定（xxx.json.tmp），A 先 os.replace 把暫存檔搬走，
B 再 os.replace 就會 FileNotFoundError。這裡改用 tempfile 的唯一檔名。
"""
import json
import os
import tempfile
import time


def write_bytes_atomic(path, data, prefix=None, retries=10):
    path = os.path.abspath(os.fspath(path))
    parent = os.path.dirname(path)
    os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=parent, prefix=prefix or f".tmp_{os.path.basename(path)}_", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        for i in range(retries):  # Windows：其他程式正在讀檔時 replace 可能短暫 PermissionError
            try:
                os.replace(tmp, path)
                tmp = None
                return path
            except PermissionError:
                if i == retries - 1:
                    raise
                time.sleep(0.1 * (i + 1))
    finally:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def write_text_atomic(path, text, prefix=None):
    return write_bytes_atomic(path, text.encode("utf-8"), prefix=prefix)


def write_json_atomic(path, data, prefix=None, default=None, indent=2):
    return write_text_atomic(path, json.dumps(data, ensure_ascii=False, indent=indent, default=default), prefix=prefix)
