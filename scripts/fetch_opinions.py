import gzip
import hashlib
import json
import os
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
import yaml
from bs4 import BeautifulSoup

TAIPEI_TZ = timezone(timedelta(hours=8))
BASE_DIR = Path(__file__).resolve().parent
SOURCES_PATH = BASE_DIR / "sources.yaml"
STATE_DIR = BASE_DIR / "state"
STATE_PATH = STATE_DIR / "crawler_state.json"

GAS_API_URL = os.environ.get("GAS_API_URL", "").strip()
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
PTT_OBSERVE_ONLY = os.environ.get("PTT_OBSERVE_ONLY", "true").lower() == "true"
EXTRA_KEYWORDS = os.environ.get("EXTRA_KEYWORDS", "").strip()
JOB_ID = os.environ.get("JOB_ID", "").strip()

SITEMAP_NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "news": "http://www.google.com/schemas/sitemap-news/0.9",
}

TAIPEI_GEO_RE = re.compile(
    r"(台北|臺北|北市|中正區|大同區|中山區|松山區|大安區|萬華區|信義區|士林區|北投區|內湖區|南港區|文山區|"
    r"松山地政|古亭地政|建成地政|士林地政|中山地政|大安地政|社子島|北士科|地政局|開發總隊)"
)
OTHER_COUNTY_RE = re.compile(r"(新北|板橋|三重|新莊|中永和|桃園|青埔|竹北|新竹|台中|臺中|台南|臺南|高雄|基隆|宜蘭|彰化)")
SHORT_WL_CONTEXT_RE = re.compile(r"(議員|議會|市府|北市|台北|臺北|地政|國民黨|民進黨|民眾黨|新黨|社民黨|委員會)")

# PTT 房板 4 道漏斗規則
PTT_ALLOW_TAGS = ("[請益]", "[心得]", "[閒聊]", "[抱怨]", "[情報]", "[爆卦]")
PTT_NOISE_RE = re.compile(r"(新青安|房貸|寬限期|多空|裝潢|驗屋|格局|風水|開箱)")
PTT_DIRECT_BUREAU_RE = re.compile(r"(北市地政局|台北市地政局|臺北市地政局|開發總隊|松山地政|古亭地政|建成地政|士林地政|中山地政|大安地政)")
PTT_PAIN_POINT_RE = re.compile(
    r"(地政局|地政事務所|實價登錄|預售屋契約|紅單|蓋牌|房仲|代書|地政士|包租代管|租賃糾紛|鑑界|過戶|"
    r"區段徵收|市地重劃|地籍異動即時通|檢舉|申訴|1999|消保官|違規|刁難|態度差|踢皮球|詐騙|地面師)"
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
    return {"seen_urls": {}, "source_last_success": {}, "ptt_observe_log": []}


def save_state(state: Dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    # 僅保留近 14 天的 seen_urls，避免快取檔無限膨脹
    cutoff = (now_taipei() - timedelta(days=14)).timestamp()
    state["seen_urls"] = {k: v for k, v in state.get("seen_urls", {}).items() if v >= cutoff}
    state["ptt_observe_log"] = state.get("ptt_observe_log", [])[-100:]
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_url(url: str) -> str:
    if not url:
        return ""
    parsed = urllib.parse.urlsplit(url.strip())
    q_pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
    clean_q = [(k, v) for k, v in q_pairs if not k.lower().startswith(("utm_", "fbclid", "gclid", "from"))]
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urllib.parse.urlencode(clean_q), ""))


def url_hash(url: str) -> str:
    return hashlib.sha256(normalize_url(url).encode("utf-8")).hexdigest()[:24]


def extract_date_from_url(url: str) -> Optional[datetime]:
    m = re.search(r"/(20\d{2})[/-]?(\d{2})[/-]?(\d{2})(?:/|\b)", url)
    if not m:
        return None
    try:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 8, 0, tzinfo=TAIPEI_TZ)
    except ValueError:
        return None


def parse_any_datetime(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    s = val.strip()
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TAIPEI_TZ)
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(TAIPEI_TZ)
    except Exception:
        return None


