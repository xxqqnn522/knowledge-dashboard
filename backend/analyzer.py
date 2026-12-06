"""Multi-platform data fusion, blue-ocean heuristics, price analysis & sentiment."""

import json
import math
import os
import statistics
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import config
from .storage import DashboardStorage

# Fallback dataset matching js/data.js for offline / zero-network mode
MOCK: Dict[str, Any] = {
    "kpis": {
        "totalContents": 1286430,
        "domains": 12,
        "comments": 4582910,
        "todayNew": 8642,
        "platforms": 5,
    },
    "domainRanking": [
        {"name": "AI人工智能", "heat": 96.8},
        {"name": "考研考公", "heat": 92.4},
        {"name": "编程技术", "heat": 89.5},
        {"name": "职场技能", "heat": 85.1},
        {"name": "理财投资", "heat": 81.7},
        {"name": "心理成长", "heat": 77.3},
        {"name": "外语学习", "heat": 74.6},
        {"name": "亲子教育", "heat": 70.2},
        {"name": "健康养生", "heat": 67.9},
        {"name": "设计创意", "heat": 63.5},
        {"name": "法律常识", "heat": 58.4},
        {"name": "历史人文", "heat": 54.8},
    ],
    "platformDistribution": [
        {"name": "B站", "value": 680},
        {"name": "稀土掘金", "value": 276},
        {"name": "喜马拉雅", "value": 216},
        {"name": "微信读书", "value": 216},
        {"name": "CSDN", "value": 240},
    ],
    "priceVsSales": {
        "buckets": ["1-19.9元", "20-39元", "40-69元", "70-129元", "130元+"],
        "salesVolume": [42, 48, 35, 19, 8],
        "conversionRate": [78.5, 86.2, 74.8, 62.6, 51.4],
        "yLeftName": "课程样本(门)",
        "yRightName": "均单热度",
        "barName": "付费课程/书籍数",
        "lineName": "均单热度指数",
    },
    "trend": {
        "months": [
            "12月", "1月", "2月", "3月", "4月", "5月",
            "6月", "7月", "8月", "9月", "10月", "11月",
        ],
        "top5Domains": ["AI人工智能", "考研考公", "编程技术", "职场技能", "理财投资"],
        "average": [68, 69, 71, 73, 74, 75, 76, 77, 79, 81, 82, 84],
        "seriesByDomain": {
            "AI人工智能": [78, 80, 82, 85, 88, 90, 91, 93, 94, 95, 96, 97],
            "考研考公": [88, 72, 74, 79, 82, 84, 86, 89, 91, 93, 94, 92],
            "编程技术": [82, 81, 83, 86, 85, 87, 86, 88, 89, 90, 89, 90],
            "职场技能": [74, 76, 81, 84, 82, 80, 81, 82, 84, 85, 84, 85],
            "理财投资": [76, 78, 75, 77, 79, 78, 80, 79, 81, 83, 82, 82],
            "心理成长": [69, 70, 72, 73, 74, 75, 74, 76, 77, 76, 78, 77],
            "外语学习": [70, 71, 73, 74, 72, 73, 75, 76, 74, 75, 74, 75],
            "亲子教育": [64, 66, 68, 67, 69, 70, 71, 72, 70, 69, 70, 70],
            "健康养生": [62, 64, 65, 64, 66, 65, 67, 68, 67, 68, 69, 68],
            "设计创意": [59, 60, 61, 62, 61, 63, 62, 64, 63, 64, 63, 64],
            "法律常识": [52, 53, 55, 56, 55, 57, 56, 58, 57, 58, 59, 58],
            "历史人文": [50, 51, 52, 53, 52, 54, 53, 55, 54, 55, 56, 55],
        },
        "note": "历史快照积累中，暂用示例趋势",
    },
    "keywords": [
        {"name": "AI智能体", "heat": 98, "category": "AI人工智能"},
        {"name": "提示词工程", "heat": 94, "category": "AI人工智能"},
        {"name": "公考行测技巧", "heat": 91, "category": "考研考公"},
        {"name": "Python自动化", "heat": 88, "category": "编程技术"},
        {"name": "副业变现", "heat": 86, "category": "职场技能"},
        {"name": "大模型微调", "heat": 85, "category": "AI人工智能"},
        {"name": "ETF定投策略", "heat": 82, "category": "理财投资"},
        {"name": "考研英语长难句", "heat": 80, "category": "考研考公"},
        {"name": "Excel高阶函数", "heat": 78, "category": "职场技能"},
        {"name": "情绪价值与沟通", "heat": 76, "category": "心理成长"},
        {"name": "雅思口语模板", "heat": 74, "category": "外语学习"},
        {"name": "全栈开发实战", "heat": 73, "category": "编程技术"},
        {"name": "自媒体IP起号", "heat": 71, "category": "职场技能"},
        {"name": "睡眠改善训练", "heat": 69, "category": "健康养生"},
        {"name": "儿童专注力", "heat": 68, "category": "亲子教育"},
        {"name": "劳动法维权", "heat": 66, "category": "法律常识"},
        {"name": "AIGC商业海报", "heat": 65, "category": "设计创意"},
        {"name": "基金资产配置", "heat": 63, "category": "理财投资"},
        {"name": "焦虑自我疗愈", "heat": 61, "category": "心理成长"},
        {"name": "资治通鉴精读", "heat": 58, "category": "历史人文"},
        {"name": "RAG知识库", "heat": 84, "category": "AI人工智能"},
        {"name": "面试结构化", "heat": 75, "category": "考研考公"},
    ],
    "blueOcean": [
        [91, 24, 92, "企业级RAG知识库实战", "AI人工智能"],
        [86, 28, 88, "AI工作流与办公提效", "AI人工智能"],
        [82, 31, 84, "非技术岗Python自动化", "编程技术"],
        [79, 22, 81, "银发族智能设备教学", "亲子教育"],
        [76, 35, 78, "职场劳动仲裁实操课", "法律常识"],
        [88, 39, 85, "选调生面试情景模拟", "考研考公"],
        [72, 26, 74, "医美/健康消费避坑", "健康养生"],
        [84, 76, 90, "考研英语政治全科", "考研考公"],
        [89, 82, 93, "Python基础入门班", "编程技术"],
        [78, 72, 80, "小红书图文起号课", "职场技能"],
        [68, 65, 71, "基金股票入门科普", "理财投资"],
        [54, 58, 60, "通用PPT美化教程", "设计创意"],
        [62, 33, 66, "小语种跨境商务口语", "外语学习"],
        [48, 40, 52, "中国近代史通识精讲", "历史人文"],
        [74, 41, 77, "高敏感人群情绪管理", "心理成长"],
    ],
    "sentimentByDomain": [
        {"domain": "AI人工智能", "positive": 74, "neutral": 18, "negative": 8},
        {"domain": "编程技术", "positive": 69, "neutral": 20, "negative": 11},
        {"domain": "考研考公", "positive": 64, "neutral": 21, "negative": 15},
        {"domain": "职场技能", "positive": 58, "neutral": 24, "negative": 18},
        {"domain": "理财投资", "positive": 46, "neutral": 26, "negative": 28},
        {"domain": "心理成长", "positive": 71, "neutral": 19, "negative": 10},
        {"domain": "外语学习", "positive": 67, "neutral": 22, "negative": 11},
        {"domain": "亲子教育", "positive": 62, "neutral": 23, "negative": 15},
        {"domain": "健康养生", "positive": 66, "neutral": 20, "negative": 14},
        {"domain": "设计创意", "positive": 68, "neutral": 21, "negative": 11},
        {"domain": "法律常识", "positive": 73, "neutral": 18, "negative": 9},
        {"domain": "历史人文", "positive": 79, "neutral": 15, "negative": 6},
    ],
    "recommendations": [
        {"rank": 1, "topic": "企业级RAG知识库搭建实战", "domain": "AI人工智能", "demand": 95, "competition": "极低", "stars": 5, "platform": "稀土掘金"},
        {"rank": 2, "topic": "零基础AI工作流与办公提效", "domain": "AI人工智能", "demand": 92, "competition": "较低", "stars": 5, "platform": "B站"},
        {"rank": 3, "topic": "选调生结构化面试真题精拆", "domain": "考研考公", "demand": 89, "competition": "较低", "stars": 5, "platform": "B站"},
        {"rank": 4, "topic": "财务/运营岗Python自动化脚本", "domain": "编程技术", "demand": 87, "competition": "低", "stars": 4.5, "platform": "CSDN"},
        {"rank": 5, "topic": "职场劳动法与社保维权全攻略", "domain": "法律常识", "demand": 83, "competition": "极低", "stars": 4.5, "platform": "喜马拉雅"},
        {"rank": 6, "topic": "高敏感人群职场抗压与边界感", "domain": "心理成长", "demand": 80, "competition": "较低", "stars": 4.5, "platform": "微信读书"},
        {"rank": 7, "topic": "家庭ETF稳健资产配置实盘", "domain": "理财投资", "demand": 78, "competition": "中等", "stars": 4, "platform": "微信读书"},
        {"rank": 8, "topic": "外贸B2B实用商务口语场景课", "domain": "外语学习", "demand": 75, "competition": "低", "stars": 4, "platform": "喜马拉雅"},
        {"rank": 9, "topic": "儿童阅读习惯与专注力养成", "domain": "亲子教育", "demand": 73, "competition": "较低", "stars": 4, "platform": "喜马拉雅"},
        {"rank": 10, "topic": "AIGC电商详情页与海报工作流", "domain": "设计创意", "demand": 71, "competition": "中等", "stars": 4, "platform": "B站"},
    ],
}

