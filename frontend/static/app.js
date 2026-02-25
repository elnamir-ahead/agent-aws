/* global WS_URL */
const els = {
  messages: document.getElementById("messages"),
  input: document.getElementById("input"),
  send: document.getElementById("send"),
  wsDot: document.getElementById("wsStatusDot"),
  wsText: document.getElementById("wsStatusText"),
  sourceMeta: document.getElementById("sourceMeta"),
  sourceBody: document.getElementById("sourceBody"),
};

let ws;
let conversation = []; // client-managed transcript (no server memory)
let lastCitations = [];

function setStatus(connected) {
  els.wsDot.style.background = connected ? "var(--good)" : "var(--bad)";
  els.wsText.textContent = connected ? "connected" : "disconnected";
}

function addMessage(role, text, citations=[]) {
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}`;
  const roleEl = document.createElement("div");
  roleEl.className = "role";
  roleEl.textContent = role === "user" ? "You" : "Agent";
  const body = document.createElement("div");
  body.className = "body";
  body.textContent = text;

  wrap.appendChild(roleEl);
  wrap.appendChild(body);

  if (citations && citations.length) {
    const chips = document.createElement("div");
    chips.className = "chips";

    citations.forEach(c => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = `[${c.key}] ${c.title}`;
      chip.onclick = () => requestSource(c);
      chips.appendChild(chip);
    });

    wrap.appendChild(chips);
  }

  els.messages.appendChild(wrap);
  els.messages.scrollTop = els.messages.scrollHeight;
}

function pretty(obj) {
  try { return JSON.stringify(obj, null, 2); } catch { return String(obj); }
}

function requestSource(citation) {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;

  els.sourceMeta.textContent = `${citation.title} • ${citation.source_type} • updated ${citation.last_updated || "?"}`;
  els.sourceBody.textContent = "Loading…";

  ws.send(JSON.stringify({
    action: "source",
    source_id: citation.source_id,
    record_id: citation.record_id,
    conversation,
  }));
}

function connect() {
  if (!WS_URL || WS_URL === "REPLACE_ME") {
    addMessage("assistant", "Set WS_URL in frontend/static/config.js to your SAM output WebSocketUrl, then refresh.", []);
    return;
  }

  ws = new WebSocket(WS_URL);

  ws.onopen = () => {
    setStatus(true);
    addMessage("assistant", "Connected. Ask about SH123, SH124, SH125, SH126, O-10021, or policies like returns/address_change/claims.", []);
  };

  ws.onclose = () => setStatus(false);
  ws.onerror = () => setStatus(false);

  ws.onmessage = (ev) => {
    let msg;
    try { msg = JSON.parse(ev.data); } catch { msg = { type: "final", content: ev.data }; }

    if (msg.type === "final") {
      lastCitations = msg.citations || [];
      conversation.push({ role: "assistant", content: msg.content });
      addMessage("assistant", msg.content, lastCitations);
      return;
    }

    if (msg.type === "source") {
      if (msg.error) {
        els.sourceBody.textContent = `Error: ${msg.error}`;
        return;
      }
      els.sourceBody.textContent = pretty({
        title: msg.title,
        record_id: msg.record_id,
        record_type: msg.record_type,
        updated_at: msg.updated_at,
        data: msg.data
      });
      return;
    }
  };
}

function send() {
  const text = els.input.value.trim();
  if (!text) return;
  els.input.value = "";

  addMessage("user", text, []);
  conversation.push({ role: "user", content: text });

  if (!ws || ws.readyState !== WebSocket.OPEN) {
    addMessage("assistant", "WebSocket not connected.", []);
    return;
  }

  ws.send(JSON.stringify({
    action: "message",
    text,
    conversation
  }));
}

els.send.onclick = send;
els.input.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") send();
});

setStatus(false);
connect();
