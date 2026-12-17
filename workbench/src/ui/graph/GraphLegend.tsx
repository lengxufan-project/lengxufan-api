/** Static legend: node kinds, edge kinds and the deterministic layout rules. */
export function GraphLegend() {
  return (
    <section className="wb-graph-panel wb-graph-legend">
      <h3>图例</h3>
      <div className="wb-legend-row">
        <span className="wb-legend-swatch wb-legend-faction" />
        <span>势力 · 方块</span>
      </div>
      <div className="wb-legend-row">
        <span className="wb-legend-swatch wb-legend-character" />
        <span>角色 · 胶囊</span>
      </div>
      <div className="wb-legend-row">
        <span className="wb-legend-swatch wb-legend-coalition" />
        <span>阵营 · 聚合节点</span>
      </div>
      <div className="wb-legend-row">
        <span className="wb-legend-swatch wb-legend-ghost" />
        <span>未挂载目标 · 虚线框</span>
      </div>
      <div className="wb-legend-row">
        <span className="wb-legend-line" />
        <span>已挂载关系 · 实线</span>
      </div>
      <div className="wb-legend-row">
        <span className="wb-legend-line wb-legend-dashed" />
        <span>未挂载关系 · 虚线</span>
      </div>
      <div className="wb-legend-row">
        <span className="wb-legend-line wb-legend-conflict" />
        <span>冲突 · 红色实线 + reason</span>
      </div>
      <div className="wb-legend-row">
        <span className="wb-legend-line wb-legend-member" />
        <span>成员 · 细虚线</span>
      </div>
      <p className="wb-graph-hint">
        布局固定：阵营最上、势力中层、角色按道德光谱分置左右（≤ -40 左，≥ 40 右），未挂载目标在最底；同势力/种族在组内相邻。
      </p>
    </section>
  );
}
