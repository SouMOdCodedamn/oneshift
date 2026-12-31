"use strict";
// The screen shows five categories as two that matter, focus and leisure, plus everything else in grey.
const GROUPS = { focus: ["learning", "building"], leisure: ["social", "entertainment"], other: ["other"] };
const NAMES = { focus: "Focus", leisure: "Leisure", other: "Other" };
const CATS = { learning: "Learning", building: "Building", social: "Social", entertainment: "Entertainment", other: "Other" };
const TYPES = { site: "Website", cloud: "Cloud app", app: "Software" };
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], LONG = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const MONTHS = "January February March April May June July August September October November December".split(" ");
const main = document.getElementById("main"), tip = document.getElementById("tip"), statusLine = document.getElementById("status");
const view = { period: "week", offset: 0, pane: "overview", type: "all", sort: "time", list: false };
let redraw = [];

// ---------- small helpers (names are always added as text, never as HTML) ----------
function h(tag, attrs, ...kids) {
  const el = /^(svg|g|rect|line|text|path)$/.test(tag) ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "style") el.style.cssText = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat(9).filter((x) => x != null && x !== false));
  return el;
}
const hm = (s) => { const m = Math.round(Math.abs(s) / 60); return m < 60 ? `${m}m` : `${Math.floor(m / 60)}h${m % 60 ? ` ${m % 60}m` : ""}`; };
const at = (iso) => new Date(iso + "T00:00");
const day = (iso) => `${at(iso).getDate()} ${MONTHS[at(iso).getMonth()].slice(0, 3)}`;
const wd = (iso) => (at(iso).getDay() + 6) % 7;
const span = (a, b) => (a === b ? day(a) : `${day(a)} to ${day(b)}`);
const clock = (x) => (x % 24 === 0 ? "12 am" : x === 12 ? "12 pm" : x < 12 ? `${x} am` : `${x - 12} pm`);
const change = (n, b) => (b == null ? "" : Math.abs(n - b) < 60 ? "no change" : `${hm(n - b)} ${n > b ? "more" : "less"}`);
const sum = (o) => Object.values(o).reduce((a, b) => a + b, 0);
const group = (cats) => Object.fromEntries(Object.entries(GROUPS).map(([g, cs]) => [g, cs.reduce((t, c) => t + (cats[c] || 0), 0)]));
const groupOf = (cat) => Object.keys(GROUPS).find((g) => GROUPS[g].includes(cat));
const dot = (g) => h("span", { class: "dot", style: `background:var(--${g})` });

async function api(path, body) {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const j = await r.json();
  if (!r.ok) throw new Error(j.error);
  return j;
}
const send = (path, body) => async () => { await api(path, body); route(); };

function showTip(e, title, rows) {
  tip.replaceChildren(h("strong", {}, title), ...rows.map(([v, name, g]) => h("div", {}, g && h("i", { style: `background:var(--${g})` }), h("b", {}, v), h("span", {}, name))));
  tip.hidden = false;
  const box = e.type === "focus" ? e.target.getBoundingClientRect() : null, x = box ? box.left + box.width / 2 : e.clientX, y = box ? box.top : e.clientY;
  tip.style.left = Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8, x + 14)) + "px";
  tip.style.top = Math.max(8, y - tip.offsetHeight - 12) + "px";
}
const hideTip = () => (tip.hidden = true);
const tips = (title, rows) => ({ tabindex: 0, role: "img", "aria-label": `${title}: ${rows.map((r) => `${r[1]} ${r[0]}`).join(", ")}`,
  onpointermove: (e) => showTip(e, title, rows), onpointerleave: hideTip, onfocus: (e) => showTip(e, title, rows), onblur: hideTip });
function chart(draw) {                                   // draws at the real width, again on resize
  const box = h("div", { class: "chart" });
  redraw.push(() => box.clientWidth && box.replaceChildren(draw(box.clientWidth)));
  return box;
}

