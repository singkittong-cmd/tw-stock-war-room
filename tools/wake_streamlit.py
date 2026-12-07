# -*- coding: utf-8 -*-
"""☀️ 用真實無頭瀏覽器喚醒 Streamlit Cloud（建立 WebSocket 連線，純 HTTP GET 喚不醒休眠中的 App）。

用法：
    C:/Users/singk/anaconda3/python.exe tools/wake_streamlit.py
    （GitHub Actions：pip install playwright && python -m playwright install chromium --with-deps）

流程：
1. Chromium headless 開啟 STREAMLIT_APP_URL（未設定時用預設網址），等 10 秒讓前端 JS 與後端建立 WebSocket。
2. 頁面（含 iframe）出現休眠喚醒按鈕（文字含 get this app back up／Wake up）→ 自動點擊，再等 30 秒；
   若仍顯示「Your app is in the oven」等開機畫面，每 5 秒再檢查，最多再等 150 秒，主畫面出現後停留 15 秒。
3. 印出結果。任何錯誤都只印警告、以 0 結束，不讓排程工作流失敗。
"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import os
import re
import time

DEFAULT_URL = "https://tw-stock-war-room-secuf6szrdnk93wbe5fcvn.streamlit.app/"
LOAD_WAIT_SEC = 10
AFTER_WAKE_WAIT_SEC = 30
MAX_BOOT_WAIT_SEC = 150   # 冷開機（in the oven）通常 1–3 分鐘
STAY_SEC = 15
WAKE_TEXT = re.compile(r"get this app back up|wake\s*up", re.I)
BOOT_TEXT = re.compile(r"in the oven|is booting|spinning up", re.I)
USER_AGENT = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0 Safari/537.36 tw-market-wake")


def _find_wake_button(page):
    for frame in page.frames:  # 喚醒頁與 App 本體可能在 iframe 內
        try:
            btn = frame.get_by_role("button", name=WAKE_TEXT)
            if btn.count() and btn.first.is_visible():
                return btn.first
        except Exception:
            continue
    return None


def _app_loaded(page):
    for frame in page.frames:
        try:
            if frame.locator('[data-testid="stApp"], [data-testid="stAppViewContainer"]').count():
                return True
        except Exception:
            continue
    return False


def _booting(page):
    for frame in page.frames:
        try:
            if frame.get_by_text(BOOT_TEXT).count():
                return True
        except Exception:
            continue
    return False


def wake(url=None):
    url = (url or os.getenv("STREAMLIT_APP_URL") or DEFAULT_URL).strip()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("⚠️ 未安裝 playwright：pip install playwright && python -m playwright install chromium --with-deps")
        return {"ok": False, "reason": "no playwright"}
    started = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(user_agent=USER_AGENT)
            page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_timeout(LOAD_WAIT_SEC * 1000)  # 讓前端與後端建立 WebSocket
            clicked = False
            btn = _find_wake_button(page)
            if btn is not None:
                print("😴 偵測到休眠頁，點擊喚醒按鈕…")
                btn.click(timeout=15_000)
                clicked = True
                page.wait_for_timeout(AFTER_WAKE_WAIT_SEC * 1000)
            # 「Your app is in the oven」＝容器還在開機：每 5 秒檢查一次，最多再等 MAX_BOOT_WAIT_SEC 秒
            deadline = time.time() + MAX_BOOT_WAIT_SEC
            while time.time() < deadline:
                if _app_loaded(page) and not _booting(page):
                    break
                btn = _find_wake_button(page)
                if btn is not None and not clicked:
                    print("😴 偵測到休眠頁，點擊喚醒按鈕…")
                    btn.click(timeout=15_000)
                    clicked = True
                page.wait_for_timeout(5_000)
            loaded = _app_loaded(page) and not _booting(page)
            still_sleeping = _find_wake_button(page) is not None
            if loaded:  # 主畫面出現後再停留，讓 WebSocket 會話確實建立、背景引擎啟動
                page.wait_for_timeout(STAY_SEC * 1000)
            result = {"ok": loaded and not still_sleeping, "clicked_wake": clicked, "app_loaded": loaded,
                      "still_sleeping": still_sleeping, "title": page.title(), "elapsed_sec": round(time.time() - started, 1)}
        finally:
            browser.close()
    icon = "✅" if result["ok"] else "⚠️"
    print(f"{icon} Streamlit 喚醒：{'已點擊喚醒按鈕、' if result['clicked_wake'] else ''}"
          f"主畫面{'已載入' if result['app_loaded'] else '未偵測到'}"
          f"{'（仍在休眠頁）' if result['still_sleeping'] else ''}｜{result['elapsed_sec']} 秒｜{result['title']}")
    return result


def main():
    try:
        wake()
    except Exception as exc:  # 喚醒失敗不影響交易排程
        print(f"⚠️ 喚醒失敗：{type(exc).__name__}: {str(exc)[:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
