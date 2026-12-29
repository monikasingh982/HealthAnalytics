import { useEffect, useRef, useState } from "react";
import { isPages, researchUrl } from "../http";
import { ArrowUpRight, Laptop, LockKeyhole } from "lucide-react";
import { request, reload, format, goto, download } from "./api";
import { Input, Select, Panel, Result, Table, Cohort, Changes, Multi, Check, Export } from "./Controls";

export function Access({ ctx }) {
  const [mode, setMode] = useState("Sign in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [token, setToken] = useState("");
  const [registration, setRegistration] = useState("");
  const privateHost = ctx.workspace.invitation_only;
  const modes = { "Sign in": "login", Register: "register", "Reset password": "reset" };
  const reset = mode === "Reset password";
  return (
    <div className="ra-split">
      <Panel tag="Private workspace" title={mode}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ctx.run(
              async () => {
                await request("account/" + modes[mode], {
                  email, password,
                  ...(reset ? {token} : {}),
                  ...(mode === "Register" && privateHost ? {registration_code: registration.trim()} : {}),
                });
                if (reset) {
                  setMode("Sign in");
                  setPassword("");
                  setToken("");
                } else reload();
              },
              reset ? "Password updated. Sign in to continue." : "",
            );
          }}
        >
          {reset ? (
            <>
              <p>Ask the workspace operator for a single-use recovery code. It expires in 15 minutes.</p>
              <Input title="Recovery code" value={token} set={setToken} required />
            </>
          ) : (
            <Input
              title="Email address"
              type="email"
              autoComplete="username"
              value={email}
              set={setEmail}
              required
            />
          )}
          {privateHost && mode === "Register" && (
            <Input title="One-time registration code" type="password" autoComplete="off"
              value={registration} set={setRegistration} maxLength={128} required />
          )}
          <Input
            title={reset ? "New password" : "Password"}
            type="password"
            autoComplete={mode === "Sign in" ? "current-password" : "new-password"}
            minLength={12}
            maxLength={256}
            placeholder="12 or more characters"
            value={password}
            set={setPassword}
            required
          />
          <button className="ra-primary">{mode}</button>
        </form>
        <div className="ra-row">
          {Object.keys(modes)
            .filter((m) => m !== mode)
            .map((m) => (
              <button key={m} onClick={() => { setMode(m); setToken(""); setRegistration(""); setPassword(""); }}>
                {m}
              </button>
            ))}
        </div>
      </Panel>
      <Panel tag="Getting started" title="A project for each study">
        <p>
          Keep the original file, preview each transformation and revisit a previous version. Invite
          collaborators and share settings, figures and reports.
        </p>
        <p>
          Use synthetic or approved de-identified data only. Never upload identifiable patient information.
        </p>
        {privateHost ? (
          <p>Register with the email and one-time code supplied by the operator. Codes expire after 24 hours.
            Your collaborator invitation is separate and can be used in Projects after sign-in.</p>
        ) : <a href="#/guide">Read the workspace guide ↗</a>}
      </Panel>
    </div>
  );
}

function RegistrationCodes({ run }) {
  const [address, setAddress] = useState("");
  const [password, setPassword] = useState("");
  const [result, setResult] = useState(null);

  function submit(revoke) {
    setResult(null);
    run(async () => {
      try {
        const data = await request("account/registration-codes", { email: address, password, revoke });
        setResult({address, code: data.code});
      } finally {
        setPassword("");
      }
    });
  }

  return (
    <Panel tag="Service operator" title="Registration codes">
      <p>Verify the email address first. Each code opens one new account, expires in 24 hours
        and replaces the previous code for that address. Project access is granted separately.</p>
      <div className="ra-row">
        <Input type="email" title="Researcher email" value={address} autoComplete="off"
          set={value => {setAddress(value); setResult(null);}} />
        <Input type="password" title="Confirm operator password" autoComplete="current-password"
          value={password} set={setPassword} />
        <button className="ra-primary" disabled={!address || !password}
          onClick={() => submit(false)}>Issue registration code</button>
        <button disabled={!address || !password} onClick={() => submit(true)}>Revoke code</button>
      </div>
      {result && (result.code ? (
        <div className="ra-fields" role="status">
          <p>Send this code privately to {result.address}. No email was sent.</p>
          <code>{result.code}</code>
          <div className="ra-row">
            <button onClick={() => run(() => navigator.clipboard.writeText(result.code), "Code copied.")}>
              Copy code
            </button>
            <button onClick={() => setResult(null)}>Hide code</button>
          </div>
        </div>
      ) : <p role="status">No outstanding code remains for {result.address}.</p>)}
    </Panel>
  );
}