// ---------- charts ----------
const cap = (x, y, w, t) => { const r = Math.min(4, t, w / 2); return `M${x},${y + t}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + t}Z`; };
function columns({ data, label, title, height = 210, max, quiet, every = 1, line, wide = 22 }) {
  return chart((W) => {
    const L = quiet ? 0 : 34, B = 24, T = line ? 18 : 6, iw = W - L, slot = iw / data.length, bw = Math.min(wide, Math.max(3, slot * 0.66));
    const top = max || Math.max(3600, line ? line.value * 1.1 : 0, ...data.map((d) => sum(d.parts)));
    const step = [1800, 3600, 7200, 10800, 14400, 21600].find((s) => top / s <= 3.4) || 28800, full = max || Math.ceil(top / step) * step;
    const y = (v) => T + (height - T - B) * (1 - v / full), svg = h("svg", { height, viewBox: `0 0 ${W} ${height}` });
    for (let v = 0; v <= full; v += quiet ? full + 1 : step) svg.append(h("line", { x1: L, x2: W, y1: y(v), y2: y(v), stroke: "var(--line)" }), !quiet && v ? h("text", { x: L - 10, y: y(v) + 4, "text-anchor": "end" }, hm(v)) : "");
    data.forEach((d, i) => {
      const x = L + slot * i + (slot - bw) / 2, g = h("g"), keys = Object.keys(d.parts).filter((k) => ((height - T - B) * d.parts[k]) / full > 0.6);
      let base = 0;
      keys.forEach((k, n) => {
        const y1 = y(base + d.parts[k]), t = Math.max(0.8, y(base) - y1 - (base ? 2 : 0)), last = n === keys.length - 1;
        g.append(last ? h("path", { class: "lift", d: cap(x, y1, bw, t), fill: `var(--${k})` }) : h("rect", { class: "lift", x, y: y1, width: bw, height: t, fill: `var(--${k})` }));
        base += d.parts[k];
      });
      g.append(h("rect", { class: "hit", x: L + slot * i, y: T, width: slot, height: height - T - B, ...tips(title(d, i), d.rows || [[hm(sum(d.parts)), "in total"], ...keys.map((k) => [hm(d.parts[k]), NAMES[k], k])]) }));
      svg.append(g);
      if (i % every === 0) svg.append(h("text", { x: quiet ? x : x + bw / 2, y: height - 4, "text-anchor": quiet ? "start" : "middle" }, label(d, i)));
    });
    if (line) svg.append(h("line", { x1: L, x2: W, y1: y(line.value), y2: y(line.value), stroke: "var(--soft)", "stroke-width": 1.5, "stroke-dasharray": "6 4" }), h("text", { class: "ink", x: W, y: y(line.value) - 7, "text-anchor": "end" }, line.name));
    return svg;
  });
}
function heat(grid) {
  return chart((W) => {
    const L = 34, order = [...Array(24).keys()].map((i) => (i + 5) % 24), cw = (W - L) / 24, ch = 24, H = ch * 7 + 24, top = Math.max(1, ...grid.flat().map((v) => v || 0)), svg = h("svg", { height: H, viewBox: `0 0 ${W} ${H}` });
    grid.forEach((r, d) => {
      svg.append(h("text", { x: 0, y: d * ch + 16 }, DAYS[d]));
      order.forEach((hr, i) => {
        const v = r[hr], share = v ? Math.round(12 + 88 * (v / top)) : 0;
        svg.append(h("rect", { x: L + i * cw + 1, y: d * ch + 1, width: cw - 2, height: ch - 2, rx: 4, ...tips(`${LONG[d]}, ${clock(hr)} to ${clock((hr + 1) % 24)}`, [[v == null ? "No data" : `${Math.round(v)}m`, v == null ? "" : "leisure on average"]]),
          class: "cell", tabindex: v ? 0 : -1, style: `fill:${share ? `color-mix(in oklab,var(--leisure) ${share}%,var(--wash))` : "var(--wash)"}` }));
      });
    });
    order.forEach((hr, i) => i % (W < 560 ? 6 : 3) === 1 && svg.append(h("text", { x: L + i * cw + cw / 2, y: H - 4, "text-anchor": "middle" }, clock(hr))));
    return svg;
  });
}
const split = (cats) => { const g = group(cats), total = sum(g) || 1; return h("div", { class: "split", role: "img", "aria-label": Object.keys(g).map((k) => `${NAMES[k]} ${hm(g[k])}`).join(", ") }, Object.keys(g).filter((k) => g[k] / total > 0.004).map((k) => h("i", { style: `width:${(100 * g[k]) / total}%;background:var(--${k})` }))); };
const key = (cats) => { const g = group(cats); return h("div", { class: "key" }, Object.keys(g).map((k) => h("span", {}, dot(k), NAMES[k], " ", h("b", {}, hm(g[k]))))); };