PLATFORM_WEIGHTS = {
    "B站": 0.34,
    "喜马拉雅": 0.22,
    "微信读书": 0.20,
    "稀土掘金": 0.14,
    "CSDN": 0.10,
}

POSITIVE_WORDS = [
    "好", "棒", "感谢", "谢谢", "有用", "学到", "干货", "清晰", "牛", "赞",
    "收藏了", "受益", "支持", "喜欢", "厉害", "通俗易懂", "不错", "实用", "良心",
    "宝藏", "神仙", "救命", "太强", "讲得好", "明白", "懂了", "推荐", "给力",
    "佩服", "认真", "细致", "精彩", "收获", "满分", "优质", "值得", "爱了",
    "超赞", "清晰明了", "醍醐灌顶", "入门神课",
]

NEGATIVE_WORDS = [
    "差", "垃圾", "骗", "割韭菜", "广告", "失望", "没用", "水", "智商税",
    "难懂", "退钱", "浪费", "敷衍", "无语", "坑", "太水", "听不懂", "照本宣科",
    "忽悠", "夸张", "差评", "不好", "套路", "营销", "卖课", "劝退", "废话",
    "拖沓", "混乱", "看不懂", "失望透顶", "虚假", "鸡肋", "过时", "翻车",
    "烦", "糊弄", "太贵", "不值", "避坑",
]


