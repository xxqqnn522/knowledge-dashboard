// 离线兜底示例数据集：当未启动 Python 后端或处于 file:// 离线模式时自动使用

const DATA = {
  kpis: {
    totalContents: 1286430,
    domains: 12,
    comments: 4582910,
    todayNew: 8642
  },

  meta: {
    source: "mock",
    updatedAt: null,
    nextUpdateAt: null,
    intervalMinutes: 30,
    lastError: null,
    sources: {
      domainRanking: "mock",
      platformDistribution: "mock",
      priceVsSales: "mock",
      trend: "mock",
      keywords: "mock",
      blueOcean: "mock",
      sentimentByDomain: "mock",
      recommendations: "mock"
    }
  },

  // 1. 各领域热度排行（12个知识领域，按热度降序）
  domainRanking: [
    { name: "AI人工智能", heat: 96.8 },
    { name: "考研考公", heat: 92.4 },
    { name: "编程技术", heat: 89.5 },
    { name: "职场技能", heat: 85.1 },
    { name: "理财投资", heat: 81.7 },
    { name: "心理成长", heat: 77.3 },
    { name: "外语学习", heat: 74.6 },
    { name: "亲子教育", heat: 70.2 },
    { name: "健康养生", heat: 67.9 },
    { name: "设计创意", heat: 63.5 },
    { name: "法律常识", heat: 58.4 },
    { name: "历史人文", heat: 54.8 }
  ],

  // 2. 平台内容分布（五大内容源）
  platformDistribution: [
    { name: "B站", value: 680 },
    { name: "稀土掘金", value: 276 },
    { name: "喜马拉雅", value: 216 },
    { name: "微信读书", value: 216 },
    { name: "CSDN", value: 240 }
  ],

  // 3. 课程价格区间 vs 销量
  priceVsSales: {
    buckets: ["1-19.9元", "20-39元", "40-69元", "70-129元", "130元+"],
    salesVolume: [42, 48, 35, 19, 8],
    conversionRate: [78.5, 86.2, 74.8, 62.6, 51.4],
    yLeftName: "课程样本(门)",
    yRightName: "均单热度",
    barName: "付费课程/书籍数",
    lineName: "均单热度指数"
  },

  // 4. 话题热度趋势
  trend: {
    months: [
      "12月", "1月", "2月", "3月", "4月", "5月",
      "6月", "7月", "8月", "9月", "10月", "11月"
    ],
    top5Domains: ["AI人工智能", "考研考公", "编程技术", "职场技能", "理财投资"],
    average: [68, 69, 71, 73, 74, 75, 76, 77, 79, 81, 82, 84],
    seriesByDomain: {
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
      "历史人文": [50, 51, 52, 53, 52, 54, 53, 55, 54, 55, 56, 55]
    },
    note: "历史快照积累中，暂用示例趋势"
  },

  // 5. 热门关键词热度
  keywords: [
    { name: "AI智能体", heat: 98, category: "AI人工智能" },
    { name: "提示词工程", heat: 94, category: "AI人工智能" },
    { name: "公考行测技巧", heat: 91, category: "考研考公" },
    { name: "Python自动化", heat: 88, category: "编程技术" },
    { name: "副业变现", heat: 86, category: "职场技能" },
    { name: "大模型微调", heat: 85, category: "AI人工智能" },
    { name: "ETF定投策略", heat: 82, category: "理财投资" },
    { name: "考研英语长难句", heat: 80, category: "考研考公" },
    { name: "Excel高阶函数", heat: 78, category: "职场技能" },
    { name: "情绪价值与沟通", heat: 76, category: "心理成长" },
    { name: "雅思口语模板", heat: 74, category: "外语学习" },
    { name: "全栈开发实战", heat: 73, category: "编程技术" },
    { name: "自媒体IP起号", heat: 71, category: "职场技能" },
    { name: "睡眠改善训练", heat: 69, category: "健康养生" },
    { name: "儿童专注力", heat: 68, category: "亲子教育" },
    { name: "劳动法维权", heat: 66, category: "法律常识" },
    { name: "AIGC商业海报", heat: 65, category: "设计创意" },
    { name: "基金资产配置", heat: 63, category: "理财投资" },
    { name: "焦虑自我疗愈", heat: 61, category: "心理成长" },
    { name: "资治通鉴精读", heat: 58, category: "历史人文" },
    { name: "RAG知识库", heat: 84, category: "AI人工智能" },
    { name: "面试结构化", heat: 75, category: "考研考公" }
  ],

  // 6. 蓝海选题推荐散点数据：[需求指数, 供给指数, 热度, 选题名称, 领域]
  blueOcean: [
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
    [74, 41, 77, "高敏感人群情绪管理", "心理成长"]
  ],

  // 7. 评论情感分析
  sentimentByDomain: [
    { domain: "AI人工智能", positive: 74, neutral: 18, negative: 8 },
    { domain: "编程技术", positive: 69, neutral: 20, negative: 11 },
    { domain: "考研考公", positive: 64, neutral: 21, negative: 15 },
    { domain: "职场技能", positive: 58, neutral: 24, negative: 18 },
    { domain: "理财投资", positive: 46, neutral: 26, negative: 28 },
    { domain: "心理成长", positive: 71, neutral: 19, negative: 10 },
    { domain: "外语学习", positive: 67, neutral: 22, negative: 11 },
    { domain: "亲子教育", positive: 62, neutral: 23, negative: 15 },
    { domain: "健康养生", positive: 66, neutral: 20, negative: 14 },
    { domain: "设计创意", positive: 68, neutral: 21, negative: 11 },
    { domain: "法律常识", positive: 73, neutral: 18, negative: 9 },
    { domain: "历史人文", positive: 79, neutral: 15, negative: 6 }
  ],

  // 8. 选题推荐榜
  recommendations: [
    { rank: 1, topic: "企业级RAG知识库搭建实战", domain: "AI人工智能", demand: 95, competition: "极低", stars: 5 },
    { rank: 2, topic: "零基础AI工作流与办公提效", domain: "AI人工智能", demand: 92, competition: "较低", stars: 5 },
    { rank: 3, topic: "选调生结构化面试真题精拆", domain: "考研考公", demand: 89, competition: "较低", stars: 5 },
    { rank: 4, topic: "财务/运营岗Python自动化脚本", domain: "编程技术", demand: 87, competition: "低", stars: 4.5 },
    { rank: 5, topic: "职场劳动法与社保维权全攻略", domain: "法律常识", demand: 83, competition: "极低", stars: 4.5 },
    { rank: 6, topic: "高敏感人群职场抗压与边界感", domain: "心理成长", demand: 80, competition: "较低", stars: 4.5 },
    { rank: 7, topic: "家庭ETF稳健资产配置实盘", domain: "理财投资", demand: 78, competition: "中等", stars: 4 },
    { rank: 8, topic: "外贸B2B实用商务口语场景课", domain: "外语学习", demand: 75, competition: "低", stars: 4 },
    { rank: 9, topic: "儿童阅读习惯与专注力养成", domain: "亲子教育", demand: 73, competition: "较低", stars: 4 },
    { rank: 10, topic: "AIGC电商详情页与海报工作流", domain: "设计创意", demand: 71, competition: "中等", stars: 4 }
  ]
};

window.DATA = DATA;
