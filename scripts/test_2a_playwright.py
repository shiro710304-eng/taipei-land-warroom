#!/usr/bin/env python3
"""
2A 議員盯哨 — Playwright 無頭瀏覽器 3 人抽測腳本（路線 A 體檢）
目的：確認在 GitHub Actions（資料中心 IP）環境下，使用真實 Chromium 渲染 JS 後，
      Threads 與 FB 公開頁免登入能否載入貼文內容與有效時間戳（<time datetime> / JSON）。
"""

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

from playwright.sync_api import sync_playwright

TAIPEI_TZ = timezone(timedelta(hours=8))
REPORT_PATH = Path(__file__).resolve().parent.parent / "reports" / "2a_playwright_smoke.md"

SAMPLE_TARGETS = [
    {
        "id": "C01",
        "name": "林延鳳",
        "threads_url": "https://www.threads.com/@callmeifeng",
        "fb_url": "https://www.facebook.com/callmeifeng",
    },
    {
        "id": "C16",
        "name": "游淑慧",
        "threads_url": "https://www.threads.com/@counciloryu10707",
        "fb_url": "https://www.facebook.com/taipeicathyyu",
    },
    {
        "id": "C29",
        "name": "許原榮（純數字ID＋無Threads）",
        "threads_url": "",
        "fb_url": "https://www.facebook.com/profile.php?id=61587728093690",
    },
]


def probe_page(page, platform: str, url: str) -> Dict:
    if not url:
        return {"status": "SKIPPED", "final_url": "", "title": "", "time_tags": 0, "json_ts": 0, "sample_time": "", "snippet": "無帳號"}

    try:
        resp = page.goto(url, wait_until="domcontentloaded", timeout=25000)
        http_code = resp.status if resp else 0
        # 等待前端 JS 渲染公開貼文
        page.wait_for_timeout(5000)
    except Exception as exc:
        return {"status": "ERROR", "final_url": url, "title": "", "time_tags": 0, "json_ts": 0, "sample_time": "", "snippet": f"載入異常: {str(exc)[:120]}"}

    final_url = page.url
    title = (page.title() or "").strip()
    html = page.content() or ""
    body_text = ""
    try:
        body_text = (page.inner_text("body") or "").strip()
    except Exception:
        pass

    # 1. 檢查 <time datetime="..."> 標籤
    time_attrs = page.eval_on_selector_all("time", "els => els.map(e => e.getAttribute('datetime') || e.innerText || '')")
    valid_times = [t.strip() for t in time_attrs if t and t.strip()]

    # 2. 檢查 HTML 內嵌 JSON 時間戳（taken_at / creation_time）
    json_ts_matches = re.findall(r'"(?:taken_at|creation_time)"\s*:\s*(\d{10})', html)

    # 3. 判定狀態
    is_login_redirect = "/login" in final_url.lower()
    has_login_wall_text = bool(re.search(r"(Log in to Threads|登入 Threads|Log into Facebook|必須先登入|See more on Facebook)", body_text[:600], re.I))

    if is_login_redirect:
        status = "LOGIN_REDIRECT"
    elif valid_times or json_ts_matches:
        status = "OK_RENDERED"
    elif has_login_wall_text:
        status = "LOGIN_WALL"
    else:
        status = f"EMPTY_OR_BLOCKED(HTTP {http_code})"

    sample_time = valid_times[0] if valid_times else (
        datetime.fromtimestamp(int(json_ts_matches[0]), tz=TAIPEI_TZ).strftime("%Y-%m-%d %H:%M:%S")
        if json_ts_matches else ""
    )
    clean_snippet = re.sub(r"\s+", " ", body_text)[:120]

    return {
        "status": status,
        "http_code": http_code,
        "final_url": final_url,
        "title": title[:60],
        "time_tags": len(valid_times),
        "json_ts": len(json_ts_matches),
        "sample_time": sample_time,
        "snippet": clean_snippet,
    }


def main() -> None:
    now_str = datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d %H:%M:%S")
    results: List[Dict] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            locale="zh-TW",
            timezone_id="Asia/Taipei",
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()

        for t in SAMPLE_TARGETS:
            print(f"=== 抽測 {t['id']} {t['name']} ===", flush=True)
            th_res = probe_page(page, "Threads", t["threads_url"])
            print(f"  [Threads] status={th_res['status']} | time_tags={th_res['time_tags']} | json_ts={th_res['json_ts']} | sample={th_res['sample_time']}", flush=True)
            fb_res = probe_page(page, "Facebook", t["fb_url"])
            print(f"  [FB]      status={fb_res['status']} | time_tags={fb_res['time_tags']} | json_ts={fb_res['json_ts']} | sample={fb_res['sample_time']}", flush=True)
            results.append({"target": t, "threads": th_res, "fb": fb_res})

        browser.close()

    lines = [
        "# 2A 議員盯哨 — Playwright 3 人抽測體檢報表",
        "",
        f"- **執行時間：** {now_str}",
        "- **測試環境：** GitHub Actions (`ubuntu-latest`) + Chromium Headless（免登入）",
        "",
        "| 編號 | 姓名 | 平台 | 狀態 | `<time>` 數 | JSON 時間戳數 | 最新時間樣本 | 頁面標題／摘要片段 |",
        "| :--- | :--- | :--- | :--- | :---: | :---: | :--- | :--- |",
    ]
    for r in results:
        t = r["target"]
        for pname, key in [("Threads", "threads"), ("Facebook", "fb")]:
            d = r[key]
            lines.append(
                f"| {t['id']} | {t['name']} | {pname} | `{d['status']}` | {d['time_tags']} | {d['json_ts']} | "
                f"{d['sample_time'] or '-'} | {d['title']} / {d['snippet'][:50]} |"
            )

    report_md = "\n".join(lines) + "\n"
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report_md, encoding="utf-8")
    print("\n" + report_md, flush=True)

    gh_summary = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if gh_summary:
        with open(gh_summary, "a", encoding="utf-8") as sf:
            sf.write(report_md)


if __name__ == "__main__":
    main()
