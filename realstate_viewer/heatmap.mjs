const svgNamespace = "http://www.w3.org/2000/svg";
const formatTick = new Intl.NumberFormat("de-DE", { maximumSignificantDigits: 4 });

function svg(name, attributes, text = "") {
  const element = document.createElementNS(svgNamespace, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  element.textContent = text;
  return element;
}

function paintTriangle(image, [a, b, c]) {
  const minX = Math.max(0, Math.floor(Math.min(a.x, b.x, c.x)));
  const maxX = Math.min(image.width, Math.ceil(Math.max(a.x, b.x, c.x)));
  const minY = Math.max(0, Math.floor(Math.min(a.y, b.y, c.y)));
  const maxY = Math.min(image.height, Math.ceil(Math.max(a.y, b.y, c.y)));
  const denominator = (b.y - c.y) * (a.x - c.x) + (c.x - b.x) * (a.y - c.y);

  for (let y = minY; y < maxY; y++) {
    for (let x = minX; x < maxX; x++) {
      const px = x + 0.5 - c.x;
      const py = y + 0.5 - c.y;
      const weightA = ((b.y - c.y) * px + (c.x - b.x) * py) / denominator;
      const weightB = ((c.y - a.y) * px + (a.x - c.x) * py) / denominator;
      const weightC = 1 - weightA - weightB;
      if (Math.min(weightA, weightB, weightC) < -1e-8) continue;

      const pixel = (y * image.width + x) * 4;
      for (let channel = 0; channel < 3; channel++) {
        image.data[pixel + channel] = weightA * a.rgb[channel] + weightB * b.rgb[channel] + weightC * c.rgb[channel];
      }
      image.data[pixel + 3] = 255;
    }
  }
}

function paintMesh(points, triangles) {
  const minX = Math.min(...points.map(point => point.x));
  const minY = Math.min(...points.map(point => point.y));
  const width = Math.max(...points.map(point => point.x)) - minX;
  const height = Math.max(...points.map(point => point.y)) - minY;
  const scale = 1500 / Math.max(width, height);
  const canvas = document.createElement("canvas");
  canvas.width = Math.ceil(width * scale);
  canvas.height = Math.ceil(height * scale);
  const context = canvas.getContext("2d");
  if (!context) throw new Error("Die Heatmap-Zeichenfläche ist nicht verfügbar.");

  // Interpolate the three vertex colors, as in Matplotlib's Gouraud shading.
  const pixels = context.createImageData(canvas.width, canvas.height);
  const raster = points.map(point => ({
    x: (point.x - minX) * scale, y: (point.y - minY) * scale, rgb: point.rgb,
  }));
  for (const triangle of triangles) paintTriangle(pixels, triangle.map(index => raster[index]));
  context.putImageData(pixels, 0, 0);

  return svg("image", {
    x: minX, y: minY, width: canvas.width / scale, height: canvas.height / scale,
    href: canvas.toDataURL(), "data-layer": "heatmap", "aria-hidden": "true", "pointer-events": "none",
  });
}

function colorbar(frame, min, max, palette) {
  const { width, height, plotRight } = frame;
  const x = plotRight + width * 0.013;
  const barWidth = width * 0.011;
  const font = width * 0.014;
  const top = height * 0.12;
  const barHeight = height * 0.76;
  const group = svg("g", {
    fill: "#111820", "font-size": font, "data-layer": "heatmap-legend", role: "img",
    "aria-label": max === min ? "MCCF einheitlich " + formatTick.format(min)
      : "MCCF-Farbskala: " + formatTick.format(min) + " bis " + formatTick.format(max),
  });
  group.append(svg("text", { x, y: top - font }, "MCCF"));

  if (max === min) {
    group.append(
      svg("rect", { x, y: top, width: barWidth, height: font, fill: palette[0] }),
      svg("text", { x: x + barWidth + font * 0.4, y: top + font * 0.85 }, formatTick.format(min)),
    );
    return group;
  }

  const gradient = svg("linearGradient", { id: "mccf-color-scale", x1: 0, y1: 1, x2: 0, y2: 0 });
  for (const [index, color] of palette.entries()) {
    gradient.append(svg("stop", { offset: index / (palette.length - 1), "stop-color": color }));
  }
  const defs = svg("defs", {});
  defs.append(gradient);
  group.append(defs, svg("rect", {
    x, y: top, width: barWidth, height: barHeight, fill: "url(#mccf-color-scale)",
  }));
  for (const tick of [0, 0.25, 0.5, 0.75, 1]) {
    const y = top + barHeight * (1 - tick);
    const spread = Math.log1p(100 * tick) / Math.log1p(100);
    const label = formatTick.format(min + (max - min) * spread);
    group.append(svg("text", { x: x + barWidth + font * 0.4, y, "dominant-baseline": "central" }, label));
  }
  return group;
}

export function createHeatmap(graph, mesh, palette, frame) {
  const values = mesh.points.map(point => point[2]);
  const min = Math.min(...values);
  const highest = Math.max(...values);
  const max = highest - min <= 1e-9 * Math.max(Math.abs(min), Math.abs(highest)) ? min : highest;
  const rgbPalette = palette.map(color => [1, 3, 5].map(start => parseInt(color.slice(start, start + 2), 16)));
  const points = mesh.points.map(([dP, dR, value]) => {
    const [x, y] = frame.project((dP - dR) * graph.spacing, (dP + dR - graph.diameter) * graph.spacing);
    const weight = max === min ? 0 : (value - min) / (max - min);
    return { x, y, rgb: rgbPalette[Math.min(rgbPalette.length - 1, Math.floor(weight * rgbPalette.length))] };
  });
  return { surface: paintMesh(points, mesh.triangles), legend: colorbar(frame, min, max, palette) };
}
