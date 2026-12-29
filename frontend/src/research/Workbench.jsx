import { useState, useEffect, useCallback, useRef } from "react";
import { Database, FlaskConical } from "lucide-react";
import { request, format } from "./api";
import { Panel, Select, Export, Table, Result } from "./Controls";
import { Projects, Importer, Quality, Explorer } from "./Workspace";
import { Lab } from "./Lab";
import "./Workbench.css";

function Reports({ ctx }) {
  const s = ctx.schema;
  const [topic, setTopic] = useState("Quality");
  const topics = s.healthcare
    ? ["Quality", "Hospital", "Demographics", "Diseases", "Outcomes", "Research", "Statistics"]
    : ["Quality"];
  return (
    <Panel tag="Research reports" title="Generate and archive">
      <Select title="Report contents" items={topics} value={topic} set={setTopic} />
      <Export body={{ topic, version: s.version }} ctx={ctx} />
      <p>
        For analysis-specific results and figures, export a completed run in{" "}
        <a href="#/models">Advanced Modelling</a> or <a href="#/workflows">Workflow Builder</a>. Retrieve
        archived files from <a href="#/projects">Projects</a>.
      </p>
    </Panel>
  );
}
function Guide({ ctx }) {
  return (
    <>
      <Panel tag={"Release " + ctx.schema.software} title="Explore in five minutes">
        <ol>
          <li>
            Open <a href="#/custom-analysis">Custom Analysis</a> with the hospital demo. Select age, length of
            stay, treatment cost and readmitted. Group by gender, diagnosis, department, admission type,
            readmitted and outcome. Choose 95% confidence. The shared binary field is skipped when paired with
            itself.
          </li>
          <li>
            In <a href="#/studio">Visualization Studio</a>, select Horizontal bar and Department, then choose
            Treatment cost for the mean. Switch to the accessible palette and download an SVG.
          </li>
          <li>
            In <a href="#/models">Advanced Modelling</a>, switch to the simulated follow-up study. Choose Time
            to event and Kaplan-Meier. Compare group curves with Log-rank. Duration ends at the event or
            censoring.
          </li>
          <li>
            Open <a href="#/workflows">Workflow Builder</a>. Add an age condition, review each stage, then run
            and export both the report and JSON. Save the settings to reproduce it.
          </li>
        </ol>
      </Panel>
      <div className="ra-split">
        <Panel tag="Researchers" title="Design a reproducible study">
          <p>
            Keep the original data and define inclusion criteria before testing. Use paired tests for matched
            rows. Welch tests allow unequal variances. Review distributions and uncertainty alongside p-values.
          </p>
          <p>
            Choose a family of hypotheses before correcting for multiple comparisons. Holm targets family-wise
            error. Benjamini–Hochberg targets the expected proportion of false discoveries under its
            assumptions.
          </p>
          <a href="#/assistant">Explore method suggestions ↗</a>
        </Panel>
        <Panel tag="Institutions" title="Work in an authorized project">
          <p>
            Create a project, assign collaborator roles, map the dataset and preview changes before approving a
            new version. Use audit history to review changes. Keep uploads free of identifiable health data.
          </p>
          <p>
            Only the full hospital schema enables predefined dashboards. Use supplied population denominators
            for rates. Patient records alone describe a sample of encounters.
          </p>
          <a href="#/projects">Open Projects ↗</a>
        </Panel>
      </div>
      <Panel tag="Methods and limitations" title="Read the evidence">
        <p>
          Methods use complete observations for the selected variables. Inspect missing values and repeat with
          alternative defensible cohorts. A held-out score is an internal evaluation. Verify the timing of
          features, repeated subjects and subgroup errors independently.
        </p>
        <p>
          Interpret regression coefficients on the stated scale. Survival models need a defined time origin,
          event coding and independent censoring. Check proportional hazards for Cox. Associations cannot
          establish causal effects.
        </p>
        <p>
          The assistant matches English questions to predefined templates on this server. It can choose
          unsuitable variables. Review every proposed analysis. This software is for research and demonstration
          only.
        </p>
        <details>
          <summary>Available methods</summary>
          <Result data={ctx.schema.methods} />
        </details>
      </Panel>
    </>
  );
}

