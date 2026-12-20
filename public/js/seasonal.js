/**
 * public/js/seasonal.js
 * Phân tích mùa vụ, Vùng Giá Vàng 12 tháng, Chỉ báo Vùng Giá 90 ngày,
 * Chênh lệch Hàng A vs Hàng Xô, và Công cụ Tính Ngược Lịch Làm Bông.
 */

let seasonalChartInstance = null;
let spreadChartInstance = null;
let regionCompareChartInstance = null;

const VARIETY_FLOWER_DAYS = {
  ri6: { label: 'Sầu riêng Ri6', harvestDays: 105, flowerPrepDays: 40, keyA: 'ri6_a', keyB: 'ri6_b' },
  monthong: { label: 'Sầu riêng Thái (Monthong)', harvestDays: 120, flowerPrepDays: 45, keyA: 'monthong_a', keyB: 'monthong_b' },
  musang_king: { label: 'Musang King', harvestDays: 115, flowerPrepDays: 40, keyA: 'musang_king', keyB: 'musang_king' },
  black_thorn: { label: 'Black Thorn', harvestDays: 115, flowerPrepDays: 40, keyA: 'black_thorn', keyB: 'black_thorn' },
  chuong_bo: { label: 'Chuồng Bò', harvestDays: 100, flowerPrepDays: 35, keyA: 'chuong_bo', keyB: 'chuong_bo' },
  sau_huu: { label: 'Sáu Hữu', harvestDays: 105, flowerPrepDays: 40, keyA: 'sau_huu', keyB: 'sau_huu' },
};

function _getDayPrices(day, region) {
  if (!day) return null;
  if (region && region !== 'all' && day.by_region && day.by_region[region]) {
    return day.by_region[region];
  }
  return day.daily_average || day;
}

function _getSortedHistoryDays() {
  if (!historyData || !historyData.days) return [];
  return Object.keys(historyData.days)
    .sort()
    .map((date) => ({ date, ...historyData.days[date] }));
}

function _getSeasonalMonthlyStats(days) {
  const months = Array.from({ length: 12 }, (_, i) => ({
    month: i + 1,
    ri6A: [],
    ri6B: [],
    thaiA: [],
    thaiB: [],
    mk: [],
    bt: [],
    cb: [],
    sh: [],
  }));

  if (!Array.isArray(days)) return months;

  days.forEach((day) => {
    if (!day || !day.date) return;
    const parts = day.date.split('-');
    if (parts.length < 2) return;
    const mIdx = parseInt(parts[1], 10) - 1;
    if (mIdx < 0 || mIdx > 11) return;

    const avg = _getDayPrices(day, currentRegion);
    if (!avg) return;

    if (avg.ri6_a) months[mIdx].ri6A.push(avg.ri6_a);
    if (avg.ri6_b) months[mIdx].ri6B.push(avg.ri6_b);
    if (avg.monthong_a) months[mIdx].thaiA.push(avg.monthong_a);
    if (avg.monthong_b) months[mIdx].thaiB.push(avg.monthong_b);
    if (avg.musang_king) months[mIdx].mk.push(avg.musang_king);
    if (avg.black_thorn) months[mIdx].bt.push(avg.black_thorn);
    if (avg.chuong_bo) months[mIdx].cb.push(avg.chuong_bo);
    if (avg.sau_huu) months[mIdx].sh.push(avg.sau_huu);
  });

  const mean = (arr) => (arr.length ? Math.round(arr.reduce((a, b) => a + b, 0) / arr.length) : null);

  return months.map((m) => ({
    month: m.month,
    ri6A: mean(m.ri6A),
    ri6B: mean(m.ri6B),
    thaiA: mean(m.thaiA),
    thaiB: mean(m.thaiB),
    mk: mean(m.mk),
    bt: mean(m.bt),
    cb: mean(m.cb),
    sh: mean(m.sh),
    count: Math.max(m.ri6A.length, m.thaiA.length),
  }));
}

function renderSeasonalSection() {
  const container = document.getElementById('seasonal-analytics-container');
  const days = _getSortedHistoryDays();
  if (!container || days.length === 0) return;

  const stats = _getSeasonalMonthlyStats(days);
  try { _renderAIHistoricalInsights(stats, days); } catch (e) { console.error('Lỗi _renderAIHistoricalInsights:', e); }
  try { _renderPriceZone90d(days); } catch (e) { console.error('Lỗi _renderPriceZone90d:', e); }
  try { _renderSeasonalChart(stats); } catch (e) { console.error('Lỗi _renderSeasonalChart:', e); }
  try { _renderSpreadChart(stats); } catch (e) { console.error('Lỗi _renderSpreadChart:', e); }
  try { _initRegionCompareChart(days); } catch (e) { console.error('Lỗi _initRegionCompareChart:', e); }
  try { _initFlowerCalculator(stats); } catch (e) { console.error('Lỗi _initFlowerCalculator:', e); }
}

