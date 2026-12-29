import { apiFetch } from "../http";
import React from "react";
import { DistributionChart, Heatmap, GroupPlot } from "./StatisticalPlots";
import { Download, FileText } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  BrainCircuit,
  RefreshCw,
  Microscope,
  ChevronDown,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";
import "./StatisticalResearch.css";


function StatisticalExportActions() {
  const [loading, setLoading] = React.useState("");

  const downloadReport = async (format) => {
    try {
      setLoading(format);

      const response = await apiFetch(
        `/api/reports/statistics/${format}`
      );

      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.error || "Report generation failed.");
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);

      const link = document.createElement("a");
      link.href = url;
      link.download =
        format === "pdf"
          ? "healthanalytics_statistical_report.pdf"
          : "healthanalytics_statistical_data.zip";

      document.body.appendChild(link);
      link.click();
      link.remove();

      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error("Export error:", error);
      window.alert(error.message || "Unable to download report.");
    } finally {
      setLoading("");
    }
  };

  return (
    <div className="stat-export-actions">
      <button
        className="stat-export-button"
        onClick={() => downloadReport("csv")}
        disabled={Boolean(loading)}
      >
        <Download size={16} />
        {loading === "csv" ? "Preparing CSV..." : "Export CSV"}
      </button>

      <button
        className="stat-export-button stat-export-primary"
        onClick={() => downloadReport("pdf")}
        disabled={Boolean(loading)}
      >
        <FileText size={16} />
        {loading === "pdf" ? "Preparing PDF..." : "Export PDF"}
      </button>
    </div>
  );
}

const API = "/api/analytics/statistics";

const number = (value, digits = 4) => {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) {
    return "—";
  }
  return Number(value).toFixed(digits);
};

const pValue = (value) => {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) {
    return "—";
  }
  const n = Number(value);
  return n < 0.0001 ? n.toExponential(2) : n.toFixed(4);
};

const significance = (value, alpha) => {
  if (value == null) return "Not available";
  const p = Number(value);
  if (!Number.isFinite(p)) return "Not available";
  return p < alpha ? "Significant" : "Not significant";
};

function Metric({ label, value, detail }) {
  return (
    <div className="stat-metric">
      <span className="stat-metric-label">{label}</span>
      <strong>{value}</strong>
      {detail && <span className="stat-metric-detail">{detail}</span>}
    </div>
  );
}

function SectionHeading({ icon: Icon, eyebrow, title, description }) {
  return (
    <div className="stat-section-heading">
      <div className="stat-section-icon"><Icon size={18} /></div>
      <div>
        <span className="stat-eyebrow">{eyebrow}</span>
        <h2>{title}</h2>
        {description && <p>{description}</p>}
      </div>
    </div>
  );
}

function ConfidenceInterval({ interval, coefficient }) {
  if (!Array.isArray(interval) || interval.length < 2) {
    return <span>—</span>;
  }

  const low = Number(interval[0]);
  const high = Number(interval[1]);
  const value = Number(coefficient);

  if (![low, high, value].every(Number.isFinite)) return <span>—</span>;

  const min = Math.min(low, -0.1);
  const max = Math.max(high, 0.1);
  const range = max - min || 1;
  const zero = ((0 - min) / range) * 100;
  const left = ((low - min) / range) * 100;
  const right = ((high - min) / range) * 100;
  const point = ((value - min) / range) * 100;

  return (
    <div className="stat-ci">
      <div className="stat-ci-track">
        <span className="stat-ci-zero" style={{ left: `${zero}%` }} />
        <span
          className="stat-ci-range"
          style={{ left: `${left}%`, width: `${Math.max(0, right - left)}%` }}
        />
        <span className="stat-ci-point" style={{ left: `${point}%` }} />
      </div>
      <small>[{number(low)}, {number(high)}]</small>
    </div>
  );
}