// ---------- shared pieces ----------
function appsTable(items, compare, unit) {
  const box = h("div");
  const paint = () => {
    const list = items.filter((i) => view.type === "all" || i.type === view.type);
    if (compare && view.sort === "change") list.sort((a, b) => Math.abs(b.now - b.before) - Math.abs(a.now - a.before));
    const pick = (name, opts) => h("div", { class: "seg noprint", role: "group" }, opts.map(([k, t]) => h("button", { "aria-pressed": String(view[name] === k), onclick: () => { view[name] = k; paint(); } }, t)));
    box.replaceChildren(h("div", { class: "row", style: "margin:0;justify-content:space-between" }, pick("type", [["all", "All"], ["site", "Websites"], ["cloud", "Cloud apps"], ["app", "Software"]]), compare && pick("sort", [["time", "Most time"], ["change", "Biggest change"]])),
      list.length ? h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Name"), h("th", {}, "Counts as"), h("th", { class: "n" }, unit ? "Time a day" : "Time"), compare && h("th", { class: "n" }, "Before"), compare && h("th", { class: "n" }, "Change"))),
        h("tbody", {}, list.map((i) => h("tr", {}, h("td", {}, dot(groupOf(i.cat)), i.name), h("td", { class: "soft" }, i.id.includes("#") ? "Learning"
          : h("select", { "aria-label": `${i.name} counts as`, onchange: async (e) => { await api("/api/category", { key: i.id, cat: e.target.value }); route(); } }, Object.entries(GROUPS).map(([g, cs]) => { const o = cs.map((c) => h("option", { value: c, selected: c === i.cat }, CATS[c])); return cs.length > 1 ? h("optgroup", { label: NAMES[g] }, o) : o; }))),
          h("td", { class: "n" }, hm(i.now)), compare && h("td", { class: "n soft" }, hm(i.before)), compare && h("td", { class: "n" }, change(i.now, i.before)))))))
        : h("p", { class: "soft", style: "margin-top:18px" }, `No ${{ site: "websites", cloud: "cloud apps", app: "software", all: "time" }[view.type]} here yet.`));
  };
  paint();
  return box;
}
const nightNote = (x) => (x.when === "night" ? " after 11 pm" : "");
const habitChart = (x) => columns({ data: x.weeks.map((w) => ({ parts: { [w.after ? "focus" : "other"]: w.sec }, from: w.from, rows: [[hm(w.sec), w.full ? "that week" : "so far"], [hm(x.target), "target"]] })),
  label: (d) => day(d.from), title: (d) => `Week of ${day(d.from)}`, every: Math.ceil(x.weeks.length / 8), height: 220, line: { value: x.target, name: `Target ${hm(x.target)}` } });
const habitKey = () => h("div", { class: "key", style: "margin:14px 0 6px" }, h("span", {}, dot("other"), "Before you started"), h("span", {}, dot("focus"), "Since you started"));
const progress = (x) => [h("div", { class: "between" }, h("strong", { style: "font-weight:500" }, `${x.name}${nightNote(x)} this week`), h("span", { class: "soft" }, `${hm(x.weekSec)} of ${hm(x.target)}`)),
  h("div", { class: "track" + (x.weekSec > x.target ? " over" : ""), role: "img", "aria-label": `${hm(x.weekSec)} of ${hm(x.target)}` }, h("i", { style: `width:${Math.min(100, (100 * x.weekSec) / (x.target || 1))}%` })), h("p", { class: "soft" }, x.plan)];