// Tự động render nếu app.js bản cũ chưa gọi renderSeasonalSection()
(function _autoInitSeasonal() {
  let tries = 0;
  const timer = setInterval(() => {
    tries += 1;
    const el = document.getElementById('ai-historical-insights');
    if (el && el.innerHTML.trim() !== '' && !el.innerHTML.includes('<!--')) {
      clearInterval(timer);
      return;
    }
    if (typeof historyData !== 'undefined' && historyData && historyData.days && Object.keys(historyData.days).length > 0) {
      renderSeasonalSection();
      clearInterval(timer);
    } else if (tries >= 20) {
      clearInterval(timer);
    }
  }, 500);
})();

function _renderPriceZone90d(days) {
  const el = document.getElementById('price-zone-90d');
  if (!el) return;

  const recent = days.slice(-90);
  const latestDay = days[days.length - 1];
  const latestAvg = _getDayPrices(latestDay, currentRegion) || {};

  const items = [
    { name: 'Ri6 (Hàng A)', val: latestAvg.ri6_a, key: 'ri6_a', extra: false },
    { name: 'Thái / Monthong (Hàng A)', val: latestAvg.monthong_a, key: 'monthong_a', extra: false },
    { name: 'Musang King', val: latestAvg.musang_king, key: 'musang_king', extra: true },
    { name: 'Black Thorn', val: latestAvg.black_thorn, key: 'black_thorn', extra: true },
    { name: 'Chuồng Bò', val: latestAvg.chuong_bo, key: 'chuong_bo', extra: true },
    { name: 'Sáu Hữu', val: latestAvg.sau_huu, key: 'sau_huu', extra: true },
  ];

  const cardsHtml = items.map((item) => {
    const vals = recent.map((d) => _getDayPrices(d, currentRegion)?.[item.key]).filter((v) => typeof v === 'number' && v > 0);
    const extraAttr = item.extra ? 'data-extra-zone="1" style="display:none"' : '';
    if (!vals.length || !item.val) {
      return `
        <div ${extraAttr} class="bg-slate-50 dark:bg-slate-800/60 rounded-xl p-3.5 border border-slate-200 dark:border-slate-700/80">
          <div class="text-xs font-bold text-slate-700 dark:text-slate-200">${item.name}</div>
          <div class="text-xs text-slate-400 mt-1">Chưa đủ dữ liệu 90 ngày</div>
        </div>`;
    }
    const minV = Math.min(...vals);
    const maxV = Math.max(...vals);
    const pct = maxV > minV ? Math.round(((item.val - minV) / (maxV - minV)) * 100) : 50;
    const clampedPct = Math.max(2, Math.min(98, pct));

    let zoneLabel = 'Vùng Trung Bình';
    let zoneClass = 'text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/60 border-amber-200 dark:border-amber-800/60';
    if (pct >= 75) {
      zoneLabel = `Vùng Giá Cao (Top ${100 - pct}%)`;
      zoneClass = 'text-emerald-700 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-950/60 border-emerald-200 dark:border-emerald-800/60';
    } else if (pct <= 25) {
      zoneLabel = 'Vùng Giá Thấp (Đáy 90 ngày)';
      zoneClass = 'text-rose-700 dark:text-rose-300 bg-rose-50 dark:bg-rose-950/60 border-rose-200 dark:border-rose-800/60';
    }

    return `
      <div ${extraAttr} class="bg-slate-50/80 dark:bg-slate-800/50 rounded-xl p-3.5 border border-slate-200 dark:border-slate-700/80 space-y-2.5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="font-bold text-xs sm:text-sm text-slate-800 dark:text-slate-100">${item.name}</span>
          <span class="text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${zoneClass}">${zoneLabel}</span>
        </div>
        <div class="relative h-2.5 bg-gradient-to-r from-rose-200 via-amber-200 to-emerald-300 dark:from-rose-900/60 dark:via-amber-900/60 dark:to-emerald-800/70 rounded-full">
          <div class="absolute top-1/2 -translate-y-1/2 -translate-x-1/2 w-4 h-4 rounded-full bg-white dark:bg-slate-900 border-2 border-slate-800 dark:border-white shadow" style="left: ${clampedPct}%"></div>
        </div>
        <div class="flex items-center justify-between text-[11px] font-mono text-slate-500 dark:text-slate-400">
          <span>Đáy: <strong class="text-slate-700 dark:text-slate-200">${formatNumber(minV)}</strong></span>
          <span>Hôm nay: <strong class="text-emerald-700 dark:text-emerald-300">${formatNumber(item.val)} đ</strong></span>
          <span>Đỉnh: <strong class="text-slate-700 dark:text-slate-200">${formatNumber(maxV)}</strong></span>
        </div>
      </div>`;
  }).join('');

  el.innerHTML = cardsHtml + `
    <div class="md:col-span-2 flex justify-center">
      <button type="button" id="btn-toggle-extra-zones" class="text-xs font-semibold text-emerald-700 dark:text-emerald-400 hover:underline cursor-pointer py-1">
        Xem thêm 4 giống khác (Musang King, Black Thorn, Chuồng Bò, Sáu Hữu)
      </button>
    </div>`;

  const toggleBtn = document.getElementById('btn-toggle-extra-zones');
  if (toggleBtn) {
    toggleBtn.addEventListener('click', () => {
      const extras = el.querySelectorAll('[data-extra-zone="1"]');
      const isHidden = extras[0]?.style.display === 'none';
      extras.forEach((node) => { node.style.display = isHidden ? '' : 'none'; });
      toggleBtn.textContent = isHidden ? 'Thu gọn 4 giống phụ' : 'Xem thêm 4 giống khác (Musang King, Black Thorn, Chuồng Bò, Sáu Hữu)';
    });
  }
}

