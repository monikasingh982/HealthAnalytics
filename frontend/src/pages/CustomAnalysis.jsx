import { apiFetch } from "../http";
import CustomAnalysisExports from "./CustomAnalysisExports";
import { CorrelationSection, GroupComparisonSection } from "./StatisticalResearch";
import { DistributionChart } from "./StatisticalPlots";
import { readConfiguration } from "./configuration";
import { useEffect, useState, useRef } from "react";
import {
  FolderOpen,
  AlertCircle,
  BarChart3,
  CheckCircle2,
  FlaskConical,
  Play,
  RefreshCw,
  SlidersHorizontal,
} from "lucide-react";
import "./CustomAnalysis.css";


export default function CustomAnalysis() {
  const picker = useRef(null);
  const [save,setSave] = useState(false);
  const [notice, setNotice] = useState("");
  const [variables, setVariables] = useState(null);
  const [numeric, setNumeric] = useState([]);
  const [groups, setGroups] = useState([]);
  const [confidence, setConfidence] = useState("0.95");
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [initialLoading, setInitialLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadVariables() {
    setInitialLoading(true);
    setError("");

    try {
      const response = await apiFetch(
        "/api/analytics/custom-statistics/variables"
      );
      const payload = await response.json();

      if (!response.ok || payload.status !== "success") {
        throw new Error(payload.error || "Unable to load variables.");
      }

      setVariables(payload);
    } catch (err) {
      setError(err.message);
    } finally {
      setInitialLoading(false);
    }
  }

  useEffect(() => {
    const id = setTimeout(loadVariables, 0);
    return () => clearTimeout(id);
  }, []);

  function select(numerical, grouping, level, message = "") {
    setNumeric(numerical);
    setGroups(grouping);
    setConfidence(level);
    setResults(null);
    setError("");
    setNotice(message);
  }

  async function importSettings(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    event.target.value = "";
    setNotice("");
    try {
      if (file.size > 65536) throw new Error("Choose a configuration file smaller than 64 KB.");
      const config = readConfiguration(await file.text(), variables);
      select(config.numeric, config.groups, config.confidence,
        "Settings loaded for " + variables.dataset_name + ". Review the selections and run the analysis.");
    } catch (err) {
      setError(err instanceof SyntaxError ? "The selected file is not valid JSON." : err.message);
    }
  }

  function toggleVariable(value, selected, setter) {
    setter(selected.includes(value) ? selected.filter(item => item !== value) : [...selected, value]);
    setResults(null);
    setNotice("");
    setError("");
  }

  async function runAnalysis() {
    if (numeric.length === 0) {
      setError("Select at least one numerical variable.");
      return;
    }

    setLoading(true);
    setNotice("");
    setError("");
    setResults(null);

    try {
      const response = await apiFetch("/api/analytics/custom-statistics", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          version: variables.version,
          save,
          numeric_variables: numeric,
          group_variables: groups,
          confidence: Number(confidence),
        }),
      });

      const payload = await response.json();

      if (!response.ok || payload.status !== "success") {
        throw new Error(payload.error || "Analysis failed.");
      }

      setResults(payload);
      if(save)setNotice("Saved to project history.");
    } catch (err) {
      setError(err.message || "Unable to complete analysis.");
    } finally {
      setLoading(false);
    }
  }

  const correlations =
    results?.correlation_analysis?.correlations ?? [];

  const comparisons =
    results?.group_comparisons?.comparisons ?? [];

  if (initialLoading) {
    return (
      <main className="ca-page">
        <div className="ca-state">
          <RefreshCw className="ca-spin" size={24} />
          Loading dataset variables...
        </div>
      </main>
    );
  }

  return (
    <main className="ca-page">
      <header className="ca-header">
        <div>
          <div className="ca-eyebrow">
            <FlaskConical size={15} />
            RESEARCH WORKSPACE
          </div>
          <h1>Custom Statistical Analysis</h1>
          <p>
            Configure your variables and run statistical analyses on
            the active dataset.
          </p>
        </div>
        <div className="ca-dataset">
          <span>ACTIVE DATASET</span>
          <strong>{variables?.dataset_name || "Active dataset"}</strong>
          <small>
            {(variables?.records || 0).toLocaleString()} records
          </small>
        </div>
      </header>

      {error && (
        <div className="ca-error" role="alert">
          <AlertCircle size={18} />
          {error}
          {!variables && <button onClick={loadVariables}>Retry</button>}
        </div>
      )}

      {notice && <p className="ca-notice" role="status">{notice}</p>}
      {variables && <fieldset className="ca-config" disabled={loading}>
        <div className="ca-section-heading">
          <div>
            <SlidersHorizontal size={19} />
            <h2>Analysis Configuration</h2>
          </div>
          <div className="ca-tools">
            <button type="button" onClick={() => picker.current.click()}><FolderOpen size={15}/> Import JSON</button>
            <input type="file" hidden ref={picker} accept=".json,application/json" onChange={importSettings}/>
            <button type="button" onClick={() => select(variables.numeric_variables, variables.categorical_variables, confidence)}>Select all</button>
            <button type="button" onClick={() => select([], [], "0.95")}>Reset</button>
          </div>
        </div>

        <div className="ca-selection-grid">
          <div role="group" aria-label="Numerical variables" className="ca-selection-card">
            <div className="ca-selection-title">
              <div>
                <h3>Numerical Variables</h3>
                <p>Variables used for correlation and group analysis.</p>
              </div>
              <span>{numeric.length} selected</span>
            </div>

            <div className="ca-variable-list">
              {(variables?.numeric_variables || []).map((item) => (
                <label className="ca-variable" key={item}>
                  <input
                    type="checkbox"
                    checked={numeric.includes(item)}
                    onChange={() =>
                      toggleVariable(item, numeric, setNumeric)
                    }
                  />
                  <span>{item.replaceAll("_", " ")}</span>
                </label>
              ))}
            </div>
          </div>

          <div role="group" aria-label="Grouping variables" className="ca-selection-card">
            <div className="ca-selection-title">
              <div>
                <h3>Grouping Variables</h3>
                <p>Compare numerical measurements between groups.</p>
              </div>
              <span>{groups.length} selected</span>
            </div>

            <div className="ca-variable-list">
              {(variables?.categorical_variables || []).map((item) => (
                <label className="ca-variable" key={item}>
                  <input
                    type="checkbox"
                    checked={groups.includes(item)}
                    onChange={() =>
                      toggleVariable(item, groups, setGroups)
                    }
                  />
                  <span>{item.replaceAll("_", " ")}</span>
                </label>
              ))}
            </div>
          </div>
        </div>

        {variables.project&&<label className="ca-hint"><input type="checkbox" checked={save} onChange={e=>setSave(e.target.checked)}/> Save results and settings to project history</label>}
        <div className="ca-settings">
          <div>
            <label htmlFor="ca-confidence">Confidence Level</label>
            <select
              id="ca-confidence"
              value={confidence}
              onChange={(event) => {
                setConfidence(event.target.value);
                setResults(null);
              }}
            >
              <option value="0.90">90%</option>
              <option value="0.95">95%</option>
              <option value="0.99">99%</option>
            </select>
          </div>

          <button
            className="ca-run"
            onClick={runAnalysis}
            disabled={loading || numeric.length === 0}
          >
            {loading ? (
              <RefreshCw size={17} className="ca-spin" />
            ) : (
              <Play size={17} />
            )}
            {loading ? "Running analysis..." : "Run Analysis"}
          </button>
        </div>
        <p className="ca-hint">
          {groups.some(name => numeric.includes(name))
            ? "A binary variable can serve both roles. Comparisons with itself are skipped."
            : "Select one measurement for a distribution or at least two for correlations. Grouping is optional."}
        </p>
      </fieldset>}

      {results && (
        <section className="ca-results">
          <div className="ca-results-heading">
            <div>
              <div className="ca-eyebrow">
                <CheckCircle2 size={15} />
                ANALYSIS COMPLETED
              </div>
              <h2>Analysis Results</h2>
              <p>
                {results.records_analysed?.toLocaleString()} records
                analysed · {results.confidence_level * 100}% confidence
              </p>
            </div>
            <BarChart3 size={28} />
          </div>

          <CustomAnalysisExports
            configuration={{
              version: variables.version,
              numeric_variables: results.selected_numeric_variables,
              group_variables: results.selected_group_variables,
              confidence: results.confidence_level,
              }}
          />

          <div className="ca-result-metrics">
            <div>
              <span>NUMERICAL VARIABLES</span>
              <strong>{results.selected_numeric_variables.length}</strong>
            </div>
            <div>
              <span>GROUPING VARIABLES</span>
              <strong>{results.selected_group_variables.length}</strong>
            </div>
            <div>
              <span>CORRELATION PAIRS</span>
              <strong>{correlations.length}</strong>
            </div>
            <div>
              <span>GROUP COMPARISONS</span>
              <strong>{comparisons.length}</strong>
            </div>
          </div>

          <DistributionChart data={results.distributions} />
          {correlations.length > 0 && <CorrelationSection analysis={results.correlation_analysis} />}
          {comparisons.length > 0 && <GroupComparisonSection analysis={results.group_comparisons} />}
          {(correlations.length > 0 || comparisons.length > 0) && <p className="ca-hint">
            FDR values use Benjamini–Hochberg adjustment within each test family.
            Pairwise tests use Holm adjustment within each comparison.
          </p>}
          <div className="ca-disclaimer">
            <AlertCircle size={17} />
            {results.disclaimer}
          </div>
        </section>
      )}
    </main>
  );
}