function review(x) {
  const hit = x.review.sec <= x.target, act = (action) => send("/api/habit/review", { action });
  return h("div", { class: "note review" }, h("p", {}, h("strong", { style: "font-weight:600" }, hit ? `${x.name} stayed under your target last week. ` : `${x.name} went over your target last week. `), h("span", { class: "soft" }, `${hm(x.review.sec)} of ${hm(x.target)}.`)),
    h("div", { class: "row" }, h("button", { class: "main", onclick: act("keep") }, `Keep ${hm(x.target)}`), hit ? h("button", { onclick: act("tighter") }, `Lower to ${hm(x.target * 0.75)}`) : h("button", { onclick: act("easier") }, `Raise to ${hm(Math.min(x.target * 1.25, Math.max(x.baseline, x.target)))}`),
      hit && h("button", { onclick: act("done") }, "It's a habit, pick the next")));
}
const note = (text, ...more) => h("div", { class: "note" }, h("p", {}, text), ...more);
/** One message at a time, the most important first. */
function message(state, active, dayNumber) {
  if (!state.tracking) return note("Counting is paused.", h("button", { onclick: send("/api/tracking", { on: true }) }, "Start counting"));
  if (!state.extension && !state.demo) {
    const steps = h("ol", { hidden: true }, h("li", {}, "Open ", h("code", {}, "chrome://extensions"), " in Chrome."), h("li", {}, "Turn on Developer mode, top right."), h("li", {}, "Click Load unpacked and choose the ", h("code", {}, "extension"), " folder inside your OneShift folder."));
    return note("Connect Chrome to see websites by name.", h("button", { onclick: () => (steps.hidden = !steps.hidden) }, "Show me how"), steps);
  }
  if (active) return active.review ? review(active) : null;
  return dayNumber <= 7 ? note(`Day ${dayNumber} of 7. Use your laptop as usual, and OneShift will learn your normal week.`) : note("You have a full week of numbers. Ready to change one habit?", h("a", { class: "btn", href: "#habit" }, "Choose a habit"));
}

// ---------- today: one number, one habit ----------
async function today() {
  const { today: t, habits, state, dayNumber } = await api("/api/today"), active = habits.find((x) => x.status === "active"), d = at(t.date);
  const m = Math.round(t.total / 60), big = m < 60 ? [m, h("span", {}, "min")] : [Math.floor(m / 60), h("span", {}, "h"), m % 60, h("span", {}, "m")];
  const rate = (t.hour >= 18 || t.rating) && t.total >= 600;
  const more = h("details", { class: "more", open: view.list, ontoggle: (e) => (view.list = e.target.open) }, h("summary", {}, "Everything you used today"), appsTable(t.items, false));
  return [message(state, active, dayNumber),
    h("p", { class: "soft" }, `${LONG[wd(t.date)]}, ${d.getDate()} ${MONTHS[d.getMonth()]}`),
    h("h1", { class: "hero", "aria-label": `${hm(t.total)} on your laptop today` }, big),
    t.total >= 60 ? [split(t.cats), key(t.cats), h("div", { style: "margin-top:36px" }, columns({ data: t.hours.map((c) => ({ parts: group(c) })), max: 3600, quiet: true, height: 92, every: 6, wide: 14, label: (_, i) => clock(i), title: (_, i) => `${clock(i)} to ${clock((i + 1) % 24)}` }))]
      : h("p", { class: "soft" }, "Your laptop time shows up here as you work."),
    active && h("div", { class: "rule" }, progress(active)),
    rate && h("div", { class: "rule between", style: "align-items:center;flex-wrap:wrap" }, h("p", {}, "Was today's laptop time well spent?"), h("div", { class: "row", style: "margin:0" }, [["yes", "Yes"], ["no", "Not really"]].map(([v, l]) => h("button", { class: t.rating === v ? "main" : "", "aria-pressed": String(t.rating === v), onclick: send("/api/rating", { value: t.rating === v ? null : v }) }, l)))),
    t.items.length > 0 && more];
}