def fetch_gas_config() -> Dict:
    if not GAS_API_URL or not BOT_TOKEN:
        raise RuntimeError("缺少環境變數 GAS_API_URL 或 BOT_TOKEN")
    resp = requests.post(
        GAS_API_URL,
        json={"action": "get_engine_config", "bot_token": BOT_TOKEN},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(f"取得 GAS 設定失敗：{data}")
    return data


def http_get_bytes(
    url: str,
    headers: Dict,
    timeout: int = 12,
    cookies: Optional[Dict] = None,
    retries: int = 1,
) -> Optional[bytes]:
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, headers=headers, cookies=cookies, timeout=timeout)
            resp.raise_for_status()
            content = resp.content
            if url.endswith(".gz") or content[:2] == b"\x1f\x8b":
                content = gzip.decompress(content)
            return content
        except Exception as exc:
            if attempt < retries:
                time.sleep(1.5)
                continue
            print(f"[WARN] GET 失敗 {url}: {exc}", flush=True)
            return None
    return None


def parse_rss_feed(url: str, source_name: str, headers: Dict, timeout: int) -> List[Dict]:
    raw = http_get_bytes(url, headers, timeout, retries=1)
    if not raw:
        return []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        print(f"[WARN] RSS XML 解析失敗 {url}: {exc}", flush=True)
        return []

    items = []
    for node in root.findall(".//item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        desc_raw = node.findtext("description") or ""
        desc = BeautifulSoup(desc_raw, "html.parser").get_text(" ", strip=True)
        pub_dt = extract_date_from_url(link) or parse_any_datetime(node.findtext("pubDate"))
        if title and link:
            items.append({
                "source_type": "網路新聞",
                "source_detail": source_name,
                "title": title,
                "content": desc[:2000] or title,
                "url": normalize_url(link),
                "published_dt": pub_dt,
            })
    return items


def parse_news_sitemap(url: str, source_name: str, headers: Dict, timeout: int, cutoff_dt: datetime, depth: int = 0) -> List[Dict]:
    if depth > 2:
        return []
    raw = http_get_bytes(url, headers, timeout, retries=1)
    if not raw:
        return []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        print(f"[WARN] Sitemap XML 解析失敗 {url}: {exc}", flush=True)
        return []

    tag = root.tag.lower()
    items: List[Dict] = []

    if tag.endswith("sitemapindex"):
        for sm in root.findall("sm:sitemap", SITEMAP_NS):
            loc = sm.findtext("sm:loc", default="", namespaces=SITEMAP_NS).strip()
            if loc and "news" in loc.lower():
                items.extend(parse_news_sitemap(loc, source_name, headers, timeout, cutoff_dt, depth + 1))
        return items

    for url_el in root.findall("sm:url", SITEMAP_NS):
        link = url_el.findtext("sm:loc", default="", namespaces=SITEMAP_NS).strip()
        if not link:
            continue
        news_el = url_el.find("news:news", SITEMAP_NS)
        title = ""
        pub_dt = None
        if news_el is not None:
            title = news_el.findtext("news:title", default="", namespaces=SITEMAP_NS).strip()
            pub_str = news_el.findtext("news:publication_date", default="", namespaces=SITEMAP_NS).strip()
            pub_dt = parse_any_datetime(pub_str)

        # 嚴守鐵律：絕不退回使用 <lastmod>，僅嘗試從 URL 抽日期
        if pub_dt is None:
            pub_dt = extract_date_from_url(link)

        if pub_dt and pub_dt < cutoff_dt:
            continue
        if title:
            items.append({
                "source_type": "網路新聞",
                "source_detail": source_name,
                "title": title,
                "content": title,
                "url": normalize_url(link),
                "published_dt": pub_dt,
            })
    return items


def build_gnews_rss_url(query: str) -> str:
    encoded = urllib.parse.quote_plus(f"{query} when:2d")
    return f"https://news.google.com/rss/search?q={encoded}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"


def fetch_ptt_home_sale(board: str, pages: int, headers: Dict, timeout: int) -> List[Dict]:
    """PTT home-sale 4 道漏斗爬蟲（含 500 重試）"""
    cookies = {"over18": "1"}
    next_url = f"https://www.ptt.cc/bbs/{board}/index.html"
    matched_items: List[Dict] = []

    for _ in range(pages):
        raw = http_get_bytes(next_url, headers, timeout, cookies=cookies, retries=2)
        if not raw:
            break
        soup = BeautifulSoup(raw.decode("utf-8", errors="ignore"), "html.parser")

        for ent in soup.select("div.r-ent"):
            a_tag = ent.select_one("div.title a")
            if not a_tag:
                continue
            title = a_tag.get_text(strip=True)
            link = "https://www.ptt.cc" + a_tag.get("href", "")
            nrec_text = (ent.select_one("div.nrec").get_text(strip=True) if ent.select_one("div.nrec") else "")
            push_num = 100 if nrec_text == "爆" else (int(nrec_text) if nrec_text.isdigit() else 0)
            is_boo_heavy = nrec_text.startswith("X")

            # 第 1 道：標題分類與雜訊硬擋
            if title.startswith("Re:"):
                continue
            if title.startswith("[新聞]") and push_num < 100:
                continue
            if not any(title.startswith(tag) for tag in PTT_ALLOW_TAGS) and not title.startswith("[新聞]"):
                continue
            if PTT_NOISE_RE.search(title) and not PTT_PAIN_POINT_RE.search(title):
                continue
            if OTHER_COUNTY_RE.search(title) and not TAIPEI_GEO_RE.search(title):
                continue

            # 抓內文前 500 字做第 2、3 道判斷
            art_raw = http_get_bytes(link, headers, timeout, cookies=cookies, retries=1)
            if not art_raw:
                continue
            art_soup = BeautifulSoup(art_raw.decode("utf-8", errors="ignore"), "html.parser")
            main_el = art_soup.select_one("#main-content")
            if not main_el:
                continue

            pushes = main_el.select("div.push")
            total_comments = len(pushes)
            boo_count = sum(1 for p in pushes if "噓" in (p.select_one(".push-tag").get_text() if p.select_one(".push-tag") else ""))

            body_text = main_el.get_text("\n", strip=True).split("※ 發信站")[0][:1200]
            check_text = title + "\n" + body_text[:500]

            # 第 2 道：北市地理 × 地政痛點雙重交集
            if not (TAIPEI_GEO_RE.search(check_text) and PTT_PAIN_POINT_RE.search(check_text)):
                continue

            # 第 3 道：點名直通（門檻 0） vs 一般爭議熱度門檻
            direct_hit = bool(PTT_DIRECT_BUREAU_RE.search(check_text))
            heat_hit = (push_num >= 20) or (boo_count >= 10) or is_boo_heavy or (total_comments >= 30)
            if not (direct_hit or heat_hit):
                continue

            matched_items.append({
                "source_type": "PTT房板",
                "source_detail": f"PTT {board}",
                "title": title,
                "content": f"【熱度：推 {push_num} / 噓 {boo_count} / 總留言 {total_comments}】\n{body_text}",
                "url": normalize_url(link),
                "published_dt": now_taipei(),
                "flags": "[PTT前置雷達]" + (" [點名直通]" if direct_hit else ""),
            })
            time.sleep(0.3)

        prev_btn = soup.select_one("div.btn-group-paging a:nth-of-type(2)")
        if not prev_btn or not prev_btn.get("href"):
            break
        next_url = "https://www.ptt.cc" + prev_btn["href"]

    return matched_items


def parse_safe_weight(val) -> float:
    try:
        w = float(val)
        return w if w > 0 else 1.0
    except (TypeError, ValueError):
        return 1.0


def split_whitelist_handles(raw_handle: str) -> List[str]:
    return [h.strip().lower() for h in re.split(r"[,，\s]+", str(raw_handle or "")) if len(h.strip()) >= 4]


def pass_local_hard_filter(item: Dict, include_kws: List[str], exclude_kws: List[str], high_priority_names: List[str]) -> bool:
    text = f"{item.get('title', '')}\n{item.get('content', '')}"
    has_short_ctx = bool(SHORT_WL_CONTEXT_RE.search(text))
    for w in high_priority_names:
        name = (w or "").strip()
        if not name or name not in text:
            continue
        if len(name) <= 2 and not has_short_ctx:
            continue
        return True
    if any(ex and ex in text for ex in exclude_kws) and not TAIPEI_GEO_RE.search(text):
        return False
    if OTHER_COUNTY_RE.search(text) and not TAIPEI_GEO_RE.search(text):
        return False
    if include_kws and not any(kw in text for kw in include_kws):
        return False
    return True



def report_urgent_crawl_result(
    status: str,
    raw_count: int = 0,
    inserted_count: int = 0,
    filtered_count: int = 0,
    summary: str = "",
    error_msg: str = "",
) -> None:
    if not JOB_ID or not GAS_API_URL or not BOT_TOKEN:
        return
    try:
        resp = requests.post(
            GAS_API_URL,
            json={
                "action": "report_urgent_crawl_result",
                "bot_token": BOT_TOKEN,
                "job_id": JOB_ID,
                "crawler_type": "news",
                "status": status,
                "raw_count": raw_count,
                "inserted_count": inserted_count,
                "filtered_count": filtered_count,
                "summary": summary,
                "error_msg": error_msg,
            },
            timeout=60,
        )
        print(f"[REPORT] 回報急爬結果 ({JOB_ID})：HTTP {resp.status_code} {resp.text[:200]}", flush=True)
    except Exception as exc:
        print(f"[WARN] 回報急爬結果失敗：{exc}", flush=True)


def post_ingest_batch(items: List[Dict], batch_size: int = 5) -> Tuple[int, int, int]:
    total_inserted = 0
    total_filtered = 0
    failed_batches = 0
    for i in range(0, len(items), batch_size):
        batch_no = i // batch_size + 1
        chunk = items[i : i + batch_size]
        try:
            resp = requests.post(
                GAS_API_URL,
                json={"action": "ingest_batch", "bot_token": BOT_TOKEN, "items": chunk},
                timeout=150,
            )
            resp.raise_for_status()
            res = resp.json()
            total_inserted += int(res.get("inserted", 0))
            total_filtered += int(res.get("filtered_out", 0))
            print(
                f"[BATCH {batch_no}] 送出 {len(chunk)} 則 -> "
                f"入庫 {res.get('inserted', 0)} / 濾除 {res.get('filtered_out', 0)} / 重複 {res.get('skipped_dup', 0)}",
                flush=True,
            )
        except Exception as exc:
            failed_batches += 1
            print(f"[WARN] [BATCH {batch_no}] 送出異常（已略過續跑下一批）：{exc}", flush=True)
    return total_inserted, total_filtered, failed_batches


def main() -> None:
    cfg_yaml = yaml.safe_load(SOURCES_PATH.read_text(encoding="utf-8"))
    defaults = cfg_yaml.get("polling_defaults", {})
    headers = {"User-Agent": defaults.get("user_agent", "Mozilla/5.0")}
    timeout = int(defaults.get("timeout_sec", 12))
    max_age_days = int(defaults.get("max_age_days", 3))
    batch_size = int(defaults.get("batch_size", 5))
    cutoff_dt = now_taipei() - timedelta(days=max_age_days)

    print("1. 正在從 GAS 拉取最新關鍵字與白名單（SSOT）...", flush=True)
    engine_cfg = fetch_gas_config()
    include_kws = engine_cfg.get("include_keywords", [])
    exclude_kws = engine_cfg.get("exclude_keywords", [])
    raw_whitelist = [w for w in engine_cfg.get("whitelist", []) if isinstance(w, dict)]
    high_priority_names = [
        str(w.get("name", "")).strip()
        for w in raw_whitelist
        if str(w.get("name", "")).strip() and parse_safe_weight(w.get("weight", 1)) >= 2
    ]
    print(
        f"   取得 include={len(include_kws)}、exclude={len(exclude_kws)}、"
        f"whitelist={len(raw_whitelist)}（高權重>=2：{len(high_priority_names)}）",
        flush=True,
    )

    state = load_state()
    seen_urls = state.setdefault("seen_urls", {})
    last_success = state.setdefault("source_last_success", {})
    now_ts = now_taipei().timestamp()

    raw_candidates: List[Dict] = []
    ptt_candidates: List[Dict] = []
    zero_yield_alerts: List[str] = []

    # 1.5 幕僚端「臨時關鍵字急爬」模式（有傳入 EXTRA_KEYWORDS 時，僅火速針對指定詞跑 Google News 急抓）
    if EXTRA_KEYWORDS:
        temp_kws = [k.strip() for k in re.split(r"[,，、\n]+", EXTRA_KEYWORDS) if k.strip()][:5]
        print(f"⚡ 啟動【臨時關鍵字急爬模式】：{temp_kws} (job_id={JOB_ID or 'manual'})", flush=True)
        urgent_to_send: List[Dict] = []
        total_raw_fetched = 0
        MAX_ITEMS_PER_TEMP_KW = 15
        try:
            for kw in temp_kws:
                q_str = kw if ("台北" in kw or "臺北" in kw or "北市" in kw) else f"{kw} (台北 OR 北市)"
                g_url = build_gnews_rss_url(q_str)
                fetched = parse_rss_feed(g_url, f"臨時急爬:{kw}", headers, timeout)
                total_raw_fetched += len(fetched)
                print(f"[TEMP_CRAWL] 關鍵字「{kw}」原始抓取 {len(fetched)} 則（單詞上限 {MAX_ITEMS_PER_TEMP_KW} 則）", flush=True)
                kept_for_kw = 0
                for item in fetched:
                    if kept_for_kw >= MAX_ITEMS_PER_TEMP_KW:
                        break
                    u_key = url_hash(item["url"])
                    if u_key in seen_urls:
                        continue
                    pub_dt = item.get("published_dt")
                    if pub_dt and pub_dt < cutoff_dt:
                        continue
                    text = f"{item.get('title', '')}\n{item.get('content', '')}"
                    if OTHER_COUNTY_RE.search(text) and not TAIPEI_GEO_RE.search(text):
                        continue
                    seen_urls[u_key] = now_ts
                    kept_for_kw += 1
                    urgent_to_send.append({
                        "source_type": "網路新聞",
                        "source_detail": f"臨時急爬({kw})",
                        "title": item["title"],
                        "content": item["content"],
                        "url": item["url"],
                        "author": item["source_detail"],
                        "published_at": fmt_taipei(pub_dt) if pub_dt else "",
                        "flags": f"[臨時急爬:{kw}]" + (" [無原始發文日]" if pub_dt is None else ""),
                        "skip_keyword_gate": True,
                    })
            print(f"=== 臨時急爬篩選完成：準備送出 {len(urgent_to_send)} 則至 GAS ===", flush=True)
            ins, flt, failed = (0, 0, 0)
            if urgent_to_send:
                ins, flt, failed = post_ingest_batch(urgent_to_send, batch_size=batch_size)
                print(f"=== 臨時急爬入庫完成：入庫 {ins} 則／AI 濾除 {flt} 則／異常批次 {failed} ===", flush=True)
            save_state(state)
            summary_str = f"原始 {total_raw_fetched} 筆 -> 入庫 {ins} 筆（濾除 {flt} 筆）"
            report_urgent_crawl_result("OK", total_raw_fetched, ins, flt, summary_str)
            print("=== crawler_state.json 已儲存完成（臨時急爬結束） ===", flush=True)
            return
        except Exception as exc:
            report_urgent_crawl_result("ERROR", total_raw_fetched, 0, 0, "", str(exc))
            raise

    # 2. Google News 主題分包查詢
    for gq in cfg_yaml.get("gnews_topic_queries", []):
        g_url = build_gnews_rss_url(gq["query"])
        fetched = parse_rss_feed(g_url, gq["name"], headers, timeout)
        print(f"[SOURCE] {gq['name']}: 原始抓取 {len(fetched)} 則", flush=True)
        raw_candidates.extend(fetched)

    # 3. 各媒體與社群來源
    for src in cfg_yaml.get("sources", []):
        sid = src["id"]
        sname = src["name"]
        stype = src["type"]
        fetched: List[Dict] = []

        if stype == "rss":
            for u in src.get("urls", []):
                fetched.extend(parse_rss_feed(u, sname, headers, timeout))
        elif stype == "sitemap_news":
            for u in src.get("urls", []):
                fetched.extend(parse_news_sitemap(u, sname, headers, timeout, cutoff_dt))
        elif stype == "gnews_site":
            q = f"site:{src['site_domain']} {src.get('extra_query', '')}".strip()
            fetched.extend(parse_rss_feed(build_gnews_rss_url(q), sname, headers, timeout))
        elif stype == "ptt_home_sale":
            fetched = fetch_ptt_home_sale(src.get("board", "home-sale"), int(src.get("pages", 3)), headers, timeout)

        # 若主要媒體抓到 0 筆且有設定 fallback_domain，自動降級改走 Google News site:
        if len(fetched) == 0 and src.get("fallback_domain"):
            fb_q = f"site:{src['fallback_domain']} (台北 OR 北市 OR 地政)"
            fetched = parse_rss_feed(build_gnews_rss_url(fb_q), f"{sname}(備援)", headers, timeout)
            print(f"[FALLBACK] {sname} 切換備援抓取：{len(fetched)} 則", flush=True)
        else:
            print(f"[SOURCE] {sname}: 原始抓取 {len(fetched)} 則", flush=True)

        # 零產出健康度監控（上班日超過 24 小時為 0 則標記告警）
        if len(fetched) > 0:
            last_success[sid] = now_ts
        elif src.get("monitor_zero_yield") and now_taipei().weekday() < 5:
            prev_ts = last_success.get(sid, 0)
            if prev_ts > 0 and (now_ts - prev_ts) > 86400:
                zero_yield_alerts.append(f"{sname} ({sid}) 已超過 24 小時零產出")

        if stype == "ptt_home_sale":
            ptt_candidates.extend(fetched)
        else:
            raw_candidates.extend(fetched)

    # 4. 本機硬篩、3 天時間窗與 URL 去重
    to_send: List[Dict] = []
    for item in raw_candidates:
        u_key = url_hash(item["url"])
        if u_key in seen_urls:
            continue

        pub_dt = item.get("published_dt")
        if pub_dt and pub_dt < cutoff_dt:
            continue

        if not pass_local_hard_filter(item, include_kws, exclude_kws, high_priority_names):
            continue

        seen_urls[u_key] = now_ts
        flags = item.get("flags", "")
        if pub_dt is None:
            flags = (flags + " [無原始發文日]").strip()

        to_send.append({
            "source_type": item["source_type"],
            "source_detail": item["source_detail"],
            "title": item["title"],
            "content": item["content"],
            "url": item["url"],
            "author": item["source_detail"],
            "published_at": fmt_taipei(pub_dt) if pub_dt else "",
            "flags": flags,
        })

    # 5. PTT 房板處理（首週觀察模式 vs 正式送案）
    for p_item in ptt_candidates:
        u_key = url_hash(p_item["url"])
        if u_key in seen_urls:
            continue
        seen_urls[u_key] = now_ts

        if PTT_OBSERVE_ONLY:
            print(f"[PTT觀察模式] 命中：{p_item['title']} | {p_item['url']}", flush=True)
            state.setdefault("ptt_observe_log", []).append({
                "time": fmt_taipei(now_taipei()),
                "title": p_item["title"],
                "url": p_item["url"],
                "flags": p_item.get("flags", ""),
            })
        else:
            to_send.append({
                "source_type": p_item["source_type"],
                "source_detail": p_item["source_detail"],
                "title": p_item["title"],
                "content": p_item["content"],
                "url": p_item["url"],
                "author": "PTT網友",
                "published_at": fmt_taipei(p_item["published_dt"]),
                "flags": p_item.get("flags", "[PTT前置雷達]"),
            })

    print(f"\n=== 篩選完成：準備分批送出 {len(to_send)} 則至 GAS（每批 {batch_size} 則） ===", flush=True)
    if to_send:
        ins, flt, failed = post_ingest_batch(to_send, batch_size=batch_size)
        print(f"=== 本輪入庫完成：入庫 {ins} 則／AI 濾除 {flt} 則／異常批次 {failed} ===", flush=True)

    if zero_yield_alerts:
        print("\n[⚠️ ZERO-YIELD ALERT] 偵測到以下主力來源異常：", flush=True)
        for msg in zero_yield_alerts:
            print("  -", msg, flush=True)

    save_state(state)
    print("=== crawler_state.json 已儲存完成 ===", flush=True)


if __name__ == "__main__":
    main()
