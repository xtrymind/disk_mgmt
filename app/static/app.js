const $ = id => document.getElementById(id);
let samples = [];
const node = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
const size = n => {
  if (n == null) return "—";
  const units = ["B","KiB","MiB","GiB","TiB","PiB"];
  let i = 0;
  while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
  return n.toFixed(i ? 1 : 0) + " " + units[i];
};
function card(disk) {
  const el = node("article", undefined, "card");
  el.append(node("span", disk.transport || "disk", "badge"),
    node("h3", disk.path), node("p", disk.model || "Model unavailable", "muted"));
  const smart = disk.smart || {};
  const metrics = node("div", undefined, "metrics");
  for (const [label, value] of [
    ["Capacity", size(disk.size_bytes)],
    ["SMART", smart.passed === true ? "Passed" : smart.passed === false ? "Failed" : smart.state === "standby" ? "Standby" : "Unavailable"],
    ["Temperature", smart.temperature_c == null ? "—" : smart.temperature_c + " °C"]
  ]) {
    const item = node("div", undefined, "muted");
    item.append(node("strong", value), node("span", label));
    metrics.append(item);
  }
  el.append(metrics);
  if ((smart.reasons || []).length) {
    const details = node("ul", undefined, "muted");
    for (const reason of smart.reasons) details.append(node("li", reason));
    el.append(node("p", "SMART details", "muted"), details);
  }
  if (disk.serial) el.append(node("p", "Serial: " + disk.serial, "muted"));
  for (const mount of disk.mounts || []) {
    const row = node("div", undefined, "mount");
    row.append(node("p", mount.mount + " · " + (mount.fstype || "—")));
    if (mount.total_bytes) {
      const pct = Math.min(100, 100 * mount.used_bytes / mount.total_bytes);
      const bar = node("div", undefined, "bar");
      const fill = node("span");
      fill.style.width = pct + "%";
      bar.append(fill);
      row.append(bar, node("p", size(mount.used_bytes) + " / " + size(mount.total_bytes) + " (" + pct.toFixed(1) + "%)", "muted"));
    }
    el.append(row);
  }
  if (!(disk.mounts || []).length) el.append(node("p", "No active mounts.", "muted"));
  return el;
}
function chart() {
  const canvas = $("chart"), ctx = canvas.getContext("2d");
  const path = $("disk-select").value;
  const points = samples.map(s => [s.timestamp, s.disks.find(d => d.path === path)?.smart?.temperature_c])
    .filter(p => typeof p[1] === "number");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  $("chart-note").textContent = points.length ? points.length + " temperature samples available." : "No temperature history for this disk yet.";
  if (!points.length) return;
  const lo = Math.min(20, ...points.map(p => p[1])), hi = Math.max(60, ...points.map(p => p[1]));
  const x = t => 45 + (t - points[0][0]) / Math.max(1, points.at(-1)[0] - points[0][0]) * 835;
  const y = v => 205 - (v - lo) / (hi - lo) * 180;
  ctx.font = "14px system-ui"; ctx.fillStyle = "#a4b5ca"; ctx.strokeStyle = "#30425a";
  for (let i = 0; i <= 4; i++) {
    const v = lo + (hi - lo) * i / 4, yy = y(v);
    ctx.fillText(Math.round(v) + "°", 2, yy + 4);
    ctx.beginPath(); ctx.moveTo(45, yy); ctx.lineTo(880, yy); ctx.stroke();
  }
  ctx.strokeStyle = "#5ee0bb"; ctx.fillStyle = "#5ee0bb"; ctx.lineWidth = 3;
  ctx.beginPath();
  points.forEach((p,i) => i ? ctx.lineTo(x(p[0]), y(p[1])) : ctx.moveTo(x(p[0]), y(p[1])));
  ctx.stroke();
  for (const p of points) { ctx.beginPath(); ctx.arc(x(p[0]), y(p[1]), 2.5, 0, Math.PI*2); ctx.fill(); }
}
async function refresh() {
  try {
    const [status, hist] = await Promise.all(["/api/status","/api/history"].map(async url => {
      const response = await fetch(url);
      if (!response.ok) throw Error("HTTP " + response.status);
      return response.json();
    }));
    const snap = status.snapshot;
    $("updated").textContent = snap ? "Host snapshot: " + new Date(snap.timestamp * 1000).toLocaleString("en-GB") : "Waiting for host snapshot.";
    $("alerts").replaceChildren(...status.alerts.map(a => node("p", a.message, a.level === "critical" ? "critical" : "warn")));
    $("disks").replaceChildren(...(snap?.disks || []).map(card));
    const select = $("disk-select"), previous = select.value;
    select.replaceChildren(...(snap?.disks || []).map(d => {
      const opt = node("option", d.path); opt.value = d.path; return opt;
    }));
    if ([...select.options].some(o => o.value === previous)) select.value = previous;
    samples = hist; chart();
  } catch (err) { $("updated").textContent = "Failed to load data: " + err.message; }
}
$("refresh").addEventListener("click", refresh);
$("disk-select").addEventListener("change", chart);
refresh();
setInterval(refresh, 30000);
