/**
 * Cloudflare Pages 高级模式 Worker
 * 作用：给 /admin 路径加 HTTP Basic 认证，其余请求原样交给静态资源。
 *
 * 密码不写在源码里，只存 SHA-256 摘要，改密码只需换下面 PASS_SHA256 一行。
 */

// 默认密码：ff14gua2026  （首次部署后请改成自己的，见 README「改后台密码」）
const PASS_SHA256 = '02cb9fc6497ae06bea565f2c0994ac44a172e79fc578ecb1b8c17f255bb2747e';

async function sha256(text) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
}

function unauthorized() {
  return new Response('401 需要登录', {
    status: 401,
    headers: {
      'WWW-Authenticate': 'Basic realm="FF14 Gua Admin", charset="UTF-8"',
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store',
    },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.toLowerCase();

    // 只保护后台与工具页
    const guarded = path === '/admin' || path.startsWith('/admin/') || path === '/admin.html';
    if (!guarded) {
      return env.ASSETS.fetch(request);
    }

    const auth = request.headers.get('Authorization') || '';
    if (!auth.startsWith('Basic ')) return unauthorized();

    let decoded;
    try {
      decoded = atob(auth.slice(6));
    } catch {
      return unauthorized();
    }

    const idx = decoded.indexOf(':');
    if (idx < 0) return unauthorized();
    const password = decoded.slice(idx + 1);

    const digest = await sha256(password);
    if (digest !== PASS_SHA256) return unauthorized();

    const res = await env.ASSETS.fetch(request);
    const out = new Response(res.body, res);
    out.headers.set('Cache-Control', 'no-store');
    return out;
  },
};
