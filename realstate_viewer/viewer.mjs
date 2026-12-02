import { layoutConfig } from "./layout-config.mjs";
import { edgeCurve, figureFrame, layoutGraph } from "./graph-layout.mjs";
import { createHeatmap } from "./heatmap.mjs";

const sizeSelect = document.getElementById("size");
const summary = document.getElementById("summary");
const download = document.getElementById("download");
const stage = document.getElementById("stage");
const figure = document.getElementById("figure");
const tooltip = document.getElementById("tooltip");
const status = document.getElementById("status");
const heatmapToggle = document.getElementById("heatmap-toggle");
const heatmapStatus = document.getElementById("heatmap-status");
const formatCount = new Intl.NumberFormat("de-DE");
const svgNamespace = "http://www.w3.org/2000/svg";
const dataDirectory = new URL("../analysis_exports/", import.meta.url);

let loadRequest;
let currentGraph;
let heatmapRequest;
let downloadUrl;
let initialView;
let view;
let drag;

function svgElement(name, attributes = {}, text = "") {
  const element = document.createElementNS(svgNamespace, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text) element.textContent = text;
  return element;
}

function applyView() {
  const { x, y, width, height } = view;
  figure.setAttribute("viewBox", [x, y, width, height].join(" "));
  tooltip.hidden = true;
}

function resetView() {
  if (!initialView) return;
  view = { ...initialView };
  applyView();
}

function showTooltip(marker, text) {
  if (drag?.moving) return;
  tooltip.textContent = text;
  tooltip.hidden = false;
  const outer = stage.getBoundingClientRect();
  const circle = marker.getBoundingClientRect();
  const x = (circle.left + circle.right) / 2 - outer.left + 12;
  const above = circle.top - outer.top - tooltip.offsetHeight - 8;
  const y = above < 8 ? circle.bottom - outer.top + 8 : above;
  tooltip.style.left = Math.max(8, Math.min(x, stage.clientWidth - tooltip.offsetWidth - 8)) + "px";
  tooltip.style.top = Math.max(8, Math.min(y, stage.clientHeight - tooltip.offsetHeight - 8)) + "px";
}

function render(graph, heatmap) {
  const frame = figureFrame(graph, Boolean(heatmap));
  const { width, height, project } = frame;
  initialView = { x: 0, y: 0, width, height };
  figure.setAttribute("aria-label", "RealState-Rollen-Graph für n=" + graph.n);

  const guides = svgElement("g", { "aria-hidden": "true", fill: "none", "stroke-width": 0.8 });
  for (const { color, points } of graph.guides) {
    guides.append(svgElement("polyline", {
      points: points.map(point => project(...point).join(",")).join(" "),
      stroke: color,
      opacity: 0.58,
    }));
  }

  const edges = svgElement("g", { "aria-hidden": "true", fill: "none", stroke: graph.edgeColor });
  const nodesById = new Map(graph.nodes.map(node => [node.id, node]));
  for (const { source, target, count } of graph.edges) {
    if (source === target) continue;
    const [start, control, end] = edgeCurve(nodesById.get(source), nodesById.get(target), project);
    edges.append(svgElement("path", {
      d: "M " + start.join(" ") + " Q " + control.join(" ") + " " + end.join(" "),
      "stroke-width": 0.28 + Math.pow(Math.log10(Math.max(1, count)), 0.86),
      opacity: 0.26,
      "data-source": source,
      "data-target": target,
      "data-raw-edge-count": count,
    }));
  }

  const nodes = svgElement("g", { fill: "#111820", "text-anchor": "middle", "font-weight": "bold" });
  for (const node of graph.nodes) {
    const [x, y] = project(node.x, node.y);
    const description = "Distanzpaar (dP, dR) = (" + node.pair.join(", ") + ")\n"
      + "Zustandszahl " + formatCount.format(node.count);
    const group = svgElement("g", {
      class: "role-node", role: "img", tabindex: 0, "aria-label": description, "data-role-id": node.id,
    });
    const circle = svgElement("circle", {
      cx: x, cy: y, r: node.radius * 8.75, fill: node.fill, stroke: "#18212a", "stroke-width": 1.15,
    });
    group.append(circle, svgElement("text", {
      x, y, "dominant-baseline": "central", "font-size": 6.8 + 1.45 * node.radius,
    }, String(node.count)));
    for (const event of ["pointerenter", "focus", "click"]) {
      group.addEventListener(event, () => showTooltip(circle, description));
    }
    for (const event of ["pointerleave", "blur"]) {
      group.addEventListener(event, () => { tooltip.hidden = true; });
    }
    nodes.append(group);
    if (node.pole) {
      const [, poleY] = project(node.x, node.y - 0.42);
      nodes.append(svgElement("text", { x, y: poleY, "font-size": 10, "aria-hidden": "true" }, node.pole));
    }
  }

  const [titleX, titleY] = project(0, graph.bounds.maxY + 0.85);
  const title = svgElement("text", {
    x: titleX, y: titleY, "font-size": 13, "font-weight": "bold", "text-anchor": "middle", fill: "#000",
  }, "RealState direct role graph n=" + graph.n);
  if (heatmap) {
    const { surface, legend } = createHeatmap(graph, heatmap.mesh, heatmap.palette, frame);
    figure.replaceChildren(guides, surface, edges, nodes, title, legend);
  } else {
    figure.replaceChildren(guides, edges, nodes, title);
  }
  if (view) applyView();
  else resetView();
}

