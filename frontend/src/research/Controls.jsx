import { useState } from "react";
import { ChevronDown, Plus, X } from "lucide-react";
import { format, label, request, download, jsonFile } from "./api";

export function Select({ title, items, value, set, optional = false, empty = "None", disabled = false }) {
  return (
    <label>
      {title}
      <select disabled={disabled} value={value ?? ""} onChange={(e) => set(e.target.value)}>
        {(optional || !value) && <option value="">{optional ? empty : "Select a field"}</option>}
        {items.map((item) => (
          <option key={item} value={item}>
            {label(item)}
          </option>
        ))}
      </select>
    </label>
  );
}
export function Input({ title, value, set, type = "text", ...props }) {
  return (
    <label>
      {title}
      <input type={type} value={value ?? ""} onChange={(e) => set(e.target.value)} {...props} />
    </label>
  );
}
export function Check({ title, value, set }) {
  return (
    <label className="ra-check">
      <input type="checkbox" checked={!!value} onChange={(e) => set(e.target.checked)} />
      {title}
    </label>
  );
}
export function Multi({ items, value, set, title }) {
  return (
    <div className="ra-fields">
      <strong>
        {title} · {value.length}
      </strong>
      <div className="ra-row">
        {items.map((v) => (
          <Check
            key={v}
            title={label(v)}
            value={value.includes(v)}
            set={(on) => set(on ? [...value, v] : value.filter((n) => n !== v))}
          />
        ))}
      </div>
    </div>
  );
}
export function Panel({ tag, title, children, extra }) {
  return (
    <section className="ra-panel">
      <div className="ra-row ra-between">
        <div>
          {tag && <small>{tag}</small>}
          <h2>{title}</h2>
        </div>
        {extra}
      </div>
      {children}
    </section>
  );
}
export function Table({ rows, columns, sort, sortKey, direction }) {
  const [limit, setLimit] = useState(30);
  if (!rows?.length) return <p>No matching rows</p>;
  const keys = columns || [...new Set(rows.flatMap((r) => Object.keys(r)))];
  return (
    <>
      <div className="ra-table">
        <table>
          <thead>
            <tr>
              {keys.map((key) => (
                <th key={key}>
                  {sort ? (
                    <button onClick={() => sort(key)}>
                      {label(key)} {sortKey === key ? (direction === "asc" ? "↑" : "↓") : "↕"}
                    </button>
                  ) : (
                    label(key)
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(0, limit).map((row, i) => (
              <tr key={i}>
                {keys.map((k) => (
                  <td key={k} className={row[k] == null ? "ra-null" : ""}>
                    {format(row[k])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > limit && (
        <button onClick={() => setLimit(limit + 50)}>Show more · {rows.length - limit} remaining</button>
      )}
    </>
  );
}
export function Result({ data }) {
  if (!data || typeof data !== "object") return <span>{format(data)}</span>;
  if (Array.isArray(data) && data.length && data.every((r) => r && typeof r === "object" && !Array.isArray(r)))
    return <Table rows={data} />;
  const fields = Object.entries(data).filter(([k]) => k !== "figure" || typeof data[k] !== "string");
  const complex = ([, v]) =>
    v && typeof v === "object" && (!Array.isArray(v) || v.some((x) => typeof x === "object" && x));
  return (
    <div className="ra-result">
      {typeof data.figure === "string" && data.figure.startsWith("iVBOR") && (
        <img alt="Workflow output" src={"data:image/png;base64," + data.figure} />
      )}
      <dl>
        {fields
          .filter((e) => !complex(e))
          .map(([key, v]) => (
            <div className={format(v).length > 46 ? "ra-wide" : ""} key={key}>
              <dt>{label(key)}</dt>
              <dd>{format(v)}</dd>
            </div>
          ))}
      </dl>
      {fields.filter(complex).map(([key, v]) => (
        <details key={key} open={!["settings", "parameters", "curves", "points", "fields"].includes(key)}>
          <summary>
            <ChevronDown size={15} /> {label(key)}
          </summary>
          <Result data={v} />
        </details>
      ))}
    </div>
  );
}
export function Cohort({ fields, value, set }) {
  const names = fields.map((f) => f.name);
  return (
    <div className="ra-group">
      <div className="ra-row ra-between">
        <strong>Cohort · {value.length ? value.length + " conditions, all required" : "All records"}</strong>
        <button
          disabled={value.length >= 20}
          onClick={() =>
            set([...value, { column: names.includes("age") ? "age" : names[0], op: "eq", value: "" }])
          }
        >
          <Plus size={15} /> Add condition
        </button>
      </div>
      {value.map((r, i) => {
        const edit = (change) => set(value.map((old, j) => (i === j ? { ...r, ...change } : old)));
        const vals = fields.find((f) => f.name === r.column)?.values;
        return (
          <div className="ra-row" key={i}>
            <Select
              title="Field"
              items={names}
              value={r.column}
              set={(column) => edit({ column, value: "" })}
            />
            <label>
              Condition
              <select value={r.op} onChange={(e) => edit({ op: e.target.value })}>
                {Object.entries({
                  eq: "Equals",
                  ne: "Excludes",
                  contains: "Contains",
                  gt: "Greater than",
                  gte: "At least",
                  lt: "Less than",
                  lte: "At most",
                  missing: "Missing",
                  present: "Present",
                }).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            {!["missing", "present"].includes(r.op) &&
              (vals?.length && ["eq", "ne"].includes(r.op) ? (
                <Select title="Value" items={vals} value={r.value} set={(value) => edit({ value })} />
              ) : (
                <Input title="Value" value={r.value} set={(value) => edit({ value })} />
              ))}
            <button aria-label="Remove condition" onClick={() => set(value.filter((_, j) => i !== j))}>
              <X size={16} />
            </button>
          </div>
        );
      })}
    </div>
  );
}
export function Changes({ fields, value, set }) {
  const names = fields.map((f) => f.name);
  return (
    <div className="ra-group">
      {value.map((step, i) => {
        const edit = (change) => set(value.map((old, j) => (i === j ? { ...step, ...change } : old)));
        return (
          <div className="ra-row" key={i}>
            <Select title="Field" items={names} value={step.column} set={(column) => edit({ column })} />
            <Select
              title="Transformation"
              items={[
                "mask",
                "trim",
                "encode",
                "mode",
                "mean",
                "median",
                "standardize",
                "normalize",
                "clip",
                "scale",
                "difference",
                "ratio",
                "sum",
              ]}
              value={step.method}
              set={(method) => edit({ method })}
            />
            {["difference", "ratio", "sum"].includes(step.method) && (
              <Select title="Second field" items={names} value={step.other} set={(other) => edit({ other })} />
            )}
            {step.method === "scale" && (
              <Input title="Multiplier" type="number" value={step.factor} set={(factor) => edit({ factor })} />
            )}
            <Input
              title="Output field"
              placeholder="Replace in copy"
              value={step.output}
              set={(output) => edit({ output })}
            />
            <button aria-label="Remove transformation" onClick={() => set(value.filter((_, j) => i !== j))}>
              <X size={16} />
            </button>
          </div>
        );
      })}
      <button onClick={() => set([...value, { column: names[0], method: "mask", output: "" }])}>
        <Plus size={15} /> Add transformation
      </button>
      <p>
        Mask redacts values. Trim also converts text to lowercase. Mean, median and mode fill missing cells.
        Clip caps values at the 1.5 × IQR fences. Arithmetic requires a new field name.
      </p>
    </div>
  );
}
export function Export({ ctx, body }) {
  const [fmt, setFmt] = useState("pdf");
  const save = (archive) =>
    ctx.run(
      async () => {
        const file = await request("exports/" + fmt, { ...body, archive }, "POST", !archive);
        if (!archive) download(file, "HealthAnalytics-" + (body.topic || "Analysis") + "." + fmt);
        else await ctx.refresh();
      },
      archive ? "Saved in project history." : "Report downloaded.",
    );
  return (
    <div className="ra-row">
      <Select
        title="Report format"
        items={["pdf", "csv", "json", "xlsx", "docx", "html"]}
        value={fmt}
        set={setFmt}
      />
      <button onClick={() => save(false)}>Download report</button>
      {ctx.workspace.current && <button onClick={() => save(true)}>Archive report</button>}
    </div>
  );
}
export function Presets({ ctx, kind, config, apply }) {
  const [name, setName] = useState("");
  const records = ctx.workspace.current?.history.filter((i) => i.kind === kind) || [];
  function load(data) {
    if (
      !data ||
      typeof data !== "object" ||
      (!data[kind] && kind !== "workflow") ||
      !Array.isArray(data.filters) ||
      data.filters.some((v) => typeof v?.column !== "string")
    )
      throw Error("Choose a valid " + kind + " configuration.");
    if (
      data.version !== ctx.schema.version &&
      !window.confirm(
        "This file uses another dataset version. Rebind to the visible data and review each field before running?",
      )
    )
      return;
    apply(data);
  }
  return (
    <details>
      <summary>Save or reuse settings</summary>
      <div className="ra-row">
        <button onClick={() => jsonFile(config, kind + "-configuration")}>Export settings</button>
        <label>
          Load settings
          <input
            type="file"
            accept=".json"
            onChange={(e) => {
              const f = e.target.files[0];
              e.target.value = "";
              if (f)
                ctx.run(async () => {
                  if (f.size > 100000) throw Error("Use a settings file under 100 KB.");
                  load(JSON.parse(await f.text()));
                });
            }}
          />
        </label>
        {ctx.workspace.current && (
          <>
            <Input title="Configuration name" placeholder={kind} value={name} set={setName} />
            <button
              onClick={() =>
                ctx.run(async () => {
                  await request("resources", { kind, config, name: name || kind });
                  await ctx.refresh();
                }, "Saved to project.")
              }
            >
              Save to project
            </button>
            {records.length > 0 && (
              <label>
                Saved settings
                <select
                  value=""
                  onChange={(e) => {
                    const id = e.target.value;
                    ctx.run(async () => load((await request("resources/" + id + "?view=1")).item));
                  }}
                >
                  <option value="">Choose a saved version</option>
                  {records.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name} · {r.created.slice(0, 16)}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </>
        )}
      </div>
    </details>
  );
}