// ---------- reports: a sentence first, details one tab at a time ----------
async function reports() {
  const r = await api(`/api/report?p=${view.period}&o=${view.offset}`), per = r.perDay ? " a day" : "", cmp = r.canCompare, y = at(r.end).getFullYear(), mon = (iso) => MONTHS[at(iso).getMonth()];
  const label = r.period === "week" ? span(r.start, r.end) : r.period === "month" ? `${mon(r.start)} ${y}` : `${mon(r.start).slice(0, 3)} to ${mon(r.end).slice(0, 3)} ${y}`;
  const go = (o) => () => { view.offset = o; route(); };
  const top = h("div", { class: "top" }, h("div", { class: "seg", role: "group", "aria-label": "Report length" }, [["week", "Week"], ["month", "Month"], ["quarter", "3 months"]].map(([k, t]) => h("button", { "aria-pressed": String(k === view.period), onclick: () => { view.period = k; view.offset = 0; route(); } }, t))),
    h("div", { class: "step" }, h("button", { "aria-label": "Earlier", disabled: !r.hasEarlier, onclick: go(view.offset - 1) }, "‹"), label, h("button", { "aria-label": "Later", disabled: view.offset === 0, onclick: go(view.offset + 1) }, "›")),
    h("details", { class: "menu" }, h("summary", {}, "Export"), h("div", {}, h("button", { onclick: (e) => { e.target.closest("details").open = false; print(); } }, "Print or save PDF"), h("a", { class: "btn", href: `/api/export.csv?p=${view.period}&o=${view.offset}` }, "Download CSV"))));
  const head = [top, h("h1", {}, r.verdict.head), h("p", { class: "lead" }, r.verdict.body)];
  if (r.empty) return head;
  const both = (g) => ({ now: GROUPS[g].reduce((t, c) => t + r.cats[c].now, 0), before: cmp ? GROUPS[g].reduce((t, c) => t + r.cats[c].before, 0) : null });
  const fact = (name, v) => h("div", {}, h("dt", {}, name), h("dd", {}, hm(v.now) + per, cmp && h("div", {}, `${change(v.now, v.before)}, was ${hm(v.before)}`)));
  const gb = r.goodbad, habits = r.habits;
  const panes = {
    overview: ["Overview", [columns({ data: r.bars.map((b) => ({ ...b, parts: group(b.cats) })), every: { week: 1, month: 5, quarter: 3 }[r.period], label: (d) => (r.period === "week" ? DAYS[wd(d.from)] : day(d.from)), title: (d) => `${span(d.from, d.to)}${r.period === "quarter" ? ", average day" : ""}${d.partial ? ", not finished" : ""}` }),
      h("dl", { class: "facts" }, fact("Laptop time", r.total), fact([dot("focus"), "Focus"], both("focus")), fact([dot("leisure"), "Leisure"], both("leisure"))),
      h("p", { class: "small soft", style: "margin-top:32px" }, cmp ? `${span(r.start, r.doneEnd)}, compared with ${span(r.prevStart, r.prevEnd)}.${r.running ? " Today counts once it's over." : ""}` : `${span(r.start, r.doneEnd || r.end)}.`)]],
    habit: habits.length && ["Habit", habits.map((x) => h("section", {}, h("h2", {}, `${x.name}${nightNote(x)}, hours a week`), habitKey(), habitChart(x),
      sum(x.pauses) > 0 && h("p", { class: "soft", style: "margin-top:20px" }, `OneShift asked \u201cwhy?\u201d ${sum(x.pauses)} times. You closed it ${x.pauses.leave} times, stayed to learn ${x.pauses.learning} times and took a break ${x.pauses.break} times.`)))],
    hours: ["Hours", [h("section", {}, h("h2", {}, "When leisure happens"), h("p", { class: "soft", style: "margin:4px 0 20px" }, "Stronger colour means more minutes. The block that repeats is the habit."), heat(r.heat),
      h("p", { style: "margin-top:18px" }, `After 11 pm: ${hm(r.late.now)}${per}`, cmp && h("span", { class: "soft" }, `, ${change(r.late.now, r.late.before)}`))),
      gb.cats && h("section", {}, h("h2", {}, "Your good days"), h("p", { class: "soft", style: "margin:4px 0 22px" }, "From your own evening answers. It shows what went together, not what caused it."),
        [["yes", "Well spent"], ["no", "Not really"]].map(([k, t]) => h("div", { style: "margin-bottom:28px" }, h("div", { class: "between", style: "margin-bottom:10px" }, h("span", {}, t), h("span", { class: "soft" }, `${gb[k]} days, ${hm(sum(gb.cats[k]))} a day`)), split(gb.cats[k]), key(gb.cats[k]))))]],
    apps: ["Apps and sites", appsTable(r.items, cmp, r.perDay)],
  };
  if (!panes[view.pane]) view.pane = "overview";
  const box = h("div"), names = Object.keys(panes).filter((k) => panes[k]), made = Object.fromEntries(names.map((k) => [k, h("div", { class: "pane", id: k, role: "tabpanel", hidden: k !== view.pane }, panes[k][1])]));
  const tabs = h("div", { class: "tabs noprint", role: "tablist" }, names.map((k) => h("button", { role: "tab", "aria-controls": k, "aria-selected": String(k === view.pane), onclick: (e) => {
    view.pane = k; names.forEach((n) => (made[n].hidden = n !== k)); [...tabs.children].forEach((b) => b.setAttribute("aria-selected", String(b === e.currentTarget))); redraw.forEach((f) => f()); } }, panes[k][0])));
  box.append(tabs, ...Object.values(made));
  return [...head, box];
}

