"""命令行全量导入：python import_all.py [--data DIR] [--no-finalize]"""
from __future__ import annotations

import argparse
import sys
import time

from app import config, db
from app.importer import ImportManager


def main():
    parser = argparse.ArgumentParser(description="Another Me - 全量导入聊天记录")
    parser.add_argument("--data", default=None, help="聊天记录目录（默认 data/）")
    parser.add_argument("--no-finalize", action="store_true", help="导入后不生成对话片段")
    args = parser.parse_args()

    if args.data:
        config.DATA_DIR = __import__("pathlib").Path(args.data)
    config.ensure_dirs()
    db.init_db()

    mgr = ImportManager(str(config.DATA_DIR))
    mgr.scan()
    ok = mgr.start(finalize=not args.no_finalize)
    if not ok:
        print("导入已在运行中")
        sys.exit(1)
    t0 = time.time()
    while mgr.busy:
        s = mgr.state
        pct = (s["messages_done"] / s["messages_total"] * 100) if s["messages_total"] else 0
        print(f"\r[{s['phase']}] {s['archives_done']}/{s['archives_total']} 包 · "
              f"{s['messages_done']}/{s['messages_total']} 条 ({pct:.1f}%) · {s.get('message','')[:40]} · {int(time.time()-t0)}s",
              end="", flush=True)
        time.sleep(1)
    print("\n完成:", mgr.state["message"])
    if mgr.state["errors"]:
        print("错误数:", len(mgr.state["errors"]))
        for e in mgr.state["errors"][:10]:
            print(" -", e)


if __name__ == "__main__":
    main()
