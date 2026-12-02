import { layoutConfig } from "./layout-config.mjs";

const palette = [
  "#2a9d8f", "#7aa6c2", "#8ab17d", "#d1495b", "#9b7ede", "#f4a261",
  "#e9c46a", "#76b7b2", "#edc948", "#af7aa1", "#59a14f", "#ff9da7",
];

function compareId(left, right) {
  return left < right ? -1 : Number(left > right);
}

function largestFirst(left, right) {
  return right.count - left.count || compareId(left.id, right.id);
}

function orderCluster(nodes, partners, selfReverse) {
  const centered = nodes.filter(node => selfReverse.has(node.id)).sort(largestFirst);
  const side = nodes.filter(node => !selfReverse.has(node.id));
  side.sort((left, right) =>
    compareId(partners.get(left.id) ?? left.id, partners.get(right.id) ?? right.id)
    || compareId(left.id, right.id));
  const anchor = centered.shift();
  side.push(...centered);
  if (!anchor) side.sort(largestFirst);
  const center = anchor ?? side.shift();

  const byId = new Map(side.map(node => [node.id, node]));
  const used = new Set([center.id]);
  const left = [];
  const right = [];
  for (const node of side) {
    const partner = partners.get(node.id);
    if (used.has(node.id) || used.has(partner)) continue;
    left.push(node);
    used.add(node.id);
    if (byId.has(partner)) {
      // The reference places an additional self-reversing role on both sides.
      right.push(byId.get(partner));
      used.add(partner);
    }
  }
  return [...left.reverse(), center, ...right];
}

function aggregateEdges(edges) {
  const byPair = new Map();
  for (const edge of edges) {
    const [source, target] = [edge.source_role_id, edge.target_role_id].sort();
    const key = [source, target].join(",");
    if (!byPair.has(key)) byPair.set(key, { source, target, count: 0 });
    byPair.get(key).count += edge.raw_edge_count;
  }
  return [...byPair.values()].sort((left, right) =>
    compareId(left.source, right.source) || compareId(left.target, right.target));
}

