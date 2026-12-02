// Display settings from notebooks/direct_role_graph_render.ipynb.
export const layoutConfig = {
  sizes: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
  initialSize: 4,
  offset: [3.5, -1.5],
  edgeColor: "#667987",
  bySize: {
    6: { offset: [1, -0.4] },
    8: { offset: [-2.5, -1] },
    10: {
      canvas: [34, 22],
      coordinates: { "5,5": { offset: [-3, -1.5] } },
    },
    11: { canvas: [34, 22], offset: [2, -1] },
    12: {
      canvas: [50, 33],
      coordinates: {
        "5,6": { offset: [2.5, -1.3] },
        "6,5": { offset: [2.5, -1.3] },
        "6,6": { offset: [-3.5, -1.5], byCount: { 31252: [0, -1.3] } },
      },
    },
  },
};
