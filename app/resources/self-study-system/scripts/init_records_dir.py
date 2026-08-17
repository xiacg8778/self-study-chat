#!/usr/bin/env python3
"""自学系统 · 记录库目录初始化（环境感知推荐 + 结果固定）。

设计目的：记录库目录不再硬编码，首次使用时探测本机环境推荐候选目录，
由用户选择后写入固定配置（~/.workbuddy/self-study/config.json），之后所有
脚本与流程从配置读取，不再询问。

用法:
  python3 scripts/init_records_dir.py --detect    # 探测候选目录，输出 JSON（无副作用）
  python3 scripts/init_records_dir.py --show      # 显示当前固定配置
  python3 scripts/init_records_dir.py --set <path>  # 用户选定后固定记录库目录（自动建目录）
  python3 scripts/init_records_dir.py --set-sync <space_id> <space_name>  # 固定资料库同步目标（团队空间）
  python3 scripts/init_records_dir.py --clear-sync  # 清除资料库同步目标配置

输出协议: stdout 首行 KS_INIT_OK <json> 表示成功；失败输出 {"error":"<msg>"}。
"""
import argparse
import json
import os
import platform
import sys
from datetime import datetime

CONFIG_DIR = os.path.expanduser("~/.workbuddy/self-study")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
SCHEMA_VERSION = "config@1.1.0"


def detect_platform():
    return {
        "system": platform.system(),
        "home": os.path.expanduser("~"),
    }


def has_data(path):
    """判断目录是否已有自学数据（profile.json 或任何记录）。"""
    if not os.path.isdir(path):
        return False
    if os.path.isfile(os.path.join(path, "profile.json")):
        return True
    for sub in ("plans", "records", "reports"):
        subdir = os.path.join(path, sub)
        if os.path.isdir(subdir) and os.listdir(subdir):
            return True
    return False


def build_candidates():
    home = os.path.expanduser("~")
    cands = []

    def add(path, reason):
        exists = os.path.isdir(path)
        data = has_data(path) if exists else False
        cands.append({
            "path": path,
            "exists": exists,
            "has_data": data,
            "reason": reason,
            "recommended": False,
        })

    # 候选 1：平台默认（WorkBuddy 生态约定位置）
    add(os.path.join(home, ".workbuddy", "self-study", "records"),
        "平台默认：随 WorkBuddy 使用，路径固定易备份")
    # 候选 2：用户已有鸡娃目录（若存在则高度相关）
    jiwa = os.path.join(home, "Documents", "鸡娃")
    if os.path.isdir(jiwa):
        add(os.path.join(jiwa, "records"),
            "检测到您已有「~/Documents/鸡娃」目录，建议就近管理")
    # 候选 3：HOME 顶层独立目录
    add(os.path.join(home, ".self-study", "records"),
        "用户目录下独立隐藏目录，与 WorkBuddy 解耦")

    # 推荐标记：已有数据的候选优先（迁移场景避免丢数据），其次已存在的
    for c in cands:
        if c["has_data"]:
            c["recommended"] = True
            break
    else:
        for c in cands:
            if c["exists"]:
                c["recommended"] = True
                break
        else:
            cands[0]["recommended"] = True
    return cands


def read_config():
    if not os.path.isfile(CONFIG_PATH):
        return None
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(json.dumps({"error": f"配置文件解析失败: {e}"}))
        sys.exit(0)


def write_config(records_dir=None, sync=None, clear_sync=False):
    """写入/更新固定配置（增量合并：records_dir 与 sync 各自可选更新）。"""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    cfg = read_config() or {
        "schema_version": SCHEMA_VERSION,
        "records_dir": None,
        "initialized_at": None,
        "platform": None,
    }
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S%z")
    if records_dir:
        cfg["records_dir"] = os.path.abspath(records_dir)
    if clear_sync:
        cfg.pop("sync", None)
    elif sync is not None:
        cfg["sync"] = {
            "space_id": sync.get("space_id"),
            "space_name": sync.get("space_name"),
            "configured_at": now,
        }
    if not cfg.get("initialized_at"):
        cfg["initialized_at"] = now
    cfg["platform"] = platform.system()
    cfg["schema_version"] = SCHEMA_VERSION
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return cfg


