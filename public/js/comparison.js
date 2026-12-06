/**
 * public/js/comparison.js
 * Quản lý logic tính toán và hiển thị Bảng so sánh biến động giá (T-1, T-7, T-30, YoY).
 */

function renderComparisonTable() {
  if (!historyData || !historyData.days) return;

  const tableBody = document.getElementById('comparison-table-body');
  if (!tableBody) return;

  // Lọc chỉ các ngày có định dạng YYYY-MM-DD hợp lệ
  const daysKeys = Object.keys(historyData.days)
    .filter(d => /^\d{4}-\d{2}-\d{2}$/.test(d))
    .sort();
  if (daysKeys.length === 0) return;

  const latestDay = daysKeys[daysKeys.length - 1];
  const dayObj = historyData.days[latestDay] || {};
  const todayAvg = (currentRegion !== 'all' && dayObj.by_region?.[currentRegion])
    ? dayObj.by_region[currentRegion]
    : (dayObj.daily_average || {});

  function getPastDay(daysAgo) {
    try {
      const parts = latestDay.split('-');
      if (parts.length !== 3) return null;
      const curDate = new Date(parseInt(parts[0], 10), parseInt(parts[1], 10) - 1, parseInt(parts[2], 10));
      if (isNaN(curDate.getTime())) return null;

      curDate.setDate(curDate.getDate() - daysAgo);
      const toISO = (d) => {
        const y = d.getFullYear();
        const m = String(d.getMonth() + 1).padStart(2, '0');
        const day = String(d.getDate()).padStart(2, '0');
        return `${y}-${m}-${day}`;
      };

      const targetStr = toISO(curDate);
      if (historyData.days[targetStr]) return targetStr;

      for (let delta = 1; delta <= 3; delta++) {
        const dPlus = new Date(curDate);
        dPlus.setDate(dPlus.getDate() + delta);
        const strPlus = toISO(dPlus);
        if (historyData.days[strPlus]) return strPlus;

        const dMinus = new Date(curDate);
        dMinus.setDate(dMinus.getDate() - delta);
        const strMinus = toISO(dMinus);
        if (historyData.days[strMinus]) return strMinus;
      }
    } catch (e) {
      return null;
    }
    return null;
  }

  const t1Key = daysKeys.length > 1 ? daysKeys[daysKeys.length - 2] : null;
  const t7Key = getPastDay(7);
  const t30Key = getPastDay(30);
  const tYoYKey = getPastDay(365);

  function getPastAvg(pastKey) {
    if (!pastKey || !historyData.days[pastKey]) return null;
    const pObj = historyData.days[pastKey];
    return (currentRegion !== 'all' && pObj.by_region?.[currentRegion])
      ? pObj.by_region[currentRegion]
      : (pObj.daily_average || null);
  }

  const t1Avg = getPastAvg(t1Key);
  const t7Avg = getPastAvg(t7Key);
  const t30Avg = getPastAvg(t30Key);
  const tYoYAvg = getPastAvg(tYoYKey);

  function formatDiffCell(todayVal, pastVal) {
    if (!todayVal || !pastVal) {
      return '<span class="text-slate-400 dark:text-slate-500 text-xs italic bg-slate-50 dark:bg-slate-800/80 px-2 py-0.5 rounded border border-slate-100 dark:border-slate-700 whitespace-nowrap">Đang tích lũy</span>';
    }
    const diff = todayVal - pastVal;
    const pct = ((diff / pastVal) * 100).toFixed(1);
    if (diff > 0) {
      return `<span class="text-emerald-700 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-950/60 px-2 py-0.5 rounded-full font-bold text-xs inline-flex items-center gap-1 border border-emerald-200 dark:border-emerald-800/60 whitespace-nowrap"><i class="fa-solid fa-arrow-trend-up text-[10px]"></i> +${new Intl.NumberFormat('vi-VN').format(diff)} đ (+${pct}%)</span>`;
    } else if (diff < 0) {
      return `<span class="text-rose-700 dark:text-rose-300 bg-rose-50 dark:bg-rose-950/60 px-2 py-0.5 rounded-full font-bold text-xs inline-flex items-center gap-1 border border-rose-200 dark:border-rose-800/60 whitespace-nowrap"><i class="fa-solid fa-arrow-trend-down text-[10px]"></i> ${new Intl.NumberFormat('vi-VN').format(diff)} đ (${pct}%)</span>`;
    }
    return '<span class="text-slate-600 dark:text-slate-300 bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded-full font-medium text-xs whitespace-nowrap border border-transparent dark:border-slate-700">Đứng giá</span>';
  }

  const items = [
    {
      name: '1. Sầu riêng Ri6',
      icon: 'fa-award text-emerald-600',
      todayDisplay: (todayAvg.ri6_b && todayAvg.ri6_a) ? `${formatNumber(todayAvg.ri6_b)} – ${formatNumber(todayAvg.ri6_a)} đ` : (todayAvg.ri6_a ? `${formatNumber(todayAvg.ri6_a)} đ` : '---'),
      val: todayAvg.ri6_a,
      t1Val: t1Avg?.ri6_a,
      t7Val: t7Avg?.ri6_a,
      t30Val: t30Avg?.ri6_a,
      tYoYVal: tYoYAvg?.ri6_a,
    },
    {
      name: '2. Sầu riêng Thái (Monthong / Dona)',
      icon: 'fa-crown text-amber-500',
      todayDisplay: (todayAvg.monthong_b && todayAvg.monthong_a) ? `${formatNumber(todayAvg.monthong_b)} – ${formatNumber(todayAvg.monthong_a)} đ` : (todayAvg.monthong_a ? `${formatNumber(todayAvg.monthong_a)} đ` : '---'),
      val: todayAvg.monthong_a,
      t1Val: t1Avg?.monthong_a,
      t7Val: t7Avg?.monthong_a,
      t30Val: t30Avg?.monthong_a,
      tYoYVal: tYoYAvg?.monthong_a,
    },
    {
      name: '3. Sầu riêng Musang King',
      icon: 'fa-gem text-purple-600',
      todayDisplay: todayAvg.musang_king ? `${formatNumber(todayAvg.musang_king)} đ` : '---',
      val: todayAvg.musang_king,
      t1Val: t1Avg?.musang_king,
      t7Val: t7Avg?.musang_king,
      t30Val: t30Avg?.musang_king,
      tYoYVal: tYoYAvg?.musang_king,
    },
    {
      name: '4. Sầu riêng Black Thorn (Gai Đen)',
      icon: 'fa-fire text-rose-600',
      todayDisplay: todayAvg.black_thorn ? `${formatNumber(todayAvg.black_thorn)} đ` : '---',
      val: todayAvg.black_thorn,
      t1Val: t1Avg?.black_thorn,
      t7Val: t7Avg?.black_thorn,
      t30Val: t30Avg?.black_thorn,
      tYoYVal: tYoYAvg?.black_thorn,
    },
    {
      name: '5. Sầu riêng Chuồng Bò',
      icon: 'fa-leaf text-cyan-600',
      todayDisplay: todayAvg.chuong_bo ? `${formatNumber(todayAvg.chuong_bo)} đ` : '---',
      val: todayAvg.chuong_bo,
      t1Val: t1Avg?.chuong_bo,
      t7Val: t7Avg?.chuong_bo,
      t30Val: t30Avg?.chuong_bo,
      tYoYVal: tYoYAvg?.chuong_bo,
    },
    {
      name: '6. Sầu riêng Sáu Hữu',
      icon: 'fa-star text-orange-500',
      todayDisplay: todayAvg.sau_huu ? `${formatNumber(todayAvg.sau_huu)} đ` : '---',
      val: todayAvg.sau_huu,
      t1Val: t1Avg?.sau_huu,
      t7Val: t7Avg?.sau_huu,
      t30Val: t30Avg?.sau_huu,
      tYoYVal: tYoYAvg?.sau_huu,
    }
  ];

  tableBody.innerHTML = items.map(item => `
    <tr class="hover:bg-slate-50/80 dark:hover:bg-slate-800/60 transition-colors">
      <td class="py-3 px-3.5 font-bold text-slate-800 dark:text-slate-200 whitespace-nowrap">
        <span class="inline-flex items-center gap-1.5"><i class="fa-solid ${item.icon}"></i> ${item.name}</span>
      </td>
      <td class="py-3 px-3 font-extrabold text-slate-900 dark:text-white whitespace-nowrap">${item.todayDisplay}</td>
      <td class="py-3 px-3 whitespace-nowrap">${formatDiffCell(item.val, item.t1Val)}</td>
      <td class="py-3 px-3 whitespace-nowrap">${formatDiffCell(item.val, item.t7Val)}</td>
      <td class="py-3 px-3 whitespace-nowrap">${formatDiffCell(item.val, item.t30Val)}</td>
      <td class="py-3 px-3.5 whitespace-nowrap">${formatDiffCell(item.val, item.tYoYVal)}</td>
    </tr>
  `).join('');

  const mobileCards = document.getElementById('comparison-cards-mobile');
  if (mobileCards) {
    mobileCards.innerHTML = items.map(item => `
      <div class="bg-slate-50/80 dark:bg-slate-800/50 rounded-xl p-3 border border-slate-200/80 dark:border-slate-700/80 space-y-2.5">
        <div class="flex items-center justify-between gap-2 pb-2 border-b border-slate-200/70 dark:border-slate-700/70">
          <span class="font-bold text-slate-800 dark:text-slate-100 text-xs inline-flex items-center gap-1.5">
            <i class="fa-solid ${item.icon}"></i> ${item.name}
          </span>
          <span class="font-mono font-extrabold text-slate-900 dark:text-white text-xs whitespace-nowrap">${item.todayDisplay}</span>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
          <div class="bg-white dark:bg-slate-800 rounded-lg p-2 border border-slate-200/70 dark:border-slate-700/70 flex sm:flex-col items-center sm:items-start justify-between gap-1">
            <span class="text-[10px] text-slate-400 font-semibold uppercase whitespace-nowrap">Hôm qua (T-1)</span>
            <div>${formatDiffCell(item.val, item.t1Val)}</div>
          </div>
          <div class="bg-white dark:bg-slate-800 rounded-lg p-2 border border-slate-200/70 dark:border-slate-700/70 flex sm:flex-col items-center sm:items-start justify-between gap-1">
            <span class="text-[10px] text-slate-400 font-semibold uppercase whitespace-nowrap">Tuần trước (T-7)</span>
            <div>${formatDiffCell(item.val, item.t7Val)}</div>
          </div>
          <div class="bg-white dark:bg-slate-800 rounded-lg p-2 border border-slate-200/70 dark:border-slate-700/70 flex sm:flex-col items-center sm:items-start justify-between gap-1">
            <span class="text-[10px] text-slate-400 font-semibold uppercase whitespace-nowrap">Tháng trước (T-30)</span>
            <div>${formatDiffCell(item.val, item.t30Val)}</div>
          </div>
          <div class="bg-white dark:bg-slate-800 rounded-lg p-2 border border-slate-200/70 dark:border-slate-700/70 flex sm:flex-col items-center sm:items-start justify-between gap-1">
            <span class="text-[10px] text-slate-400 font-semibold uppercase whitespace-nowrap">Năm trước (YoY)</span>
            <div>${formatDiffCell(item.val, item.tYoYVal)}</div>
          </div>
        </div>
      </div>
    `).join('');
  }
}