function ResearchAccess() {
  if (!researchUrl) return null;
  return (
    <aside className="ra-private-link">
      <LockKeyhole size={20} aria-hidden="true" />
      <div>
        <strong>Need to save projects?</strong>
        <p>Sign in on the separate research site. New accounts need a one-time registration code.
          Your local file stays here.</p>
      </div>
      <a href={researchUrl} target="_blank" rel="noopener noreferrer">Private workspace <ArrowUpRight size={15}/></a>
    </aside>
  );
}

export function Projects({ ctx }) {
  const { workspace: w, run } = ctx;
  const p = w.current,
    admin = p?.role === "administrator";
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [role, setRole] = useState("researcher");
  const [email, setEmail] = useState("");
  const [invite, setInvite] = useState("");
  const [days, setDays] = useState(p?.retention || 0);
  const [pass, setPass] = useState("");
  const [view, setView] = useState(null);
  const action = (path, body = {}, method = "POST", ask) => {
    if (!ask || window.confirm(ask))
      run(async () => {
        await request(path, body, method);
        reload();
      });
  };
  if (!w.enabled)
    return (
      <Panel tag="Showcase" title="Explore without an account">
        {isPages ? <>
          <p>Explore simulated admissions or analyse a file in this tab. Download results before refreshing.</p>
          <a href="#/data">Open Data Workspace ↗</a>
          <ResearchAccess />
        </> : <p>This demonstration uses synthetic data. For private projects, open your research server.</p>}
        <a href="#/guide">Explore the tutorials ↗</a>
      </Panel>
    );
  if (!w.user) return <Access ctx={ctx} />;
  return (
    <>
      <div className="ra-row ra-between">
        <strong>{w.user}</strong>
        <button onClick={() => action("account/logout")}>Sign out everywhere</button>
      </div>
      {w.operator && <RegistrationCodes run={run} />}
      <Panel tag="Study library" title="My projects">
        <div className="ra-row">
          {w.projects.map((item) => (
            <button
              className={p?.id === item.id ? "ra-active" : ""}
              key={item.id}
              onClick={() => p?.id !== item.id && action("projects/select", { id: item.id })}
            >
              {item.name} · {item.role}
            </button>
          ))}
          {p && <button onClick={() => action("projects/select", { id: null })}>Close project</button>}
        </div>
        <div className="ra-row">
          <Input title="New project" value={name} set={setName} placeholder="Study name" maxLength={100} />
          <button className="ra-primary" disabled={!name.trim()} onClick={() => action("projects", { name })}>
            Create project
          </button>
          <Input title="Invitation code" value={code} set={setCode} />
          <button disabled={!code} onClick={() => action("projects/join", { code })}>
            Join project
          </button>
        </div>
      </Panel>
      {p && (
        <>
          <Panel tag={p.role} title={p.name} extra={<a href="#/data">Data Workspace ↗</a>}>
            <p>
              Every saved dataset is a separate version. Select one to use it across the dashboard. Restore
              settings in the corresponding analysis, figure or workflow panel.
            </p>
            {!p.history.length && (
              <button className="ra-primary" onClick={() => goto("data")}>
                Add your first dataset
              </button>
            )}
            {w.version && (
              <button onClick={() => action("datasets/use", { id: null })}>Return to hospital demo</button>
            )}
            {p.history.map((item) => (
              <details key={item.id}>
                <summary>
                  {w.version === item.id ? "● Active · " : ""}
                  {item.kind} · {item.name} · {item.created.slice(0, 16).replace("T", " ")} UTC
                </summary>
                <div className="ra-row">
                  {item.kind === "dataset" && (
                    <button onClick={() => action("datasets/use", { id: item.id })}>Use version</button>
                  )}
                  {item.kind === "raw" && (
                    <button
                      onClick={() => {
                        sessionStorage.setItem("inspect-id", item.id);
                        goto("data");
                      }}
                    >
                      Map again
                    </button>
                  )}
                  {["analysis", "workflow", "figure", "result"].includes(item.kind) && (
                    <button
                      onClick={() =>
                        run(async () =>
                          setView({
                            id: item.id,
                            data: (await request("resources/" + item.id + "?view=1")).item,
                          }),
                        )
                      }
                    >
                      Inspect
                    </button>
                  )}
                  <a href={"/api/resources/" + item.id} download>
                    Download
                  </a>
                  {admin && (
                    <button
                      className="ra-danger"
                      onClick={() =>
                        action(
                          "resources/" + item.id,
                          {},
                          "DELETE",
                          "Permanently delete this resource and all linked versions, results and reports?",
                        )
                      }
                    >
                      Delete
                    </button>
                  )}
                </div>
                <Result data={{ id: item.id, parent: item.parent, ...item.details }} />
                {view?.id === item.id && <Result data={view.data} />}
              </details>
            ))}
          </Panel>
          <Panel tag="Project access" title="Collaborators">
            {p.members.map((m) => (
              <div className="ra-row ra-between" key={m.id}>
                <span>
                  {m.email} · {m.owner ? "owner" : m.role}
                </span>
                {admin && !m.owner && (
                  <button
                    onClick={() =>
                      action("projects/member/" + m.id, {}, "DELETE", "Revoke this member’s access?")
                    }
                  >
                    Revoke
                  </button>
                )}
              </div>
            ))}
            {admin && (
              <>
                <p>
                  Analysts can read and download files and save results. Researchers can also import and
                  transform data. Administrators manage membership, storage and retention.
                </p>
                <div className="ra-row">
                  <Input title="Invite by email address" type="email" value={email} set={setEmail} />
                  <Select
                    title="Role"
                    items={["analyst", "researcher", "administrator"]}
                    value={role}
                    set={setRole}
                  />
                  <button
                    onClick={() =>
                      run(async () => setInvite((await request("projects/invite", { email, role })).code))
                    }
                  >
                    Generate code
                  </button>
                </div>
                {invite && (
                  <p>
                    Share this single-use code securely with the intended collaborator. Valid for 24 hours.{" "}
                    <code>{invite}</code>
                  </p>
                )}
              </>
            )}
          </Panel>
          <details>
            <summary>Recent audit events</summary>
            <Table rows={p.audit} />
          </details>
          {admin && (
            <details>
              <summary>Retention and project deletion</summary>
              <p>
                Zero keeps files until manual deletion. The operator’s purge command removes resources older
                than the selected period.
              </p>
              <div className="ra-row">
                <Input title="Days" type="number" min="0" max="3650" value={days} set={setDays} />
                <button onClick={() => action("projects/retention", { days })}>Save retention</button>
                {p.owner && (
                  <button
                    className="ra-danger"
                    onClick={() =>
                      action(
                        "projects/" + p.id,
                        {},
                        "DELETE",
                        "Delete the entire project for every collaborator? This cannot be undone.",
                      )
                    }
                  >
                    Delete project
                  </button>
                )}
              </div>
            </details>
          )}
        </>
      )}
      <details>
        <summary>Delete account</summary>
        <p>
          This permanently deletes your account and all projects you own, including files shared with
          collaborators.
        </p>
        <div className="ra-row">
          <Input title="Current password" type="password" value={pass} set={setPass} />
          <button
            className="ra-danger"
            disabled={!pass}
            onClick={() =>
              action("account", { password: pass }, "DELETE", "Confirm permanent account and project deletion?")
            }
          >
            Delete account
          </button>
        </div>
      </details>
    </>
  );
}

