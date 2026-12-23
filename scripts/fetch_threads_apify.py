import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

TAIPEI_TZ = timezone(timedelta(hours=8))
BASE_DIR = Path(__file__).resolve().parent
STATE_DIR = BASE_DIR / "state"
STATE_PATH = STATE_DIR / "threads_apify_state.json"

APIFY_TOKEN = os.environ.get("APIFY_TOKEN", "").strip()
GAS_API_URL = os.environ.get("GAS_API_URL", "").strip()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()

EXTRA_KEYWORDS = os.environ.get("EXTRA_KEYWORDS", "").strip()
MAX_POSTS_PER_KW = max(10, int(os.environ.get("MAX_POSTS_PER_KW", "20")))
MAX_AGE_HOURS = int(os.environ.get("MAX_AGE_HOURS", "24"))
SEARCH_FILTER = os.environ.get("SEARCH_FILTER", "recent").strip() or "recent"
ENABLE_REPLY_DEEPDIVE = os.environ.get("ENABLE_REPLY_DEEPDIVE", "true").lower() == "true"
DRY_RUN = os.environ.get("DRY_RUN", "false").lower() == "true"
JOB_ID = os.environ.get("JOB_ID", "").strip()

SEARCH_ACTOR_ID = "futurizerush~meta-threads-scraper"
REPLIES_ACTOR_ID = "futurizerush~threads-replies-scraper-zh-tw"

# 2B 預設 14 組高敏詞（與 MUSE 2B 基準對齊）
DEFAULT_KEYWORDS = [
    "北市地政局",
    "地政事務所 台北",
    "社子島",
    "北士科",
    "平均地權基金",
    "平權基金",
    "地面師 台北",
    "預售屋 紅單 台北",
    "實價登錄 蓋牌",
    "松山地政",
    "古亭地政",
    "建成地政",
    "士林地政",
    "中山地政",
    "大安地政",
]

TAIPEI_GEO_RE = re.compile(
    r"(台北|臺北|北市|中正區|大同區|中山區|松山區|大安區|萬華區|信義區|士林區|北投區|內湖區|南港區|文山區|"
    r"松山地政|古亭地政|建成地政|士林地政|中山地政|大安地政|社子島|北士科|地政局|開發總隊)"
)
OTHER_COUNTY_RE = re.compile(
    r"(新北|板橋|三重|新莊|中永和|桃園|青埔|竹北|新竹|台中|臺中|台南|臺南|高雄|基隆|宜蘭|彰化|嘉義|屏東)"
)
DIRECT_HIGH_SENS_RE = re.compile(
    r"(地政局|地政事務所|開發總隊|松山地政|古亭地政|建成地政|士林地政|中山地政|大安地政|平權基金|平均地權基金|地面師|社子島|北士科)"
)
MEDIA_INQUIRY_RE = re.compile(
    r"(記者|媒體|新聞台|新聞雲|電視台|東森|三立|民視|中天|TVBS|華視|台視|中視|年代|壹電視|聯合報|自由時報|中時|鏡週刊|ETtoday|NOWnews|"
    r"敝姓|請問可以授權|方便授權|請求授權|影音授權|圖片授權|可否引用|方便私訊|受訪|採訪)"
)
LAND_OFFICE_CLUE_RE = re.compile(
    r"(松山地政|古亭地政|建成地政|士林地政|中山地政|大安地政|松山|信義|南港|中正|文山|大同|萬華|士林|北投|中山|內湖|大安)"
)


def now_taipei() -> datetime:
    return datetime.now(TAIPEI_TZ)


def fmt_taipei(dt: datetime) -> str:
    return dt.astimezone(TAIPEI_TZ).strftime("%Y-%m-%d %H:%M:%S")


def load_state() -> Dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"seen_urls": {}}