def cmd_detect():
    cfg = read_config()
    out = {
        "api": "init_records_dir.detect",
        "data": {
            "config_path": CONFIG_PATH,
            "config_exists": cfg is not None,
            "current_records_dir": cfg.get("records_dir") if cfg else None,
            "platform": detect_platform(),
            "candidates": build_candidates(),
        },
    }
    print("KS_INIT_OK " + json.dumps(out, ensure_ascii=False))
    print("KS_USER_REPLY\t检测完成，共 %d 个候选目录。" % len(out["data"]["candidates"]))


def cmd_show():
    cfg = read_config()
    if cfg is None:
        print(json.dumps({"error": "尚未初始化：请先运行 --detect 选择记录库目录，或 --set <path> 直接固定"}))
        return
    out = {"api": "init_records_dir.show", "data": cfg}
    print("KS_INIT_OK " + json.dumps(out, ensure_ascii=False))
    sync = cfg.get("sync")
    if sync and sync.get("space_id"):
        print("KS_USER_REPLY\t记录库目录：%s；同步目标：%s（space_id=%s）" % (
            cfg.get("records_dir"), sync.get("space_name"), sync.get("space_id")))
    else:
        print("KS_USER_REPLY\t当前记录库目录：%s（尚未配置资料库同步目标）" % cfg.get("records_dir"))


def cmd_set(path):
    if not path:
        print(json.dumps({"error": "--set 需要目录路径"}))
        return
    path = os.path.expanduser(path)
    try:
        os.makedirs(path, exist_ok=True)
    except Exception as e:
        print(json.dumps({"error": f"创建目录失败: {e}"}))
        return
    cfg = write_config(records_dir=path)
    print("KS_INIT_OK " + json.dumps({"api": "init_records_dir.set", "data": cfg}, ensure_ascii=False))
    print("KS_USER_REPLY\t已固定记录库目录：%s（后续流程自动读取，不再询问）" % path)


def cmd_set_sync(space_id, space_name):
    if not space_id:
        print(json.dumps({"error": "--set-sync 需要 space_id"}))
        return
    if read_config() is None:
        print(json.dumps({"error": "尚未固定记录库目录：请先 --detect 选择并 --set <path>"}))
        return
    cfg = write_config(sync={"space_id": space_id, "space_name": space_name})
    print("KS_INIT_OK " + json.dumps({"api": "init_records_dir.set_sync", "data": cfg.get("sync")}, ensure_ascii=False))
    print("KS_USER_REPLY\t已固定资料库同步目标：%s（space_id=%s）；后续学习收尾后同步路径自动获取" % (space_name, space_id))


def cmd_clear_sync():
    if read_config() is None:
        print(json.dumps({"error": "尚未初始化"}))
        return
    cfg = write_config(clear_sync=True)
    print("KS_INIT_OK " + json.dumps({"api": "init_records_dir.clear_sync", "data": cfg}, ensure_ascii=False))
    print("KS_USER_REPLY\t已清除资料库同步目标配置")


def main():
    ap = argparse.ArgumentParser(description="自学系统记录库目录初始化")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--detect", action="store_true", help="探测候选目录并输出 JSON")
    g.add_argument("--show", action="store_true", help="显示当前固定配置")
    g.add_argument("--set", metavar="PATH", help="用户选定后固定记录库目录")
    g.add_argument("--set-sync", nargs=2, metavar=("SPACE_ID", "SPACE_NAME"),
                   help="固定资料库同步目标（团队空间）")
    g.add_argument("--clear-sync", action="store_true", help="清除资料库同步目标配置")
    args = ap.parse_args()

    if args.detect:
        cmd_detect()
    elif args.show:
        cmd_show()
    elif args.set:
        cmd_set(args.set)
    elif args.set_sync:
        cmd_set_sync(args.set_sync[0], args.set_sync[1])
    elif args.clear_sync:
        cmd_clear_sync()


if __name__ == "__main__":
    main()
