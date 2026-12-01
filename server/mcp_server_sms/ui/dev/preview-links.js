// 由本地宿主处理链接，不放宽 App iframe 沙箱权限；只允许页面配置的官方站点。
const allowedOrigins = new Set([
  'https://www.volcengine.com', 'https://docs.volcengine.com', 'https://console.volcengine.com',
]);

export function openPreviewLink(value, open = window.open.bind(window)) {
  let url;
  try { url = new URL(value); } catch { return { isError: true }; }
  if (!allowedOrigins.has(url.origin) || url.username || url.password) return { isError: true };
  open(url.href, '_blank', 'noopener,noreferrer');
  return {};
}
