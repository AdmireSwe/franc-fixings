"use strict";

const byId = (id) => document.getElementById(id);
const svgNamespace = "http://www.w3.org/2000/svg";
const formatDay = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const formatAxis = new Intl.DateTimeFormat("en-GB", { month: "short", year: "2-digit", timeZone: "UTC" });
const pageSize = 8;
let archive = [];
let weeks = [];
let currentPage = 0;

function timestamp(day) {
  return Date.parse(day + "T00:00:00Z");
}

function dayLabel(day) {
  return formatDay.format(timestamp(day));
}

function buildWeeks(records) {
  const groups = new Map();
  for (const record of records) {
    const rate = Number(record.rate);
    if (!Number.isFinite(rate) || rate <= 0 || !Number.isFinite(timestamp(record.week)) ||
        !Number.isFinite(timestamp(record.date)) || !Number.isInteger(record.n) || record.n < 1 ||
        !["low", "high", "both"].includes(record.kind)) {
      throw new Error("Invalid observation in the weekly archive");
    }
    const group = groups.get(record.week) || { week: record.week, n: record.n };
    const quote = { date: record.date, rate };
    if (record.kind !== "high") group.low = quote;
    if (record.kind !== "low") group.high = quote;
    groups.set(group.week, group);
  }
  const sorted = [...groups.values()].sort((a, b) => a.week.localeCompare(b.week));
  if (!sorted.length || sorted.some((w) => !w.low || !w.high || w.low.rate > w.high.rate)) {
    throw new Error("Incomplete weekly archive");
  }
  return sorted;
}

function svgElement(tag, attributes, content) {
  const element = document.createElementNS(svgNamespace, tag);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (content !== undefined) element.textContent = content;
  return element;
}

function plotRange() {
  if (!weeks.length) return;
  const container = byId("plot-area");
  const width = Math.max(220, Math.round(container.clientWidth));
  const compact = width < 550;
  const height = compact ? 200 : 256;
  const left = 51, top = 14, right = width - 7, bottom = height - 31;
  const low = Math.min(...weeks.map((w) => w.low.rate));
  const high = Math.max(...weeks.map((w) => w.high.rate));
  const spread = high - low;
  const padding = spread ? spread * 0.1 : Math.max(0.001, low * 0.002);
  const min = low - padding, max = high + padding;
  const first = timestamp(weeks[0].week), last = timestamp(weeks[weeks.length - 1].week);
  const x = (w) => first === last ? (left + right) / 2 : left + (timestamp(w.week) - first) / (last - first) * (right - left);
  const y = (rate) => bottom - (rate - min) / (max - min) * (bottom - top);
  const svg = svgElement("svg", { viewBox: "0 0 " + width + " " + height, role: "img", "aria-labelledby": "plot-title plot-desc" });
  svg.append(svgElement("title", {id: "plot-title"}, "Weekly high and low ECB reference rates"));
  svg.append(svgElement("desc", {id: "plot-desc"}, weeks.length + " weeks. Lowest " + low.toFixed(4) + ", highest " + high.toFixed(4) + " Swiss francs per euro. Dates and rates appear in the table."));
  for (let i = 0; i <= 4; i++) {
    const rate = max - i / 4 * (max - min);
    const position = y(rate);
    svg.append(svgElement("line", { x1: left, y1: position, x2: right, y2: position, stroke: "#d0d0c3", "stroke-width": 1 }));
    svg.append(svgElement("text", { x: left - 6, y: position + 4, "text-anchor": "end", fill: "#50594f", "font-family": "monospace", "font-size": 10 }, rate.toFixed(4)));
  }
  const points = (list, key) => list.map((week) => x(week).toFixed(2) + "," + y(week[key].rate).toFixed(2)).join(" ");
  svg.append(svgElement("polygon", { points: points(weeks,"high") + " " + points([...weeks].reverse(),"low"), fill: "#cab593", opacity: ".55" }));
  for (const key of ["high", "low"]) {
    const stroke = key === "high" ? "#ab341d" : "#232722";
    if (weeks.length === 1) {
      svg.append(svgElement("circle", {cx:x(weeks[0]), cy:y(weeks[0][key].rate), r:3, fill:stroke}));
    } else {
      const attributes = {points:points(weeks,key), fill:"none", stroke, "stroke-width":compact ? 1.4 : 1.8, "stroke-linejoin":"round"};
      if (key === "low") attributes["stroke-dasharray"] = "4 2";
      svg.append(svgElement("polyline", attributes));
    }
  }
  const labels = Math.min(weeks.length, compact ? 3 : 6);
  for (let i = 0; i < labels; i++) {
    const index = Math.round(i * (weeks.length - 1) / Math.max(1, labels - 1));
    const week = weeks[index];
    const anchor = labels === 1 ? "middle" : i === 0 ? "start" : i === labels - 1 ? "end" : "middle";
    svg.append(svgElement("text", {x:x(week), y:height - 7, "text-anchor":anchor, fill:"#50594f", "font-size":10, "font-family":"monospace"}, formatAxis.format(timestamp(week.week))));
  }
  container.replaceChildren(svg);
}