def save_state(state: Dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    cutoff = (now_taipei() - timedelta(days=14)).timestamp()
    state["seen_urls"] = {k: v for k, v in state.get("seen_urls", {}).items() if v >= cutoff}
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def parse_apify_utc_time(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    s = str(val).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S UTC", "%Y-%m-%d %H:%M UTC", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).astimezone(TAIPEI_TZ)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TAIPEI_TZ)
    except ValueError:
        return None


def normalize_threads_url(url: str, username: str = "", post_code: str = "") -> str:
    if url:
        u = url.strip().replace("https://www.threads.net/", "https://www.threads.com/").split("?")[0]
        return u
    if username and post_code:
        return f"https://www.threads.com/@{username.lstrip('@')}/post/{post_code}"
    return ""


def run_apify_actor(actor_id: str, run_input: Dict, timeout_sec: int = 300) -> List[Dict]:
    """啟動 Apify Actor 並輪詢至完成，回傳 Dataset Items"""
    if not APIFY_TOKEN:
        raise RuntimeError("缺少環境變數 APIFY_TOKEN")

    start_url = f"https://api.apify.com/v2/acts/{actor_id}/runs"
    resp = requests.post(
        start_url,
        params={"token": APIFY_TOKEN},
        json=run_input,
        timeout=30,
    )
    if not resp.ok:
        raise RuntimeError(f"Apify {actor_id} HTTP {resp.status_code}：{resp.text[:500]}")
    run_data = resp.json().get("data", {})
    run_id = run_data.get("id")
    dataset_id = run_data.get("defaultDatasetId")
    if not run_id:
        raise RuntimeError(f"Apify 啟動失敗：{resp.text[:300]}")

    print(f"[APIFY] 已啟動 {actor_id} (run_id={run_id})", flush=True)
    deadline = time.time() + timeout_sec
    status = run_data.get("status", "RUNNING")

    while status in ("READY", "RUNNING") and time.time() < deadline:
        time.sleep(5)
        st_resp = requests.get(
            f"https://api.apify.com/v2/actor-runs/{run_id}",
            params={"token": APIFY_TOKEN},
            timeout=20,
        )
        st_resp.raise_for_status()
        run_data = st_resp.json().get("data", {})
        status = run_data.get("status", "UNKNOWN")
        dataset_id = run_data.get("defaultDatasetId", dataset_id)

    if status != "SUCCEEDED":
        raise RuntimeError(f"Apify {actor_id} 執行未成功（status={status}, run_id={run_id}）")

    items_resp = requests.get(
        f"https://api.apify.com/v2/datasets/{dataset_id}/items",
        params={"token": APIFY_TOKEN, "clean": "true"},
        timeout=60,
    )
    items_resp.raise_for_status()
    items = items_resp.json()
    return items if isinstance(items, list) else []


def strict_keyword_match(text: str, kw: str) -> bool:
    """嚴格比對關鍵字（消除 Threads 單字拆解雜訊如『社』『子』誤中）"""
    if not text or not kw:
        return False
    t_low = text.lower()
    terms = [p.strip().lower() for p in re.split(r"\s+", kw.strip()) if p.strip()]
    if not terms:
        return False
    return all(term in t_low for term in terms)



def report_urgent_crawl_result(
    status: str,
    raw_count: int = 0,
    inserted_count: int = 0,
    deepdive_count: int = 0,
    media_inquiry_count: int = 0,
    summary: str = "",
    error_msg: str = "",
) -> None:
    if DRY_RUN or not JOB_ID or not GAS_API_URL or not BOT_TOKEN:
        return
    try:
        resp = requests.post(
            GAS_API_URL,
            json={
                "action": "report_urgent_crawl_result",
                "bot_token": BOT_TOKEN,
                "job_id": JOB_ID,
                "crawler_type": "threads",
                "status": status,
                "raw_count": raw_count,
                "inserted_count": inserted_count,
                "deepdive_count": deepdive_count,
                "media_inquiry_count": media_inquiry_count,
                "summary": summary,
                "error_msg": error_msg,
            },
            timeout=90,
        )
        print(f"[REPORT] 回報脆急爬結果 ({JOB_ID})：HTTP {resp.status_code} {resp.text[:200]}", flush=True)
    except Exception as exc:
        print(f"[WARN] 回報脆急爬結果失敗：{exc}", flush=True)


def push_to_gas_staging(rows: List[Dict], status_code: str, summary: str) -> None:
    if DRY_RUN:
        print(f"[DRY_RUN] 略過寫入 GAS，預計寫入 {len(rows)} 筆｜{summary}", flush=True)
        for r in rows[:5]:
            print("  -", r.get("url"), "|", r.get("author"), "|", (r.get("content") or "")[:60], flush=True)
        return

    if not GAS_API_URL or not BOT_TOKEN:
        raise RuntimeError("缺少環境變數 GAS_API_URL 或 BOT_TOKEN")

    payload = {
        "action": "push_staging_inbox",
        "bot_token": BOT_TOKEN,
        "source_tag": "2B_apify_threads",
        "heartbeat_status": status_code,
        "heartbeat_note": summary,
        "items": rows,
    }
    resp = requests.post(GAS_API_URL, json=payload, timeout=90)
    resp.raise_for_status()
    res = resp.json()
    print(f"[GAS] push_staging_inbox 回覆：{res}", flush=True)


def deepdive_replies(post_urls: List[str]) -> Dict[str, Dict]:
    """第二段條件深挖留言：抓記者索授權與地所線索"""
    if not post_urls:
        return {}
    print(f"[DEEPDIVE] 針對 {len(post_urls)} 篇重點貼文啟動留言深挖...", flush=True)
    run_input = {
        "post_urls": post_urls,
        "max_replies": 30,
    }
    try:
        reply_items = run_apify_actor(REPLIES_ACTOR_ID, run_input, timeout_sec=180)
    except Exception as exc:
        print(f"[WARN] 留言深挖失敗（不影響主文入庫）：{exc}", flush=True)
        return {}

    result_map: Dict[str, Dict] = {}
    for rep in reply_items:
        parent_url = normalize_threads_url(
            rep.get("replied_to_post_url") or rep.get("parent_url") or rep.get("post_url") or ""
        )
        r_text = str(rep.get("text_content") or rep.get("text") or "").strip()
        r_user = str(rep.get("username") or "").strip()
        if not parent_url or not r_text:
            continue

        entry = result_map.setdefault(parent_url, {"media_hits": [], "office_clues": []})
        if MEDIA_INQUIRY_RE.search(r_text):
            entry["media_hits"].append(f"@{r_user}: {r_text[:80]}")
        elif LAND_OFFICE_CLUE_RE.search(r_text) and len(entry["office_clues"]) < 3:
            entry["office_clues"].append(f"@{r_user}: {r_text[:80]}")

    return result_map


def main() -> None:
    if EXTRA_KEYWORDS:
        keywords = [k.strip() for k in re.split(r"[,，、\n]+", EXTRA_KEYWORDS) if k.strip()][:5]
        mode_label = f"臨時急爬({','.join(keywords)})"
    else:
        keywords = DEFAULT_KEYWORDS
        mode_label = f"常態海巡({len(keywords)}詞)"

    start_date_str = (now_taipei() - timedelta(hours=MAX_AGE_HOURS)).strftime("%Y-%m-%d")
    cutoff_dt = now_taipei() - timedelta(hours=MAX_AGE_HOURS)
    state = load_state()
    seen_urls = state.setdefault("seen_urls", {})
    now_ts = now_taipei().timestamp()

    print(f"=== 2B Apify 脆海巡啟動｜{mode_label}｜起始日 {start_date_str}｜DRY_RUN={DRY_RUN} ===", flush=True)

    search_input = {
        "keywords": keywords,
        "max_posts": MAX_POSTS_PER_KW,
        "mode": "search",
        "search_filter": SEARCH_FILTER,
        "search_language": "chinese",
        "start_date": start_date_str,
    }

    try:
        raw_posts = run_apify_actor(SEARCH_ACTOR_ID, search_input, timeout_sec=360)
    except Exception as exc:
        print(f"[ERROR] Apify 主搜尋失敗：{exc}", flush=True)
        push_to_gas_staging([], "ERROR", f"{mode_label} Apify 執行失敗：{exc}")
        report_urgent_crawl_result("ERROR", 0, 0, 0, 0, "", str(exc))
        raise

    print(f"[APIFY] 原始抓回 {len(raw_posts)} 筆貼文，開始本機嚴格濾噪...", flush=True)

    candidates: List[Dict] = []
    deepdive_urls: List[str] = []

    for item in raw_posts:
        lang = str(item.get("language") or "").strip()
        if lang == "zh_CN":
            continue

        text = str(item.get("text_content") or "").strip()
        kw = str(item.get("search_keyword") or "").strip()
        if not text:
            continue

        # 嚴格關鍵字核對（排除 Threads 單字模糊匹配）
        if kw and not strict_keyword_match(text, kw):
            if not DIRECT_HIGH_SENS_RE.search(text):
                continue

        # 外縣市濾噪
        if OTHER_COUNTY_RE.search(text) and not TAIPEI_GEO_RE.search(text):
            continue

        pub_dt = parse_apify_utc_time(item.get("created_at"))
        if pub_dt and pub_dt < cutoff_dt:
            continue

        username = str(item.get("username") or "").strip()
        display_name = str(item.get("display_name") or username).strip()
        post_code = str(item.get("post_code") or "").strip()
        post_url = normalize_threads_url(str(item.get("post_url") or ""), username, post_code)
        if not post_url or post_url in seen_urls:
            continue

        reply_cnt = int(item.get("reply_count") or 0)
        like_cnt = int(item.get("like_count") or 0)
        view_cnt = int(item.get("view_count") or 0)

        candidates.append({
            "platform": "2b_threads",
            "keyword": kw or (keywords[0] if keywords else "脆海巡"),
            "author": f"{display_name} (@{username})" if username else display_name,
            "url": post_url,
            "published_at": fmt_taipei(pub_dt) if pub_dt else fmt_taipei(now_taipei()),
            "content": text[:1800],
            "reply_count": reply_cnt,
            "like_count": like_cnt,
            "view_count": view_cnt,
            "media_inquiry": bool(MEDIA_INQUIRY_RE.search(text)),
            "media_comment": "",
            "collected_at": fmt_taipei(now_taipei()),
        })

        # 第二段留言深挖門檻：留言 >= 3 則，或直接命中高敏詞
        if ENABLE_REPLY_DEEPDIVE and (reply_cnt >= 3 or (reply_cnt >= 1 and DIRECT_HIGH_SENS_RE.search(text))):
            if post_url not in deepdive_urls and len(deepdive_urls) < 10:
                deepdive_urls.append(post_url)

    # 執行第二段條件深挖留言
    reply_insights = deepdive_replies(deepdive_urls) if deepdive_urls else {}

    staging_rows: List[Dict] = []
    for c in candidates:
        u = c["url"]
        insight = reply_insights.get(u, {})
        media_hits = insight.get("media_hits", [])
        office_clues = insight.get("office_clues", [])

        if media_hits:
            c["media_inquiry"] = True
            c["media_comment"] = "；".join(media_hits[:2])

        extra_note = ""
        if office_clues:
            extra_note = "\n【留言補充線索】" + " / ".join(office_clues)

        engagement = f"讚:{c['like_count']} 回覆:{c['reply_count']} 瀏覽:{c['view_count']}"
        staging_rows.append({
            "platform": "Threads海巡",
            "keyword": c["keyword"],
            "author": c["author"],
            "url": u,
            "published_at": c["published_at"],
            "content": c["content"] + extra_note,
            "media_inquiry": "YES" if c["media_inquiry"] else "NO",
            "media_comment": c["media_comment"],
            "engagement_ref": engagement,
            "collected_at": c["collected_at"],
        })
        seen_urls[u] = now_ts

    media_inq_cnt = sum(1 for r in staging_rows if r.get("media_inquiry") == "YES")
    summary = f"{mode_label} 原始 {len(raw_posts)} 筆 -> 濾後 {len(staging_rows)} 筆（深挖留言 {len(deepdive_urls)} 篇）"
    print(f"=== {summary} ===", flush=True)
    push_to_gas_staging(staging_rows, "OK", summary)
    report_urgent_crawl_result(
        "OK",
        raw_count=len(raw_posts),
        inserted_count=len(staging_rows),
        deepdive_count=len(deepdive_urls),
        media_inquiry_count=media_inq_cnt,
        summary=summary,
    )
    if not DRY_RUN:
        save_state(state)


if __name__ == "__main__":
    main()