function _renderSeasonalChart(stats) {
  const canvas = document.getElementById('seasonal-chart');
  if (!canvas || typeof Chart === 'undefined') return;

  const isDark = document.documentElement.classList.contains('dark');
  const gridColor = isDark ? 'rgba(148, 163, 184, 0.12)' : 'rgba(148, 163, 184, 0.2)';
  const textColor = isDark ? '#94a3b8' : '#64748b';

  if (seasonalChartInstance) seasonalChartInstance.destroy();

  seasonalChartInstance = new Chart(canvas, {
    type: 'bar',
    data: {
      labels: stats.map((s) => `T${s.month}`),
      datasets: [
        {
          label: 'Thái / Monthong (A)',
          data: stats.map((s) => s.thaiA),
          backgroundColor: 'rgba(245, 158, 11, 0.75)',
          borderColor: '#f59e0b',
          borderWidth: 1,
          borderRadius: 6,
        },
        {
          label: 'Ri6 (A)',
          data: stats.map((s) => s.ri6A),
          backgroundColor: 'rgba(16, 185, 129, 0.75)',
          borderColor: '#10b981',
          borderWidth: 1,
          borderRadius: 6,
        },
        {
          label: 'Musang King',
          data: stats.map((s) => s.mk),
          backgroundColor: 'rgba(168, 85, 247, 0.75)',
          borderColor: '#a855f7',
          borderWidth: 1,
          borderRadius: 6,
          hidden: true,
        },
        {
          label: 'Black Thorn',
          data: stats.map((s) => s.bt),
          backgroundColor: 'rgba(244, 63, 94, 0.75)',
          borderColor: '#f43f5e',
          borderWidth: 1,
          borderRadius: 6,
          hidden: true,
        },
        {
          label: 'Chuồng Bò',
          data: stats.map((s) => s.cb),
          backgroundColor: 'rgba(6, 182, 212, 0.75)',
          borderColor: '#06b6d4',
          borderWidth: 1,
          borderRadius: 6,
          hidden: true,
        },
        {
          label: 'Sáu Hữu',
          data: stats.map((s) => s.sh),
          backgroundColor: 'rgba(249, 115, 22, 0.75)',
          borderColor: '#f97316',
          borderWidth: 1,
          borderRadius: 6,
          hidden: true,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: textColor, font: { size: 11, weight: 'bold' } } },
        tooltip: {
          callbacks: {
            label: (ctx) => `${ctx.dataset.label}: ${ctx.parsed.y ? formatNumber(ctx.parsed.y) + ' đ/kg' : 'Chưa có dữ liệu'}`,
          },
        },
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: textColor, font: { size: 11 } } },
        y: {
          grid: { color: gridColor },
          ticks: {
            color: textColor,
            font: { size: 11 },
            callback: (v) => (v >= 1000 ? `${Math.round(v / 1000)}k` : v),
          },
        },
      },
    },
  });
}