export default function Workbench({ page }) {
  const [workspace, setWorkspace] = useState();
  const [schema, setSchema] = useState();
  const [source, setSource] = useState("active");
  const [notice, setNotice] = useState(null);
  const [busy, setBusy] = useState(false);
  const working = useRef(false);
  const refresh = useCallback(async () => setWorkspace(await request("workspace")), []);
  const run = useCallback(async (fn, done) => {
    if (working.current) return;
    working.current = true;
    setBusy(true);
    setNotice(null);
    try {
      await fn();
      if (done) setNotice({ message: done });
    } catch (e) {
      setNotice({ message: e.message, error: true });
    } finally {
      working.current = false;
      setBusy(false);
    }
  }, []);
  useEffect(() => {
    const ctrl = new AbortController();
    Promise.all([
      request("workspace", undefined, "GET", false, ctrl.signal),
      request("schema?source=" + source, undefined, "GET", false, ctrl.signal),
    ])
      .then(([w, s]) => {
        setWorkspace(w);
        setSchema(s);
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) setNotice({ message: e.message, error: true });
      });
    return () => ctrl.abort();
  }, [source]);
  const ctx = { schema, workspace, source, run, refresh };
  const lab = ["models", "studio", "assistant", "workflows", "population"].includes(page);
  return (
    <div className="ra" aria-busy={busy}>
      {notice && (
        <div className="ra-notice" role={notice.error ? "alert" : "status"}>
          {notice.message}
          <button onClick={() => setNotice(null)}>Dismiss</button>
        </div>
      )}
      {busy && (
        <div className="ra-busy" role="status">
          Working…
        </div>
      )}
      {schema && workspace ? (
        <div className="ra-body" key={source}>
          {page !== "projects" && page !== "guide" && (
            <div className="ra-source">
              <div>
                <Database size={18} />
                <div>
                  <strong>{schema.name}</strong>
                  <small>
                    {format(schema.records)} rows · {schema.fields.length} fields ·{" "}
                    {schema.version.slice(0, 12)}
                  </small>
                </div>
              </div>
              {lab && (
                <button
                  disabled={busy}
                  onClick={() => {
                    setSchema(null);
                    setNotice(null);
                    setSource(source === "study" ? "active" : "study");
                  }}
                >
                  <FlaskConical size={15} />
                  {source === "study" ? "Use active dataset" : "Try follow-up study"}
                </button>
              )}
            </div>
          )}
          {page === "projects" ? (
            <Projects ctx={ctx} />
          ) : page === "data" ? (
            <Importer ctx={ctx} />
          ) : page === "quality" ? (
            <Quality ctx={ctx} />
          ) : page === "explorer" ? (
            <Explorer ctx={ctx} />
          ) : page === "reports" ? (
            <Reports ctx={ctx} />
          ) : page === "guide" ? (
            <Guide ctx={ctx} />
          ) : lab ? (
            <Lab page={page} ctx={ctx} />
          ) : (
            <Panel tag="Flexible dataset" title="Explore the active version">
              <p>
                Hospital dashboards require all 12 mapped roles and approved normalization. This dataset
                supports the tools below.
              </p>
              <div className="ra-row">
                <a href="#/explorer">Explore rows ↗</a>
                <a href="#/models">Advanced Modelling ↗</a>
                <a href="#/population">Population measures ↗</a>
                <a href="#/studio">Create figure ↗</a>
                <a href="#/data">Import and map ↗</a>
              </div>
              <Table
                rows={schema.fields}
                columns={["name", "kind", "distinct", "missing", "mean", "median", "sd"]}
              />
            </Panel>
          )}
        </div>
      ) : notice ? (
        <button onClick={() => window.location.reload()}>Reload workspace</button>
      ) : (
        <p>Reading dataset…</p>
      )}
    </div>
  );
}