export function CorrelationSection({ analysis }) {
  const correlations = analysis?.correlations || [];

  return (
    <section className="stat-panel">
      <SectionHeading
        icon={Activity}
        eyebrow="ASSOCIATION ANALYSIS"
        title="Correlation Matrix"
        description="Pearson measures linear association. Spearman measures rank association. Select a cell to inspect the pair."
      />

      <Heatmap analysis={analysis} />
      <div className="stat-table-wrap">
        <table className="stat-table">
          <thead>
            <tr>
              <th>Variables</th>
              <th>Pearson r</th>
              <th>Spearman ρ</th>
              <th>Pearson {number(analysis.confidence_level * 100, 0)}% CI</th>
              <th>Pearson p</th>
              <th>Spearman p</th>
              <th>Pearson FDR</th>
              <th>Spearman FDR</th>
            </tr>
          </thead>
          <tbody>
            {correlations.map((item, index) => (
              <tr key={`${item.variable_1}-${item.variable_2}-${index}`}>
                <td>
                  <strong>{item.variable_1}</strong>
                  <span className="stat-variable-join">vs</span>
                  <strong>{item.variable_2}</strong>
                </td>
                <td>{number(item.pearson)}</td>
                <td>{number(item.spearman)}</td>
                <td>
                  <ConfidenceInterval
                    interval={item.pearson_ci}
                    coefficient={item.pearson}
                  />
                </td>
                <td>{pValue(item.pearson_p_value)}</td>
                <td>{pValue(item.spearman_p_value)}</td>
                <td>
                  <span className="stat-pvalue">
                    {pValue(item.pearson_fdr_p_value)}
                  </span>
                </td>
                <td>
                  <span className="stat-pvalue">
                    {pValue(item.spearman_fdr_p_value)}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {correlations.length === 0 && (
          <p className="stat-empty">No correlation results available.</p>
        )}
      </div>

      <div className="stat-info-strip">
        <span>Confidence level: {number(analysis?.confidence_level * 100, 0)}%</span>
        <span>Variable pairs: {analysis?.total_pairs ?? correlations.length}</span>
        <span>Pairwise complete observations</span>
      </div>
    </section>
  );
}

export function GroupComparisonSection({ analysis }) {
  const comparisons = analysis?.comparisons || [];
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [postHocMethod, setPostHocMethod] = useState("welch");

  const selected = comparisons[selectedIndex];
  const result = selected?.analysis || {};
  const tests = result.tests || {};
  const groups = result.groups || [];
  const postHoc = result.post_hoc || [];

  const alpha = Number((1 - analysis.confidence_level).toFixed(2));
  const effects = Object.entries(result.effect_sizes || {});
  const testRows = [
    ["Welch t-test", tests.welch_t_test],
    ["Mann–Whitney U", tests.mann_whitney_u],
    ["One-way ANOVA", tests.one_way_anova],
    ["Kruskal–Wallis", tests.kruskal_wallis],
    ["Levene variance test", tests.levene_variance_test],
  ].filter(([, test]) => test);

  return (
    <section className="stat-panel">
      <SectionHeading
        icon={BarChart3}
        eyebrow="INFERENTIAL STATISTICS"
        title="Group Comparisons"
        description="Compare numeric measurements across diagnoses, departments and demographic groups."
      />

      <div className="stat-comparison-controls">
        <label htmlFor="stat-comparison-select">Select comparison</label>
        <div className="stat-select-wrap">
          <select
            id="stat-comparison-select"
            value={selectedIndex}
            onChange={(event) => setSelectedIndex(Number(event.target.value))}
          >
            {comparisons.map((item, index) => (
              <option value={index} key={`${item.group_variable}-${item.numeric_variable}-${index}`}>
                {item.group_variable} — {item.numeric_variable}
              </option>
            ))}
          </select>
          <ChevronDown size={16} />
        </div>
      </div>

      {selected ? (
        <>
          <div className="stat-comparison-meta">
            <span>Grouping: <strong>{selected.group_variable}</strong></span>
            <span>Measurement: <strong>{selected.numeric_variable}</strong></span>
            <span>Groups: <strong>{selected.number_of_groups}</strong></span>
            <span>Status: <strong>{selected.status}</strong></span>
            <span>Threshold <strong>α = {alpha}</strong></span>
          </div>

          {selected.message && <p role="status">{selected.message}</p>}
          <GroupPlot key={selectedIndex} groups={groups} measurement={selected.numeric_variable} />
          {testRows.length > 0 && <h3 className="stat-subheading">Statistical test results</h3>}
          <div className="stat-test-grid">
            {testRows.map(([label, test]) => (
              <div className="stat-test-card" key={label}>
                <span>{label}</span>
                <strong>{number(test?.statistic, 4)}</strong>
                <div className="stat-test-bottom">
                  <span>Raw p: {pValue(test?.p_value)}</span>
                  <span>FDR: {pValue(test?.fdr_p_value)}</span>
                </div>
                <span className={`stat-status ${test.fdr_p_value != null && test.fdr_p_value < alpha ? "is-significant" : ""}`}>
                  {significance(test?.fdr_p_value, alpha)} after FDR
                </span>
              </div>
            ))}
          </div>

          <div className="plot-summary">
            {effects.map(([key, value]) => <span key={key}>{key.replaceAll("_", " ")} <b>{number(value,4)}</b></span>)}
            {result.mean_difference_ci && <span>{result.comparison_order} <b>{number(result.mean_difference)}</b>
              {" · "}{Math.round(analysis.confidence_level * 100)}% CI [{result.mean_difference_ci.map(n => number(n)).join(", ")}]</span>}
          </div>
          {groups.length > 0 && <>
          <h3 className="stat-subheading">Group-level descriptive statistics</h3>
          <div className="stat-table-wrap">
            <table className="stat-table">
              <thead>
                <tr>
                  <th>Group</th>
                  <th>Sample size</th>
                  <th>Mean</th>
                  <th>Median</th>
                  <th>Standard deviation</th>
                </tr>
              </thead>
              <tbody>
                {groups.map((group, index) => (
                  <tr key={`${group.name}-${index}`}>
                    <td><strong>{group.name}</strong></td>
                    <td>{group.sample_size}</td>
                    <td>{number(group.mean, 2)}</td>
                    <td>{number(group.median, 2)}</td>
                    <td>{number(group.standard_deviation, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          </>}
          {postHoc.length > 0 && (
            <>
              <div className="stat-posthoc-heading">
                <div>
                  <h3 className="stat-subheading">Pairwise post-hoc analysis</h3>
                  <p>{result.post_hoc_method || "Pairwise comparisons with Holm correction"}</p>
                </div>
                <div className="stat-method-toggle">
                  <button
                    className={postHocMethod === "welch" ? "active" : ""}
                    onClick={() => setPostHocMethod("welch")}
                  >
                    Welch
                  </button>
                  <button
                    className={postHocMethod === "mann" ? "active" : ""}
                    onClick={() => setPostHocMethod("mann")}
                  >
                    Mann–Whitney
                  </button>
                </div>
              </div>

              <div className="stat-table-wrap">
                <table className="stat-table">
                  <thead>
                    <tr>
                      <th>Group 1</th>
                      <th>Group 2</th>
                      <th>Mean difference</th>
                      <th>Raw p-value</th>
                      <th>Holm-adjusted p</th>
                      <th>Interpretation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {postHoc.map((pair, index) => {
                      const raw = postHocMethod === "welch"
                        ? pair.welch_t_p_value
                        : pair.mann_whitney_p_value;
                      const adjusted = postHocMethod === "welch"
                        ? pair.welch_t_holm_p_value
                        : pair.mann_whitney_holm_p_value;

                      return (
                        <tr key={`${pair.group_1}-${pair.group_2}-${index}`}>
                          <td>{pair.group_1}</td>
                          <td>{pair.group_2}</td>
                          <td>{number(pair.mean_difference, 3)}</td>
                          <td>{pValue(raw)}</td>
                          <td>{pValue(adjusted)}</td>
                          <td>
                            <span className={`stat-status ${adjusted != null && adjusted < alpha ? "is-significant" : ""}`}>
                              {significance(adjusted, alpha)}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </>
      ) : (
        <p className="stat-empty">No group comparison results are available.</p>
      )}
    </section>
  );
}

export default function StatisticalResearch() {
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadStatistics = async () => {
    setLoading(true);
    setError("");

    try {
      const response = await apiFetch(API);
      const json = await response.json();

      if (!response.ok || json.status !== "success") {
        throw new Error(json.error || "Unable to load statistical analysis.");
      }

      setPayload(json);
    } catch (err) {
      setError(err.message || "An unexpected error occurred.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const id = setTimeout(loadStatistics, 0);
    return () => clearTimeout(id);
  }, []);

  const data = payload?.data;
  const correlationCount = data?.correlation_analysis?.total_pairs ?? 0;
  const comparisonCount = data?.group_comparisons?.comparisons_performed ?? 0;
  const postHocCount = useMemo(
    () => (data?.group_comparisons?.comparisons || [])
      .reduce((total, item) => total + (item.analysis?.post_hoc?.length || 0), 0),
    [data]
  );

  if (loading) {
    return (
      <div className="stat-loading">
        <RefreshCw className="stat-spin" size={24} />
        <p>Running statistical research analysis...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="stat-error">
        <AlertCircle size={24} />
        <h2>Statistical analysis unavailable</h2>
        <p>{error}</p>
        <button onClick={loadStatistics}>Retry analysis</button>
      </div>
    );
  }

  return (
    <main className="stat-page">
      <header className="stat-page-header">
        <div>
          <span className="stat-eyebrow">HEALTHANALYTICS / RESEARCH ENGINE</span>
          <h1>Statistical Research</h1>
          <p>Explore associations, group differences and inferential statistics.</p>
        </div>
        <StatisticalExportActions />
        <button className="stat-refresh" onClick={loadStatistics}>
          <RefreshCw size={15} /> Refresh analysis
        </button>
      </header>

      <div className="stat-dataset-banner">
        <div>
          <span>ACTIVE DATASET</span>
          <strong>{payload?.dataset_name || "Unknown dataset"}</strong>
          <small>{payload?.source || "Active dataset"}</small>
        </div>
        <div className="stat-dataset-status">
          <CheckCircle2 size={17} />
          Analysis completed
        </div>
      </div>

      <div className="stat-metric-grid">
        <Metric label="Records analysed" value={(data?.dataset_records || 0).toLocaleString()} detail="Active dataset" />
        <Metric label="Correlation pairs" value={correlationCount} detail="Pearson + Spearman" />
        <Metric label="Group comparisons" value={comparisonCount} detail="Inferential test sets" />
        <Metric label="Post-hoc comparisons" value={postHocCount} detail="Pairwise comparisons" />
      </div>

      <DistributionChart data={data.distributions} />
      <CorrelationSection analysis={data.correlation_analysis} />
      <GroupComparisonSection analysis={data?.group_comparisons} />

      <section className="stat-methodology">
        <SectionHeading
          icon={Microscope}
          eyebrow="METHODS & INTERPRETATION"
          title="Statistical methodology"
          description="Methods used by the current research engine."
        />
        <div className="stat-method-grid">
          {(data?.correlation_analysis?.method_notes || []).map((note, index) => (
            <p key={`correlation-${index}`}>{note}</p>
          ))}
          {(data?.group_comparisons?.method_notes || []).map((note, index) => (
            <p key={`group-${index}`}>{note}</p>
          ))}
        </div>
        <div className="stat-disclaimer">
          <BrainCircuit size={18} />
          <p>
            {data?.disclaimer || "Exploratory statistical analysis only. Results do not establish causation or clinical significance."}
            {" "}Interpret findings in the context of dataset quality, study design and statistical assumptions.
          </p>
        </div>
      </section>
    </main>
  );
}
