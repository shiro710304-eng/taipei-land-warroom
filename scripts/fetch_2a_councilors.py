#!/usr/bin/env python3
"""
臺北市政府地政局「智慧輿情戰情室 V1.0」— PR-2：2A 議員盯哨免登入灰度爬蟲（Playwright 正式版）
功能：
  1. 透過 GAS get_2a_targets 讀取隔離中繼表 Target_Accounts 與主庫 SSOT 關鍵字（免額外 GCP Service Account）
  2. 使用 Playwright 無頭 Chromium（攔截圖片／影音／字型加速），免登入巡檢 Threads（52 位）與 FB（61 位）
  3. 遇登入牆立即標記 LOGIN_WALL 跳過、不重試洗版
  4. 嚴格執行 72 小時發布時間窗與「無時間戳不放行」防呆，杜絕置頂舊文洗版
  5. 寫入前以 SSOT 地政關鍵字＋媒體索授權詞做前置快篩，僅將命中貼文送進隔離中繼表 Raw_Inbox
  6. 產出灰度體檢報表（reports/2a_canary_report.md 與 GitHub Actions Job Summary）
"""

import argparse
import csv
import hashlib
import json
import os
import random
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import requests
from playwright.sync_api import sync_playwright

TAIPEI_TZ = timezone(timedelta(hours=8))
BASE_DIR = Path(__file__).resolve().parent
STATE_DIR = BASE_DIR / "state"
STATE_PATH = STATE_DIR / "councilor_2a_state.json"
REPORT_DIR = BASE_DIR.parent / "reports"
REPORT_PATH = REPORT_DIR / "2a_canary_report.md"

GAS_API_URL = os.environ.get("GAS_API_URL", "").strip()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()

MEDIA_INQUIRY_RE = re.compile(r"(索授權|請問可否授權|可否授權|新聞引用|記者.{0,6}採訪|採訪聯繫)")
DOUBLE_BLIND_NAMES = {"許原榮", "吳志剛", "李傅鈺婷"}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


def now_taipei() -> datetime:
    return datetime.now(TAIPEI_TZ)


def fmt_taipei(dt: datetime) -> str:
    return dt.astimezone(TAIPEI_TZ).strftime("%Y-%m-%d %H:%M:%S")


def url_hash(url: str) -> str:
    return hashlib.sha256(url.strip().encode("utf-8")).hexdigest()[:24]


def load_state() -> Dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"seen_posts": {}}


