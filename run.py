"""启动入口：python run.py [--port 8730] [--no-browser] [--data DIR] [--desktop]"""
from __future__ import annotations

import argparse
import socket
import sys
import threading
import webbrowser

from app import config, db
from app.server import AppServer


def find_free_port(prefer: int) -> int:
    for port in [prefer] + list(range(prefer + 1, prefer + 50)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def main():
    parser = argparse.ArgumentParser(description="Another Me - 人格与记忆聊天系统")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8730)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--data", default=None, help="聊天记录目录（默认 data/）")
    parser.add_argument("--desktop", action="store_true", help="尝试用桌面窗口（需 pywebview），否则用浏览器")
    args = parser.parse_args()

    config.ensure_dirs()
    if args.data:
        config.DATA_DIR = __import__("pathlib").Path(args.data)
    db.init_db()

    port = find_free_port(args.port)
    if not port:
        print("无法找到可用端口")
        sys.exit(1)
    server = AppServer((args.host, port), data_dir=str(config.DATA_DIR))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://{args.host}:{port}/"
    print("=" * 60)
    print("Another Me 已启动")
    print(f"  控制台地址: {url}")
    print(f"  数据目录  : {config.DATA_DIR}")
    print(f"  数据库    : {config.DB_PATH}")
    print("  按 Ctrl+C 停止")
    print("=" * 60)

    if not args.no_browser:
        if args.desktop:
            try:
                import webview
                webview.create_window("Another Me", url, width=1280, height=820)
                webview.start()
                return
            except Exception as e:
                print(f"桌面窗口不可用（{e}），改用浏览器打开")
        webbrowser.open(url)

    try:
        while True:
            import time
            time.sleep(3600)
    except KeyboardInterrupt:
        print("\n正在停止…")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