function showHeatmapStatus(message = "") {
  heatmapStatus.value = message;
  heatmapStatus.hidden = !message;
}

async function updateHeatmap() {
  const graph = currentGraph;
  showHeatmapStatus();
  if (!graph) return;
  if (!heatmapToggle.checked) {
    if (figure.querySelector('[data-layer="heatmap"]')) render(graph);
    return;
  }

  showHeatmapStatus("Heatmap wird geladen …");
  heatmapRequest ??= fetch(new URL("./mccf-heatmap.json", import.meta.url)).then(response => {
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  }).catch(error => {
    heatmapRequest = undefined;
    throw error;
  });
  try {
    const { graphs, palette } = await heatmapRequest;
    if (graph !== currentGraph || !heatmapToggle.checked) return;
    const mesh = graphs[graph.n];
    if (!mesh?.points.length) showHeatmapStatus("Für diese Kartenzahl fehlen MCCF-Daten.");
    else if (!mesh.triangles.length) {
      showHeatmapStatus("Die Koordinaten bilden für n=" + graph.n + " keine Fläche für die Heatmap.");
    } else {
      render(graph, { mesh, palette });
      showHeatmapStatus();
    }
  } catch (error) {
    if (graph === currentGraph && heatmapToggle.checked) {
      showHeatmapStatus("Heatmap konnte nicht geladen werden. " + error.message);
    }
  }
}

async function loadGraph(n) {
  loadRequest?.abort();
  const request = new AbortController();
  loadRequest = request;
  const filename = "realstate_role_graph_direct_n" + n + ".json";
  if (downloadUrl) URL.revokeObjectURL(downloadUrl);
  downloadUrl = undefined;
  download.removeAttribute("href");
  download.setAttribute("aria-disabled", "true");
  figure.replaceChildren();
  currentGraph = undefined;
  showHeatmapStatus();
  initialView = undefined;
  view = undefined;
  tooltip.hidden = true;
  summary.value = "";
  status.textContent = "Graph wird geladen …";
  status.hidden = false;
  stage.setAttribute("aria-busy", "true");

  try {
    const response = await fetch(new URL(filename, dataDirectory), { signal: request.signal });
    if (!response.ok) throw new Error("HTTP " + response.status);
    const original = await response.blob();
    const data = JSON.parse(await original.text());
    if (request.signal.aborted) return;
    if (data.metadata.N !== n) throw new Error("Kartenzahl im JSON stimmt nicht überein.");
    const graph = layoutGraph(data);
    render(graph);
    currentGraph = graph;
    summary.value = [
      formatCount.format(graph.states) + (graph.states === 1 ? " Zustand" : " Zustände"),
      graph.nodes.length + (graph.nodes.length === 1 ? " Rolle" : " Rollen"),
      graph.coordinates + (graph.coordinates === 1 ? " Koordinate" : " Koordinaten"),
    ].join(" · ");
    downloadUrl = URL.createObjectURL(original);
    download.href = downloadUrl;
    download.download = filename;
    download.removeAttribute("aria-disabled");
    status.hidden = true;
    if (heatmapToggle.checked) updateHeatmap();
  } catch (error) {
    if (!request.signal.aborted) status.textContent = "Graph für n=" + n + " konnte nicht geladen werden. " + error.message;
  } finally {
    if (!request.signal.aborted) stage.removeAttribute("aria-busy");
  }
}

