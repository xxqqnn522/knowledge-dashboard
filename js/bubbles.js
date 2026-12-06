(function (global) {
  "use strict";

  function formatBubbleLabel(name) {
    if (!name || name.length <= 4) return [name || ""];
    const asciiMatch = name.match(/^([A-Za-z0-9]+)([\u4e00-\u9fa5].*)$/);
    if (asciiMatch) return [asciiMatch[1], asciiMatch[2]];
    const cnAsciiMatch = name.match(/^([\u4e00-\u9fa5]+)([A-Za-z0-9].*)$/);
    if (cnAsciiMatch) return [cnAsciiMatch[1], cnAsciiMatch[2]];
    const mid = Math.ceil(name.length / 2);
    return [name.slice(0, mid), name.slice(mid)];
  }

  function hexToRgba(hex, alpha) {
    const clean = (hex || "#00e5ff").replace("#", "");
    const r = parseInt(clean.substring(0, 2), 16) || 0;
    const g = parseInt(clean.substring(2, 4), 16) || 229;
    const b = parseInt(clean.substring(4, 6), 16) || 255;
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }

  class BubbleField {
    constructor(container, options = {}) {
      this.container = container;
      this.canvas = container.querySelector("canvas");
      this.tooltip = container.querySelector(".bubble-tooltip");
      this.ctx = this.canvas ? this.canvas.getContext("2d") : null;
      this.onSelect = options.onSelect || function () {};
      this.onHover = options.onHover || function () {};

      this.width = 0;
      this.height = 0;
      this.dpr = Math.min(window.devicePixelRatio || 1, 2);

      this.keywords = [];
      this.categories = [];
      this.palette = ["#00e5ff", "#3b82f6", "#22d3ee", "#34d399", "#fbbf24"];
      this.bubbles = [];
      this.ripples = [];
      this.activeCategory = null;
      this.selectedName = null;

      this.hovered = null;
      this.dragging = null;
      this.dragOffsetX = 0;
      this.dragOffsetY = 0;
      this.downX = 0;
      this.downY = 0;
      this.movedDist = 0;
      this.lastInteraction = -Infinity;
      this.settled = false;
      this._dirty = true;
      this._sizeChanged = false;
      this._rafId = null;
      this._resizePending = false;
      this._ro = null;
      this._roRaf = null;

      this._bindEvents();
      this._observeResize();
      this.resize();
      this._startLoop();
    }

    _observeResize() {
      if (typeof ResizeObserver === "undefined" || !this.container) return;
      this._ro = new ResizeObserver(() => {
        if (this._roRaf) return;
        this._roRaf = requestAnimationFrame(() => {
          this._roRaf = null;
          if (!this.container) return;
          const rect = this.container.getBoundingClientRect();
          if (
            Math.abs(rect.width - this.width) > 1 ||
            Math.abs(rect.height - this.height) > 1
          ) {
            this.resize();
          }
        });
      });
      this._ro.observe(this.container);
    }

    _bindEvents() {
      if (!this.canvas) return;
      this.canvas.style.touchAction = "none";
      this.canvas.style.cursor = "grab";

      this.canvas.addEventListener("pointerdown", (e) => this._onPointerDown(e));
      this.canvas.addEventListener("pointermove", (e) => this._onPointerMove(e));
      this.canvas.addEventListener("pointerup", (e) => this._onPointerUp(e));
      this.canvas.addEventListener("pointercancel", (e) => this._onPointerUp(e));
      this.canvas.addEventListener("pointerleave", () => {
        if (!this.dragging && this.hovered) {
          this.hovered = null;
          this._dirty = true;
          this._hideTooltip();
        }
      });
    }

    _getLocalPos(e) {
      const rect = this.canvas.getBoundingClientRect();
      return {
        x: e.clientX - rect.left,
        y: e.clientY - rect.top,
      };
    }

    _hitTest(x, y) {
      for (let i = this.bubbles.length - 1; i >= 0; i--) {
        const b = this.bubbles[i];
        const dx = x - b.x;
        const dy = y - b.y;
        const hitR = b.r * b.scale;
        if (dx * dx + dy * dy <= hitR * hitR) {
          return b;
        }
      }
      return null;
    }

    _onPointerDown(e) {
      const pos = this._getLocalPos(e);
      const hit = this._hitTest(pos.x, pos.y);
      if (!hit) return;

      this.dragging = hit;
      this.lastInteraction = performance.now();
      this.settled = false;
      this._dirty = true;
      this.downX = pos.x;
      this.downY = pos.y;
      this.movedDist = 0;
      this.dragOffsetX = hit.x - pos.x;
      this.dragOffsetY = hit.y - pos.y;
      this.canvas.style.cursor = "grabbing";
      if (this.canvas.setPointerCapture) {
        try {
          this.canvas.setPointerCapture(e.pointerId);
        } catch (_) {
          // Ignore synthetic events without active pointerId
        }
      }
    }

    _onPointerMove(e) {
      const pos = this._getLocalPos(e);
      if (this.dragging) {
        this.lastInteraction = performance.now();
        this.settled = false;
        this._dirty = true;
        const dx = pos.x - this.downX;
        const dy = pos.y - this.downY;
        this.movedDist = Math.max(this.movedDist, Math.hypot(dx, dy));

        const pad = this.dragging.r + 4;
        this.dragging.x = Math.max(pad, Math.min(this.width - pad, pos.x + this.dragOffsetX));
        this.dragging.y = Math.max(pad, Math.min(this.height - pad, pos.y + this.dragOffsetY));
        this.dragging.vx = 0;
        this.dragging.vy = 0;
        this._showTooltip(this.dragging, pos.x, pos.y);
        return;
      }

      const hit = this._hitTest(pos.x, pos.y);
      if (hit !== this.hovered) {
        this.hovered = hit;
        this._dirty = true;
        this.settled = false;
        this.onHover(hit ? hit.raw : null);
      }
      if (hit) {
        this.canvas.style.cursor = "grab";
        this._showTooltip(hit, pos.x, pos.y);
      } else {
        this.canvas.style.cursor = "default";
        this._hideTooltip();
      }
    }

    _onPointerUp(e) {
      if (!this.dragging) return;
      const released = this.dragging;
      this.dragging = null;
      this.lastInteraction = performance.now();
      this.settled = false;
      this._dirty = true;
      this.canvas.style.cursor = this.hovered ? "grab" : "default";

      if (this.canvas.releasePointerCapture) {
        try {
          this.canvas.releasePointerCapture(e.pointerId);
        } catch (_) {
          // Ignore
        }
      }

      this.ripples.push({
        x: released.x,
        y: released.y,
        r: released.r * 0.9,
        maxR: released.r * 2.1,
        alpha: 0.75,
        color: released.color,
      });

      if (this.movedDist < 4) {
        this.selectedName = released.name;
        this.onSelect(released.raw);
      }
    }

    _showTooltip(bubble, px, py) {
      if (!this.tooltip) return;
      this.tooltip.innerHTML =
        `<div>关键词：<b>${bubble.name}</b></div>` +
        `<div>所属领域：${bubble.category}</div>` +
        `<div>热度指数：${bubble.heat}</div>` +
        `<div class="tip-hint">拖拽可移动松开回弹 · 点击联动蓝海图</div>`;
      this.tooltip.style.display = "block";

      const tipW = this.tooltip.offsetWidth || 160;
      const tipH = this.tooltip.offsetHeight || 70;
      let left = px + 14;
      let top = py - tipH - 8;
      if (left + tipW > this.width - 6) left = Math.max(6, px - tipW - 14);
      if (top < 6) top = Math.min(this.height - tipH - 6, py + 14);

      this.tooltip.style.left = `${left}px`;
      this.tooltip.style.top = `${top}px`;
    }

    _hideTooltip() {
      if (this.tooltip) {
        this.tooltip.style.display = "none";
      }
    }

    setActiveCategory(category) {
      this.activeCategory = category || null;
      this._dirty = true;
    }

    setData(keywords, categories, palette) {
      this.keywords = Array.isArray(keywords) ? keywords.slice() : [];
      this.categories = Array.isArray(categories) ? categories.slice() : [];
      if (Array.isArray(palette) && palette.length) {
        this.palette = palette;
      }
      this._dirty = true;
      this._layoutBubbles();
    }

    resize() {
      if (!this.container || !this.canvas) return;
      const rect = this.container.getBoundingClientRect();
      if (rect.width < 10 || rect.height < 10) {
        if (!this._resizePending) {
          this._resizePending = true;
          requestAnimationFrame(() => {
            this._resizePending = false;
            this.resize();
          });
        }
        return;
      }

      const sizeChanged =
        Math.abs(rect.width - this.width) > 1 ||
        Math.abs(rect.height - this.height) > 1;
      this._sizeChanged = sizeChanged;
      this.dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.width = rect.width;
      this.height = rect.height;
      this.canvas.width = Math.round(this.width * this.dpr);
      this.canvas.height = Math.round(this.height * this.dpr);
      this.canvas.style.width = `${this.width}px`;
      this.canvas.style.height = `${this.height}px`;
      if (this.ctx) {
        this.ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
      }
      this._dirty = true;
      this._layoutBubbles();
    }

    _layoutBubbles() {
      if (!this.keywords.length || this.width < 20 || this.height < 20) return;

      const existingMap = new Map(this.bubbles.map((b) => [b.name, b]));
      const sorted = [...this.keywords].sort((a, b) => b.heat - a.heat);
      const heats = sorted.map((k) => Number(k.heat) || 60);
      const minH = Math.min(...heats);
      const maxH = Math.max(...heats);
      const span = Math.max(1, maxH - minH);

      const minDim = Math.min(this.width, this.height);
      const baseMinR = Math.max(14, minDim * 0.065);
      const baseMaxR = Math.max(24, minDim * 0.13);

      const packed = [];
      const cx = this.width / 2;
      const cy = this.height / 2;
      const aspectX = Math.max(1.0, (this.width / Math.max(1, this.height)) * 0.92);
      const gap = 4;

      for (let i = 0; i < sorted.length; i++) {
        const item = sorted[i];
        const t = (item.heat - minH) / span;
        const r = baseMinR + t * (baseMaxR - baseMinR);

        let placedX = cx;
        let placedY = cy;
        if (i > 0) {
          let angle = i * 2.3999632; // golden angle
          const step = 4;
          let found = false;
          let lastTx = cx;
          let lastTy = cy;
          for (let iter = 0; iter < 600; iter++) {
            const dist = step * Math.sqrt(iter + 1);
            const tx = cx + Math.cos(angle) * dist * aspectX;
            const ty = cy + Math.sin(angle) * dist * 0.85;
            lastTx = tx;
            lastTy = ty;
            angle += 0.35;

            let overlaps = false;
            for (let j = 0; j < packed.length; j++) {
              const o = packed[j];
              const minD = r + o.targetR + gap;
              const dx = tx - o.homeX;
              const dy = ty - o.homeY;
              if (dx * dx + dy * dy < minD * minD) {
                overlaps = true;
                break;
              }
            }
            if (!overlaps) {
              placedX = tx;
              placedY = ty;
              found = true;
              break;
            }
          }
          if (!found) {
            placedX = lastTx;
            placedY = lastTy;
          }
        }

        const catIdx = Math.max(0, this.categories.indexOf(item.category));
        const color = this.palette[catIdx % this.palette.length];
        packed.push({
          raw: item,
          name: item.name,
          category: item.category,
          heat: item.heat,
          color,
          targetR: r,
          homeX: placedX,
          homeY: placedY,
        });
      }

      // Scale packed bounding box into container bounds with padding
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      for (const p of packed) {
        minX = Math.min(minX, p.homeX - p.targetR);
        maxX = Math.max(maxX, p.homeX + p.targetR);
        minY = Math.min(minY, p.homeY - p.targetR);
        maxY = Math.max(maxY, p.homeY + p.targetR);
      }

      const packW = Math.max(1, maxX - minX);
      const packH = Math.max(1, maxY - minY);
      const pad = 8;
      const availW = Math.max(40, this.width - pad * 2);
      const availH = Math.max(40, this.height - pad * 2);
      const fitScale = Math.min(1.0, availW / packW, availH / packH);
      const packCx = (minX + maxX) / 2;
      const packCy = (minY + maxY) / 2;

      for (const p of packed) {
        p.homeX = cx + (p.homeX - packCx) * fitScale;
        p.homeY = cy + (p.homeY - packCy) * fitScale;
        p.targetR = p.targetR * fitScale;
      }

      // Deterministic post-pass to guarantee zero home overlaps & full bounds containment
      const margin = 4;
      const sepGap = 2;
      for (let round = 0; round < 8; round++) {
        let clean = false;
        for (let iter = 0; iter < 200; iter++) {
          let hadOverlap = false;
          for (let i = 0; i < packed.length; i++) {
            const a = packed[i];
            for (let j = i + 1; j < packed.length; j++) {
              const b = packed[j];
              let dx = b.homeX - a.homeX;
              let dy = b.homeY - a.homeY;
              let dist = Math.hypot(dx, dy);
              const minD = a.targetR + b.targetR + sepGap;
              if (dist < minD - 0.01) {
                hadOverlap = true;
                if (dist < 0.001) {
                  dx = 1;
                  dy = 0;
                  dist = 1;
                }
                const push = (minD - dist) * 0.55;
                const nx = dx / dist;
                const ny = dy / dist;
                a.homeX -= nx * push;
                a.homeY -= ny * push;
                b.homeX += nx * push;
                b.homeY += ny * push;
              }
            }
          }

          for (let i = 0; i < packed.length; i++) {
            const p = packed[i];
            const minBx = p.targetR + margin;
            const maxBx = Math.max(minBx, this.width - p.targetR - margin);
            const minBy = p.targetR + margin;
            const maxBy = Math.max(minBy, this.height - p.targetR - margin);
            if (p.homeX < minBx) { p.homeX = minBx; }
            if (p.homeX > maxBx) { p.homeX = maxBx; }
            if (p.homeY < minBy) { p.homeY = minBy; }
            if (p.homeY > maxBy) { p.homeY = maxBy; }
          }

          // Re-check after clamping
          if (!hadOverlap) {
            let postOverlap = false;
            for (let i = 0; i < packed.length && !postOverlap; i++) {
              const a = packed[i];
              for (let j = i + 1; j < packed.length; j++) {
                const b = packed[j];
                const d = Math.hypot(b.homeX - a.homeX, b.homeY - a.homeY);
                if (d < a.targetR + b.targetR + sepGap - 0.05) {
                  postOverlap = true;
                  break;
                }
              }
            }
            if (!postOverlap) {
              clean = true;
              break;
            }
          }
        }
        if (clean) break;
        for (const p of packed) {
          p.targetR *= 0.92;
        }
      }

      const snapToHome = this._sizeChanged;
      this._sizeChanged = false;

      this.bubbles = packed.map((p) => {
        const prev = existingMap.get(p.name);
        const snap = !prev || snapToHome;
        return {
          raw: p.raw,
          name: p.name,
          category: p.category,
          heat: p.heat,
          color: p.color,
          lines: formatBubbleLabel(p.name),
          homeX: p.homeX,
          homeY: p.homeY,
          x: snap ? p.homeX : prev.x,
          y: snap ? p.homeY : prev.y,
          vx: snap ? 0 : prev.vx,
          vy: snap ? 0 : prev.vy,
          r: snap ? p.targetR : prev.r,
          targetR: p.targetR,
          scale: snap ? 1 : prev.scale,
        };
      });
      this.settled = false;
      this._dirty = true;
    }

    _stepPhysics() {
      if (
        this.settled &&
        !this.dragging &&
        !this.hovered &&
        this.ripples.length === 0
      ) {
        return;
      }

      const k = 0.08;
      const damping = 0.82;
      const list = this.bubbles;
      const now = performance.now();
      const runCollisions =
        Boolean(this.dragging) || now - this.lastInteraction < 1200;

      let allAtHome = true;
      for (let i = 0; i < list.length; i++) {
        const b = list[i];
        b.r += (b.targetR - b.r) * 0.14;
        if (Math.abs(b.targetR - b.r) < 0.05) {
          b.r = b.targetR;
        } else {
          allAtHome = false;
        }

        let targetScale = 1.0;
        if (this.dragging === b) targetScale = 1.12;
        else if (this.hovered === b) targetScale = 1.06;
        b.scale += (targetScale - b.scale) * 0.22;
        if (Math.abs(targetScale - b.scale) < 0.002) {
          b.scale = targetScale;
        } else {
          allAtHome = false;
        }

        if (this.dragging === b) {
          allAtHome = false;
          continue;
        }

        const fx = (b.homeX - b.x) * k;
        const fy = (b.homeY - b.y) * k;
        b.vx = (b.vx + fx) * damping;
        b.vy = (b.vy + fy) * damping;
        b.x += b.vx;
        b.y += b.vy;

        if (
          Math.abs(b.homeX - b.x) < 0.15 &&
          Math.abs(b.homeY - b.y) < 0.15 &&
          Math.abs(b.vx) < 0.05 &&
          Math.abs(b.vy) < 0.05
        ) {
          b.x = b.homeX;
          b.y = b.homeY;
          b.vx = 0;
          b.vy = 0;
        } else {
          allAtHome = false;
        }
      }

      if (runCollisions) {
        for (let i = 0; i < list.length; i++) {
          const a = list[i];
          for (let j = i + 1; j < list.length; j++) {
            const b = list[j];
            const dx = b.x - a.x;
            const dy = b.y - a.y;
            const dist = Math.hypot(dx, dy) || 0.001;
            const minD =
              this.dragging === a || this.dragging === b
                ? a.r * a.scale + b.r * b.scale + 2.5
                : a.r + b.r + 1;
            if (dist < minD) {
              const push = (minD - dist) * 0.45;
              const nx = dx / dist;
              const ny = dy / dist;
              if (this.dragging === a) {
                b.x += nx * push * 1.6;
                b.y += ny * push * 1.6;
                b.vx += nx * push * 0.25;
                b.vy += ny * push * 0.25;
              } else if (this.dragging === b) {
                a.x -= nx * push * 1.6;
                a.y -= ny * push * 1.6;
                a.vx -= nx * push * 0.25;
                a.vy -= ny * push * 0.25;
              } else {
                a.x -= nx * push * 0.5;
                a.y -= ny * push * 0.5;
                b.x += nx * push * 0.5;
                b.y += ny * push * 0.5;
              }
            }
          }
        }
      }

      for (let i = this.ripples.length - 1; i >= 0; i--) {
        const rp = this.ripples[i];
        rp.r += (rp.maxR - rp.r) * 0.12;
        rp.alpha *= 0.9;
        if (rp.alpha < 0.03) {
          this.ripples.splice(i, 1);
        }
      }

      this.settled = !runCollisions && allAtHome && this.ripples.length === 0;
    }

    _fitAndDrawLabel(ctx, b, radius) {
      const maxWidth = 1.7 * radius;
      const maxTotalHeight = 1.5 * radius;
      const weight = b.heat >= 85 ? 600 : 500;
      let lines = b.lines;
      let fontSize = Math.min(13, radius * 0.36);

      while (fontSize > 8) {
        ctx.font = `${weight} ${fontSize}px "Microsoft YaHei", sans-serif`;
        const widest = Math.max(...lines.map((ln) => ctx.measureText(ln).width));
        const lineH = fontSize * 1.15;
        if (widest <= maxWidth && lineH * lines.length <= maxTotalHeight) {
          break;
        }
        fontSize = Math.max(8, fontSize - 0.5);
      }

      ctx.font = `${weight} ${fontSize}px "Microsoft YaHei", sans-serif`;
      let lineH = fontSize * 1.15;
      let widest = Math.max(...lines.map((ln) => ctx.measureText(ln).width));

      // If 2 lines still overflow at 8px, fall back to truncated single line
      if (lines.length === 2 && (widest > maxWidth || lineH * 2 > maxTotalHeight)) {
        lines = [b.name];
        widest = ctx.measureText(lines[0]).width;
      }

      if (lines.length === 1 && widest > maxWidth) {
        let txt = lines[0];
        while (txt.length > 1 && ctx.measureText(`${txt}…`).width > maxWidth) {
          txt = txt.slice(0, -1);
        }
        lines = [txt.length < lines[0].length ? `${txt}…` : txt];
      }

      ctx.fillStyle = "#ffffff";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      if (lines.length === 1) {
        ctx.fillText(lines[0], b.x, b.y);
      } else {
        ctx.fillText(lines[0], b.x, b.y - lineH * 0.5);
        ctx.fillText(lines[1], b.x, b.y + lineH * 0.5);
      }
    }

    _draw() {
      const ctx = this.ctx;
      if (!ctx || this.width < 10 || this.height < 10) return;

      ctx.clearRect(0, 0, this.width, this.height);

      for (const rp of this.ripples) {
        ctx.save();
        ctx.beginPath();
        ctx.arc(rp.x, rp.y, rp.r, 0, Math.PI * 2);
        ctx.strokeStyle = hexToRgba(rp.color, rp.alpha);
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.restore();
      }

      const ordered = [...this.bubbles].sort((a, b) => {
        const pa = a === this.dragging ? 2 : a === this.hovered ? 1 : 0;
        const pb = b === this.dragging ? 2 : b === this.hovered ? 1 : 0;
        return pa - pb;
      });

      for (const b of ordered) {
        const isDimmed =
          this.activeCategory && b.category !== this.activeCategory;
        const isActive =
          this.dragging === b || this.hovered === b || this.selectedName === b.name;
        const radius = b.r * b.scale;

        ctx.save();
        ctx.globalAlpha = isDimmed ? 0.24 : 1.0;

        if (isActive) {
          ctx.shadowBlur = this.dragging === b ? 22 : 14;
          ctx.shadowColor = hexToRgba(b.color, 0.85);
        } else {
          ctx.shadowBlur = 8;
          ctx.shadowColor = hexToRgba(b.color, 0.35);
        }

        const grad = ctx.createRadialGradient(
          b.x - radius * 0.3,
          b.y - radius * 0.3,
          radius * 0.1,
          b.x,
          b.y,
          radius
        );
        grad.addColorStop(0, hexToRgba(b.color, 0.9));
        grad.addColorStop(1, hexToRgba(b.color, 0.28));

        ctx.beginPath();
        ctx.arc(b.x, b.y, radius, 0, Math.PI * 2);
        ctx.fillStyle = grad;
        ctx.fill();

        ctx.lineWidth = isActive ? 2.2 : 1.3;
        ctx.strokeStyle = isActive ? "#ffffff" : b.color;
        ctx.stroke();

        ctx.shadowBlur = 0;
        this._fitAndDrawLabel(ctx, b, radius);
        ctx.restore();
      }
    }

    _startLoop() {
      const tick = () => {
        if (
          !this.settled ||
          this._dirty ||
          this.dragging ||
          this.hovered ||
          this.ripples.length > 0
        ) {
          this._stepPhysics();
          this._draw();
          this._dirty = false;
        }
        this._rafId = requestAnimationFrame(tick);
      };
      this._rafId = requestAnimationFrame(tick);
    }

    destroy() {
      if (this._rafId) cancelAnimationFrame(this._rafId);
      if (this._roRaf) cancelAnimationFrame(this._roRaf);
      if (this._ro) this._ro.disconnect();
    }
  }

  global.BubbleField = BubbleField;
})(window);