def _raw_heat(items: List[Dict[str, Any]]) -> float:
    return float(
        sum(
            int(v.get("views") or v.get("play") or 0)
            + 20 * int(v.get("comments") or v.get("review") or 0)
            + 5 * int(v.get("favorites") or 0)
            + 3 * int(v.get("likes") or v.get("like") or 0)
            for v in items
        )
    )


def _log_minmax(values: List[float], low: float, high: float) -> List[float]:
    if not values:
        return []
    logs = [math.log10(max(1.0, v)) for v in values]
    mn, mx = min(logs), max(logs)
    if mx - mn < 1e-9:
        mid = round((low + high) / 2.0, 1)
        return [mid for _ in values]
    return [round(low + (high - low) * (lv - mn) / (mx - mn), 1) for lv in logs]


def _linear_minmax(values: List[float], low: float, high: float) -> List[float]:
    if not values:
        return []
    mn, mx = min(values), max(values)
    if mx - mn < 1e-9:
        mid = round((low + high) / 2.0, 1)
        return [mid for _ in values]
    return [round(low + (high - low) * (v - mn) / (mx - mn), 1) for v in values]


def score_comment(text: str) -> str:
    pos = sum(1 for w in POSITIVE_WORDS if w in text)
    neg = sum(1 for w in NEGATIVE_WORDS if w in text)
    if pos - neg > 0:
        return "positive"
    if pos - neg < 0:
        return "negative"
    return "neutral"


