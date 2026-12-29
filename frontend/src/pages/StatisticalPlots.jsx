import { useState } from "react";
import "./StatisticalPlots.css";

const label = (name) => name.replaceAll("_", " ");
const fmt = (n) => Number.isFinite(n)
  ? n.toLocaleString(undefined, { maximumSignificantDigits: 5 })
  : "—";

function Switch({ options, selected, onChange }) {
  return <div className="plot-switch">
    {options.map((option) => <button key={option} type="button"
      aria-pressed={option === selected} onClick={() => onChange(option)}>{option}</button>)}
  </div>;
}

export function DistributionChart({ data }) {
  const [name, setName] = useState(Object.keys(data)[0]);
  const [bin, setBin] = useState(null);
  const stats = data[name];
  const highest = Math.max(1, ...stats.counts);
  const interval = (i) => {
    const end = i === stats.counts.length - 1 ? "]" : ")";
    return `[${fmt(stats.edges[i])}, ${fmt(stats.edges[i+1])}${end} · ${fmt(stats.counts[i])} records`;
  };
  return <section className="stat-panel">
    <div className="plot-heading">
      <h2>Measurement distribution</h2>
      <select aria-label="Distribution variable" value={name}
        onChange={(event) => { setName(event.target.value); setBin(null); }}>
        {Object.keys(data).map((key) => <option key={key} value={key}>{label(key)}</option>)}
      </select>
    </div>
    {stats.sample_size ? <>
      <div className="plot-summary">
        <span>Records <b>{fmt(stats.sample_size)}</b></span>
        <span>Mean <b>{fmt(stats.mean)}</b></span>
        <span>Median <b>{fmt(stats.median)}</b></span>
        <span>Standard deviation <b>{fmt(stats.standard_deviation)}</b></span>
      </div>
      <div className="plot-hist" aria-label={label(name) + " histogram"}>
        {stats.counts.map((count, i) => (
          <button key={i} aria-label={interval(i)} title={interval(i)} aria-pressed={bin === i}
            onFocus={() => setBin(i)} onMouseEnter={() => setBin(i)} onClick={() => setBin(i)}>
            <span style={{ height: (100 * count / highest) + "%" }} />
          </button>
        ))}
      </div>
      <div className="plot-axis"><span>{fmt(stats.edges[0])}</span>
        <span aria-live="polite">{bin === null ? "Select a bar for its count" : interval(bin)}</span>
        <span>{fmt(stats.edges.at(-1))}</span>
      </div>
    </> : <p>No finite observations for this measurement.</p>}
  </section>;
}

export function Heatmap({ analysis }) {
  const [method, setMethod] = useState("Pearson");
  const [pair, setPair] = useState(null);
  const { variables_analysed: names, correlations } = analysis;
  if (!correlations.length) return null;
  const chosen = pair ?? correlations[0];
  const key = method.toLowerCase();
  return <div className="plot-map">
    <div className="plot-heading"><h3>Association heatmap</h3>
      <Switch options={["Pearson", "Spearman"]} selected={method} onChange={setMethod} />
    </div>
    <div className="stat-table-wrap">
      <table><thead><tr><th aria-label="Variable" />{names.map(n => <th key={n}>{label(n)}</th>)}</tr></thead>
        <tbody>{names.map(a => <tr key={a}><th scope="row">{label(a)}</th>{names.map(b => {
          if (a === b) return <td key={b} aria-label="Same variable">—</td>;
          const row = correlations.find(r =>
            (r.variable_1 === a && r.variable_2 === b) || (r.variable_1 === b && r.variable_2 === a));
          const score = row[key];
          const color = score < 0 ? "69,167,221" : "246,117,57";
          const fill = score == null ? 0 : 0.09 + Math.abs(score) * 0.68;
          return <td key={b}><button style={{background: `rgba(${color},${fill})`}}
            aria-label={label(a) + " and " + label(b) + " " + fmt(score)}
            aria-pressed={chosen === row} onClick={() => setPair(row)}
            onFocus={() => setPair(row)}>{score == null ? "—" : score.toFixed(3)}</button></td>;
        })}</tr>)}</tbody></table>
    </div>
    <div className="plot-axis"><span>−1 · Negative</span><i /><span>Positive · +1</span></div>
    <div className="plot-summary" aria-live="polite">
      <b>{label(chosen.variable_1)} × {label(chosen.variable_2)}</b>
      <span>{method} <b>{fmt(chosen[key])}</b></span>
      <span>Raw p <b>{fmt(chosen[key + "_p_value"])}</b></span>
      <span>FDR p <b>{fmt(chosen[key + "_fdr_p_value"])}</b></span>
      <span>n = {fmt(chosen.sample_size)}</span>
      {chosen[key] == null && <span>{chosen.interpretation}</span>}
    </div>
  </div>;
}

export function GroupPlot({ groups, measurement }) {
  const [mode, setMode] = useState("Box plot");
  const [selected, setSelected] = useState(0);
  if (!groups.length) return null;
  const low = Math.min(...groups.map(g => g.minimum));
  const high = Math.max(...groups.map(g => g.maximum));
  const pos = value => 4 + 592 * (value - low) / (high - low || 1);
  const focus = groups[selected] ?? groups[0];
  const detail = g => `${g.name} · n = ${g.sample_size} · Min ${fmt(g.minimum)} · Q1 ${fmt(g.q1)} · Median ${fmt(g.median)} · Q3 ${fmt(g.q3)} · Max ${fmt(g.maximum)}`;
  return <div className="plot-group">
    <div className="plot-heading"><h3>{label(measurement)} by group</h3>
      {groups.every(g => g.density?.length) && <Switch options={["Box plot", "Violin"]} selected={mode} onChange={setMode} />}
    </div>
    {groups.map((g, i) => {
      const heights = g.density ?? [];
      const points = heights.map((h,j) => [pos(g.minimum + j * (g.maximum - g.minimum) / (heights.length-1)), h * 19]);
      const polygon = [[pos(g.minimum),22], ...points.map(([x,h]) => [x,22-h]),
        [pos(g.maximum),22], ...points.reverse().map(([x,h]) => [x,22+h])];
      return <button className="plot-row" key={g.name} title={detail(g)} aria-label={detail(g)}
        aria-pressed={g === focus} onClick={() => setSelected(i)} onFocus={() => setSelected(i)}>
        <span>{g.name}</span>
        <svg viewBox="0 0 600 44" preserveAspectRatio="none" aria-hidden="true">
          {mode === "Box plot" ? <>
            <path d={`M${pos(g.minimum)} 22 H${pos(g.maximum)} M${pos(g.minimum)} 12 v20 M${pos(g.maximum)} 12 v20`} stroke="currentColor"/>
            <rect x={pos(g.q1)} y={8} width={Math.max(1,pos(g.q3)-pos(g.q1))} height={28} fill="#994d34" stroke="currentColor" />
          </> : <polygon points={polygon.map(p => p.join(",")).join(" ")} fill="#994d34" stroke="currentColor" />}
          <line x1={pos(g.median)} x2={pos(g.median)} y1="5" y2="39" stroke="white" strokeWidth="3"/>
        </svg>
        <b>{fmt(g.median)}</b>
      </button>;
    })}
    <p aria-live="polite">{detail(focus)}</p>
    <small>{mode === "Box plot" ? "Whiskers show the minimum and maximum. The box spans the middle 50%." :
      "Width shows the smoothed density, scaled to each group’s own peak."} The white line marks the median.</small>
  </div>;
}