export function Importer({ ctx }) {
  const { workspace: w, schema, run, busy } = ctx;
  const [file, setFile] = useState(null);
  const picker = useRef(null);
  const limited = isPages || w.small_pilot;
  const formats = isPages ? ".csv,.tsv,.xlsx,.json" : ".csv,.tsv,.xlsx,.json,.parquet";
  const maxMiB = limited ? 5 : 50;
  const problem = !file ? "" :
    !formats.split(",").some(ext => file.name.toLowerCase().endsWith(ext)) ? "Unsupported format. Choose one of the listed file types." :
    file.size === 0 ? "The file is empty. Choose a dataset with column names and data rows." :
    file.size > maxMiB * 1024 * 1024 ? `Choose a file up to ${maxMiB} MiB.` : "";
  const [raw, setRaw] = useState(null);
  const [mapping, setMapping] = useState({});
  const [hospital, setHospital] = useState(true);
  const [preview, setPreview] = useState();
  const [table, setTable] = useState(w.sources[0]);
  useEffect(() => {
    if (isPages) return;
    const id = sessionStorage.getItem("inspect-id");
    if (!id) return;
    const timer = setTimeout(() => {
      sessionStorage.removeItem("inspect-id");
      run(async () => setRaw(await request("datasets/inspect/" + id)));
    }, 0);
    return () => clearTimeout(timer);
  }, [run]);
  function inspect(key, val) {
    if (!val) return;
    const body = new FormData();
    body.append(key, val);
    setRaw(null);
    setPreview(null);
    run(async () => {
      const data = await request(isPages ? "browser/inspect" : "datasets/inspect", body);
      setMapping({});
      if (!isPages) {
        setFile(null);
        if (picker.current) picker.current.value = "";
      }
      setRaw(data);
    });
  }
  function submit(approve) {
    run(async () => {
      const settings = { id: raw.id, mapping, hospital, approve };
      const body = new FormData();
      if (isPages) {
        body.append("file", file);
        body.append("settings", JSON.stringify(settings));
      }
      const result = await request(isPages ? "browser/version" : "datasets/version", isPages ? body : settings);
      if (!approve) setPreview(result);
      else if (!isPages) reload();
    });
  }
  if (isPages && schema.version.startsWith("local-"))
    return (
      <Panel tag="This tab only" title="Explore your dataset">
        <p>Download your results before refreshing or closing this tab. Clearing the file restores the sample data.</p>
        <div className="ra-row">
          <a href="#/explorer">Explore rows ↗</a>
          <a href="#/quality">Review quality ↗</a>
          <a href="#/custom-analysis">Custom Analysis ↗</a>
          <a href="#/models">Advanced Modelling ↗</a>
          <a href="#/studio">Create a figure ↗</a>
        </div>
        <ResearchAccess />
      </Panel>
    );
  if (!isPages && !w.current)
    return (
      <Panel tag="Project imports" title="Work with your own schema">
        <p>Open a project for versioned imports, column mapping and reversible cleaning.</p>
        <a href="#/projects">Open Projects ↗</a>
      </Panel>
    );
  return (
    <Panel tag={isPages ? "Browser only" : w.current.name}
      title={isPages ? "Analyse your own file" : "Import and map a dataset"}>
      {isPages ? <p><Laptop size={16} aria-hidden="true" /> Your file is processed in this tab. It is never uploaded.
        Refreshing or closing this tab clears the session. The first analysis downloads the scientific libraries.</p> :
        <p>Uploading saves the original file in this project. Project members can download it, including fields you later exclude.</p>}
      <p>Use synthetic or approved de-identified data only. Keep identifiable patient information out of this workspace.</p>
      {w.current?.role === "analyst" ? (
        <p>Researchers and administrators can add versions. Choose a saved dataset in Projects.</p>
      ) : (
        <>
          <div className="ra-file-box">
            <label>
              {isPages ? "CSV, TSV, Excel (.xlsx) or JSON" : "CSV, TSV, XLSX, JSON, FHIR Bundle or Parquet"}
              <input
                ref={picker}
                type="file"
                disabled={busy}
                accept={formats}
                onChange={(e) => {
                  const choice = e.target.files[0];
                  setFile(choice || null);
                  setRaw(null);
                  setPreview(null);
                }}
              />
            </label>
            <p>{limited ? "Up to 5 MiB, 20,000 rows, 60 columns and 600,000 cells." : "Up to 50 MiB, 200,000 rows and 160 columns."} Use UTF-8 for text files and column headers in the first row. Excel imports use the first sheet.</p>
            {file && <div className="ra-row">
              <strong>{file.name} · {Math.ceil(file.size / 1024)} KiB</strong>
              {!problem && !raw && <button className="ra-primary" disabled={busy} onClick={() => inspect("file", file)}>
                {isPages ? "Inspect in browser" : "Upload to project"}
              </button>}
              <button disabled={busy} onClick={() => { picker.current.value = ""; setFile(null); setRaw(null); setPreview(null); }}>Remove selection</button>
            </div>}
            {problem && <p role="alert">{problem}</p>}
          </div>
          {!isPages && !file && <div className="ra-row">
            <button onClick={() => inspect("sample", "hospital")}>Use hospital sample</button>
            <button onClick={() => inspect("sample", "study")}>Use follow-up sample</button>
          </div>}
          {isPages && !raw && <ResearchAccess />}
          {!file && w.sources.length > 0 && (
            <div className="ra-row">
              <Select title="Approved SQL source" items={w.sources} value={table} set={setTable} />
              <button onClick={() => inspect("table", table)}>Read table</button>
            </div>
          )}
          {raw && (
            <>
              <h3>
                {raw.name} · {format(raw.records)} rows
              </h3>
              <p>
                Review possible identifiers before analysis. Keep the detected roles or change them below.
                Excluding a field leaves the original file unchanged.
              </p>
              <div className="ra-grid">
                {raw.fields.map((f) => (
                  <Select
                    key={f.name}
                    title={f.name + " · " + f.kind + (f.sensitive ? " · Check privacy" : "")}
                    items={schema.roles}
                    value={Object.hasOwn(mapping, f.name) ? mapping[f.name] : ""}
                    disabled={busy}
                    optional
                    empty="Keep as detected"
                    set={(role) => {
                      const next = { ...mapping, [f.name]: role };
                      if (!role) delete next[f.name];
                      setMapping(next);
                      setPreview(null);
                    }}
                  />
                ))}
              </div>
              <Check
                title="Normalize hospital fields if all 12 roles are present"
                value={hospital}
                set={(v) => {
                  setHospital(v);
                  setPreview(null);
                }}
              />
              <button disabled={busy} onClick={() => submit(false)}>Preview changes</button>
              {preview && (
                <>
                  <h3>
                    {preview.hospital ? "Hospital dashboard enabled" : "Flexible research dataset"} ·{" "}
                    {preview.fields.length} fields
                  </h3>
                  {preview.quality && (
                    <details>
                      <summary>{preview.quality.total_issues} findings before approval</summary>
                      <Result data={preview.quality} />
                    </details>
                  )}
                  {preview.changes.length ? <Table rows={preview.changes} /> : <p>No conversions requested.</p>}
                  <Table rows={preview.fields} columns={["name","kind","missing","distinct","sensitive"]}/>
                  <button disabled={busy} className="ra-primary" onClick={() => submit(true)}>
                    {isPages ? "Use file in this tab" : "Approve and activate version"}
                  </button>
                </>
              )}
            </>
          )}
        </>
      )}
    </Panel>
  );
}
export function Quality({ ctx }) {
  const { schema: s, run, workspace: w } = ctx;
  const [steps, setSteps] = useState([]);
  const [preview, setPreview] = useState(null);
  function submit(approve) {
    run(async () => {
      const data = await request("datasets/clean", { id: s.version, steps, approve });
      if (approve) reload();
      else setPreview(data);
    });
  }
  return (
    <>
      <Panel tag={s.quality.validation_status} title="Quality profile">
        <p>
          Outliers use the 1.5 × IQR rule. Variants count case and spacing differences. Privacy flags and unit
          hints are heuristic and require manual inspection.
        </p>
        <Table
          rows={s.fields}
          columns={["name", "kind", "missing", "distinct", "outliers", "variants", "units", "sensitive"]}
        />
        {s.quality.detail_rows < s.quality.total_issues && (
          <p>Issue details show the first 100,000 findings. The totals include all findings.</p>
        )}
        <details>
          <summary>Validation summary</summary>
          <Result data={s.quality} />
        </details>
        <Export ctx={ctx} body={{ topic: "Quality", version: s.version }} />
      </Panel>
      <Panel tag="Version control" title="Prepare a new version">
        {w.version && w.current?.role !== "analyst" ? (
          <>
            <Changes
              fields={s.fields}
              value={steps}
              set={(v) => {
                setSteps(v);
                setPreview(null);
              }}
            />
            <button disabled={!steps.length} onClick={() => submit(false)}>
              Preview changes
            </button>
            {preview && (
              <>
                <Table rows={preview.changes} />
                <p>
                  The original remains available in Projects. Editing a required hospital field switches the
                  copy to flexible analysis.
                </p>
                <button className="ra-primary" onClick={() => submit(true)}>
                  Approve and save new version
                </button>
              </>
            )}
          </>
        ) : (
          <p>
            Open a project version with researcher access to apply transformations.{" "}
            <a href="#/data">Go to Data Workspace ↗</a>
          </p>
        )}
      </Panel>
    </>
  );
}

