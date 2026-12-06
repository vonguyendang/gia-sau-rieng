/**
 * functions/api/tts.js
 * Cloudflare Pages Function (0đ, 100.000 req/ngày miễn phí):
 * Proxy âm thanh Tiếng Việt (audio/mpeg) giúp iOS cũ & Android cài TTSLexx nghe được báo giá.
 */

export async function onRequestGet(context) {
  const url = new URL(context.request.url);
  const q = (url.searchParams.get('q') || '').trim();
  if (!q) {
    return new Response('Missing q parameter', { status: 400 });
  }

  const text = q.slice(0, 200);
  const ttsUrl = `https://translate.google.com/translate_tts?ie=UTF-8&tl=vi&client=tw-ob&q=${encodeURIComponent(text)}`;

  try {
    const upstream = await fetch(ttsUrl, {
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
      },
    });

    if (!upstream.ok) {
      return new Response('Upstream TTS unavailable', { status: 502 });
    }

    const audioBuffer = await upstream.arrayBuffer();
    return new Response(audioBuffer, {
      status: 200,
      headers: {
        'Content-Type': 'audio/mpeg',
        'Cache-Control': 'public, max-age=86400',
        'Access-Control-Allow-Origin': 'https://giasr.dangvo.io.vn',
      },
    });
  } catch (err) {
    return new Response('TTS proxy error', { status: 500 });
  }
}