export function layoutGraph(data, config = layoutConfig) {
  const n = data.metadata.N;
  const settings = config.bySize[n] ?? {};
  const perfect = data.role_nodes.find(node => node.contains_perfect);
  const diameter = perfect.distance_pairs_present[0].reduce((sum, distance) => sum + distance, 0);
  const colorRoots = [...new Set(Object.values(data.reverse_color_groups))].sort();
  const colors = new Map(colorRoots.map((root, index) => [root, palette[index % palette.length]]));
  const partners = new Map(data.reverse_links.map(link => [link.source_role_id, link.target_role_id]));
  const selfReverse = new Set(data.reverse_links
    .filter(link => link.is_self_reverse_role).map(link => link.source_role_id));

  const nodes = data.role_nodes.map(node => ({
    id: node.role_id,
    pair: node.distance_pairs_present[0],
    count: node.count,
    radius: Math.sqrt(Math.log1p(node.count)),
    fill: colors.get(data.reverse_color_groups[node.role_id]),
    pole: node.contains_perfect ? "P" : node.contains_reverse_perfect ? "R" : "",
  })).sort((left, right) => compareId(left.id, right.id));

  const clusters = new Map();
  for (const node of nodes) {
    const key = node.pair.join(",");
    if (!clusters.has(key)) clusters.set(key, []);
    clusters.get(key).push(node);
  }
  const maxRadius = Math.max(...nodes.map(node => node.radius));
  const maxRoles = Math.max(...[...clusters.values()].map(cluster => cluster.length));
  const maxDistance = Math.max(...nodes.flatMap(node => node.pair));
  const spacing = 3.2 + 0.4 * maxRadius + 0.85 * (maxRoles - 1);
  const basePoint = ([dP, dR]) => [(dP - dR) * spacing, (dP + dR - diameter) * spacing];

  for (const [key, cluster] of clusters) {
    const [baseX, baseY] = basePoint(cluster[0].pair);
    const ordered = orderCluster(cluster, partners, selfReverse);
    const largest = ordered.length === 2
      ? [...ordered].sort((left, right) => right.count - left.count || compareId(right.id, left.id))[0]
      : null;
    const coordinate = settings.coordinates?.[key];
    for (const [index, node] of ordered.entries()) {
      const [dx, dy] = coordinate?.byCount?.[node.count] ?? coordinate?.offset ?? settings.offset ?? config.offset;
      // A two-role cluster anchors its largest role at the exact distance coordinate.
      const offset = largest ? Number(node !== largest) : index - (ordered.length - 1) / 2;
      node.x = baseX + offset * (baseX > 0 ? -dx : dx);
      node.y = baseY + Math.abs(offset) * dy;
    }
  }

  const xs = nodes.map(node => node.x);
  const ys = nodes.map(node => node.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const canvas = settings.canvas ?? [
    8.5 + 0.7 * maxDistance + 0.05 * nodes.length + 0.28 * maxRadius + 0.19 * (maxX - minX),
    6.5 + 0.4 * maxDistance + 0.07 * nodes.length + 0.36 * maxRadius
      + 0.22 * (maxY - minY) + 0.18 * maxRoles,
  ];

  const guides = [];
  const margin = 0.75 + 0.12 * maxRadius;
  for (const [axis, color] of ["#cdd9e1", "#dce1c8"].entries()) {
    for (let fixed = 0; fixed <= maxDistance; fixed++) {
      const points = [];
      for (let free = 0; free <= maxDistance; free++) {
        const [x, y] = basePoint(axis === 0 ? [fixed, free] : [free, fixed]);
        if (minX - margin <= x && x <= maxX + margin && minY - margin <= y && y <= maxY + margin) {
          points.push([x, y]);
        }
      }
      if (points.length > 1) guides.push({ color, points: points.sort((left, right) => left[0] - right[0]) });
    }
  }

  return {
    n, nodes, guides, canvas, spacing, diameter,
    coordinates: clusters.size,
    states: data.metadata.state_count,
    edges: aggregateEdges(data.role_edges),
    edgeColor: config.edgeColor,
    bounds: { minX, maxX, minY, maxY },
  };
}

function lerp(from, to, t) {
  return [from[0] + (to[0] - from[0]) * t, from[1] + (to[1] - from[1]) * t];
}

function trimCurveStart(curve, padding) {
  const [start, control, end] = curve;
  const distance = point => Math.hypot(point[0] - start[0], point[1] - start[1]);
  if (distance(end) <= padding) return curve;

  let low = 0;
  let high = 1;
  for (let step = 0; step < 20; step++) {
    const t = (low + high) / 2;
    const point = lerp(lerp(start, control, t), lerp(control, end, t), t);
    if (distance(point) < padding) low = t;
    else high = t;
  }
  const t = (low + high) / 2;
  const rightControl = lerp(control, end, t);
  return [lerp(lerp(start, control, t), rightControl, t), rightControl, end];
}

export function edgeCurve(source, target, project) {
  const [start, end] = [project(source.x, source.y), project(target.x, target.y)];
  const dataDx = Math.round((target.x - source.x) * 1e6);
  const dataDy = Math.round((target.y - source.y) * 1e6);
  const radius = dataDx === 0 || dataDy === 0 ? 0.08 : 0.055 * Math.sign(dataDx * dataDy);
  const dx = end[0] - start[0];
  const dy = end[1] - start[1];
  const control = [(start[0] + end[0]) / 2 - radius * dy, (start[1] + end[1]) / 2 + radius * dx];
  // FancyArrowPatch uses Arc3 and shrinks both ends by 22 points in figure space.
  const forward = trimCurveStart([start, control, end], 22);
  return trimCurveStart(forward.reverse(), 22).reverse();
}

export function figureFrame({ canvas, bounds }, hasHeatmap = false) {
  const [width, height] = canvas.map(inches => inches * 72);
  const { minX, maxX, minY, maxY } = bounds;
  const padding = 5.5;
  const plotWidth = (width - 2 * padding) * (hasHeatmap ? 0.9 : 1);
  return {
    width, height, plotRight: padding + plotWidth,
    project: (x, y) => [
      padding + (x - (minX - 0.85)) * plotWidth / (maxX - minX + 1.7),
      height - padding - (y - (minY - 0.85)) * (height - 2 * padding) / (maxY - minY + 1.9),
    ],
  };
}
