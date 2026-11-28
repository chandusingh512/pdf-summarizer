(function () {
  const vscode = acquireVsCodeApi();
  const $ = (id) => document.getElementById(id);
  let pro = false;
  let rawSummary = "";

  const show = (id, on) => $(id).classList.toggle("hidden", !on);

  // Safe renderer: builds DOM nodes, never uses innerHTML.
  function render(el, text) {
    el.replaceChildren();
    let ul = null;
    const inline = (parent, s) => {
      s.split(/(\*\*[^*]+\*\*)/g).forEach((part) => {
        if (/^\*\*[^*]+\*\*$/.test(part)) {
          const b = document.createElement("strong");
          b.textContent = part.slice(2, -2);
          parent.appendChild(b);
        } else if (part) parent.appendChild(document.createTextNode(part));
      });
    };
    for (const line of text.split("\n")) {
      const t = line.trim();
      if (!t) { ul = null; continue; }
      if (t.startsWith("- ")) {
        if (!ul) { ul = document.createElement("ul"); el.appendChild(ul); }
        const li = document.createElement("li");
        inline(li, t.slice(2));
        ul.appendChild(li);
      } else {
        ul = null;
        const isHead = /^\*\*[^*]+\*\*$/.test(t);
        const p = document.createElement(isHead ? "h4" : "p");
        isHead ? (p.textContent = t.slice(2, -2)) : inline(p, t);
        el.appendChild(p);
      }
    }
  }

  const chip = (t) => { const s = document.createElement("span"); s.className = "chip"; s.textContent = t; return s; };

  $("pick").onclick = () => vscode.postMessage({ type: "pick", mode: $("mode").value });
  $("activate").onclick = () => vscode.postMessage({ type: "activate" });
  $("buy").onclick = () => vscode.postMessage({ type: "buy" });
  $("copy").onclick = () => vscode.postMessage({ type: "copy", text: rawSummary });
  $("ai").onclick = () => vscode.postMessage({ type: "ai", mode: $("mode").value });

  window.addEventListener("message", (e) => {
    const m = e.data;
    if (m.type === "license") {
      pro = m.pro;
      $("badge").textContent = pro ? "Pro" : "Free";
      $("badge").classList.toggle("pro", pro);
      show("activate", !pro);
      show("buy", !pro);
      show("ai", pro && !$("out").classList.contains("hidden"));
    } else if (m.type === "busy") {
      $("busyText").textContent = "Reading " + m.name + "…";
      $("pick").disabled = true;
      show("busy", true); show("err", false); show("out", false); show("aiOut", false);
    } else if (m.type === "result") {
      $("pick").disabled = false;
      show("busy", false); show("err", false);
      rawSummary = m.summary;
      const meta = $("meta");
      meta.replaceChildren(chip(m.name), chip(m.info.pages_read + "/" + m.info.total_pages + " pages"), chip(m.info.char_count + " chars"));
      if (m.info.unreadable_pages) meta.appendChild(chip(m.info.unreadable_pages + " unreadable page(s) skipped"));
      show("notice", m.capped);
      if (m.capped) $("notice").textContent = "Free tier reads the first 20 pages. Activate a license to read up to 200.";
      render($("summary"), m.summary);
      show("out", true);
      show("ai", pro);
    } else if (m.type === "ai") {
      render($("aiSummary"), m.summary);
      show("aiOut", true);
    } else if (m.type === "error") {
      $("pick").disabled = false;
      show("busy", false);
      $("errText").textContent = m.message;
      show("err", true);
    }
  });

  vscode.postMessage({ type: "ready" });
})();
