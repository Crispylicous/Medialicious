# Claude panel: Claude Code in a browser terminal (ttyd + tmux), built by the media stack installer.
# It works on the server only through SSH as 'mediabot' (key mounted from control-center/ssh, accepted only
# from this container's network). Sign in inside the terminal with /login, or save an API key with:
#   sudo media-claude-key
FROM node:22-alpine
RUN apk add --no-cache bash tmux ttyd openssh-client git curl ripgrep libgcc libstdc++ ca-certificates jq less tzdata
ARG CLAUDE_CODE_VERSION=latest
RUN npm install -g @anthropic-ai/claude-code@${CLAUDE_CODE_VERSION} && npm cache clean --force
# Claude Code on Alpine (musl) uses the system ripgrep
ENV USE_BUILTIN_RIPGREP=0 \
    DISABLE_AUTOUPDATER=1 \
    TERM=xterm-256color
COPY tmux.conf /etc/tmux.conf
COPY clipboard.js /opt/panel/clipboard.js
# ttyd's own page + the clipboard bridge (ttyd's terminal ignores OSC 52, which is how Claude Code copies)
RUN (ttyd --port 7999 --interface lo true >/dev/null 2>&1 &) && sleep 1 \
 && curl -fsS http://127.0.0.1:7999/ -o /opt/panel/index.html \
 && node -e 'const fs=require("fs");const p="/opt/panel/index.html";let h=fs.readFileSync(p,"utf8");const js=fs.readFileSync("/opt/panel/clipboard.js","utf8");if(!h.includes("</body>"))throw new Error("no </body>");h=h.replace("</body>","<script>"+js+"</script></body>");fs.writeFileSync(p,h)' \
 && grep -q registerOscHandler /opt/panel/index.html
RUN addgroup -g 1500 claude && adduser -D -u 1500 -G claude -h /home/claude -s /bin/bash claude
COPY entrypoint.sh session.sh /usr/local/bin/
RUN chmod 755 /usr/local/bin/entrypoint.sh /usr/local/bin/session.sh
USER claude
WORKDIR /work
EXPOSE 7681
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