export function Explorer({ ctx }) {
  const all = ctx.schema.fields.map((f) => f.name);
  const [fields, setFields] = useState(all);
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState([]);
  const [sort, setSort] = useState("");
  const [dir, setDir] = useState("asc");
  const [page, setPage] = useState(1);
  const [size, setSize] = useState("20");
  const [data, setData] = useState();
  const [error, setError] = useState("");
  const params = new URLSearchParams({
    version: ctx.schema.version,
    search: query,
    filters: JSON.stringify(filters),
    sort,
    direction: dir,
    page,
    per_page: size,
  });
  if (fields.length !== all.length) fields.forEach((f) => params.append("field", f));
  const url = "explorer?" + params;
  useEffect(() => {
    const ctrl = new AbortController();
    const id = setTimeout(async () => {
      setError("");
      try {
        setData(await request(url, undefined, "GET", false, ctrl.signal));
      } catch (e) {
        if (!ctrl.signal.aborted) setError(e.message);
      }
    }, 260);
    return () => {
      clearTimeout(id);
      ctrl.abort();
    };
  }, [url]);
  const edit = (setter) => (v) => {
    setter(v);
    setPage(1);
  };
  return (
    <Panel
      tag="Dataset explorer"
      title={data ? format(data.total_records) + (data.total_records === 1 ? " matching record" : " matching records") : "Searching…"}
    >
      <div className="ra-row">
        <Input
          title="Search all fields"
          type="search"
          placeholder="Find records"
          value={query}
          set={edit(setQuery)}
        />
        <Select title="Rows per page" items={["10", "20", "50", "100"]} value={size} set={edit(setSize)} />
        <button
          disabled={!!error || !fields.length}
          onClick={() =>
            ctx.run(async () =>
              download(await request(url + "&export=csv", undefined, "GET", true), "filtered_records.csv"),
            )
          }
        >
          Export filtered CSV
        </button>
      </div>
      <Cohort fields={ctx.schema.fields} value={filters} set={edit(setFilters)} />
      <details>
        <summary>Choose columns · {fields.length}</summary>
        <Multi title="Visible fields" items={all} value={fields} set={edit(setFields)} />
        <button onClick={() => setFields(all)}>Show all</button>
      </details>
      {error ? (
        <p role="alert">{error}</p>
      ) : !fields.length ? (
        <p>Select at least one column.</p>
      ) : (
        data && (
          <>
            <Table
              key={url}
              rows={data.records}
              columns={fields}
              sort={(k) => {
                setDir(k === sort && dir === "asc" ? "desc" : "asc");
                setSort(k);
                setPage(1);
              }}
              sortKey={sort}
              direction={dir}
            />
            <div className="ra-row">
              <button disabled={data.page <= 1} onClick={() => setPage(data.page - 1)}>
                Previous
              </button>
              Page {data.page} of {data.total_pages}
              <button disabled={data.page >= data.total_pages} onClick={() => setPage(data.page + 1)}>
                Next
              </button>
            </div>
            <details>
              <summary>Filtered column summaries</summary>
              <Table
                rows={data.fields}
                columns={["name", "dtype", "distinct", "missing", "mean", "median", "sd", "minimum", "maximum"]}
              />
            </details>
          </>
        )
      )}
    </Panel>
  );
}