// ---------- habit: one at a time ----------
async function habit() {
  const { habits, suggestions } = await api("/api/habits"), active = habits.find((x) => x.status === "active"), past = habits.filter((x) => x.status !== "active").reverse();
  const old = past.length > 0 && h("details", { class: "more" }, h("summary", {}, "Earlier habits"), h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Habit"), h("th", {}, "When"), h("th", {}, "Result"), h("th", { class: "n" }, "Before"), h("th", { class: "n" }, "Last full week"))),
    h("tbody", {}, past.map((x) => h("tr", {}, h("td", {}, x.name + nightNote(x)), h("td", { class: "soft" }, span(x.start, x.ended)), h("td", {}, x.status === "kept" ? "Kept" : "Stopped"), h("td", { class: "n" }, hm(x.baseline)), h("td", { class: "n" }, x.final == null ? "" : hm(x.final))))))));
  if (active) return [active.review && review(active),
    h("h1", {}, active.latest == null ? `${active.name}, first week` : active.latest < active.baseline ? `${active.name} is down from ${hm(active.baseline)} to ${hm(active.latest)} a week` : `${active.name} hasn't gone down yet`),
    h("div", { style: "margin-top:36px" }, progress(active)), h("section", {}, h("h2", {}, "Hours a week"), habitKey(), habitChart(active)),
    h("div", { class: "row", style: "margin-top:40px" }, h("button", { onclick: async () => { if (await sure("Stop this habit? Your numbers stay.", "Stop habit")) { await api("/api/habit/review", { action: "stop" }); route(); } } }, "Stop this habit")), old];

  let pick = suggestions[0];
  const err = h("p", { class: "error", hidden: true }), form = h("div");
  const paint = () => {
    if (!pick) return;
    const base = pick.when === "night" ? pick.late : pick.week, target = h("input", { type: "number", id: "target", min: 0, step: 0.5, style: "width:96px", value: Math.max(0.5, Math.round((base * 0.7) / 1800) / 2) });
    const plan = h("input", { type: "text", id: "plan", maxlength: 200, placeholder: `When I open ${pick.name} without a reason, I'll\u2026` }), when = h("select", { id: "when" }, h("option", { value: "always" }, "Any time"), h("option", { value: "night", selected: pick.when === "night" }, "Only after 11 pm"));
    form.replaceChildren(h("div", { class: "field" }, h("label", { for: "target" }, "Hours a week you'd be happy with"), target, h("p", { class: "small soft" }, `You're at ${hm(base)} now. A third less is easier to keep than zero.`)),
      h("div", { class: "field" }, h("label", { for: "when" }, "Ask me"), when), h("div", { class: "field" }, h("label", { for: "plan" }, "What will you do instead?"), plan, h("p", { class: "small soft" }, "You'll see this sentence each time you open it.")), err,
      h("div", { class: "row", style: "margin-top:28px" }, h("button", { class: "main", onclick: async () => { try { await api("/api/habit/start", { key: pick.key, target: Number(target.value) * 3600, when: when.value, plan: plan.value }); route(); } catch (e) { err.textContent = e.message; err.hidden = false; } } }, "Start this habit")));
  };
  paint();
  return [h("h1", {}, "Change one habit"), h("p", { class: "lead" }, "OneShift asks why before it opens. You decide, and it never blocks you."),
    suggestions.length ? [h("div", { style: "margin-top:28px", role: "radiogroup", "aria-label": "Habit" }, suggestions.map((s) => h("label", { class: "choice" }, h("input", { type: "radio", name: "pick", checked: s === pick, onchange: () => { pick = s; paint(); } }), h("b", {}, s.name), h("span", { class: "soft" }, s.why)))), form]
      : h("p", { style: "margin-top:28px" }, "Suggestions appear once something social or entertaining takes 30 minutes a week, counted from tomorrow."), old];
}
const sure = (q, yes) => new Promise((done) => {
  const end = (v) => () => { box.close(); box.remove(); done(v); };
  const box = h("dialog", { oncancel: () => done(false) }, h("p", {}, q), h("div", { class: "row" }, h("button", { class: "main", onclick: end(true) }, yes), h("button", { onclick: end(false) }, "Go back")));
  document.body.append(box); box.showModal();
});