function rateCell(quote) {
  const td = document.createElement("td");
  const value = document.createElement("span");
  value.className = "rate-number";
  value.textContent = quote.rate.toFixed(4);
  const date = document.createElement("span");
  date.className = "rate-date";
  date.textContent = dayLabel(quote.date);
  td.append(value, " ", date);
  return td;
}

function drawTable() {
  const start = currentPage * pageSize;
  const end = Math.min(start + pageSize, weeks.length);
  const rows = document.createDocumentFragment();
  for (let i = start; i < end; i++) {
    const week = weeks[weeks.length - 1 - i];
    const row = document.createElement("tr");
    const startDate = document.createElement("th");
    startDate.scope = "row";
    startDate.textContent = dayLabel(week.week);
    const count = document.createElement("td");
    count.className = "count-col";
    count.textContent = week.n;
    row.append(startDate, rateCell(week.low), rateCell(week.high), count);
    rows.append(row);
  }
  byId("weekly-rows").replaceChildren(rows);
  byId("page-info").textContent = "Weeks " + (start + 1) + "–" + end + " of " + weeks.length;
  byId("newer").disabled = currentPage === 0;
  byId("older").disabled = end === weeks.length;
}

function showSelection(year) {
  weeks = archive.filter((week) => year === "all" || week.week.slice(0,4) === year);
  currentPage = 0;
  const low = weeks.reduce((a, w) => w.low.rate < a.rate ? w.low : a, weeks[0].low);
  const high = weeks.reduce((a, w) => w.high.rate > a.rate ? w.high : a, weeks[0].high);
  byId("lowest").textContent = low.rate.toFixed(4);
  byId("highest").textContent = high.rate.toFixed(4);
  byId("lowest-date").textContent = dayLabel(low.date);
  byId("highest-date").textContent = dayLabel(high.date);
  byId("weeks").textContent = weeks.length;
  const fixings = weeks.reduce((sum, week) => sum + week.n, 0);
  byId("window").textContent = fixings.toLocaleString("en-GB") + " daily fixings";
  byId("explorer").hidden = false;
  plotRange();
  drawTable();
}

async function start() {
  const status = byId("load-status");
  try {
    const response = await fetch("data/archive.json");
    if (!response.ok) throw new Error("Archive HTTP " + response.status);
    archive = buildWeeks(await response.json());
    const years = [...new Set(archive.map((week) => week.week.slice(0,4)))].sort().reverse();
    const select = byId("year-filter");
    for (const year of years) select.append(new Option(year, year));
    const requestedYear = new URLSearchParams(location.search).get("year");
    if (years.includes(requestedYear)) select.value = requestedYear;
    select.disabled = false;
    select.addEventListener("change", () => {
      showSelection(select.value);
      const url = new URL(location.href);
      if (select.value === "all") url.searchParams.delete("year");
      else url.searchParams.set("year", select.value);
      history.replaceState(null, "", url);
    });
    byId("older").addEventListener("click", () => { currentPage++; drawTable(); });
    byId("newer").addEventListener("click", () => { currentPage--; drawTable(); });
    showSelection(select.value);
    status.hidden = true;
    if ("ResizeObserver" in window) {
      const observer = new ResizeObserver(plotRange);
      observer.observe(byId("plot-area"));
    } else {
      window.addEventListener("resize", plotRange);
    }
  } catch (error) {
    byId("explorer").hidden = true;
    byId("year-filter").disabled = true;
    status.hidden = false;
    status.textContent = "The archive could not load. ";
    const link = document.createElement("a");
    link.href = "data/archive.json";
    link.textContent = "Open the data file";
    status.append(link, ". For a local checkout, start a web server from the project folder.");
  }
}

start();
