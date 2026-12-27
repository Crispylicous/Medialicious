// Clipboard bridge for the Claude panel (injected into ttyd's page at image build).
// ttyd's terminal ignores OSC 52 ("put this text on the clipboard"), which is how Claude Code and tmux copy.
// This registers a handler that puts the text on the browser's clipboard and shows a small "Copied" note.
(function () {
  function toast(msg) {
    var t = document.createElement('div');
    t.textContent = msg;
    t.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:99;padding:6px 12px;border-radius:6px;' +
      'background:#2b6;color:#fff;font:13px sans-serif;opacity:.95';
    document.body.appendChild(t);
    setTimeout(function () { t.remove(); }, 1500);
  }
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    ta.remove();
    return ok;
  }
  function copy(text) {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { toast('Copied'); },
        function () { toast(fallbackCopy(text) ? 'Copied' : 'Copy blocked by the browser'); });
    } else {
      toast(fallbackCopy(text) ? 'Copied' : 'Copy needs the https:// address of this page');
    }
  }
  function decode(b64) {
    var bin = atob(b64), bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder().decode(bytes);
  }
  var tries = 0;
  (function attach() {
    if (!window.term || !window.term.parser) {
      if (tries++ < 200) setTimeout(attach, 100);
      return;
    }
    window.term.parser.registerOscHandler(52, function (data) {
      var b64 = data.slice(data.indexOf(';') + 1);
      if (!b64 || b64 === '?') return true;       // clipboard read requests are ignored on purpose
      try { copy(decode(b64)); } catch (e) { toast('Copy failed'); }
      return true;
    });
  })();
})();