async function settings() {
  const s = await api("/api/settings"), set = (name, text, control) => h("div", { class: "set" }, h("div", {}, h("h2", {}, name), h("p", {}, text)), control);
  const toggle = (name, on, path) => h("button", { class: "switch", role: "switch", "aria-checked": String(on), "aria-label": name, onclick: send(path, { on: !on }) });
  return [h("h1", { style: "margin-bottom:20px" }, "Settings"),
    set("Count my laptop time", s.tracking ? "On" : "Paused. Nothing is recorded.", toggle("Count my laptop time", s.tracking, "/api/tracking")),
    s.autostart != null && set("Start with Windows", "OneShift only counts while it's running.", toggle("Start with Windows", s.autostart, "/api/autostart")),
    set("Chrome extension", s.extension ? "Connected. Websites are counted by name." : "Not connected. Open Chrome, or load the extension folder at chrome://extensions.", null),
    set("Your data", ["Names of apps and sites, and time per hour. Never page addresses, titles or typing. Saved only here: ", h("code", {}, s.folder)],
      h("button", { onclick: async () => { if (await sure("Delete every day, habit and setting? This can't be undone.", "Delete everything")) { await api("/api/wipe", { sure: "delete" }); location.hash = "#today"; route(); } } }, "Delete")),
    !document.documentElement.classList.contains("demo") && set("Close OneShift", "Counting stops until you open it again.", h("button", { onclick: async () => { await api("/api/quit", { ok: 1 }); closed("OneShift is closed", "Open OneShift.bat to start again."); } }, "Close"))];
}

// ---------- routing ----------
const pages = { today, reports, habit, settings };
let turn = 0, off = false;
function closed(title, text) { off = true; statusLine.textContent = "Not running"; statusLine.className = "off"; main.replaceChildren(h("div", { class: "page" }, h("h1", {}, title), h("p", { class: "lead" }, text))); }
async function route() {
  const me = ++turn, name = pages[location.hash.slice(1)] ? location.hash.slice(1) : "today", old = redraw;
  document.querySelectorAll("nav a").forEach((a) => (a.hash === "#" + name ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  hideTip();
  try {
    const s = await api("/api/settings");
    redraw = [];
    const kids = await pages[name]();
    if (me !== turn) { redraw = old; return; }
    off = false;
    statusLine.textContent = s.demo ? "Sample data, made up" : s.tracking ? "Counting" : "Paused";
    statusLine.className = s.tracking && !s.demo ? "" : "off";
    main.replaceChildren(h("div", { class: "page" }, s.demo && h("p", { class: "paperonly soft" }, "OneShift sample data. Every number is made up."), kids));
    redraw.forEach((f) => f());
  } catch (e) {
    if (me === turn) closed("OneShift isn't running", "Open OneShift.bat, then come back to this page.");
  }
}
addEventListener("hashchange", () => { scrollTo(0, 0); route(); });
addEventListener("resize", () => redraw.forEach((f) => f()));
document.addEventListener("click", (e) => document.querySelectorAll(".menu[open]").forEach((m) => m.contains(e.target) || (m.open = false)));
const paper = (on) => () => {                            // for print: every tab, redrawn at paper width
  document.body.classList.toggle("paper", on);
  document.querySelectorAll(".pane").forEach((p) => (p.hidden = on ? false : p.id !== view.pane));
  redraw.forEach((f) => f());
};
addEventListener("beforeprint", paper(true));
addEventListener("afterprint", paper(false));
setInterval(() => { const n = location.hash.slice(1) || "today"; if (!document.hidden && (off || n === "today") && !main.contains(document.activeElement)) route(); }, 60000);
route();