function _renderSpreadChart(stats) {
  const canvas = document.getElementById('spread-chart');
  if (!canvas || typeof Chart === 'undefined') return;

  const isDark = document.documentElement.classList.contains('dark');
  const gridColor = isDark ? 'rgba(148, 163, 184, 0.12)' : 'rgba(148, 163, 184, 0.2)';
  const textColor = isDark ? '#94a3b8' : '#64748b';

  const valid = stats.filter((s) => s.ri6A || s.thaiA);
  if (spreadChartInstance) spreadChartInstance.destroy();

  spreadChartInstance = new Chart(canvas, {
    type: 'line',
    data: {
      labels: valid.map((s) => `T${s.month}`),
      datasets: [
        {
          label: 'Chênh lệch Thái (A - Xô)',
          data: valid.map((s) => (s.thaiA && s.thaiB ? s.thaiA - s.thaiB : null)),
          borderColor: '#f59e0b',
          backgroundColor: 'rgba(245, 158, 11, 0.15)',
          tension: 0.35,
          fill: true,
        },
        {
          label: 'Chênh lệch Ri6 (A - Xô)',
          data: valid.map((s) => (s.ri6A && s.ri6B ? s.ri6A - s.ri6B : null)),
          borderColor: '#10b981',
          backgroundColor: 'rgba(16, 185, 129, 0.15)',
          tension: 0.35,
          fill: true,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: textColor, font: { size: 11, weight: 'bold' } } },
        tooltip: {
          callbacks: {
            label: (ctx) => `${ctx.dataset.label}: +${ctx.parsed.y ? formatNumber(ctx.parsed.y) + ' đ/kg' : '---'}`,
          },
        },
      },
      scales: {
        x: { grid: { display: false }, ticks: { color: textColor, font: { size: 11 } } },
        y: {
          grid: { color: gridColor },
          ticks: {
            color: textColor,
            font: { size: 11 },
            callback: (v) => `+${Math.round(v / 1000)}k`,
          },
        },
      },
    },
  });
}

function _initFlowerCalculator(stats) {
  const varietyEl = document.getElementById('flower-calc-variety');
  const monthEl = document.getElementById('flower-calc-month');
  const resultEl = document.getElementById('flower-calc-result');
  if (!varietyEl || !monthEl || !resultEl) return;

  const updateCalc = () => {
    const vKey = varietyEl.value || 'ri6';
    const targetMonth = parseInt(monthEl.value, 10) || 1;
    const cfg = VARIETY_FLOWER_DAYS[vKey] || VARIETY_FLOWER_DAYS.ri6;

    const now = new Date();
    let targetYear = now.getFullYear();
    if (targetMonth < now.getMonth() + 1) targetYear += 1;
    const harvestDate = new Date(targetYear, targetMonth - 1, 15);

    const pollinationDate = new Date(harvestDate);
    pollinationDate.setDate(pollinationDate.getDate() - cfg.harvestDays);

    const prepDate = new Date(pollinationDate);
    prepDate.setDate(prepDate.getDate() - cfg.flowerPrepDays);

    const fmt = (d) => `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}`;
    const mStat = stats[targetMonth - 1];
    const statMap = { ri6: mStat?.ri6A, monthong: mStat?.thaiA, musang_king: mStat?.mk, black_thorn: mStat?.bt, chuong_bo: mStat?.cb, sau_huu: mStat?.sh };
    const histPrice = statMap[vKey];

    resultEl.innerHTML = `
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
        <div class="bg-white dark:bg-slate-800 p-3 rounded-xl border border-slate-200 dark:border-slate-700">
          <div class="text-[10px] text-slate-400 font-semibold uppercase">1. Xiết nước / Kích bông</div>
          <div class="font-mono font-bold text-amber-600 dark:text-amber-400 text-sm mt-1">~ ${fmt(prepDate)}</div>
          <div class="text-[11px] text-slate-500 mt-0.5">Trước thu hoạch ${cfg.harvestDays + cfg.flowerPrepDays} ngày</div>
        </div>
        <div class="bg-white dark:bg-slate-800 p-3 rounded-xl border border-slate-200 dark:border-slate-700">
          <div class="text-[10px] text-slate-400 font-semibold uppercase">2. Dự kiến Xổ nhụy</div>
          <div class="font-mono font-bold text-emerald-600 dark:text-emerald-400 text-sm mt-1">~ ${fmt(pollinationDate)}</div>
          <div class="text-[11px] text-slate-500 mt-0.5">Nuôi trái ${cfg.harvestDays} ngày</div>
        </div>
        <div class="bg-white dark:bg-slate-800 p-3 rounded-xl border border-emerald-200 dark:border-emerald-800/60">
          <div class="text-[10px] text-emerald-600 dark:text-emerald-400 font-bold uppercase">3. Thu hoạch (Tháng ${targetMonth})</div>
          <div class="font-mono font-bold text-slate-800 dark:text-slate-100 text-sm mt-1">${histPrice ? formatNumber(histPrice) + ' đ/kg' : 'Chưa có dữ liệu'}</div>
          <div class="text-[11px] text-slate-500 mt-0.5">Giá TB lịch sử tháng ${targetMonth}</div>
        </div>
      </div>`;
  };

  if (!varietyEl.dataset.bound) {
    varietyEl.addEventListener('change', updateCalc);
    monthEl.addEventListener('change', updateCalc);
    varietyEl.dataset.bound = '1';
  }
  updateCalc();
}