function svgPoint(clientX, clientY) {
  return new DOMPoint(clientX, clientY).matrixTransform(figure.getScreenCTM().inverse());
}

function zoom(multiplier, point) {
  if (!view) return;
  const { x, y, width, height } = view;
  const ratio = Math.min(1.5 * initialView.width, Math.max(initialView.width / 16, width * multiplier)) / width;
  const anchor = point ?? { x: x + width / 2, y: y + height / 2 };
  view = {
    x: anchor.x + (x - anchor.x) * ratio,
    y: anchor.y + (y - anchor.y) * ratio,
    width: width * ratio,
    height: height * ratio,
  };
  applyView();
}

stage.addEventListener("wheel", event => {
  if (!view) return;
  event.preventDefault();
  const units = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? stage.clientHeight : 1;
  zoom(Math.exp(event.deltaY * units * 0.0015), svgPoint(event.clientX, event.clientY));
}, { passive: false });

stage.addEventListener("pointerdown", event => {
  if (!view || !event.isPrimary || event.button !== 0) return;
  drag = { id: event.pointerId, x: event.clientX, y: event.clientY, moving: false };
});

stage.addEventListener("pointermove", event => {
  if (!view || drag?.id !== event.pointerId) return;
  if (!drag.moving) {
    if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;
    stage.setPointerCapture(event.pointerId);
    stage.classList.add("dragging");
    drag.moving = true;
  }
  const previous = svgPoint(drag.x, drag.y);
  const current = svgPoint(event.clientX, event.clientY);
  view.x += previous.x - current.x;
  view.y += previous.y - current.y;
  drag.x = event.clientX;
  drag.y = event.clientY;
  applyView();
});

for (const event of ["pointerup", "pointercancel", "lostpointercapture", "pointerleave"]) {
  stage.addEventListener(event, pointer => {
    if (drag?.id !== pointer.pointerId || (event === "pointerleave" && drag.moving)) return;
    drag = undefined;
    stage.classList.remove("dragging");
  });
}

stage.addEventListener("keydown", event => {
  if (event.key === "Escape") tooltip.hidden = true;
  if (!view) return;
  const pan = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
  if (pan) {
    event.preventDefault();
    view.x += pan[0] * view.width * 0.05;
    view.y += pan[1] * view.height * 0.05;
    applyView();
  }
});

document.getElementById("zoom-in").addEventListener("click", () => zoom(0.8));
document.getElementById("zoom-out").addEventListener("click", () => zoom(1.25));
document.getElementById("reset").addEventListener("click", resetView);
heatmapToggle.addEventListener("change", updateHeatmap);
sizeSelect.addEventListener("change", () => loadGraph(Number(sizeSelect.value)));
for (const n of layoutConfig.sizes) sizeSelect.add(new Option(String(n), String(n)));
sizeSelect.value = String(layoutConfig.initialSize);
heatmapToggle.checked = false;
loadGraph(layoutConfig.initialSize);