def _competition_label(supply: float) -> str:
    if supply < 30:
        return "极低"
    if supply < 42:
        return "低"
    if supply < 55:
        return "较低"
    if supply < 70:
        return "中等"
    return "较高"


def _build_live_price_vs_sales(
    paid_rows: List[Dict[str, Any]],
) -> Tuple[Optional[Dict[str, Any]], str]:
    """Aggregate real paid courses/books/albums into 5 price tiers."""
    if len(paid_rows) < 12:
        return None, "mock"

    buckets = ["1-19.9元", "20-39元", "40-69元", "70-129元", "130元+"]
    grouped: List[List[Dict[str, Any]]] = [[] for _ in buckets]
    for item in paid_rows:
        p = float(item.get("price") or 0.0)
        if p <= 0:
            continue
        if p < 20:
            grouped[0].append(item)
        elif p < 40:
            grouped[1].append(item)
        elif p < 70:
            grouped[2].append(item)
        elif p < 130:
            grouped[3].append(item)
        else:
            grouped[4].append(item)

    counts = [len(g) for g in grouped]
    avg_pop_raw: List[float] = []
    for g in grouped:
        if not g:
            avg_pop_raw.append(1.0)
            continue
        scores = [
            max(
                1.0,
                float(x.get("sales") or 0) * 10.0
                + float(x.get("views") or 0) * 0.02
                + float(x.get("comments") or 0) * 3.0,
            )
            for x in g
        ]
        avg_pop_raw.append(sum(scores) / len(scores))

    pop_indices = _log_minmax(avg_pop_raw, 42.0, 92.0)
    return (
        {
            "buckets": buckets,
            "salesVolume": counts,
            "conversionRate": pop_indices,
            "yLeftName": "课程样本(门)",
            "yRightName": "均单热度",
            "barName": "付费课程/书籍数",
            "lineName": "均单热度指数",
        },
        "live",
    )


def build_mock_dashboard(
    updated_at: Optional[str] = None,
    next_update_at: Optional[str] = None,
    interval_minutes: int = config.INTERVAL_MINUTES,
    last_error: Optional[str] = None,
) -> Dict[str, Any]:
    data = json.loads(json.dumps(MOCK, ensure_ascii=False))
    data["meta"] = {
        "source": "mock",
        "activePlatforms": [],
        "updatedAt": updated_at,
        "nextUpdateAt": next_update_at,
        "intervalMinutes": interval_minutes,
        "lastError": last_error,
        "sources": {
            "domainRanking": "mock",
            "platformDistribution": "mock",
            "priceVsSales": "mock",
            "trend": "mock",
            "keywords": "mock",
            "blueOcean": "mock",
            "sentimentByDomain": "mock",
            "recommendations": "mock",
        },
    }
    return data