function _initRegionCompareChart(days) {
  const selectEl = document.getElementById('region-compare-variety');
  const canvas = document.getElementById('region-compare-chart');
  if (!canvas || typeof Chart === 'undefined') return;

  const draw = () => {
    const vKey = selectEl ? selectEl.value : 'ri6_a';
    const recent = days.slice(-30);
    const isDark = document.documentElement.classList.contains('dark');
    const gridColor = isDark ? 'rgba(148, 163, 184, 0.12)' : 'rgba(148, 163, 184, 0.2)';
    const textColor = isDark ? '#94a3b8' : '#64748b';

    const labels = recent.map((d) => {
      const p = (d.date || '').split('-');
      return p.length === 3 ? `${p[2]}/${p[1]}` : d.date;
    });

    const getSeries = (region) =>
      recent.map((d) => {
        const avg = _getDayPrices(d, region);
        return avg && avg[vKey] ? avg[vKey] : null;
      });

    if (regionCompareChartInstance) regionCompareChartInstance.destroy();

    regionCompareChartInstance = new Chart(canvas, {
      type: 'line',
      data: {
        labels,
        datasets: [
          {
            label: 'Miền Tây',
            data: getSeries('mientay'),
            borderColor: '#0ea5e9',
            backgroundColor: 'rgba(14, 165, 233, 0.1)',
            tension: 0.3,
            spanGaps: true,
          },
          {
            label: 'Miền Đông',
            data: getSeries('miendong'),
            borderColor: '#10b981',
            backgroundColor: 'rgba(16, 185, 129, 0.1)',
            tension: 0.3,
            spanGaps: true,
          },
          {
            label: 'Tây Nguyên',
            data: getSeries('taynguyen'),
            borderColor: '#f59e0b',
            backgroundColor: 'rgba(245, 158, 11, 0.1)',
            tension: 0.3,
            spanGaps: true,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: textColor, font: { size: 11, weight: 'bold' } } },
          tooltip: {
            callbacks: {
              label: (ctx) => `${ctx.dataset.label}: ${ctx.parsed.y ? formatNumber(ctx.parsed.y) + ' đ/kg' : '---'}`,
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: textColor, font: { size: 10 }, maxTicksLimit: 10 } },
          y: {
            grid: { color: gridColor },
            ticks: {
              color: textColor,
              font: { size: 11 },
              callback: (v) => (v >= 1000 ? `${Math.round(v / 1000)}k` : v),
            },
          },
        },
      },
    });
  };

  if (selectEl && !selectEl.dataset.bound) {
    selectEl.addEventListener('change', draw);
    selectEl.dataset.bound = '1';
  }
  draw();
}

