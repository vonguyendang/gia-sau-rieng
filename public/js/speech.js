/**
 * public/js/speech.js
 * Đọc bảng giá sầu riêng hôm nay bằng giọng nói tiếng Việt tự nhiên (Web Speech API).
 * Chạy 100% offline ngay trên trình duyệt (0đ, không cần gọi API Cloud TTS bên thứ ba).
 */

const AVAILABLE_SPEECH_RATES = [1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0];
let currentSpeechRate = parseFloat(localStorage.getItem('durian_speech_rate')) || 1.2;
let isSpeaking = false;
let currentUtterance = null;

function toggleSpeechPlayback() {
  if (!('speechSynthesis' in window)) {
    alert('Trình duyệt của bạn chưa hỗ trợ tính năng đọc giọng nói Web Speech.');
    return;
  }

  const synth = window.speechSynthesis;

  if (isSpeaking) {
    synth.cancel();
    setSpeakingState(false);
    return;
  }

  const textToRead = generateSpeechScript();
  if (!textToRead) {
    alert('Dữ liệu giá chưa sẵn sàng để đọc.');
    return;
  }

  // Trên iOS/Android, gọi cancel() khi không có gì đang phát có thể làm speak() bị im lặng
  if (synth.speaking || synth.pending) {
    synth.cancel();
  }
  if (synth.paused) {
    synth.resume();
  }

  // Chia nhỏ theo từng câu (không dùng regex lookbehind để tương thích 100% iOS Safari cũ)
  const chunks = (textToRead.match(/[^.!?]+[.!?]*/g) || [textToRead])
    .map(s => s.trim())
    .filter(Boolean);

  const voices = synth.getVoices() || [];
  const isViVoice = (v) => {
    const lang = (v.lang || '').replace('_', '-').toLowerCase();
    return lang.startsWith('vi') || /tiếng việt|vietnam|\blinh\b/i.test(v.name || '');
  };
  const viVoice = voices.find(v => isViVoice(v) && v.localService !== false) || voices.find(isViVoice);

  setSpeakingState(true);
  let idx = 0;
  let allowCustomVoice = Boolean(viVoice);

  function speakNextChunk() {
    if (!isSpeaking || idx >= chunks.length) {
      setSpeakingState(false);
      return;
    }

    const utterance = new SpeechSynthesisUtterance(chunks[idx]);
    currentUtterance = utterance;
    window._activeUtterance = utterance; // Chống Android Chrome GC thu hồi utterance giữa chừng
    utterance.lang = 'vi-VN';
    utterance.rate = currentSpeechRate;
    utterance.pitch = 1.0;
    if (allowCustomVoice && viVoice) {
      utterance.voice = viVoice;
    }

    utterance.onend = () => {
      idx += 1;
      if (isSpeaking && idx < chunks.length) {
        speakNextChunk();
      } else {
        setSpeakingState(false);
      }
    };

    utterance.onerror = (e) => {
      const errCode = e && e.error;
      if (errCode === 'interrupted' || errCode === 'canceled') {
        setSpeakingState(false);
        return;
      }
      if (allowCustomVoice) {
        allowCustomVoice = false;
        speakNextChunk();
        return;
      }
      console.warn('Lỗi đọc giọng nói:', errCode || e);
      setSpeakingState(false);
      const textSpan = document.getElementById('speech-text');
      if (textSpan) {
        textSpan.textContent = 'Máy chưa bật giọng Việt';
        setTimeout(() => {
          if (!isSpeaking) textSpan.textContent = 'Nghe Báo Giá';
        }, 3000);
      }
    };

    synth.speak(utterance);
  }

  speakNextChunk();
}

function cycleSpeechSpeed() {
  const currentIndex = AVAILABLE_SPEECH_RATES.indexOf(currentSpeechRate);
  const nextIndex = currentIndex === -1 ? 1 : (currentIndex + 1) % AVAILABLE_SPEECH_RATES.length;
  currentSpeechRate = AVAILABLE_SPEECH_RATES[nextIndex];
  localStorage.setItem('durian_speech_rate', currentSpeechRate);
  updateSpeedButtonUI();

  // Nếu đang đọc thì áp dụng tốc độ mới ngay lập tức
  if (isSpeaking && window.speechSynthesis) {
    window.speechSynthesis.cancel();
    isSpeaking = false;
    toggleSpeechPlayback();
  }
}

function updateSpeedButtonUI() {
  const speedBtn = document.getElementById('btn-speech-speed');
  if (speedBtn) {
    speedBtn.textContent = `${currentSpeechRate.toFixed(1)}x`;
    speedBtn.title = `Tốc độ đọc: ${currentSpeechRate.toFixed(1)}x (Bấm để đổi 1.0x – 2.0x, mỗi nấc +0.1x)`;
  }
}

