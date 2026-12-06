"""Configuration for the multi-platform knowledge-payment dashboard backend."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("KD_DATA_DIR", str(BASE_DIR / "data")))
DB_PATH = Path(os.getenv("KD_DB_PATH", str(DATA_DIR / "dashboard.db")))
LATEST_JSON = Path(os.getenv("KD_LATEST_JSON", str(DATA_DIR / "latest.json")))

PORT = int(os.getenv("KD_PORT", "8000"))
HOST = os.getenv("KD_HOST", "127.0.0.1")
INTERVAL_MINUTES = max(1, int(os.getenv("KD_INTERVAL", "30")))
REQUEST_DELAY = float(os.getenv("KD_REQUEST_DELAY", "1.1"))
OTHER_PLATFORM_DELAY = float(os.getenv("KD_OTHER_DELAY", "0.5"))
REQUEST_TIMEOUT = float(os.getenv("KD_REQUEST_TIMEOUT", "12"))
REQUEST_RETRIES = int(os.getenv("KD_REQUEST_RETRIES", "2"))

PLATFORMS = ["B站", "喜马拉雅", "微信读书", "稀土掘金", "CSDN"]

# 12 knowledge domains mapped to platform search queries
DOMAINS = {
    "AI人工智能": "AI人工智能教程",
    "考研考公": "考研考公",
    "编程技术": "编程教程",
    "职场技能": "职场技能",
    "理财投资": "理财投资入门",
    "心理成长": "心理学成长",
    "外语学习": "英语学习",
    "亲子教育": "亲子教育",
    "健康养生": "健康养生知识",
    "设计创意": "设计教程",
    "法律常识": "法律常识",
    "历史人文": "历史人文",
}

# Concise domain queries suited for book/audio/article search engines
DOMAIN_SHORT_QUERIES = {
    "AI人工智能": "人工智能",
    "考研考公": "公考面试",
    "编程技术": "Python编程",
    "职场技能": "职场沟通",
    "理财投资": "理财投资",
    "心理成长": "心理学",
    "外语学习": "英语口语",
    "亲子教育": "家庭教育",
    "健康养生": "睡眠健康",
    "设计创意": "平面设计",
    "法律常识": "法律常识",
    "历史人文": "中国历史",
}

# 22 tracked keywords and their domain categories
KEYWORDS = [
    {"name": "AI智能体", "category": "AI人工智能"},
    {"name": "提示词工程", "category": "AI人工智能"},
    {"name": "公考行测技巧", "category": "考研考公"},
    {"name": "Python自动化", "category": "编程技术"},
    {"name": "副业变现", "category": "职场技能"},
    {"name": "大模型微调", "category": "AI人工智能"},
    {"name": "ETF定投策略", "category": "理财投资"},
    {"name": "考研英语长难句", "category": "考研考公"},
    {"name": "Excel高阶函数", "category": "职场技能"},
    {"name": "情绪价值与沟通", "category": "心理成长"},
    {"name": "雅思口语模板", "category": "外语学习"},
    {"name": "全栈开发实战", "category": "编程技术"},
    {"name": "自媒体IP起号", "category": "职场技能"},
    {"name": "睡眠改善训练", "category": "健康养生"},
    {"name": "儿童专注力", "category": "亲子教育"},
    {"name": "劳动法维权", "category": "法律常识"},
    {"name": "AIGC商业海报", "category": "设计创意"},
    {"name": "基金资产配置", "category": "理财投资"},
    {"name": "焦虑自我疗愈", "category": "心理成长"},
    {"name": "资治通鉴精读", "category": "历史人文"},
    {"name": "RAG知识库", "category": "AI人工智能"},
    {"name": "面试结构化", "category": "考研考公"},
]