def build_live_dashboard(
    storage: DashboardStorage,
    platform_domain_items: Dict[str, Dict[str, List[Dict[str, Any]]]],
    keyword_videos: Dict[str, List[Dict[str, Any]]],
    domain_comments: Dict[str, List[str]],
    active_platforms: List[str],
    now_ts: str,
    next_update_at: str,
    success_ratio: float,
    last_error: Optional[str] = None,
) -> Dict[str, Any]:
    """Build complete multi-platform dashboard JSON."""
    mock_copy = json.loads(json.dumps(MOCK, ensure_ascii=False))
    mock_domain_map = {d["name"]: d["heat"] for d in mock_copy["domainRanking"]}
    mock_kw_map = {k["name"]: k["heat"] for k in mock_copy["keywords"]}
    mock_sent_map = {s["domain"]: s for s in mock_copy["sentimentByDomain"]}
    domain_names = list(config.DOMAINS.keys())

    # 1. Multi-platform domain heat fusion
    per_plat_scores: Dict[str, Dict[str, float]] = {}
    for plat, dom_map in platform_domain_items.items():
        valid_doms = [d for d in domain_names if dom_map.get(d)]
        if len(valid_doms) < 3:
            continue
        raws = [_raw_heat(dom_map[d]) for d in valid_doms]
        norms = _log_minmax(raws, 50.0, 99.0)
        per_plat_scores[plat] = dict(zip(valid_doms, norms))

    if per_plat_scores:
        fused_raw: List[float] = []
        for d in domain_names:
            w_sum = 0.0
            v_sum = 0.0
            for plat, score_map in per_plat_scores.items():
                if d in score_map:
                    w = PLATFORM_WEIGHTS.get(plat, 0.15)
                    v_sum += w * score_map[d]
                    w_sum += w
            fused_raw.append(v_sum / w_sum if w_sum > 0 else mock_domain_map.get(d, 65.0))
        scaled_heats = _linear_minmax(fused_raw, 54.0, 98.5)
        domain_heat_map = dict(zip(domain_names, scaled_heats))
        domain_ranking = sorted(
            [{"name": d, "heat": domain_heat_map[d]} for d in domain_names],
            key=lambda x: x["heat"],
            reverse=True,
        )
        domain_source = "live"
    else:
        domain_ranking = mock_copy["domainRanking"]
        domain_heat_map = mock_domain_map
        domain_source = "mock"

    if domain_source == "live":
        storage.insert_snapshots(
            now_ts, [(d, domain_heat_map[d]) for d in domain_names]
        )

    # 2. Platform distribution from real SQLite multi-platform counts
    plat_counts = storage.get_platform_counts()
    if len(plat_counts) >= 2:
        platform_distribution = plat_counts
        platform_source = "live" if len(plat_counts) >= 3 else "partial"
    else:
        platform_distribution = mock_copy["platformDistribution"]
        platform_source = "mock"

    # 3. Real course/book price tiers vs popularity from paid SQLite items
    paid_rows = storage.get_paid_contents()
    live_price_data, price_source = _build_live_price_vs_sales(paid_rows)
    price_vs_sales = live_price_data if live_price_data else mock_copy["priceVsSales"]

    # 4. Trend from snapshots (>= 2 timestamps -> live)
    snapshot_rows = storage.get_recent_snapshots(limit_timestamps=24)
    distinct_ts: List[str] = []
    for row in snapshot_rows:
        if not distinct_ts or distinct_ts[-1] != row["ts"]:
            distinct_ts.append(row["ts"])

    if len(distinct_ts) >= 2:
        by_ts: Dict[str, Dict[str, float]] = {ts: {} for ts in distinct_ts}
        for row in snapshot_rows:
            by_ts[row["ts"]][row["domain"]] = round(float(row["heat"]), 1)

        labels: List[str] = []
        for ts in distinct_ts:
            try:
                labels.append(datetime.fromisoformat(ts).strftime("%m-%d %H:%M"))
            except ValueError:
                labels.append(ts[5:16])

        series_by_domain: Dict[str, List[float]] = {d: [] for d in domain_names}
        averages: List[float] = []
        for ts in distinct_ts:
            vals_at_ts: List[float] = []
            for d in domain_names:
                v = by_ts[ts].get(d, domain_heat_map.get(d, 65.0))
                series_by_domain[d].append(v)
                vals_at_ts.append(v)
            averages.append(round(sum(vals_at_ts) / max(1, len(vals_at_ts)), 1))

        trend_data = {
            "months": labels,
            "top5Domains": [d["name"] for d in domain_ranking[:5]],
            "average": averages,
            "seriesByDomain": series_by_domain,
            "note": f"多源融合快照 · 共 {len(distinct_ts)} 期",
        }
        trend_source = "live"
    else:
        trend_data = mock_copy["trend"]
        trend_source = "mock"

    # Collect flat pool of non-Bili items by domain for multi-platform recommendation enrichment
    extra_domain_pool: Dict[str, List[Dict[str, Any]]] = {d: [] for d in domain_names}
    for plat, dom_map in platform_domain_items.items():
        if plat == "B站":
            continue
        for d, items in dom_map.items():
            if d in extra_domain_pool:
                extra_domain_pool[d].extend(items)

    # 5. Keywords, Blue Ocean, Multi-platform Recommendations
    kw_names = [k["name"] for k in config.KEYWORDS]
    kw_cats = {k["name"]: k["category"] for k in config.KEYWORDS}
    raw_kw_heats = [
        _raw_heat(keyword_videos.get(name, [])) if keyword_videos.get(name) else 0.0
        for name in kw_names
    ]
    live_kw_indices = [i for i, h in enumerate(raw_kw_heats) if h > 0]

    if live_kw_indices:
        norm_kw_heats = _log_minmax([raw_kw_heats[i] for i in live_kw_indices], 55.0, 99.0)
        kw_heat_map: Dict[str, float] = {}
        for idx, val in zip(live_kw_indices, norm_kw_heats):
            kw_heat_map[kw_names[idx]] = round(val, 1)
        for name in kw_names:
            if name not in kw_heat_map:
                kw_heat_map[name] = mock_kw_map.get(name, 65.0)
        keywords_out = [
            {"name": name, "heat": kw_heat_map[name], "category": kw_cats[name]}
            for name in kw_names
        ]
        kw_source = "live" if len(live_kw_indices) >= 15 else "partial"

        avg_plays: List[float] = []
        med_plays: List[float] = []
        recent_shares: List[float] = []
        rep_items: List[Optional[Dict[str, Any]]] = []
        cutoff_ts = int(time.time()) - 365 * 86400

        for pos_i, idx in enumerate(live_kw_indices):
            name = kw_names[idx]
            cat = kw_cats[name]
            vids = keyword_videos[name]
            plays = [max(1, int(v.get("play") or v.get("views") or 0)) for v in vids]
            avg_plays.append(sum(plays) / len(plays))
            med_plays.append(float(statistics.median(plays)))
            recent_cnt = sum(1 for v in vids if int(v.get("pubdate") or 0) >= cutoff_ts)
            recent_shares.append(recent_cnt / len(vids))

            # Pick representative item: check if a high-heat non-Bili item in this domain matches keyword tokens
            best_item: Optional[Dict[str, Any]] = max(
                vids, key=lambda v: int(v.get("play") or v.get("views") or 0)
            )
            short_tok = name[:2]
            matching_extra = [
                it
                for it in extra_domain_pool.get(cat, [])
                if short_tok in (it.get("title") or "") and it.get("url")
            ]
            if matching_extra and pos_i % 2 == 1:
                best_item = max(
                    matching_extra, key=lambda x: int(x.get("views") or 0)
                )
            rep_items.append(best_item)

        norm_demands = _log_minmax(avg_plays, 40.0, 98.0)
        norm_meds = _log_minmax(med_plays, 0.0, 1.0)

        blue_ocean_out: List[List[Any]] = []
        scored_recs: List[Dict[str, Any]] = []
        for pos, idx in enumerate(live_kw_indices):
            name = kw_names[idx]
            category = kw_cats[name]
            demand = round(norm_demands[pos], 1)
            supply_raw = 100.0 * recent_shares[pos] * 0.6 + 40.0 * (1.0 - norm_meds[pos])
            supply = round(max(15.0, min(95.0, supply_raw)), 1)
            heat = kw_heat_map[name]
            rep = rep_items[pos]
            url = (rep.get("url") or "") if rep else ""
            plat = (rep.get("platform") or "B站") if rep else "B站"
            rep_title = (rep["title"][:12] if rep and rep.get("title") else "")

            blue_ocean_out.append([demand, supply, heat, name, category, url, plat])
            scored_recs.append(
                {
                    "score": demand - 0.6 * supply,
                    "topic": f"[{plat}] {name} · {rep_title}" if rep_title else f"[{plat}] {name}",
                    "domain": category,
                    "demand": int(round(demand)),
                    "competition": _competition_label(supply),
                    "platform": plat,
                    "url": url,
                }
            )

        scored_recs.sort(key=lambda r: r["score"], reverse=True)
        top10 = scored_recs[:10]
        recommendations_out: List[Dict[str, Any]] = []
        for rank_idx, rec in enumerate(top10, start=1):
            star_raw = 5.0 - (rank_idx - 1) * (2.0 / 9.0)
            stars = round(star_raw * 2.0) / 2.0
            recommendations_out.append(
                {
                    "rank": rank_idx,
                    "topic": rec["topic"],
                    "domain": rec["domain"],
                    "demand": rec["demand"],
                    "competition": rec["competition"],
                    "stars": stars,
                    "platform": rec["platform"],
                    "url": rec["url"],
                }
            )
    else:
        keywords_out = mock_copy["keywords"]
        blue_ocean_out = mock_copy["blueOcean"]
        recommendations_out = mock_copy["recommendations"]
        kw_source = "mock"

    # 6. Sentiment by domain
    bili_domain_videos = platform_domain_items.get("B站") or {}
    sentiment_out: List[Dict[str, Any]] = []
    live_sent_domains = 0
    for d in domain_names:
        texts = domain_comments.get(d) or []
        if texts:
            counts = {"positive": 0, "neutral": 0, "negative": 0}
            scored_pairs: List[Tuple[str, str]] = []
            for t in texts:
                label = score_comment(t)
                counts[label] += 1
                scored_pairs.append((t, label))
            total = len(texts)
            pos_pct = round(counts["positive"] * 100 / total)
            neg_pct = round(counts["negative"] * 100 / total)
            neu_pct = max(0, 100 - pos_pct - neg_pct)
            if pos_pct + neu_pct + neg_pct != 100:
                pos_pct = max(0, 100 - neu_pct - neg_pct)
            sentiment_out.append(
                {
                    "domain": d,
                    "positive": pos_pct,
                    "neutral": neu_pct,
                    "negative": neg_pct,
                }
            )
            live_sent_domains += 1

            vids = bili_domain_videos.get(d) or []
            if vids:
                top_aid = max(vids, key=lambda v: int(v.get("play") or 0)).get("aid") or 0
                if top_aid:
                    storage.replace_comments(int(top_aid), scored_pairs, now_ts)
        else:
            fallback = mock_sent_map.get(
                d, {"domain": d, "positive": 65, "neutral": 22, "negative": 13}
            )
            sentiment_out.append(fallback)

    if live_sent_domains >= 6:
        sentiment_source = "live"
    elif live_sent_domains > 0:
        sentiment_source = "partial"
    else:
        sentiment_source = "mock"

    # 7. KPIs
    if storage.content_count() > 0:
        kpis = storage.get_kpis()
    else:
        kpis = mock_copy["kpis"]

    if len(active_platforms) >= 3 and success_ratio >= 0.55:
        overall_source = "live"
    elif len(active_platforms) >= 1 and success_ratio > 0:
        overall_source = "partial"
    else:
        overall_source = "mock"

    return {
        "kpis": kpis,
        "domainRanking": domain_ranking,
        "platformDistribution": platform_distribution,
        "priceVsSales": price_vs_sales,
        "trend": trend_data,
        "keywords": keywords_out,
        "blueOcean": blue_ocean_out,
        "sentimentByDomain": sentiment_out,
        "recommendations": recommendations_out,
        "meta": {
            "source": overall_source,
            "activePlatforms": active_platforms,
            "updatedAt": now_ts,
            "nextUpdateAt": next_update_at,
            "intervalMinutes": config.INTERVAL_MINUTES,
            "lastError": last_error,
            "sources": {
                "domainRanking": domain_source,
                "platformDistribution": platform_source,
                "priceVsSales": price_source,
                "trend": trend_source,
                "keywords": kw_source,
                "blueOcean": kw_source,
                "sentimentByDomain": sentiment_source,
                "recommendations": kw_source,
            },
        },
    }


def write_latest_atomic(payload: Dict[str, Any], target: Path = config.LATEST_JSON) -> None:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_suffix(".json.tmp")
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    os.replace(tmp_path, target)


def read_latest(target: Path = config.LATEST_JSON) -> Optional[Dict[str, Any]]:
    target = Path(target)
    if not target.exists():
        return None
    try:
        with open(target, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None
