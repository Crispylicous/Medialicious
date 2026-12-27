'use strict';
// Link to the Claude panel, only shown when it is installed: same host, port 3004 (plain) or 13004 (Tailscale HTTPS).
(function () {
  const a = document.getElementById('claude-link');
  if (!a) return;
  const https = location.protocol === 'https:';
  fetch('/healthz').then(r => r.json()).then(h => a.classList.toggle('hidden', !h.claude)).catch(() => {});
  a.href = `${location.protocol}//${location.hostname}:${https ? 13004 : 3004}/`;
})();