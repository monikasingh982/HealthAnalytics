import { useState, useEffect, useRef } from "react";
import { ArrowDown, ArrowUp, GripVertical, X } from "lucide-react";
import { request, download, format, jsonFile } from "./api";
import { Cohort, Changes, Check, Export, Input, Multi, Panel, Presets, Result, Select } from "./Controls";

function columns(s) {
  const safe = s.fields.filter((f) => !f.sensitive);
  const nums = safe.filter((f) => f.kind === "numeric").map((f) => f.name);
  const groups = safe.filter((f) => f.distinct > 1 && f.distinct <= 30).map((f) => f.name);
  const flag = safe.find((f) => f.values?.join() === "0,1")?.name;
  const binary = safe.filter((f) => f.distinct === 2).map((f) => f.name);
  return { nums, groups, binary, flag, all: safe.map((f) => f.name) };
}
function initial(s, method = "Summary") {
  const { nums, groups, binary, flag } = columns(s);
  const family = Object.keys(s.methods).find((key) => s.methods[key].includes(method));
  const time = family === "Time to event";
  const paired = family === "Paired observations";
  const multi = family === "Multivariate";
  const predict = family === "Held-out prediction";
  const assoc = ["Pearson", "Spearman", "Kendall"].includes(method);
  const target = time
    ? nums.includes("duration")
      ? "duration"
      : ""
    : paired && nums.includes("baseline")
      ? "baseline"
      : ["Logistic", "Binary classification", "Risk and odds", "Fisher exact", "Chi-square"].includes(method)
        ? nums.includes("readmitted")
          ? "readmitted"
          : flag || binary[0]
        : ["Negative binomial", "Poisson"].includes(method) && nums.includes("visits")
          ? "visits"
          : (predict || family === "Regression") && nums.includes("length_of_stay")
            ? "length_of_stay"
            : nums[0];
  const needsGroup =
    ["Independent groups", "Categorical", "Cohort design"].includes(family) ||
    ["Log-rank", "Kaplan-Meier"].includes(method) ||
    predict;
  const group = needsGroup
    ? (["ANOVA", "Welch ANOVA", "Kruskal-Wallis", "Dunn", "Tukey", "Chi-square"].includes(method)
        ? groups.find((c) => c !== target && !binary.includes(c))
        : null) ||
      binary.find((c) => c !== target && c !== "event") ||
      groups.find((c) => c !== target) ||
      ""
    : "";
  const candidates = nums.filter((c) => c !== target && c !== group && c !== "event");
  const predictors = multi
    ? nums.slice(0, 4)
    : paired && nums.includes("followup")
      ? ["followup"]
      : paired || assoc
        ? candidates.slice(0, 1)
        : predict || ["Regression", "Cohort design"].includes(family) || method === "Cox"
          ? candidates.filter((c) => c !== "readmitted" && c !== "treatment_cost").slice(0, 3)
          : [];
  return {
    method,
    target: multi ? "" : target || "",
    group,
    event: time && nums.includes("event") ? "event" : "",
    predictors,
    confidence: 0.95,
    seed: 42,
    clusters: 3,
    power: 0.8,
    effect: 0.5,
    adjust: "holm",
  };
}
function initialFigure(s, kind = "Horizontal bar") {
  const { nums, groups, all, flag } = columns(s);
  if (!groups.length && kind === "Horizontal bar") kind = "Histogram";
  const xcat = groups.includes("department") ? "department" : groups[0];
  const category = ["Horizontal bar", "Donut", "Stacked bar", "Sankey"].includes(kind);
  const x = category
    ? xcat
    : kind === "Coordinate map"
      ? "longitude"
      : kind === "Kaplan-Meier"
        ? "duration"
        : kind === "Line"
          ? all.includes("admission_date")
            ? "admission_date"
            : groups[0]
          : ["ROC", "Precision-recall"].includes(kind)
            ? flag
            : nums[0];
  const y =
    kind === "Coordinate map"
      ? "latitude"
      : kind === "Kaplan-Meier"
        ? "event"
        : kind === "Sankey"
          ? groups.find((n) => n !== x)
          : ["Scatter", "Regression"].includes(kind)
            ? nums[1]
            : "";
  const group = ["Forest", "Stacked bar"].includes(kind) ? groups.find((n) => n !== x) : "";
  const features = ["ROC", "Precision-recall"].includes(kind)
    ? nums.filter((n) => n !== x).slice(0, 3)
    : ["PCA", "Correlation heatmap", "Clustered heatmap"].includes(kind)
      ? nums.slice(0, 5)
      : [];
  return {
    kind,
    x: x || "",
    y: y || "",
    group: group || "",
    features,
    palette: "Marigold",
    confidence: 0.95,
    seed: 42,
    width: 10,
    height: 6,
    dark: true,
    ci: true,
    labels: true,
    legend: true,
  };
}
function Confidence({ value, set }) {
  return (
    <label>
      Confidence
      <select value={value} onChange={(e) => set(Number(e.target.value))}>
        {[0.9, 0.95, 0.99].map((v) => (
          <option key={v} value={v}>
            {v * 100}%
          </option>
        ))}
      </select>
    </label>
  );
}
function Method({ s, value: a, set }) {
  const { nums, groups, all } = columns(s);
  const method = a.method;
  const family = Object.keys(s.methods).find((k) => s.methods[k].includes(method));
  const change = (key) => (v) => set({ ...a, [key]: v });
  const time = family === "Time to event";
  const pair = ["Pearson", "Spearman", "Kendall", "Paired t", "Wilcoxon"].includes(method);
  const multi = family === "Multivariate";
  const prediction = family === "Held-out prediction";
  const useGroup =
    ["Independent groups", "Categorical", "Cohort design"].includes(family) ||
    prediction ||
    (time && method !== "Cox");
  const covars =
    multi || prediction || family === "Regression" || ["Matched comparison", "Cox"].includes(method);
  return (
    <>
      <div className="ra-grid">
        <Select
          title="Method family"
          items={Object.keys(s.methods)}
          value={family}
          set={(v) => set(initial(s, s.methods[v][0]))}
        />
        <Select title="Method" items={s.methods[family] || []} value={method} set={(v) => set(initial(s, v))} />
        {!multi && family !== "Study planning" && (
          <Select
            title={time ? "Follow-up duration" : pair ? "First measurement" : "Outcome or measurement"}
            items={family === "Categorical" ? all : nums}
            value={a.target}
            set={(v) => set({ ...a, target: v, predictors: a.predictors.filter((n) => n !== v) })}
          />
        )}
        {time && (
          <Select title="Event · 1 observed, 0 censored" items={nums} value={a.event} set={change("event")} />
        )}
        {pair && (
          <Select
            title="Second measurement"
            items={nums.filter((n) => n !== a.target)}
            value={a.predictors[0]}
            set={(v) => change("predictors")([v])}
          />
        )}
        {useGroup && (
          <Select
            title={prediction ? "Subgroup error check" : "Group or exposure"}
            items={groups.filter((n) => n !== a.target)}
            value={a.group}
            set={change("group")}
            optional={prediction || method === "Kaplan-Meier"}
          />
        )}
        {method === "Dunn" && (
          <Select
            title="Correction"
            items={["holm", "bonferroni", "fdr_bh"]}
            value={a.adjust}
            set={change("adjust")}
          />
        )}
        {["Hierarchical", "K-means"].includes(method) && (
          <Input title="Clusters" type="number" min="2" max="10" value={a.clusters} set={change("clusters")} />
        )}
        {family === "Study planning" && (
          <>
            <Input
              type="number"
              title="Standardized difference"
              step=".05"
              value={a.effect}
              set={change("effect")}
            />
            <Input type="number" title="Power" step=".01" value={a.power} set={change("power")} />
          </>
        )}
        <Confidence value={a.confidence} set={change("confidence")} />
        <Input title="Random seed" value={a.seed} type="number" min="0" set={change("seed")} />
      </div>
      {covars && (
        <Multi
          title={multi ? "Features" : "Numeric predictors"}
          items={nums.filter((n) => multi || (n !== a.target && n !== a.event))}
          value={a.predictors}
          set={change("predictors")}
        />
      )}
      {["Regression", "Distribution and association", "Independent groups", "Categorical"].includes(family) && (
        <details>
          <summary>Stratified analysis</summary>
          <Select
            title="Also run separately within each level"
            optional
            items={groups.filter((n) => n !== a.target && n !== a.group && !a.predictors.includes(n))}
            value={a.stratify}
            set={change("stratify")}
          />
          <p>
            Use 2–8 strata. Compare alternative cohort definitions in a workflow batch for sensitivity analysis.
          </p>
        </details>
      )}
      {time && !nums.includes("duration") && (
        <p>
          Use a true duration and event indicator. To try an example, switch to the simulated follow-up study
          above.
        </p>
      )}
      {prediction && (
        <p>
          Use only features known before the outcome. Verify one observation per subject. Evaluation uses a
          seeded 75/25 split and a training-only scaler. Small subgroup results may be omitted.
        </p>
      )}
    </>
  );
}
function Chart({ s, value: f, set }) {
  const { all, nums, groups } = columns(s);
  const k = f.kind;
  const multi = ["PCA", "Correlation heatmap", "Clustered heatmap"].includes(k);
  const prediction = ["ROC", "Precision-recall"].includes(k);
  const group = [
    "Stacked bar",
    "Box",
    "Violin",
    "Histogram",
    "Density",
    "Scatter",
    "Regression",
    "Forest",
    "Line",
    "Kaplan-Meier",
    "Coordinate map",
  ].includes(k);
  const change = (key) => (v) => set({ ...f, [key]: v });
  return (
    <>
      <div className="ra-grid">
        <Select
          title="Chart"
          items={s.charts}
          value={k}
          set={(v) => set({ ...f, ...initialFigure(s, v), palette: f.palette, dark: f.dark })}
        />
        {!multi && (
          <Select
            title={prediction ? "Binary target" : k === "Kaplan-Meier" ? "Follow-up duration" : "X field"}
            value={f.x}
            items={all}
            set={change("x")}
          />
        )}
        {[
          "Horizontal bar",
          "Line",
          "Scatter",
          "Regression",
          "Coordinate map",
          "Sankey",
          "Kaplan-Meier",
        ].includes(k) && (
          <Select
            title={k === "Kaplan-Meier" ? "Event indicator" : "Y field"}
            optional={["Horizontal bar", "Line"].includes(k)}
            empty="Count records"
            items={all}
            value={f.y}
            set={change("y")}
          />
        )}
        {group && (
          <Select
            title="Group"
            optional={k !== "Stacked bar"}
            value={f.group}
            items={groups}
            set={change("group")}
          />
        )}
        <Select title="Palette" items={s.palettes} value={f.palette} set={change("palette")} />
      </div>
      {(multi || prediction) && (
        <Multi
          title="Features"
          items={nums.filter((n) => multi || n !== f.x)}
          value={f.features}
          set={change("features")}
        />
      )}
      <div className="ra-row">
        {Object.entries({
          dark: "Dark canvas",
          labels: "Labels",
          legend: "Legend",
          ci: "Intervals where supported",
        }).map(([k, v]) => (
          <Check key={k} title={v} value={f[k]} set={change(k)} />
        ))}
      </div>
      <details>
        <summary>Titles, dimensions and confidence</summary>
        <div className="ra-grid">
          {["title", "xlabel", "ylabel"].map((k, i) => (
            <Input
              key={k}
              title={["Title", "X axis", "Y axis"][i]}
              maxLength={80}
              value={f[k]}
              set={change(k)}
            />
          ))}
          <Input type="number" title="Width in inches" min="5" max="14" value={f.width} set={change("width")} />
          <Input
            type="number"
            title="Height in inches"
            min="4"
            max="10"
            value={f.height}
            set={change("height")}
          />
          <Confidence value={f.confidence} set={change("confidence")} />
        </div>
      </details>
    </>
  );
}
function Preview({ config, ctx }) {
  const [url, setUrl] = useState();
  const [error, setError] = useState("");
  const [zoom, setZoom] = useState("100");
  const [fmt, setFmt] = useState("png");
  const body = JSON.stringify(config);
  useEffect(() => {
    const ctrl = new AbortController();
    let address;
    const id = setTimeout(async () => {
      setError("");
      setUrl(null);
      try {
        const blob = await request("figures/preview", JSON.parse(body), "POST", true, ctrl.signal);
        if (!ctrl.signal.aborted) {
          address = URL.createObjectURL(blob);
          setUrl(address);
        }
      } catch (e) {
        if (!ctrl.signal.aborted) setError(e.message);
      }
    }, 400);
    return () => {
      ctrl.abort();
      clearTimeout(id);
      if (address) URL.revokeObjectURL(address);
    };
  }, [body]);
  return (
    <div className="ra-preview">
      {url ? (
        <div>
          <img width={zoom + "%"} alt={config.figure.kind + " preview"} src={url} />
        </div>
      ) : (
        <p role="status">{error || "Rendering figure…"}</p>
      )}
      <div className="ra-row">
        <Input
          title={"Zoom · " + zoom + "%"}
          type="range"
          min="70"
          max="220"
          step="10"
          value={zoom}
          set={setZoom}
        />
        <Select title="File format" items={["png", "svg", "pdf", "tiff"]} value={fmt} set={setFmt} />
        <button
          disabled={!url}
          className="ra-primary"
          onClick={() =>
            ctx.run(async () =>
              download(await request("figures/" + fmt, config, "POST", true), "HealthAnalytics." + fmt),
            )
          }
        >
          Export figure
        </button>
      </div>
      <p>Raster exports use 300 DPI. SVG and PDF keep vector elements.</p>
    </div>
  );
}
function Population({ s, value: a, set }) {
  const { nums, groups } = columns(s);
  const change = (key) => (v) => set({ ...a, [key]: v });
  const mode = a.indicator;
  return (
    <>
      <div className="ra-grid">
        <Select
          title="Indicator"
          value={mode}
          items={[
            "Breakdown",
            "Admissions",
            "Capacity",
            "Forecast",
            "Event rates",
            "Longitudinal change",
            "Disease co-occurrence",
            "Incidence",
            "Prevalence",
            "Standardized rate",
          ]}
          set={change("indicator")}
        />
        {["Longitudinal change", "Disease co-occurrence"].includes(mode) && (
          <Select
            title="Subject key"
            items={s.fields.map((f) => f.name)}
            value={a.subject}
            set={change("subject")}
          />
        )}
        {mode === "Longitudinal change" && (
          <Select title="Visit date" items={s.fields.map((f) => f.name)} value={a.time} set={change("time")} />
        )}
        {["Event rates", "Longitudinal change", "Disease co-occurrence"].includes(mode) && (
          <Select
            title={
              mode === "Longitudinal change"
                ? "Measurement"
                : mode === "Event rates"
                  ? "Event field"
                  : "Diagnosis"
            }
            items={mode === "Longitudinal change" ? nums : columns(s).all}
            value={a.field}
            set={change("field")}
          />
        )}
        {mode === "Event rates" && (
          <>
            <Input title="Event value" value={a.value} placeholder="Deceased or 1" set={change("value")} />
            <Select title="Compare by" items={groups} value={a.row} set={change("row")} />
          </>
        )}
        {mode === "Admissions" && (
          <label>
            Period
            <select value={a.frequency} onChange={(e) => change("frequency")(e.target.value)}>
              <option value="D">Daily</option>
              <option value="M">Monthly</option>
              <option value="Y">Yearly</option>
            </select>
          </label>
        )}
        {mode === "Capacity" && (
          <>
            <Input title="Available beds" type="number" min="1" value={a.beds} set={change("beds")} />
            <Input title="From" type="date" value={a.start} set={change("start")} />
            <Input title="Exclusive end" type="date" value={a.end} set={change("end")} />
          </>
        )}
        {mode === "Breakdown" &&
          ["row", "column"].map((k) => (
            <Select key={k} title={k} items={groups} value={a[k]} set={change(k)} />
          ))}
        {["Incidence", "Prevalence", "Standardized rate"].includes(mode) && (
          <>
            <Select title="Cases" items={nums} value={a.cases} set={change("cases")} />
            <Select
              title="Population or person-time"
              items={nums}
              value={a.denominator}
              set={change("denominator")}
            />
            {mode === "Standardized rate" && (
              <Select title="Standard weights" items={nums} value={a.weight} set={change("weight")} />
            )}
            <Check
              title="I verified case definitions and non-overlapping denominators"
              value={a.confirmed}
              set={change("confirmed")}
            />
          </>
        )}
      </div>
      <p>
        Admissions, capacity and forecasts need admission and discharge dates. Population rates require a
        separate study with matching denominators. The synthetic hospital file contains encounter records only.
      </p>
    </>
  );
}