function setSpeakingState(speaking) {
  isSpeaking = speaking;
  const btn = document.getElementById('btn-speech-toggle');
  const icon = document.getElementById('speech-icon');
  const textSpan = document.getElementById('speech-text');

  if (!btn) return;

  if (speaking) {
    btn.classList.add('bg-amber-400', 'text-emerald-950');
    btn.classList.remove('text-slate-700', 'dark:text-slate-200');
    if (icon) {
      icon.className = 'fa-solid fa-volume-high text-xs text-emerald-950 animate-pulse';
    }
    if (textSpan) textSpan.textContent = 'Đang phát... (Bấm dừng)';
  } else {
    btn.classList.remove('bg-amber-400', 'text-emerald-950');
    btn.classList.add('text-slate-700', 'dark:text-slate-200');
    if (icon) {
      icon.className = 'fa-solid fa-volume-high text-xs text-emerald-600 dark:text-emerald-400';
    }
    if (textSpan) textSpan.textContent = 'Nghe Báo Giá';
  }
}

function generateSpeechScript() {
  if (!historyData || !historyData.days) return '';

  const daysKeys = historyData.available_days || Object.keys(historyData.days).sort().reverse();
  const activeDay = currentSelectedDay || daysKeys[0];
  const dayData = historyData.days[activeDay];
  if (!dayData) return '';

  let prices = dayData.daily_average || {};
  let regName = 'toàn quốc';
  if (currentRegion !== 'all' && dayData.by_region && dayData.by_region[currentRegion]) {
    prices = dayData.by_region[currentRegion];
    const regNames = {
      mientay: 'miền Tây',
      miendong: 'miền Đông',
      taynguyen: 'Tây Nguyên'
    };
    regName = regNames[currentRegion] || currentRegion;
  }

  const parts = activeDay.split('-');
  const d = parseInt(parts[2], 10);
  const m = parseInt(parts[1], 10);

  // Kịch bản đọc chuẩn giá xô tại vườn: đọc đúng khoảng dao động Min - Max
  let script = `Giá sầu riêng ngày ${d} tháng ${m}, khu vực ${regName}. `;

  function formatRangeSpeech(label, minVal, maxVal) {
    if (!minVal && !maxVal) return '';
    const mn = minVal || maxVal;
    const mx = maxVal || minVal;
    if (mn === mx) {
      return `${label} giá trung bình khoảng ${formatSpeechNumber(mx)}. `;
    }
    return `${label} dao động trong khoảng ${formatSpeechNumber(mn)} đến ${formatSpeechNumber(mx)}. `;
  }

  script += formatRangeSpeech('Ri Sáu xô', prices.ri6_b, prices.ri6_a);
  script += formatRangeSpeech('Thái xô', prices.monthong_b, prices.monthong_a);
  script += formatRangeSpeech('Musang King', prices.musang_king, prices.musang_king);
  script += formatRangeSpeech('Black Thorn', prices.black_thorn, prices.black_thorn);
  script += formatRangeSpeech('Chuồng bò', prices.chuong_bo, prices.chuong_bo);
  script += formatRangeSpeech('Sáu Hữu', prices.sau_huu, prices.sau_huu);

  // Tích hợp tóm tắt dự báo xu hướng 3 ngày tới nếu có dữ liệu cho đầy đủ cả 6 giống
  if (typeof calculatePriceForecast === 'function') {
    try {
      const forecastData = calculatePriceForecast(currentRegion);
      if (forecastData && Array.isArray(forecastData.forecasts) && forecastData.forecasts.length > 0) {
        const fcParts = [];
        forecastData.forecasts.forEach(f => {
          let speechName = f.name.replace(' Xô', '');
          if (f.keyMin.includes('ri6')) speechName = 'Ri Sáu';
          else if (f.keyMin.includes('monthong')) speechName = 'Thái';

          const mn = f.projectedMin3d || f.projectedMid3d;
          const mx = f.projectedMax3d || f.projectedMid3d;
          const targetPrice = (mn && mx && mn !== mx)
            ? `${formatSpeechNumber(mn)} đến ${formatSpeechNumber(mx)}`
            : formatSpeechNumber(f.projectedMid3d || mx || mn);

          const delta = f.projectedDelta3d || 0;
          if (delta > 0) {
            fcParts.push(`${speechName} dự báo tăng khoảng ${formatSpeechNumber(delta)}, lên mức ${targetPrice}`);
          } else if (delta < 0) {
            fcParts.push(`${speechName} dự báo giảm khoảng ${formatSpeechNumber(Math.abs(delta))}, về mức ${targetPrice}`);
          } else {
            fcParts.push(`${speechName} dự báo đi ngang quanh mức ${targetPrice}`);
          }
        });
        if (fcParts.length > 0) {
          script += `Dự báo xu hướng 3 đến 5 ngày tới: ${fcParts.join(', ')}. `;
        }
      }
    } catch (e) {
      console.warn('Lỗi bổ sung dự báo vào giọng đọc:', e);
    }
  }

  script += `Giá tham khảo cắt xô tại vườn. Chúc bà con giao dịch thuận lợi!`;
  return script;
}

function formatSpeechNumber(num) {
  if (!num) return 'không';
  // Đọc số tự nhiên cho máy đọc: ví dụ 60000 -> 60 nghìn
  if (num >= 1000) {
    const thousands = Math.round(num / 1000);
    return `${thousands} nghìn`;
  }
  return num.toString();
}

// Khởi tạo tốc độ ban đầu & Voice list khi nạp trang
document.addEventListener('DOMContentLoaded', () => {
  updateSpeedButtonUI();
});

if ('speechSynthesis' in window) {
  window.speechSynthesis.onvoiceschanged = () => {
    window.speechSynthesis.getVoices();
  };
}
