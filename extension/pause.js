const APP = "http://127.0.0.1:47821", q = new URLSearchParams(location.search), $ = (id) => document.getElementById(id);
const key = q.get("key"), to = q.get("to"), source = Number(q.get("tab")), beside = q.get("mode") === "front";
const send = async (path, body) => { const r = await fetch(APP + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); if (!r.ok) throw 0; return r.json(); };
const hm = (s) => { const m = Math.round(s / 60); return m < 60 ? `${m}m` : `${Math.floor(m / 60)}h${m % 60 ? ` ${m % 60}m` : ""}`; };

async function carryOn() {
  if (beside) {
    try { await chrome.tabs.update(source, { active: true }); return window.close(); } catch { /* that tab is gone */ }
  }
  if (/^https?:\/\//.test(to)) location.replace(to);
}
async function leave() {
  if (beside) await chrome.tabs.remove(source).catch(() => {});
  const me = await chrome.tabs.getCurrent();
  chrome.tabs.update(me.id, { url: "chrome://newtab" });
}
for (const c of ["leave", "learning", "break"]) $(c).onclick = async () => {
  document.querySelectorAll("button").forEach((b) => (b.disabled = true));
  try { await send("/api/ext/choice", { key, choice: c }); } catch { /* app closed: never trap the person here */ }
  c === "leave" ? leave() : carryOn();
};
(async () => {
  try {
    const i = await send("/api/ext/info", { key });
    document.title = `Why ${i.name}?`;
    $("why").textContent = `Why ${i.name}?`;
    $("facts").textContent = `${hm(i.today)} today. ${hm(i.week)} of ${hm(i.target)} this week.`;
    $("plan").textContent = i.plan;
  } catch { return carryOn(); }
  $("leave").focus();
  let n = 0;
  const step = () => {
    $("fill").style.width = `${Math.min(100, (++n / 8) * 100)}%`;
    if (n <= 8) return;
    clearInterval(t);
    $("learning").disabled = $("break").disabled = false;
    $("wait").className = "done";
    $("say").textContent = "You can carry on now.";
  };
  const t = setInterval(step, 1000);
  requestAnimationFrame(step);
})();