export function Lab({ ctx, page }) {
  const { schema: s, source, run } = ctx;
  const studio = page === "studio",
    workflow = page === "workflows",
    assistant = page === "assistant",
    pop = page === "population";
  const { groups } = columns(s);
  const [a, setA] = useState(() =>
    pop
      ? {
          indicator: s.healthcare ? "Admissions" : "Breakdown",
          row: groups[0],
          column: groups[1],
          frequency: "M",
        }
      : initial(s),
  );
  const [f, setF] = useState(() => initialFigure(s));
  const [filters, setFilters] = useState([]);
  const [steps, setSteps] = useState([]);
  const [stages, setStages] = useState(["Quality", "Cohort", "Analysis", "Figure", "Report"]);
  const [proposal, setProposal] = useState(null);
  const [question, setQuestion] = useState("Which variables are associated with longer hospital stays?");
  const [design, setDesign] = useState("independent");
  const [parametric, setParametric] = useState(true);
  const [result, setResult] = useState();
  const [save, setSave] = useState(false);
  const [pending, setPending] = useState(null);
  const [batch, setBatch] = useState([]);
  const [history, setHistory] = useState([]);
  const cancel = useRef(false);
  const base = { source, version: s.version, software: s.software, filters };
  const cfg = studio
    ? { ...base, figure: f }
    : workflow
      ? { ...base, analysis: a, stages, steps, figure: f }
      : { ...base, analysis: a, op: pop ? "population" : "science", draft: assistant };
  const kind = studio ? "figure" : workflow ? "workflow" : "analysis";
  const options = ["Quality", "Cohort", "Clean", "Analysis", "Figure", "Report"];
  function load(data) {
    if (
      !studio &&
      (!data.analysis ||
        !s.methods ||
        !Object.values(s.methods).flat().includes(data.analysis.method) ||
        !Array.isArray(data.analysis.predictors))
    )
      throw Error("Use a supported statistical method and predictor list.");
    if ((studio || workflow) && (!s.charts.includes(data.figure?.kind) || !Array.isArray(data.figure.features)))
      throw Error("Check the figure settings.");
    if (
      workflow &&
      (!Array.isArray(data.stages) ||
        data.stages.some((stage) => !options.includes(stage)) ||
        !Array.isArray(data.steps) ||
        data.steps.some((step) => !step?.column))
    )
      throw Error("Review workflow stages and transformations.");
    const fields = s.fields.map((v) => v.name);
    const analysis = data.analysis || {},
      figure = data.figure || {};
    const refs = [
      ...data.filters.map((r) => r.column),
      analysis.target,
      analysis.event,
      analysis.group,
      analysis.stratify,
      ...(analysis.predictors || []),
      figure.x,
      figure.y,
      figure.group,
      ...(figure.features || []),
    ];
    if (refs.some((v) => v && !fields.includes(v)))
      throw Error("These settings reference fields missing from the current dataset.");
    if (!studio) setA(data.analysis);
    if (workflow || studio) setF(data.figure);
    if (workflow) {
      setStages(data.stages);
      setSteps(data.steps);
    }
    setFilters(data.filters);
    setResult(null);
    setProposal(null);
  }
  const ask = () =>
    run(async () => {
      const res = await request("compute", {
        ...cfg,
        op: assistant ? "suggest" : "recommend",
        question,
        analysis: { ...a, design, parametric },
      });
      setProposal(res.results);
      setResult(null);
    });
  function move(i, j) {
    const next = stages.slice();
    next.splice(j, 0, ...next.splice(i, 1));
    setStages(next);
  }
  async function execute() {
    cancel.current = false;
    const list = [...batch, cfg];
    setHistory([]);
    try {
      for (const [index, body] of list.entries()) {
        if (cancel.current) break;
        const { id } = await request("runs", body);
        let run;
        do {
          await new Promise((resolve) => setTimeout(resolve, 500));
          run = (await request("runs/" + id, undefined, cancel.current ? "DELETE" : "GET")).run;
          setPending({ ...run, index, id });
        } while (["running", "queued"].includes(run.status));
        if (run.status === "cancelled") break;
        if (run.status !== "completed") throw Error(run.message || "The workflow failed.");
        setHistory((old) => [...old, { id, output: run.result }]);
        if (save) await request("runs/" + id, {});
      }
    } finally {
      setPending(null);
    }
  }
  const method = <Method s={s} value={a} set={setA} />;
  const chart = <Chart s={s} value={f} set={setF} />;
  const cohort = <Cohort fields={s.fields} value={filters} set={setFilters} />;
  return (
    <>
      {assistant && (
        <Panel tag="HealthAnalytics AI · Local text matching" title="Ask a research question">
          <p>
            Choose a short English question about associations, costs, groups, prediction or survival. A local
            text model matches it to a study template. Check the variables before approving a calculation.
          </p>
          <Input
            title="Question"
            value={question}
            set={(v) => {
              setQuestion(v);
              setProposal(null);
              setResult(null);
            }}
            maxLength={500}
          />
          <button onClick={ask}>Propose analysis</button>
          {proposal && (
            <>
              <p>{proposal.rationale}</p>
              <Result data={proposal.config} />
              <button
                onClick={() => {
                  setA({ ...initial(s, proposal.config.method), ...proposal.config });
                  setProposal(null);
                  setResult(null);
                }}
              >
                Use proposed settings
              </button>
            </>
          )}
        </Panel>
      )}
      <Panel
        tag={
          workflow
            ? "Pipeline"
            : studio
              ? "Live preview"
              : pop
                ? "Hospital and population measures"
                : "Study design"
        }
        title={
          studio
            ? "Figure settings"
            : workflow
              ? "Build a workflow"
              : pop
                ? "Indicators"
                : assistant
                  ? "Review and approve"
                  : "Configure analysis"
        }
      >
        {assistant && (
          <button
            disabled={!!proposal}
            onClick={() =>
              jsonFile(
                {
                  ...base,
                  analysis: a,
                  stages: ["Quality", "Cohort", "Analysis", "Report"],
                  steps: [],
                  figure: f,
                },
                "proposed-workflow",
              )
            }
          >
            Export proposed workflow
          </button>
        )}
        {!pop && <Presets ctx={ctx} kind={kind} config={cfg} apply={load} />}
        {workflow ? (
          <>
            <p>
              Drag stages or use the arrows. Prepare your data before analysis and place the report last.
              Transformations run on a temporary copy.
            </p>
            {stages.map((stage, i) => (
              <div className="ra-stage" key={stage}>
                <div
                  className="ra-row"
                  draggable
                  onDragStart={(e) => e.dataTransfer.setData("text/plain", stage)}
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => {
                    e.preventDefault();
                    const k = stages.indexOf(e.dataTransfer.getData("text/plain"));
                    if (k >= 0) move(k, i);
                  }}
                >
                  <GripVertical size={18} />
                  <strong>
                    {i + 1} · {stage}
                  </strong>
                  <button aria-label={"Move " + stage + " up"} disabled={!i} onClick={() => move(i, i - 1)}>
                    <ArrowUp size={14} />
                  </button>
                  <button
                    aria-label={"Move " + stage + " down"}
                    disabled={i === stages.length - 1}
                    onClick={() => move(i, i + 1)}
                  >
                    <ArrowDown size={14} />
                  </button>
                  {stage !== "Analysis" && (
                    <button
                      aria-label={"Remove " + stage}
                      onClick={() => setStages(stages.filter((v) => v !== stage))}
                    >
                      <X size={14} />
                    </button>
                  )}
                </div>
                {stage === "Cohort" ? (
                  cohort
                ) : stage === "Clean" ? (
                  <Changes fields={s.fields} value={steps} set={setSteps} />
                ) : stage === "Analysis" ? (
                  method
                ) : stage === "Figure" ? (
                  chart
                ) : null}
              </div>
            ))}
            <div className="ra-row">
              {options
                .filter((v) => !stages.includes(v))
                .map((v) => (
                  <button
                    key={v}
                    onClick={() => {
                      const next = stages.slice();
                      next.splice(next.filter((x) => options.indexOf(x) < options.indexOf(v)).length, 0, v);
                      setStages(next);
                    }}
                  >
                    + {v}
                  </button>
                ))}
            </div>
          </>
        ) : (
          <>
            {cohort}
            {studio ? (
              <>
                {chart}
                <Preview config={cfg} ctx={ctx} />
              </>
            ) : pop ? (
              <Population s={s} value={a} set={setA} />
            ) : (
              method
            )}
          </>
        )}
        {!assistant && !workflow && !studio && !pop && (
          <details>
            <summary>Method recommendation</summary>
            <div className="ra-row">
              <Select
                title="Design"
                items={["independent", "paired", "adjusted", "survival"]}
                value={design}
                set={setDesign}
              />
              <Check title="Parametric assumptions plausible" value={parametric} set={setParametric} />
              <button onClick={ask}>Recommend from selection</button>
            </div>
            {proposal && (
              <>
                <p>
                  <strong>{proposal.method}</strong> · {proposal.reason}
                </p>
                <button
                  onClick={() => {
                    const next = initial(s, proposal.method);
                    setA({ ...next, target: a.target, group: a.group, predictors: a.predictors });
                    setProposal(null);
                  }}
                >
                  Review recommendation
                </button>
              </>
            )}
          </details>
        )}
        {!studio && (
          <div className="ra-row">
            {ctx.workspace.current && <Check title="Save result in project" value={save} set={setSave} />}
            {workflow ? (
              <>
                <button disabled={batch.length >= 4} onClick={() => setBatch([...batch, cfg])}>
                  Queue this configuration
                </button>
                {batch.length > 0 && <button onClick={() => setBatch([])}>Clear {batch.length} queued</button>}
                <button className="ra-primary" onClick={() => run(execute)}>
                  {batch.length ? "Run batch of " + (batch.length + 1) : "Run workflow"}
                </button>
              </>
            ) : (
              <button
                className="ra-primary"
                disabled={assistant && !!proposal}
                onClick={() =>
                  run(async () => {
                    setResult(null);
                    setResult({ body: cfg, output: await request("compute", { ...cfg, save }) });
                  })
                }
              >
                {assistant ? "Approve and run" : "Run analysis"}
              </button>
            )}
          </div>
        )}
        {workflow &&
          batch.map((b, i) => (
            <p key={i}>
              {i + 1} · {b.analysis.method} · {b.stages.join(" → ")}
            </p>
          ))}
      </Panel>
      {pending && (
        <Panel tag={"Run " + (pending.index + 1)} title={pending.step}>
          <progress value={pending.progress} max="100" />
          <button
            className="ra-cancel"
            onClick={() => {
              cancel.current = true;
            }}
          >
            Cancel after current stage
          </button>
        </Panel>
      )}
      {history.map(({ id, output }, i) => (
        <Panel key={id} tag={"Completed run " + (i + 1)} title={output.analysis.method}>
          <Result data={output} />
          <button onClick={() => jsonFile(output, "workflow-run")}>Download run JSON</button>
          <Export ctx={ctx} body={{ source, version: s.version, topic: "Workflow", run: id }} />
        </Panel>
      ))}
      {result && (
        <Panel tag={format(result.output.records) + " cohort records"} title="Analysis results">
          {JSON.stringify(result.body) !== JSON.stringify(cfg) && (
            <p role="alert">The settings have changed. Results and exports below use the last completed run.</p>
          )}
          <Result data={result.output.results} />
          <details>
            <summary>Run settings</summary>
            <Result data={result.body} />
          </details>
          <Export ctx={ctx} body={result.body} />
        </Panel>
      )}
    </>
  );
}
