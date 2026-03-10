#!/usr/bin/env python3
"""
GraphQL Enrichment Template
============================
从 JSON 原始数据中读取用户列表，通过 GraphQL API 批量获取详情，
合并后导出 CSV + JSON。

使用步骤:
1. 修改 GQL_URL, HEADERS, QUERY, parse_response() 适配目标平台
2. 修改 FIELDS 定义导出字段
3. python3 graphql-enrichment-template.py
"""

import csv
import json
import sys
import time
from datetime import datetime, timezone
from typing import Optional

import requests

# ============================================================
# 配置区 — 根据目标平台修改
# ============================================================

# GraphQL 端点 (从 DevTools Network 标签页获取)
GQL_URL = "https://api.example.com/graphql/"

# 请求头 (从 DevTools Network 标签页复制)
HEADERS = {
    "Content-Type": "application/json",
    "Origin": "https://www.example.com",
    "Referer": "https://www.example.com/",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    # 平台特定头 — 例:
    # "Apollographql-Client-Name": "web",
    # "X-App-Name": "web",
}

# GraphQL 查询 (从 DevTools Network 标签页复制/修改)
QUERY = """query GetUser($username: String) {
    getUser(username: $username) {
        id
        username
        followerCount
        followingCount
        soldCount
        sellerRating { overall numReviews }
        averageShipDays
        isVerifiedSeller
        bio
    }
}"""

OPERATION_NAME = "GetUser"

# 请求间隔 (秒) — 避免被限速
RATE_LIMIT_DELAY = 0.25

# 输入/输出路径
INPUT_PATH = "/tmp/scraper/raw_data.json"
OUTPUT_DIR = "/tmp/scraper"

# 导出字段定义
FIELDS = [
    # (字段名, 来源, 默认值)
    # 来源: "raw" = 原始数据, "api" = API 返回, "computed" = 计算得出
    ("username", "raw", ""),
    ("title", "raw", ""),
    ("category", "raw", ""),
    ("viewers", "raw", 0),
    ("tags", "raw", ""),
    ("url", "computed", ""),
    ("follower_count", "api", ""),
    ("sold_count", "api", ""),
    ("rating", "api", ""),
    ("num_reviews", "api", ""),
    ("avg_ship_days", "api", ""),
    ("is_verified", "api", False),
    ("bio", "api", ""),
]


# ============================================================
# API 调用 — 根据 GraphQL schema 修改
# ============================================================

def query_user(session: requests.Session, username: str) -> dict:
    """查询单个用户详情"""
    payload = {
        "operationName": OPERATION_NAME,
        "query": QUERY,
        "variables": {"username": username},
    }
    try:
        resp = session.post(GQL_URL, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if "errors" in data:
            print(f"  GraphQL error: {data['errors'][0].get('message', '?')}")
            return {}
        return data.get("data", {}).get("getUser") or {}
    except Exception as e:
        print(f"  Request failed: {e}")
        return {}


def parse_api_response(api_data: dict) -> dict:
    """解析 API 返回数据为统一格式"""
    rating_obj = api_data.get("sellerRating") or {}
    return {
        "follower_count": api_data.get("followerCount", ""),
        "following_count": api_data.get("followingCount", ""),
        "sold_count": api_data.get("soldCount", ""),
        "rating": rating_obj.get("overall", ""),
        "num_reviews": rating_obj.get("numReviews", ""),
        "avg_ship_days": api_data.get("averageShipDays", ""),
        "is_verified": api_data.get("isVerifiedSeller", False),
        "bio": (api_data.get("bio") or "").replace("\n", " ").strip(),
    }


def compute_fields(raw_item: dict) -> dict:
    """计算衍生字段"""
    return {
        "url": f"https://www.example.com/user/{raw_item.get('username', '')}",
    }


# ============================================================
# 主流程
# ============================================================

def main():
    # 1. 读取原始数据
    print(f"[+] Reading {INPUT_PATH}...")
    with open(INPUT_PATH, "r") as f:
        raw_data = json.load(f)
    print(f"[+] Loaded {len(raw_data)} records")

    # 2. 去重 (按 username，保留 viewers 最高的)
    unique = {}
    for item in raw_data:
        uname = item.get("username", "")
        if not uname:
            continue
        if uname not in unique or item.get("viewers", 0) > unique[uname].get("viewers", 0):
            unique[uname] = item

    usernames = sorted(unique.keys())
    print(f"[+] Unique users: {len(usernames)}")

    # 3. 批量查询 API
    session = requests.Session()
    session.headers.update(HEADERS)

    details = {}
    failed = []

    print(f"\n[+] Querying API for {len(usernames)} users...")
    for i, uname in enumerate(usernames):
        print(f"  [{i+1}/{len(usernames)}] {uname:<30}", end=" ", flush=True)
        info = query_user(session, uname)
        if info:
            details[uname] = info
            print(f"OK (followers: {info.get('followerCount', '?')})")
        else:
            print("FAILED")
            failed.append(uname)

        if i < len(usernames) - 1:
            time.sleep(RATE_LIMIT_DELAY)

    print(f"\n[+] Success: {len(details)}/{len(usernames)}")
    if failed:
        print(f"[!] Failed ({len(failed)}): {', '.join(failed[:10])}")

    # 4. 合并数据
    merged = []
    for uname, raw_item in unique.items():
        api_data = details.get(uname, {})
        parsed = parse_api_response(api_data)
        computed = compute_fields(raw_item)

        record = {}
        for field_name, source, default in FIELDS:
            if source == "raw":
                record[field_name] = raw_item.get(field_name, default)
            elif source == "api":
                record[field_name] = parsed.get(field_name, default)
            elif source == "computed":
                record[field_name] = computed.get(field_name, default)

        merged.append(record)

    # 按观众数排序
    merged.sort(key=lambda x: x.get("viewers", 0), reverse=True)
    print(f"[+] Merged {len(merged)} records")

    # 5. 导出
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    field_names = [f[0] for f in FIELDS]

    # JSON
    json_path = f"{OUTPUT_DIR}/enriched_{ts}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
    print(f"[+] JSON: {json_path}")

    # CSV
    csv_path = f"{OUTPUT_DIR}/enriched_{ts}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=field_names)
        writer.writeheader()
        writer.writerows(merged)
    print(f"[+] CSV: {csv_path}")

    # Latest symlink-like copies
    for ext in ["json", "csv"]:
        src = f"{OUTPUT_DIR}/enriched_{ts}.{ext}"
        dst = f"{OUTPUT_DIR}/enriched_latest.{ext}"
        with open(src, "r") as s, open(dst, "w") as d:
            d.write(s.read())

    # Save raw API responses for debugging
    with open(f"{OUTPUT_DIR}/api_raw_responses.json", "w", encoding="utf-8") as f:
        json.dump(details, f, ensure_ascii=False, indent=2)

    print(f"\n[+] Done! Files in {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