function _renderAIHistoricalInsights(stats, days) {
  const el = document.getElementById('ai-historical-insights');
  if (!el || !Array.isArray(days) || days.length < 7) return;

  const validRi6 = stats.filter((s) => s.ri6A).sort((a, b) => b.ri6A - a.ri6A);
  const validThai = stats.filter((s) => s.thaiA).sort((a, b) => b.thaiA - a.thaiA);

  const peakRi6 = validRi6[0];
  const lowRi6 = validRi6[validRi6.length - 1];
  const peakThai = validThai[0];

  const recent7 = days.slice(-7);
  const prev7 = days.slice(-14, -7);
  const avg7 = (arr, key) => {
    const vals = arr.map((d) => _getDayPrices(d, currentRegion)?.[key]).filter((v) => typeof v === 'number' && v > 0);
    return vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : null;
  };

  const ri6Now = avg7(recent7, 'ri6_a');
  const ri6Prev = avg7(prev7, 'ri6_a');
  const thaiNow = avg7(recent7, 'monthong_a');
  const thaiPrev = avg7(prev7, 'monthong_a');

  let actionAdvice = 'Thị trường đang đi ngang ổn định. Nhà vườn có thể thu hoạch theo đúng độ chín tự nhiên.';
  if (ri6Now && ri6Prev && thaiNow && thaiPrev) {
    const ri6Diff = ri6Now - ri6Prev;
    const thaiDiff = thaiNow - thaiPrev;
    if (ri6Diff > 2000 || thaiDiff > 3000) {
      actionAdvice = 'Đà giá 7 ngày qua đang tăng tốt. Nếu trái chưa quá lứa, có thể cân nhắc neo thêm 2–4 ngày để đón nhịp giá cao hơn.';
    } else if (ri6Diff < -2000 || thaiDiff < -3000) {
      actionAdvice = 'Giá đang có nhịp điều chỉnh giảm nhẹ so với tuần trước. Nên ưu tiên cắt bán sớm các vườn đã đủ độ già để tránh rủi ro.';
    }
  }

  // Tìm vùng đang hút hàng nhất 7 ngày qua
  const regionNames = { mientay: 'Miền Tây', miendong: 'Miền Đông', taynguyen: 'Tây Nguyên' };
  const regionScores = Object.keys(regionNames).map((rk) => {
    const vals = recent7.map((d) => _getDayPrices(d, rk)?.ri6_a).filter((v) => typeof v === 'number' && v > 0);
    return { key: rk, name: regionNames[rk], avg: vals.length ? Math.round(vals.reduce((a, b) => a + b, 0) / vals.length) : 0 };
  }).filter((r) => r.avg > 0).sort((a, b) => b.avg - a.avg);

  const topRegionText = regionScores.length >= 2
    ? `<strong>${regionScores[0].name}</strong> đang dẫn đầu giá Ri6 (${formatNumber(regionScores[0].avg)} đ/kg), cao hơn ${regionScores[regionScores.length - 1].name} <strong>+${formatNumber(regionScores[0].avg - regionScores[regionScores.length - 1].avg)} đ/kg</strong>.`
    : 'Đang tích lũy thêm dữ liệu so sánh giữa các vùng.';

  el.innerHTML = `
    <div class="flex items-center gap-2 text-xs sm:text-sm font-bold text-emerald-900 dark:text-emerald-200">
      <i class="fa-solid fa-wand-magic-sparkles text-amber-500"></i>
      Đánh Giá & Khuyến Nghị AI Từ ${days.length} Ngày Dữ Liệu Lịch Sử
    </div>
    <div class="grid grid-cols-1 md:grid-cols-3 gap-2.5 text-xs text-slate-700 dark:text-slate-300">
      <div class="bg-white/80 dark:bg-slate-800/70 rounded-lg p-3 border border-slate-200/70 dark:border-slate-700/70">
        <div class="text-[10px] font-bold uppercase text-emerald-600 dark:text-emerald-400 mb-1">Mùa Vụ Giá Đỉnh</div>
        <p>${peakRi6 ? `Ri6 cao nhất vào <strong>Tháng ${peakRi6.month}</strong> (~${formatNumber(peakRi6.ri6A)} đ), thấp nhất Tháng ${lowRi6?.month || '-'}.` : ''} ${peakThai ? `Thái đỉnh vào <strong>Tháng ${peakThai.month}</strong> (~${formatNumber(peakThai.thaiA)} đ).` : ''}</p>
      </div>
      <div class="bg-white/80 dark:bg-slate-800/70 rounded-lg p-3 border border-slate-200/70 dark:border-slate-700/70">
        <div class="text-[10px] font-bold uppercase text-sky-600 dark:text-sky-400 mb-1">Vùng Hút Hàng (7 Ngày)</div>
        <p>${topRegionText}</p>
      </div>
      <div class="bg-white/80 dark:bg-slate-800/70 rounded-lg p-3 border border-slate-200/70 dark:border-slate-700/70">
        <div class="text-[10px] font-bold uppercase text-amber-600 dark:text-amber-400 mb-1">Khuyến Nghị Thu Hoạch</div>
        <p>${actionAdvice}</p>
      </div>
    </div>`;
}
