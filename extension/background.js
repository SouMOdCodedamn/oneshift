// Sends ONLY the site name (like "youtube.com") to the OneShift app on this laptop. Never the page address,
// never page content, never incognito tabs. If the app isn't running, nothing is sent and nothing is blocked.
const APP = "http://127.0.0.1:47821";
const PAUSE = chrome.runtime.getURL("pause.html");

async function send(path, body) {
  const r = await fetch(APP + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(r.status);
  return r.json();
}
const hostOf = (url) => { try { const u = new URL(url); return /^https?:$/.test(u.protocol) ? u.hostname : null; } catch { return null; } };
const browserName = async () => navigator.brave ? "brave" : /Edg\//.test(navigator.userAgent) ? "edge" : "chrome";

let queue = Promise.resolve();                       // one check at a time, so one visit never opens two pause pages
const check = (freshTabId) => (queue = queue.then(() => doCheck(freshTabId)).catch(() => {}));

async function doCheck(freshTabId) {
  let tab;
  try {
    const win = await chrome.windows.getLastFocused({ windowTypes: ["normal", "app", "popup"] });
    [tab] = await chrome.tabs.query({ active: true, windowId: win.id });
  } catch { return; }
  if (!tab) return;
  const url = tab.pendingUrl || tab.url || "";
  const host = tab.incognito ? null : hostOf(url);
  const known = (await chrome.storage.session.get("t" + tab.id))["t" + tab.id];
  const fresh = freshTabId === tab.id || (!!tab.pendingUrl && known === undefined);   // still arriving
  try {
    const { pause } = await send("/api/ext/site", { browser: await browserName(), host, audible: !!tab.audible });
    chrome.action.setBadgeText({ text: "" });
    if (pause) await showPause(tab, url, pause, fresh);
  } catch {
    chrome.action.setBadgeBackgroundColor({ color: "#7D879C" });
    chrome.action.setBadgeText({ text: "off" });
  }
}

async function showPause(tab, url, key, fresh) {
  const q = new URLSearchParams({ key, to: url, tab: tab.id, mode: fresh ? "replace" : "front" });
  if (fresh) return chrome.tabs.update(tab.id, { url: `${PAUSE}?${q}` });       // just arrived: ask before the page loads
  const open = (await chrome.tabs.query({ url: PAUSE + "*" })).find((t) => new URL(t.url).searchParams.get("tab") === String(tab.id));
  if (open) return chrome.tabs.update(open.id, { active: true });
  return chrome.tabs.create({ url: `${PAUSE}?${q}`, index: tab.index + 1, windowId: tab.windowId }); // page was open already: ask beside it, so nothing typed is lost
}

chrome.tabs.onUpdated.addListener(async (id, change, tab) => {
  if ("audible" in change && tab.active) check();
  if (!change.url) return;
  const k = "t" + id, host = hostOf(change.url);
  const before = (await chrome.storage.session.get(k))[k];
  await chrome.storage.session.set({ [k]: host });
  if (tab.active) check(host !== before ? id : undefined);
});
chrome.tabs.onRemoved.addListener((id) => chrome.storage.session.remove("t" + id));
chrome.tabs.onActivated.addListener(() => check());
chrome.windows.onFocusChanged.addListener((id) => { if (id !== chrome.windows.WINDOW_ID_NONE) check(); });
chrome.alarms.onAlarm.addListener(() => check());
chrome.action.onClicked.addListener(() => chrome.tabs.create({ url: APP + "/" }));
const wake = () => { chrome.alarms.create("tick", { periodInMinutes: 0.5 }); check(); };
chrome.runtime.onInstalled.addListener(wake);
chrome.runtime.onStartup.addListener(wake);