def save_state(state: Dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    cutoff = (now_taipei() - timedelta(days=14)).timestamp()
    state["seen_posts"] = {k: v for k, v in state.get("seen_posts", {}).items() if v >= cutoff}
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def fetch_2a_config_from_gas() -> Dict:
    if not GAS_API_URL or not BOT_TOKEN:
        raise RuntimeError("缺少環境變數 GAS_API_URL 或 BOT_TOKEN")
    resp = requests.post(
        GAS_API_URL,
        json={"action": "get_2a_targets", "bot_token": BOT_TOKEN},
        timeout=40,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(f"取得 2A 名單失敗：{data}")
    return data


def load_local_csv_targets(csv_path: str) -> Dict:
    accounts = []
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            accounts.append({
                "councilor_id": str(row.get("councilor_id", "")).strip(),
                "name": str(row.get("name", "")).strip(),
                "district": str(row.get("district", "")).strip(),
                "committee": str(row.get("committee", "")).strip(),
                "fb_url": str(row.get("fb_url", "")).strip(),
                "fb_handle": str(row.get("fb_handle", "")).strip().lower(),
                "fb_is_numeric_id": str(row.get("fb_is_numeric_id", "")).upper() == "TRUE",
                "fb_page_name": str(row.get("fb_page_name", "")).strip(),
                "fb_enabled": str(row.get("fb_enabled", "TRUE")).upper() == "TRUE",
                "threads_handle": str(row.get("threads_handle", "")).strip().lower(),
                "threads_url": str(row.get("threads_url", "")).strip(),
                "threads_enabled": str(row.get("threads_enabled", "")).upper() == "TRUE",
                "batch_group": str(row.get("batch_group", "A")).strip().upper(),
                "enabled": str(row.get("enabled", "TRUE")).upper() == "TRUE",
            })
    return {
        "ok": True,
        "accounts": accounts,
        "include_keywords": ["地政局", "地政事務所", "社子島", "北士科", "實價登錄", "預售屋", "區段徵收", "市地重劃"],
        "exclude_keywords": [],
    }


def _walk_threads_items(obj, out: List[Dict]) -> None:
    """遞迴掃描 Threads 內嵌 JSON 中的貼文物件"""
    if isinstance(obj, dict):
        if "taken_at" in obj and ("caption" in obj or "code" in obj):
            cap = obj.get("caption")
            text = ""
            if isinstance(cap, dict):
                text = str(cap.get("text") or "").strip()
            elif isinstance(cap, str):
                text = cap.strip()
            code = str(obj.get("code") or "").strip()
            taken_at = obj.get("taken_at")
            if text and isinstance(taken_at, (int, float)) and taken_at > 1_600_000_000:
                out.append({"text": text, "code": code, "taken_at": int(taken_at)})
        for v in obj.values():
            _walk_threads_items(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _walk_threads_items(item, out)


def _walk_fb_items(obj, out: List[Dict]) -> None:
    """遞迴掃描 Facebook 內嵌 JSON 中的貼文物件（creation_time + message.text / permalink）"""
    if isinstance(obj, dict):
        ts = obj.get("creation_time")
        if isinstance(ts, (int, float)) and ts > 1_600_000_000:
            # 嘗試從同層或相鄰結構找正文
            text = ""
            msg = obj.get("message")
            if isinstance(msg, dict) and msg.get("text"):
                text = str(msg.get("text")).strip()
            elif isinstance(obj.get("text"), str) and len(obj.get("text").strip()) >= 10:
                text = obj.get("text").strip()
            permalink = str(obj.get("permalink_url") or obj.get("wwwURL") or "").strip()
            if text:
                out.append({"text": text, "ts": int(ts), "url": permalink})
        for v in obj.values():
            _walk_fb_items(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _walk_fb_items(item, out)


def crawl_threads_page(page, acc: Dict, cutoff_dt: datetime, wait_ms: int = 3000) -> Tuple[str, List[Dict], str]:
    """
    回傳: (status_code, posts_list, note)
    status_code: OK_POSTS | OK_NO_RECENT | LOGIN_WALL | NO_TIMESTAMP | HTTP_ERROR
    """
    handle = acc.get("threads_handle", "").strip().lstrip("@")
    url = acc.get("threads_url") or f"https://www.threads.com/@{handle}"
    try:
        resp = page.goto(url, wait_until="domcontentloaded", timeout=25000)
        http_code = resp.status if resp else 0
        page.wait_for_timeout(wait_ms)
    except Exception as exc:
        return "HTTP_ERROR", [], f"連線失敗: {str(exc)[:80]}"

    if http_code in (401, 403, 429):
        return "LOGIN_WALL", [], f"HTTP {http_code}"
    if http_code and http_code >= 400:
        return "HTTP_ERROR", [], f"HTTP {http_code}"

    final_url = page.url or ""
    if "/login" in final_url.lower():
        return "LOGIN_WALL", [], "重導向至登入頁"

    html = page.content() or ""
    raw_items: List[Dict] = []
    for m in re.finditer(r'<script[^>]+type=["\']application/json["\'][^>]*>(.*?)</script>', html, re.S):
        blob = m.group(1).strip()
        if "taken_at" not in blob:
            continue
        try:
            parsed = json.loads(blob)
            _walk_threads_items(parsed, raw_items)
        except Exception:
            continue

    if not raw_items:
        if re.search(r"(log in to threads|登入 threads|must log in)", html, re.I):
            return "LOGIN_WALL", [], "頁面要求登入"
        return "NO_TIMESTAMP", [], "未解析到含時間戳之貼文 JSON"

    seen_codes = set()
    recent_posts: List[Dict] = []
    for it in raw_items:
        code = it["code"]
        key = code or hashlib.md5(it["text"][:80].encode("utf-8")).hexdigest()
        if key in seen_codes:
            continue
        seen_codes.add(key)

        pub_dt = datetime.fromtimestamp(it["taken_at"], tz=TAIPEI_TZ)
        if pub_dt < cutoff_dt:
            continue

        post_url = f"https://www.threads.com/@{handle}/post/{code}" if code else url
        text = it["text"]
        first_line = text.splitlines()[0].strip()[:60]
        recent_posts.append({
            "platform": "2a_threads",
            "source_detail": f"{acc['name']}｜@{handle}",
            "title": f"[{acc['name']} Threads] {first_line}",
            "content": text[:3000],
            "url": post_url,
            "author": acc["name"],
            "published_at": fmt_taipei(pub_dt),
            "media_inquiry": bool(MEDIA_INQUIRY_RE.search(text)),
            "media_inquiry_snippet": "",
        })

    if recent_posts:
        return "OK_POSTS", recent_posts, f"抓到 {len(recent_posts)} 則近 72h 貼文"
    return "OK_NO_RECENT", [], f"頁面可讀（共 {len(seen_codes)} 則，皆逾 72h）"


def crawl_fb_page(page, acc: Dict, cutoff_dt: datetime, wait_ms: int = 3000) -> Tuple[str, List[Dict], str]:
    """
    FB Playwright 免登入抓取：單次請求、攔截圖片加速、遇登入牆即跳過
    """
    url = acc.get("fb_url", "").strip()
    handle = acc.get("fb_handle", "").strip()
    if not url:
        return "HTTP_ERROR", [], "缺少 fb_url"

    try:
        resp = page.goto(url, wait_until="domcontentloaded", timeout=25000)
        http_code = resp.status if resp else 0
        page.wait_for_timeout(wait_ms)
    except Exception as exc:
        return "HTTP_ERROR", [], f"連線失敗: {str(exc)[:80]}"

    if http_code in (401, 403, 429):
        return "LOGIN_WALL", [], f"HTTP {http_code}"
    if http_code and http_code >= 400:
        return "HTTP_ERROR", [], f"HTTP {http_code}"

    final_url = page.url or ""
    if "/login" in final_url.lower():
        return "LOGIN_WALL", [], "重導向至 FB 登入頁"

    html = page.content() or ""

    # 1. 優先解析 <script type="application/json"> 結構化資料
    raw_items: List[Dict] = []
    for m in re.finditer(r'<script[^>]+type=["\']application/json["\'][^>]*>(.*?)</script>', html, re.S):
        blob = m.group(1).strip()
        if "creation_time" not in blob:
            continue
        try:
            parsed = json.loads(blob)
            _walk_fb_items(parsed, raw_items)
        except Exception:
            continue

    # 2. 備援：正則掃描 creation_time + text（涵蓋非標準巢狀結構）
    found_any_ts = bool(raw_items) or bool(re.search(r'"creation_time"\s*:\s*(\d{10})', html))
    if not raw_items and found_any_ts:
        pattern = re.compile(
            r'"creation_time"\s*:\s*(\d{10}).{0,1200}?"text"\s*:\s*"((?:[^"\\]|\\.)*)"',
            re.S,
        )
        for m in pattern.finditer(html):
            ts = int(m.group(1))
            if ts < 1_600_000_000:
                continue
            try:
                text = json.loads(f'"{m.group(2)}"').strip()
            except Exception:
                continue
            if len(text) >= 10:
                raw_items.append({"text": text, "ts": ts, "url": ""})

    if not found_any_ts:
        if re.search(r'(id="login_form"|必須先登入|Log into Facebook)', html, re.I):
            return "LOGIN_WALL", [], "觸發 FB 登入牆"
        return "NO_TIMESTAMP", [], "未解析到公開貼文時間戳"

    seen_sigs = set()
    recent_posts: List[Dict] = []
    for it in raw_items:
        pub_dt = datetime.fromtimestamp(it["ts"], tz=TAIPEI_TZ)
        if pub_dt < cutoff_dt:
            continue
        text = it["text"]
        sig = hashlib.md5(text[:80].encode("utf-8")).hexdigest()
        if sig in seen_sigs:
            continue
        seen_sigs.add(sig)
        post_url = it.get("url") or url
        first_line = text.splitlines()[0].strip()[:60]
        recent_posts.append({
            "platform": "2a_fb",
            "source_detail": f"{acc['name']}｜{handle}",
            "title": f"[{acc['name']} FB] {first_line}",
            "content": text[:3000],
            "url": post_url,
            "author": acc["name"],
            "published_at": fmt_taipei(pub_dt),
            "media_inquiry": bool(MEDIA_INQUIRY_RE.search(text)),
            "media_inquiry_snippet": "",
        })

    if recent_posts:
        return "OK_POSTS", recent_posts, f"抓到 {len(recent_posts)} 則近 72h 貼文"
    return "OK_NO_RECENT", [], "頁面可讀，但無近 72h 貼文"


def pass_2a_prefilter(post: Dict, include_kws: List[str]) -> Tuple[bool, str]:
    """2A 寫入 Raw_Inbox 前置快篩：命中 SSOT 地政關鍵字或媒體索授權詞才放行"""
    text = f"{post.get('title', '')}\n{post.get('content', '')}"
    if post.get("media_inquiry") or MEDIA_INQUIRY_RE.search(text):
        return True, "媒體索授權"
    for kw in include_kws:
        if kw and kw in text:
            return True, kw
    return False, ""


def push_to_staging_via_gas(posts: List[Dict], heartbeat: Dict) -> Dict:
    resp = requests.post(
        GAS_API_URL,
        json={
            "action": "push_staging_inbox",
            "bot_token": BOT_TOKEN,
            "items": posts,
            "heartbeat": heartbeat,
        },
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


def write_canary_report(
    run_time: str,
    batch_group: str,
    dry_run: bool,
    max_age_hours: int,
    th_stats: Dict[str, int],
    fb_stats: Dict[str, int],
    blind_spot_rows: List[Dict],
    matched_posts: List[Dict],
    total_recent_before_filter: int,
    elapsed_sec: float,
) -> str:
    lines = [
        "# 2A 議員盯哨免登入灰度體檢報表（Playwright 版）",
        "",
        f"- **執行時間：** {run_time}（耗時 {elapsed_sec:.1f} 秒）",
        f"- **巡檢分組：** `{batch_group}`｜**模式：** `{'DRY_RUN（僅產報表不寫表）' if dry_run else '寫入隔離中繼表 Raw_Inbox'}`｜**時間窗：** 近 {max_age_hours} 小時",
        f"- **抓到近 {max_age_hours}h 貼文總數：** {total_recent_before_filter} 則 → **通過地政關鍵字快篩：** {len(matched_posts)} 則",
        "",
        "## 一、平台存活率總覽",
        "",
        "| 平台 | 抓到新貼文 (`OK_POSTS`) | 可讀但無新文 (`OK_NO_RECENT`) | 登入牆 (`LOGIN_WALL`) | 無時間戳 (`NO_TIMESTAMP`) | 連線錯誤 (`HTTP_ERROR`) | 未啟用 (`SKIPPED`) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        f"| **Threads** | {th_stats['OK_POSTS']} | {th_stats['OK_NO_RECENT']} | {th_stats['LOGIN_WALL']} | {th_stats['NO_TIMESTAMP']} | {th_stats['HTTP_ERROR']} | {th_stats['SKIPPED']} |",
        f"| **Facebook** | {fb_stats['OK_POSTS']} | {fb_stats['OK_NO_RECENT']} | {fb_stats['LOGIN_WALL']} | {fb_stats['NO_TIMESTAMP']} | {fb_stats['HTTP_ERROR']} | {fb_stats['SKIPPED']} |",
        "",
        "## 二、高風險觀測組（5 位 FB 純數字 ID ＋ 3 位雙重盲點）",
        "",
        "| 編號 | 姓名 | 雙重盲點 | Threads 狀態 | FB 狀態 | 備註 |",
        "| :--- | :--- | :---: | :--- | :--- | :--- |",
    ]
    for r in blind_spot_rows:
        lines.append(
            f"| {r['id']} | {r['name']} | {'⚠️ 是' if r['is_double'] else '否'} | "
            f"`{r['th_status']}` | `{r['fb_status']}` | {r['note']} |"
        )

    lines.extend(["", "## 三、通過地政快篩之候選貼文", ""])
    if not matched_posts:
        lines.append("本輪無命中地政關鍵字或媒體索授權之近 72 小時議員貼文。")
    else:
        for idx, p in enumerate(matched_posts[:30], 1):
            lines.append(
                f"{idx}. **[{p['platform']}] {p['author']}**（{p['published_at']}｜命中：`{p.get('_hit_kw', '')}`）— "
                f"{p['title']} [連結]({p['url']})"
            )

    report_md = "\n".join(lines) + "\n"
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report_md, encoding="utf-8")

    gh_summary = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if gh_summary:
        try:
            with open(gh_summary, "a", encoding="utf-8") as sf:
                sf.write(report_md)
        except Exception:
            pass
    return report_md


def main() -> None:
    parser = argparse.ArgumentParser(description="2A 議員盯哨免登入灰度爬蟲（Playwright 正式版）")
    parser.add_argument("--batch-group", default=os.environ.get("BATCH_GROUP", "ALL"), choices=["ALL", "A", "B"])
    parser.add_argument("--dry-run", default=os.environ.get("DRY_RUN", "true"), help="true=僅產報表不寫入 Raw_Inbox")
    parser.add_argument("--max-age-hours", type=int, default=int(os.environ.get("MAX_AGE_HOURS", "72")))
    parser.add_argument("--wait-ms", type=int, default=int(os.environ.get("PAGE_WAIT_MS", "3000")))
    parser.add_argument("--local-csv", default="", help="本機測試用：直接讀取 Target_Accounts_v2.csv")
    args = parser.parse_args()

    t0 = time.time()
    dry_run = str(args.dry_run).strip().lower() == "true"
    cutoff_dt = now_taipei() - timedelta(hours=args.max_age_hours)
    run_time_str = fmt_taipei(now_taipei())

    print(
        f"=== 2A 議員盯哨 Playwright 爬蟲啟動（{run_time_str}｜batch={args.batch_group}｜dry_run={dry_run}｜wait={args.wait_ms}ms） ===",
        flush=True,
    )

    cfg = load_local_csv_targets(args.local_csv) if args.local_csv else fetch_2a_config_from_gas()
    accounts = cfg.get("accounts", [])
    include_kws = cfg.get("include_keywords", [])
    print(f"取得 Target_Accounts={len(accounts)} 筆、SSOT include_keywords={len(include_kws)} 個", flush=True)

    state = load_state()
    seen_posts = state.setdefault("seen_posts", {})
    now_ts = now_taipei().timestamp()

    stat_keys = ["OK_POSTS", "OK_NO_RECENT", "LOGIN_WALL", "NO_TIMESTAMP", "HTTP_ERROR", "SKIPPED"]
    th_stats = {k: 0 for k in stat_keys}
    fb_stats = {k: 0 for k in stat_keys}
    blind_spot_rows: List[Dict] = []
    matched_posts: List[Dict] = []
    total_recent_before_filter = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=USER_AGENT,
            locale="zh-TW",
            timezone_id="Asia/Taipei",
            viewport={"width": 1280, "height": 900},
        )
        # 攔截圖片、影音、字型以大幅加速頁面載入
        context.route(
            "**/*",
            lambda route: route.abort()
            if route.request.resource_type in ("image", "media", "font")
            else route.continue_(),
        )
        page = context.new_page()

        for acc in accounts:
            if not acc.get("enabled", True):
                th_stats["SKIPPED"] += 1
                fb_stats["SKIPPED"] += 1
                continue
            if args.batch_group != "ALL" and acc.get("batch_group", "A") != args.batch_group:
                continue

            # 1. Threads
            if acc.get("threads_enabled") and acc.get("threads_handle"):
                th_status, th_posts, th_note = crawl_threads_page(page, acc, cutoff_dt, wait_ms=args.wait_ms)
                th_stats[th_status] += 1
                total_recent_before_filter += len(th_posts)
                for post in th_posts:
                    ok_kw, hit_kw = pass_2a_prefilter(post, include_kws)
                    if not ok_kw:
                        continue
                    dedup_k = f"2a_threads:{url_hash(post['url'] + '|' + post['title'])}"
                    if dedup_k in seen_posts:
                        continue
                    seen_posts[dedup_k] = now_ts
                    post["_hit_kw"] = hit_kw
                    matched_posts.append(post)
                time.sleep(random.uniform(0.3, 0.7))
            else:
                th_status, th_note = "SKIPPED", "無公開 Threads"
                th_stats["SKIPPED"] += 1

            # 2. Facebook
            if acc.get("fb_enabled", True) and acc.get("fb_url"):
                fb_status, fb_posts, fb_note = crawl_fb_page(page, acc, cutoff_dt, wait_ms=args.wait_ms)
                fb_stats[fb_status] += 1
                total_recent_before_filter += len(fb_posts)
                for post in fb_posts:
                    ok_kw, hit_kw = pass_2a_prefilter(post, include_kws)
                    if not ok_kw:
                        continue
                    dedup_k = f"2a_fb:{url_hash(post['url'] + '|' + post['title'])}"
                    if dedup_k in seen_posts:
                        continue
                    seen_posts[dedup_k] = now_ts
                    post["_hit_kw"] = hit_kw
                    matched_posts.append(post)
                time.sleep(random.uniform(0.3, 0.7))
            else:
                fb_status, fb_note = "SKIPPED", "FB 未啟用"
                fb_stats["SKIPPED"] += 1

            print(f"[{acc['councilor_id']} {acc['name']}] TH={th_status} | FB={fb_status}", flush=True)

            if acc.get("fb_is_numeric_id") or acc.get("name") in DOUBLE_BLIND_NAMES:
                blind_spot_rows.append({
                    "id": acc["councilor_id"],
                    "name": acc["name"],
                    "is_double": acc["name"] in DOUBLE_BLIND_NAMES,
                    "th_status": th_status,
                    "fb_status": fb_status,
                    "note": f"TH:{th_note} / FB:{fb_note}",
                })

        browser.close()

    elapsed_sec = time.time() - t0
    report_md = write_canary_report(
        run_time_str, args.batch_group, dry_run, args.max_age_hours,
        th_stats, fb_stats, blind_spot_rows, matched_posts, total_recent_before_filter, elapsed_sec,
    )
    print("\n" + report_md, flush=True)

    if not dry_run and not args.local_csv:
        clean_items = [{k: v for k, v in p.items() if not k.startswith("_")} for p in matched_posts]
        hb = {
            "checked_at": run_time_str,
            "task_name": f"2A_councilor_monitor_{args.batch_group}",
            "items_found": len(clean_items),
            "status": "OK",
            "note": f"PW_TH_OK={th_stats['OK_POSTS']+th_stats['OK_NO_RECENT']}/PW_FB_OK={fb_stats['OK_POSTS']+fb_stats['OK_NO_RECENT']} ({elapsed_sec:.0f}s)",
        }
        res = push_to_staging_via_gas(clean_items, hb)
        print(f"=== 已寫入隔離中繼表 Raw_Inbox：{res} ===", flush=True)
        save_state(state)
    else:
        print("=== DRY_RUN 模式：未寫入 Raw_Inbox 與 state，僅產出灰度體檢報表 ===", flush=True)


if __name__ == "__main__":
    main()
