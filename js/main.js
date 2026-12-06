(function () {
  "use strict";

  const PALETTE = [
    "#00e5ff",
    "#3b82f6",
    "#22d3ee",
    "#34d399",
    "#fbbf24",
    "#a78bfa",
    "#f472b6",
    "#fb923c"
  ];

  const TEXT_COLOR = "#cbe3ff";
  const MUTED_COLOR = "#7da2c8";
  const GRID_LINE_COLOR = "rgba(125, 162, 200, 0.14)";

  const charts = {};
  let bubbleField = null;
  let scrollRafStarted = false;
  let scrollPausedUntil = 0;
  let scrollHovered = false;
  let toastTimer = null;

  const state = {
    data: null,
    currentDomain: "all",
    activeCategory: null,
    offline: false,
    fromServer: false,
    lostNotified: false,
    refreshing: false,
    pollTimer: null,
    kpiValues: {
      totalContents: 0,
      domains: 0,
      comments: 0,
      todayNew: 0
    },
    lastUpdatedAt: null
  };

  function hexToRgba(hex, alpha) {
    const clean = (hex || "#00e5ff").replace("#", "");
    const r = parseInt(clean.substring(0, 2), 16) || 0;
    const g = parseInt(clean.substring(2, 4), 16) || 229;
    const b = parseInt(clean.substring(4, 6), 16) || 255;
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }

  function showToast(msg) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 3200);
  }

  function updateClockAndMeta() {
    const now = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    const dateStr = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
    const timeStr = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    const clockEl = document.getElementById("liveClock");
    if (clockEl) clockEl.textContent = `${dateStr} ${timeStr}`;

    const metaEl = document.getElementById("updateMeta");
    if (!metaEl) return;
    const meta = (state.data && state.data.meta) || {};
    if (state.offline || !meta.updatedAt) {
      metaEl.textContent = state.offline ? "本地示例模式" : "等待首次采集...";
      return;
    }

    const upd = new Date(meta.updatedAt);
    const updText = isNaN(upd.getTime())
      ? "--:--"
      : `${pad(upd.getHours())}:${pad(upd.getMinutes())}`;

    let nextText = "--:--";
    if (meta.nextUpdateAt) {
      const next = new Date(meta.nextUpdateAt);
      if (!isNaN(next.getTime())) {
        const diffSec = Math.max(0, Math.floor((next.getTime() - now.getTime()) / 1000));
        const mins = Math.floor(diffSec / 60);
        const secs = diffSec % 60;
        nextText = `${pad(mins)}:${pad(secs)}`;
      }
    }
    metaEl.textContent = `更新于 ${updText} · 下次更新 ${nextText}`;
  }

  function renderHeaderStatus(d) {
    const dot = document.getElementById("statusDot");
    const text = document.getElementById("statusText");
    const btn = document.getElementById("refreshBtn");
    const meta = (d && d.meta) || {};
    const src = state.offline ? "mock" : meta.source || "mock";

    if (dot) {
      dot.className = `dot ${src}`;
    }
    if (text) {
      const platCount = Array.isArray(meta.activePlatforms) ? meta.activePlatforms.length : 0;
      if (state.offline) {
        text.textContent = state.fromServer ? "服务未连接（示例/缓存数据）" : "离线演示数据";
      } else if (src === "live") {
        text.textContent = platCount > 1 ? `实时数据 · ${platCount}大平台` : "实时数据 · 多源在线";
      } else if (src === "partial") {
        text.textContent = platCount > 0 ? `部分实时 · ${platCount}个平台` : "部分实时";
      } else {
        text.textContent = "示例数据";
      }
    }
    if (btn) {
      btn.disabled = state.offline;
    }

    // Update panel source chips
    const sources = meta.sources || {};
    document.querySelectorAll("[data-source-for]").forEach((chip) => {
      const key = chip.getAttribute("data-source-for");
      const val = state.offline ? "mock" : sources[key] || "mock";
      chip.className = `source-chip ${val}`;
      if (val === "live") chip.textContent = "实时";
      else if (val === "partial") chip.textContent = "部分";
      else chip.textContent = key === "platformDistribution" || key === "priceVsSales" ? "示例数据" : "示例";
    });
  }

  function animateValue(el, from, to) {
    if (!el) return;
    const duration = 900;
    const startTime = performance.now();
    function tick(now) {
      const p = Math.min((now - startTime) / duration, 1);
      const eased = 1 - Math.pow(1 - p, 3);
      const val = Math.round(from + (to - from) * eased);
      el.textContent = val.toLocaleString("zh-CN");
      if (p < 1) requestAnimationFrame(tick);
      else el.textContent = to.toLocaleString("zh-CN");
    }
    requestAnimationFrame(tick);
  }

  function renderKpis(d) {
    const kpis = (d && d.kpis) || {
      totalContents: 1286430,
      domains: (d && d.domainRanking ? d.domainRanking.length : 12),
      comments: 4582910,
      todayNew: 8642
    };
    const mapping = [
      ["kpiTotal", "totalContents"],
      ["kpiDomains", "domains"],
      ["kpiComments", "comments"],
      ["kpiToday", "todayNew"]
    ];
    mapping.forEach(([id, key]) => {
      const el = document.getElementById(id);
      const next = Number(kpis[key]) || 0;
      const prev = Number(state.kpiValues[key]) || 0;
      animateValue(el, prev, next);
      state.kpiValues[key] = next;
    });
  }

  function rebuildDomainFilter(d) {
    const select = document.getElementById("domainFilter");
    if (!select) return;
    const prev = state.currentDomain;
    const domains = (d && d.domainRanking) || [];
    select.innerHTML = '<option value="all">全部领域（默认对比）</option>';
    domains.forEach((item) => {
      const opt = document.createElement("option");
      opt.value = item.name;
      opt.textContent = item.name;
      select.appendChild(opt);
    });
    const exists = domains.some((item) => item.name === prev);
    state.currentDomain = exists ? prev : "all";
    select.value = state.currentDomain;
  }

  function setDomainSelection(domainName) {
    const next = state.currentDomain === domainName ? "all" : domainName;
    state.currentDomain = next;
    const select = document.getElementById("domainFilter");
    if (select) select.value = next;
    if (state.data) {
      renderDomainRank(state.data);
      renderTrend(state.data);
      renderSentiment(state.data);
    }
  }

  // 图表1：各领域热度排行
  function renderDomainRank(d) {
    if (!charts.domainRank) {
      charts.domainRank = echarts.init(document.getElementById("chartDomainRank"));
      charts.domainRank.on("click", (params) => {
        if (params && params.name) {
          setDomainSelection(params.name);
        }
      });
    }

    const sorted = [...(d.domainRanking || [])].sort((a, b) => a.heat - b.heat);
    charts.domainRank.setOption({
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: "rgba(6, 18, 44, 0.92)",
        borderColor: PALETTE[0],
        textStyle: { color: "#fff" }
      },
      grid: { top: 8, right: 38, bottom: 8, left: 78, containLabel: false },
      xAxis: {
        type: "value",
        max: 100,
        splitLine: { lineStyle: { color: GRID_LINE_COLOR } },
        axisLabel: { color: MUTED_COLOR, fontSize: 10 }
      },
      yAxis: {
        type: "category",
        data: sorted.map((item) => item.name),
        axisLine: { lineStyle: { color: GRID_LINE_COLOR } },
        axisTick: { show: false },
        axisLabel: {
          color: (val) => (val === state.currentDomain ? "#fbbf24" : TEXT_COLOR),
          fontWeight: (val) => (val === state.currentDomain ? 700 : 400),
          fontSize: 11
        }
      },
      series: [
        {
          name: "综合热度指数",
          type: "bar",
          barWidth: 10,
          cursor: "pointer",
          data: sorted.map((item, idx) => {
            const selected = item.name === state.currentDomain;
            const dimmed = state.currentDomain !== "all" && !selected;
            return {
              value: item.heat,
              itemStyle: {
                borderRadius: [0, 5, 5, 0],
                opacity: dimmed ? 0.35 : 1,
                borderColor: selected ? "#fbbf24" : "transparent",
                borderWidth: selected ? 1.5 : 0,
                color: selected
                  ? new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                      { offset: 0, color: "#f59e0b" },
                      { offset: 1, color: "#fde047" }
                    ])
                  : new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                      { offset: 0, color: idx >= sorted.length - 3 ? "#0284c7" : "#1d4ed8" },
                      { offset: 1, color: idx >= sorted.length - 3 ? "#00e5ff" : "#38bdf8" }
                    ])
              }
            };
          }),
          label: {
            show: true,
            position: "right",
            color: PALETTE[0],
            fontSize: 10,
            formatter: "{c}"
          }
        }
      ]
    });
  }

  // 图表2：平台内容分布
  function renderPlatform(d) {
    if (!charts.platformPie) {
      charts.platformPie = echarts.init(document.getElementById("chartPlatformPie"));
    }
    charts.platformPie.setOption({
      color: PALETTE,
      tooltip: {
        trigger: "item",
        backgroundColor: "rgba(6, 18, 44, 0.92)",
        borderColor: PALETTE[0],
        textStyle: { color: "#fff" },
        formatter: "{b}<br/>采集量：{c} 条 ({d}%)"
      },
      legend: {
        orient: "vertical",
        right: 6,
        top: "middle",
        itemWidth: 10,
        itemHeight: 10,
        textStyle: { color: TEXT_COLOR, fontSize: 11 }
      },
      series: [
        {
          name: "平台分布",
          type: "pie",
          radius: ["22%", "62%"],
          center: ["42%", "52%"],
          roseType: "radius",
          itemStyle: {
            borderRadius: 4,
            borderColor: "#071430",
            borderWidth: 2
          },
          label: {
            color: TEXT_COLOR,
            fontSize: 10.5,
            formatter: "{b}\n{d}%"
          },
          labelLine: { length: 6, length2: 6 },
          data: d.platformDistribution || []
        }
      ]
    });
  }

  // 图表3：课程价格区间 vs 销量
  function renderPriceSales(d) {
    if (!charts.priceSales) {
      charts.priceSales = echarts.init(document.getElementById("chartPriceSales"));
    }
    const pv = d.priceVsSales || { buckets: [], salesVolume: [], conversionRate: [] };
    const yLeftName = pv.yLeftName || "销量(万)";
    const yRightName = pv.yRightName || "转化率(%)";
    const barName = pv.barName || "课程销量";
    const lineName = pv.lineName || "平均转化率";
    const rightHasPct = yRightName.includes("%");

    charts.priceSales.setOption({
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(6, 18, 44, 0.92)",
        borderColor: PALETTE[0],
        textStyle: { color: "#fff" }
      },
      legend: {
        top: 0,
        right: 8,
        textStyle: { color: TEXT_COLOR, fontSize: 11 }
      },
      grid: { top: 30, right: 42, bottom: 24, left: 40 },
      xAxis: {
        type: "category",
        data: pv.buckets,
        axisLine: { lineStyle: { color: GRID_LINE_COLOR } },
        axisLabel: { color: TEXT_COLOR, fontSize: 10 }
      },
      yAxis: [
        {
          type: "value",
          name: yLeftName,
          nameTextStyle: { color: MUTED_COLOR, fontSize: 10 },
          splitLine: { lineStyle: { color: GRID_LINE_COLOR } },
          axisLabel: { color: MUTED_COLOR, fontSize: 10 }
        },
        {
          type: "value",
          name: yRightName,
          nameTextStyle: { color: MUTED_COLOR, fontSize: 10 },
          splitLine: { show: false },
          axisLabel: {
            color: MUTED_COLOR,
            fontSize: 10,
            formatter: rightHasPct ? "{value}%" : "{value}"
          }
        }
      ],
      series: [
        {
          name: barName,
          type: "bar",
          barWidth: 18,
          itemStyle: {
            borderRadius: [4, 4, 0, 0],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "#00e5ff" },
              { offset: 1, color: "rgba(59, 130, 246, 0.25)" }
            ])
          },
          data: pv.salesVolume
        },
        {
          name: lineName,
          type: "line",
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 6,
          itemStyle: { color: "#fbbf24" },
          lineStyle: { width: 2, color: "#fbbf24" },
          data: pv.conversionRate
        }
      ]
    });
  }

  // 图表4：话题热度趋势（支持滚轮缩放 + 领域筛选）
  function renderTrend(d) {
    if (!charts.trendLine) {
      charts.trendLine = echarts.init(document.getElementById("chartTrendLine"));
    }

    const trend = d.trend || { months: [], top5Domains: [], seriesByDomain: {}, average: [] };
    const subTag = document.getElementById("trendSubTag");
    const domainsToShow =
      state.currentDomain === "all"
        ? trend.top5Domains || []
        : [state.currentDomain];

    if (subTag) {
      if (state.currentDomain !== "all") {
        subTag.textContent = `${state.currentDomain} vs 全网均值`;
      } else if (trend.note) {
        subTag.textContent = trend.note;
      } else {
        subTag.textContent = "Top 5 领域趋势";
      }
    }

    const series = domainsToShow.map((domain, idx) => {
      const color = PALETTE[idx % PALETTE.length];
      return {
        name: domain,
        type: "line",
        smooth: true,
        symbol: "circle",
        symbolSize: 5,
        lineStyle: { width: 2.2, color },
        itemStyle: { color },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: hexToRgba(color, 0.34) },
            { offset: 1, color: hexToRgba(color, 0.01) }
          ])
        },
        data: (trend.seriesByDomain && trend.seriesByDomain[domain]) || []
      };
    });

    if (state.currentDomain !== "all") {
      series.push({
        name: "全网领域均值",
        type: "line",
        smooth: true,
        symbol: "none",
        lineStyle: { width: 1.8, type: "dashed", color: "#fbbf24" },
        itemStyle: { color: "#fbbf24" },
        data: trend.average || []
      });
    }

    charts.trendLine.setOption(
      {
        tooltip: {
          trigger: "axis",
          backgroundColor: "rgba(6, 18, 44, 0.92)",
          borderColor: PALETTE[0],
          textStyle: { color: "#fff" }
        },
        legend: {
          top: 2,
          textStyle: { color: TEXT_COLOR, fontSize: 11 }
        },
        grid: { top: 34, right: 36, bottom: 26, left: 38 },
        dataZoom: [
          {
            type: "inside",
            xAxisIndex: 0,
            zoomOnMouseWheel: true,
            moveOnMouseMove: true
          }
        ],
        xAxis: {
          type: "category",
          boundaryGap: false,
          data: trend.months || [],
          axisLine: { lineStyle: { color: GRID_LINE_COLOR } },
          axisLabel: { color: TEXT_COLOR, fontSize: 10.5 }
        },
        yAxis: {
          type: "value",
          min: 45,
          max: 100,
          splitLine: { lineStyle: { color: GRID_LINE_COLOR } },
          axisLabel: { color: MUTED_COLOR, fontSize: 11 }
        },
        series
      },
      true
    );
  }

  // 模块5：可拖拽关键词气泡场 + 图例芯片
  function renderBubbles(d) {
    const keywords = d.keywords || [];
    const categories = Array.from(new Set(keywords.map((k) => k.category)));

    if (!bubbleField) {
      const container = document.getElementById("bubbleField");
      bubbleField = new window.BubbleField(container, {
        onSelect: (kw) => {
          highlightBlueOceanByName(kw.name, kw.category);
          if (kw.category) {
            state.currentDomain = kw.category;
            const select = document.getElementById("domainFilter");
            if (select) select.value = kw.category;
            renderDomainRank(state.data);
            renderTrend(state.data);
            renderSentiment(state.data);
          }
        }
      });
    }

    bubbleField.setData(keywords, categories, PALETTE);
    bubbleField.setActiveCategory(state.activeCategory);

    const legendEl = document.getElementById("bubbleLegend");
    if (legendEl) {
      legendEl.innerHTML = "";
      categories.forEach((cat, idx) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "legend-chip";
        if (state.activeCategory) {
          chip.classList.add(state.activeCategory === cat ? "active" : "dimmed");
        }
        const color = PALETTE[idx % PALETTE.length];
        chip.innerHTML = `<span class="legend-dot" style="background:${color}"></span><span>${cat}</span>`;
        chip.addEventListener("click", () => {
          state.activeCategory = state.activeCategory === cat ? null : cat;
          bubbleField.setActiveCategory(state.activeCategory);
          legendEl.querySelectorAll(".legend-chip").forEach((c, cIdx) => {
            const cName = categories[cIdx];
            c.classList.toggle("active", state.activeCategory === cName);
            c.classList.toggle("dimmed", Boolean(state.activeCategory && state.activeCategory !== cName));
          });
        });
        legendEl.appendChild(chip);
      });
    }
  }

  function highlightBlueOceanByName(keywordName, fallbackDomain) {
    if (!charts.blueOcean || !state.data) return;
    const points = state.data.blueOcean || [];
    const stripped = (keywordName || "").replace(/^\[[^\]]+\]\s*/, "");
    const cleanTarget = stripped.split(" · ")[0].trim();
    let idx = points.findIndex((p) => p[3] === cleanTarget || p[3].includes(cleanTarget));
    if (idx < 0 && fallbackDomain) {
      idx = points.findIndex((p) => p[4] === fallbackDomain);
    }
    if (idx >= 0) {
      charts.blueOcean.dispatchAction({
        type: "showTip",
        seriesIndex: 0,
        dataIndex: idx
      });
    }
  }

  // 图表6：蓝海选题推荐
  function renderBlueOcean(d) {
    if (!charts.blueOcean) {
      charts.blueOcean = echarts.init(document.getElementById("chartBlueOcean"));
      charts.blueOcean.on("click", (params) => {
        if (params && Array.isArray(params.data) && params.data[5]) {
          window.open(params.data[5], "_blank", "noopener");
        }
      });
    }

    const points = d.blueOcean || [];
    charts.blueOcean.setOption({
      tooltip: {
        confine: true,
        backgroundColor: "rgba(6, 18, 44, 0.92)",
        borderColor: PALETTE[0],
        textStyle: { color: "#fff" },
        formatter: (p) => {
          const [demand, supply, heat, title, domain, url, plat] = p.data;
          const zone = demand >= 65 && supply <= 45 ? "【蓝海高潜区】" : "【常规竞争区】";
          const platStr = plat ? ` | 代表源：${plat}` : "";
          const linkHint = url ? `<br/><span style='color:#00e5ff'>点击打开${plat || "源站"}代表内容 ↗</span>` : "";
          return `${zone}<br/>选题：<b>${title}</b><br/>领域：${domain}${platStr}<br/>需求指数：${demand} | 供给指数：${supply}<br/>综合热度：${heat}${linkHint}`;
        }
      },
      grid: { top: 24, right: 20, bottom: 30, left: 42 },
      xAxis: {
        name: "需求指数",
        nameLocation: "middle",
        nameGap: 20,
        nameTextStyle: { color: MUTED_COLOR, fontSize: 10 },
        min: 35,
        max: 102,
        splitLine: { lineStyle: { color: GRID_LINE_COLOR } },
        axisLabel: { color: MUTED_COLOR, fontSize: 10 }
      },
      yAxis: {
        name: "供给指数",
        nameTextStyle: { color: MUTED_COLOR, fontSize: 10 },
        min: 10,
        max: 100,
        splitLine: { lineStyle: { color: GRID_LINE_COLOR } },
        axisLabel: { color: MUTED_COLOR, fontSize: 10 }
      },
      series: [
        {
          type: "scatter",
          cursor: "pointer",
          symbolSize: (item) => Math.max(12, Number(item[2] || 60) * 0.24),
          data: points,
          itemStyle: {
            color: (p) => {
              const [demand, supply] = p.data;
              return demand >= 65 && supply <= 45 ? "#00e5ff" : "#64748b";
            },
            shadowBlur: 10,
            shadowColor: "rgba(0, 229, 255, 0.35)"
          },
          label: {
            show: true,
            position: "top",
            distance: 4,
            fontSize: 9.5,
            color: "#d9f6ff",
            formatter: (p) => {
              const title = p.data[3] || "";
              const [demand, supply] = p.data;
              if (demand >= 65 && supply <= 45 && p.dataIndex < 2) {
                return title.slice(0, 7);
              }
              if (title === "企业级RAG知识库实战") return "企业级RAG";
              if (title === "选调生面试情景模拟") return "选调生面试";
              return "";
            }
          },
          labelLayout: {
            hideOverlap: true
          },
          markArea: {
            silent: true,
            itemStyle: {
              color: "rgba(0, 229, 255, 0.11)",
              borderColor: "rgba(0, 229, 255, 0.48)",
              borderWidth: 1,
              borderType: "dashed"
            },
            label: {
              show: true,
              position: ["3%", "6%"],
              color: "#00e5ff",
              fontWeight: 700,
              fontSize: 11,
              formatter: "蓝海区"
            },
            data: [[{ coord: [65, 10] }, { coord: [102, 45] }]]
          }
        }
      ]
    });
  }

  // 图表7：评论情感分析
  function renderSentiment(d) {
    if (!charts.sentiment) {
      charts.sentiment = echarts.init(document.getElementById("chartSentiment"));
    }

    const allRows = d.sentimentByDomain || [];
    const subTag = document.getElementById("sentimentSubTag");
    const rows =
      state.currentDomain === "all"
        ? allRows.slice(0, 6)
        : allRows.filter((item) => item.domain === state.currentDomain);

    if (subTag) {
      subTag.textContent =
        state.currentDomain === "all"
          ? "重点领域情感占比"
          : `${state.currentDomain} · 评论情感占比`;
    }

    charts.sentiment.setOption(
      {
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          backgroundColor: "rgba(6, 18, 44, 0.92)",
          borderColor: PALETTE[0],
          textStyle: { color: "#fff" },
          formatter: (params) =>
            params.map((p) => `${p.marker}${p.seriesName}：${p.value}%`).join("<br/>")
        },
        legend: {
          top: 0,
          textStyle: { color: TEXT_COLOR, fontSize: 11 }
        },
        grid: { top: 28, right: 16, bottom: 16, left: 74 },
        xAxis: {
          type: "value",
          max: 100,
          splitLine: { lineStyle: { color: GRID_LINE_COLOR } },
          axisLabel: { color: MUTED_COLOR, fontSize: 10, formatter: "{value}%" }
        },
        yAxis: {
          type: "category",
          data: rows.map((r) => r.domain),
          axisLine: { lineStyle: { color: GRID_LINE_COLOR } },
          axisTick: { show: false },
          axisLabel: { color: TEXT_COLOR, fontSize: 11 }
        },
        series: [
          {
            name: "正面",
            type: "bar",
            stack: "total",
            barWidth: 13,
            itemStyle: { color: "#22d3ee" },
            data: rows.map((r) => r.positive)
          },
          {
            name: "中性",
            type: "bar",
            stack: "total",
            itemStyle: { color: "#3b82f6" },
            data: rows.map((r) => r.neutral)
          },
          {
            name: "负面",
            type: "bar",
            stack: "total",
            itemStyle: { color: "#f87171", borderRadius: [0, 4, 4, 0] },
            data: rows.map((r) => r.negative)
          }
        ]
      },
      true
    );
  }

  // 模块8：选题推荐榜（支持点击定位与外部跳转）
  function renderTable(d) {
    const viewport = document.getElementById("topicScrollViewport");
    const track = document.getElementById("topicTableBody");
    if (!viewport || !track) return;

    const list = d.recommendations || [];
    const renderStars = (score) => {
      const full = Math.floor(score);
      const half = score % 1 >= 0.5 ? "☆" : "";
      return "★".repeat(full) + half;
    };

    const compClass = (c) => {
      if (c === "极低" || c === "低" || c === "较低") return "comp-low";
      if (c === "中等") return "comp-mid";
      return "comp-high";
    };

    const buildRowsHtml = (items) =>
      items
        .map((item) => {
          const topClass = item.rank <= 3 ? `top${item.rank}` : "";
          const safeUrl = item.url ? item.url.replace(/"/g, "&quot;") : "";
          const linkHtml = safeUrl
            ? `<a class="topic-link" href="${safeUrl}" target="_blank" rel="noopener" title="打开源平台代表内容">↗</a>`
            : "";
          return `
            <div class="table-row" data-topic="${item.topic.replace(/"/g, "&quot;")}" data-domain="${item.domain}">
              <span><i class="rank-badge ${topClass}">${item.rank}</i></span>
              <span class="topic-cell">
                <span class="topic-name" title="${item.topic}">${item.topic}</span>
                ${linkHtml}
              </span>
              <span>${item.domain}</span>
              <span>${item.demand}</span>
              <span class="${compClass(item.competition)}">${item.competition}</span>
              <span class="stars">${renderStars(item.stars)}</span>
            </div>
          `;
        })
        .join("");

    const rowsHtml = buildRowsHtml(list);
    track.innerHTML = rowsHtml + rowsHtml;

    track.querySelectorAll(".table-row").forEach((row) => {
      row.addEventListener("click", (e) => {
        if (e.target && e.target.closest(".topic-link")) {
          return;
        }
        track.querySelectorAll(".table-row.selected").forEach((r) => r.classList.remove("selected"));
        row.classList.add("selected");
        scrollPausedUntil = Date.now() + 4500;
        const topic = row.getAttribute("data-topic") || "";
        const domain = row.getAttribute("data-domain") || "";
        highlightBlueOceanByName(topic, domain);
      });
    });

    if (!scrollRafStarted) {
      scrollRafStarted = true;
      let offset = 0;
      viewport.addEventListener("mouseenter", () => {
        scrollHovered = true;
      });
      viewport.addEventListener("mouseleave", () => {
        scrollHovered = false;
      });

      const scrollStep = () => {
        if (!scrollHovered && Date.now() > scrollPausedUntil) {
          offset += 0.45;
          const halfHeight = track.scrollHeight / 2;
          if (halfHeight > 0 && offset >= halfHeight) {
            offset = 0;
          }
          track.style.transform = `translateY(-${offset}px)`;
        }
        requestAnimationFrame(scrollStep);
      };
      requestAnimationFrame(scrollStep);
    }
  }

  function renderAll(d) {
    state.data = d;
    rebuildDomainFilter(d);
    renderHeaderStatus(d);
    renderKpis(d);
    renderDomainRank(d);
    renderPlatform(d);
    renderPriceSales(d);
    renderTrend(d);
    renderBubbles(d);
    renderBlueOcean(d);
    renderSentiment(d);
    renderTable(d);
    updateClockAndMeta();
  }

  function schedulePoll() {
    if (state.pollTimer) clearTimeout(state.pollTimer);
    const delay = state.offline ? 10000 : 60000;
    state.pollTimer = setTimeout(async () => {
      await fetchDashboard(true);
      schedulePoll();
    }, delay);
  }

  async function fetchDashboard(isPoll) {
    try {
      const resp = await fetch("/api/dashboard", { cache: "no-store" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const payload = await resp.json();

      const wasOffline = state.offline;
      state.offline = false;
      state.fromServer = true;
      state.lostNotified = false;

      const nextUpdated = payload && payload.meta ? payload.meta.updatedAt : null;
      const changed = isPoll && nextUpdated && nextUpdated !== state.lastUpdatedAt;
      state.lastUpdatedAt = nextUpdated;

      renderAll(payload);
      if (wasOffline) {
        renderHeaderStatus(payload);
        showToast("已重新连接本地采集服务");
      } else if (changed) {
        const now = new Date();
        const pad = (n) => String(n).padStart(2, "0");
        showToast(`数据已更新 · ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`);
      }
    } catch (_) {
      if (state.data) {
        const wasOnline = !state.offline;
        state.offline = true;
        renderHeaderStatus(state.data);
        updateClockAndMeta();
        if (wasOnline && !state.lostNotified) {
          state.lostNotified = true;
          showToast("本地采集服务未运行，请双击 start.bat 启动");
        }
      } else if (window.DATA) {
        state.offline = true;
        renderAll(window.DATA);
      }
    }
  }

  async function triggerManualRefresh() {
    if (state.offline || state.refreshing) return;
    const btn = document.getElementById("refreshBtn");
    const label = btn ? btn.querySelector(".refresh-label") : null;

    state.refreshing = true;
    if (btn) btn.classList.add("spinning");
    if (label) label.textContent = "启动中...";

    try {
      const resp = await fetch("/api/refresh", { method: "POST" });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const pollStatus = async () => {
        try {
          const res = await fetch("/api/status", { cache: "no-store" });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const st = await res.json();
          if (st.running) {
            if (label) label.textContent = `采集中 ${st.progress || ""}`;
            setTimeout(pollStatus, 3000);
          } else {
            state.refreshing = false;
            if (btn) btn.classList.remove("spinning");
            if (label) label.textContent = "立即刷新";
            await fetchDashboard(true);
            if (st.lastError) {
              showToast(`采集完成（部分异常：${st.lastError}）`);
            }
          }
        } catch (_) {
          state.refreshing = false;
          state.offline = true;
          renderHeaderStatus(state.data);
          if (btn) btn.classList.remove("spinning");
          if (label) label.textContent = "立即刷新";
          showToast("无法连接本地采集服务，请先双击 start.bat 启动后端");
          schedulePoll();
        }
      };
      setTimeout(pollStatus, 1200);
    } catch (_) {
      state.refreshing = false;
      state.offline = true;
      renderHeaderStatus(state.data);
      if (btn) btn.classList.remove("spinning");
      if (label) label.textContent = "立即刷新";
      showToast("无法连接本地采集服务，请先双击 start.bat 启动后端");
      schedulePoll();
    }
  }

  function init() {
    updateClockAndMeta();
    setInterval(updateClockAndMeta, 1000);

    const select = document.getElementById("domainFilter");
    if (select) {
      select.addEventListener("change", (e) => {
        state.currentDomain = e.target.value;
        if (state.data) {
          renderDomainRank(state.data);
          renderTrend(state.data);
          renderSentiment(state.data);
        }
      });
    }

    const refreshBtn = document.getElementById("refreshBtn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", triggerManualRefresh);
    }

    fetchDashboard(false).then(schedulePoll);

    window.addEventListener("resize", () => {
      Object.values(charts).forEach((chart) => {
        if (chart && typeof chart.resize === "function") {
          chart.resize();
        }
      });
      if (bubbleField) {
        bubbleField.resize();
      }
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
