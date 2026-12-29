import { apiFetch, isPages } from "../http";


import CustomAnalysis from "./CustomAnalysis";
const Workbench = lazy(() => import("../research/Workbench"));
import StatisticalResearch from "./StatisticalResearch";
import ResearchIntelligence from "./ResearchIntelligence";
import { lazy, Suspense, useEffect, useState } from "react";
import {
  FolderKanban, Shapes, Workflow, FlaskConical, BookOpen, Sparkles, Globe,
  Activity,
  ArrowLeft,
  ArrowUpRight,
  BarChart3,
  Bell,
  CheckCircle2,
  Database,
  Download,
  FileBarChart,
  FileText,
  HeartPulse,
  LayoutDashboard,
  Menu,
  Microscope,
  Search,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Users,
  X,
  TableProperties,
} from "lucide-react";

import "./Dashboard.css";

// ==================================================
// NAVIGATION
// ==================================================



const navigation = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "projects", label: "Projects", icon: FolderKanban },
  { id: "data", label: "Data Workspace", icon: Database },
  { id: "explorer", label: "Dataset Explorer", icon: TableProperties },
  { id: "quality", label: "Data Quality", icon: ShieldCheck },
  { id: "hospital", label: "Hospital Intelligence", icon: HeartPulse },
  { id: "public-health", label: "Public Health", icon: Users },
  { id: "population", label: "Population & Capacity", icon: Globe },
  { id: "outcomes", label: "Clinical Outcomes", icon: Activity },
  { id: "research", label: "Research Intelligence", icon: Microscope },
  { id: "statistics", label: "Statistical Research", icon: BarChart3 },
  { id: "custom-analysis", label: "Custom Analysis", icon: SlidersHorizontal },
  { id: "models", label: "Advanced Modelling", icon: FlaskConical },
  { id: "studio", label: "Visualization Studio", icon: Shapes },
  { id: "workflows", label: "Workflow Builder", icon: Workflow },
  { id: "assistant", label: "Research Assistant", icon: Sparkles },
  { id: "reports", label: "Reports", icon: FileBarChart },
  { id: "guide", label: "Guides & Methods", icon: BookOpen },
  { id: "settings", label: "Settings", icon: Settings },
];

const descriptions = {
  projects:"Manage your account, collaborators, datasets and saved research.",
  explorer:"Search, filter and export a subset of your data.",
  quality:"Review flagged fields and preview changes before creating a new version.",
  population:"Explore patient flow, hospital capacity and population measures.",
  models:"Select a cohort and choose a statistical method or predictive model.",
  studio:"Build a figure, inspect a preview and export it for publication.",
  workflows:"Combine preparation, modelling, visualization and reporting in a repeatable study.",
  assistant:"Translate a research question into a proposed analysis for review.",
  guide:"Try the sample studies and explore the assumptions behind the results.",
};

const moduleInfo = {
  overview: {
    eyebrow: "PLATFORM OVERVIEW",
    title: "Analytics Overview",
    description:
      "Your central workspace for healthcare data and biomedical intelligence.",
  },
  hospital: {
    eyebrow: "HEALTHCARE ANALYTICS",
    title: "Hospital Intelligence",
    description:
      "Explore hospital utilization, patient distributions and healthcare performance indicators.",
  },
  outcomes: {
    eyebrow: "CLINICAL OUTCOME ANALYTICS",
    title: "Clinical Outcomes",
    description:
    "Explore patient outcome distributions, readmission patterns and diagnosis-wise clinical statistics.",
  },

  research: {
    eyebrow: "SCIENTIFIC DISCOVERY",
    title: "Research Intelligence",
    description:
      "A computational workspace for biomedical datasets and scientific analysis.",
  },
  "public-health": {
    eyebrow: "POPULATION ANALYTICS",
    title: "Public Health Intelligence",
    description:
      "Explore descriptive demographic and disease indicators from your dataset.",
  },
  data: {
    eyebrow: "DATA MANAGEMENT",
    title: "Data Workspace",
    description:
      "Inspect dataset records, schema and data quality.",
  },
  reports: {
    eyebrow: "ANALYTICAL OUTPUTS",
    title: "Reports Centre",
    description:
      "Review analytical results and export dataset reports.",
  },
  settings: {
    eyebrow: "WORKSPACE CONFIGURATION",
    title: "Settings",
    description:
      "Manage your local dashboard preferences and workspace configuration.",
  },
};

// ==================================================
// API CONFIGURATION
// ==================================================

const API = {
  overview: "/api/analytics/overview",
  hospital: "/api/analytics/hospital",
  patients: "/api/analytics/patients",
  diseases: "/api/analytics/diseases",
  outcomes: "/api/analytics/outcomes",
  quality: "/api/analytics/data-quality",
  dataset: "/api/dataset",
};

async function fetchJSON(url) {
  const response = await apiFetch(url);

  if (!response.ok) {
    throw new Error(`Request failed (${response.status}): ${url}`);
  }

  const result = await response.json();

  if (result.status === "error") {
    throw new Error(result.message || "API returned an error.");
  }

  return result;
}

// ==================================================
// GENERAL HELPERS
// ==================================================

function formatNumber(value, decimals = 0) {
  if (
    value === null ||
    value === undefined ||
    !Number.isFinite(Number(value))
  ) {
    return "—";
  }

  return Number(value).toLocaleString("en-IN", {
    maximumFractionDigits: decimals,
    minimumFractionDigits: decimals,
  });
}

function formatCurrency(value) {
  if (
    value === null ||
    value === undefined ||
    !Number.isFinite(Number(value))
  ) {
    return "—";
  }

  return `₹${Number(value).toLocaleString("en-IN", {
    maximumFractionDigits: 0,
  })}`;
}

function titleCase(value) {
  return String(value ?? "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function getArray(value) {
  return Array.isArray(value) ? value : [];
}

function getErrorMessage(error) {
  return error instanceof Error
    ? error.message
    : "Unable to load data.";
}

function getPercentage(value) {
  const number = Number(value);

  return Number.isFinite(number)
    ? `${number.toFixed(1)}%`
    : "—";
}

// ==================================================
// SHARED COMPONENTS
// ==================================================

function SourceBadge({ isUploaded = false }) {
  return (
    <span className="preview-badge">
      {isUploaded
          ? (isPages ? "LOCAL FILE · THIS TAB" : "UPLOADED DATA · LIVE API")
        : (isPages ? "SYNTHETIC DEMO" : "SYNTHETIC DATA · LIVE API")}
    </span>
  );
}

function MetricCard({ icon: Icon, label, value, detail }) {
  return (
    <article className="ha-metric-card">
      <div className="ha-metric-top">
        <span className="ha-metric-icon">
          <Icon size={19} />
        </span>

        <span className="ha-metric-detail">
          {detail}
        </span>
      </div>

      <div className="ha-metric-value">
        {value ?? "—"}
      </div>

      <div className="ha-metric-label">
        {label}
      </div>
    </article>
  );
}

function LoadingState({
  message = "Loading analytical data...",
}) {
  return (
    <div className="ha-notice">
      <Activity size={19} />

      <div>
        <strong>{message}</strong>
        <p>
          Preparing your dashboard.
        </p>
      </div>
    </div>
  );
}

function ErrorState({ message, onRetry }) {
  return (
    <div className="ha-notice">
      <ShieldCheck size={19} />

      <div>
        <strong>Unable to load analytical data</strong>
        <p>{message}</p>

        {onRetry && (
          <button
            className="ha-export-button"
            onClick={onRetry}
          >
            Retry connection
          </button>
        )}
      </div>
    </div>
  );
}

function EmptyState({
  message = "No data available.",
}) {
  return (
    <div className="ha-empty-row">
      {message}
    </div>
  );
}

function DataNotice({
  children,
  isUploaded = false,
}) {
  return (
    <div className="ha-notice">
      <ShieldCheck size={19} />

      <div>
        <strong>
          {isUploaded
            ? (isPages ? "Local file analysis" : "Uploaded dataset analysis")
            : "Demonstration dataset"}
        </strong>

        <p>
          {children ||
            (isUploaded
              ? "Results are calculated from the currently uploaded healthcare dataset."
              : "Results are calculated from synthetic data for software demonstration and testing.")}
        </p>
      </div>
    </div>
  );
}

// ==================================================
// DISTRIBUTION CHART
// ==================================================

function DistributionChart({
  items,
  labelKey,
  valueKey,
  valueLabel = "Records",
}) {
  const values = getArray(items).filter((item) =>
    Number.isFinite(Number(item?.[valueKey]))
  );

  if (!values.length) {
    return (
      <EmptyState message="No distribution results available." />
    );
  }

  const maximum = Math.max(
    ...values.map((item) => Number(item[valueKey])),
    1
  );

  return (
    <div className="ha-workflow-list">
      {values.map((item, index) => {
        const value = Number(item[valueKey]);
        const percentage = Math.max(
          0,
          Math.min(100, (value / maximum) * 100)
        );

        return (
          <div
            className="ha-workflow-item"
            key={`${item[labelKey]}-${index}`}
          >
            <span>
              {String(index + 1).padStart(2, "0")}
            </span>

            <div style={{ flex: 1, minWidth: 0 }}>
              <strong>
                {titleCase(item[labelKey])}
              </strong>

              <div
                style={{
                  height: "5px",
                  background: "rgba(255,255,255,0.08)",
                  borderRadius: "10px",
                  marginTop: "8px",
                  overflow: "hidden",
                }}
              >
                <div
                  style={{
                    width: `${percentage}%`,
                    height: "100%",
                    background: "#e6a928",
                    borderRadius: "10px",
                    transition: "width 0.4s ease",
                  }}
                />
              </div>
            </div>

            <span className="ha-workflow-status">
              {formatNumber(value)}
            </span>
          </div>
        );
      })}

      <p className="ha-panel-description">
        {valueLabel} · Relative bar lengths show the distribution.
      </p>
    </div>
  );
}

// ==================================================
// MONTHLY ADMISSIONS CHART
// ==================================================

function TrendChart({ items }) {
  const values = getArray(items);

  if (!values.length) {
    return (
      <EmptyState message="No monthly trend data is available." />
    );
  }

  const maximum = Math.max(
    ...values.map((item) => Number(item.admissions) || 0),
    1
  );

  const width = 600;
  const height = 190;
  const padding = 12;

  const points = values.map((item, index) => {
    const x =
      values.length === 1
        ? width / 2
        : padding +
          (index / (values.length - 1)) *
            (width - padding * 2);

    const value = Number(item.admissions) || 0;

    const y =
      height -
      padding -
      (value / maximum) *
        (height - padding * 2);

    return {
      x,
      y,
      label: item.month,
      value,
    };
  });

  const linePath = points
    .map(
      (point, index) =>
        `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`
    )
    .join(" ");

  const areaPath =
    `${linePath} L ${points[points.length - 1].x} ${height} L ${points[0].x} ${height} Z`;

  return (
    <div className="ha-trend-chart">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="none"
        role="img"
        aria-label="Monthly hospital admissions"
      >
        <defs>
          <linearGradient
            id="haLiveTrendFill"
            x1="0"
            y1="0"
            x2="0"
            y2="1"
          >
            <stop
              offset="0%"
              stopColor="#e6a928"
              stopOpacity="0.28"
            />

            <stop
              offset="100%"
              stopColor="#e6a928"
              stopOpacity="0"
            />
          </linearGradient>
        </defs>

        {[35, 80, 125, 170].map((y) => (
          <line
            key={y}
            x1="0"
            y1={y}
            x2={width}
            y2={y}
            className="ha-chart-grid"
          />
        ))}

        <path
          d={areaPath}
          fill="url(#haLiveTrendFill)"
        />

        <path
          d={linePath}
          className="ha-chart-line"
        />

        {points.map((point, index) => (
          <circle
            key={`${point.label}-${index}`}
            cx={point.x}
            cy={point.y}
            r="3"
            fill="#e6a928"
          >
            <title>
              {point.label}: {point.value} admissions
            </title>
          </circle>
        ))}
      </svg>

      <div className="ha-chart-axis">
        {points.map((point, index) => (
          <span key={`${point.label}-${index}`}>
            {point.label}
          </span>
        ))}
      </div>
    </div>
  );
}

// ==================================================
// DATA TABLE
// ==================================================

function DataTable({
  fields,
  records,
  totalRecords,
  page,
  perPage,
  onPageChange,
  loading,
}) {
  const columns = fields?.length ? fields.map(key=>[key,titleCase(key)]) : [
    ["patient_id", "Record ID"],
    ["age", "Age"],
    ["gender", "Gender"],
    ["diagnosis", "Diagnosis"],
    ["department", "Department"],
    ["admission_type", "Admission"],
    ["length_of_stay", "Stay (days)"],
    ["treatment_cost", "Cost"],
    ["outcome", "Outcome"],
  ];

  const totalPages = Math.max(
    1,
    Math.ceil(totalRecords / perPage)
  );

  return (
    <div className="ha-table-wrap">
      <table className="ha-data-table">
        <thead>
          <tr>
            {columns.map(([key, label]) => (
              <th key={key}>{label}</th>
            ))}
          </tr>
        </thead>

        <tbody>
          {loading ? (
            <tr>
              <td
                colSpan={columns.length}
                className="ha-empty-row"
              >
                Loading records...
              </td>
            </tr>
          ) : records.length ? (
            records.map((record, index) => (
              <tr key={index}>
                {columns.map(([key]) => (
                  <td
                    key={key}
                    className={
                      key === "patient_id"
                        ? "ha-record-id"
                        : ""
                    }
                  >
                    {!fields && key === "treatment_cost" && record[key]!=null
                      ? formatCurrency(record[key])
                      : String(record[key] ?? "—")}
                  </td>
                ))}
              </tr>
            ))
          ) : (
            <tr>
              <td
                colSpan={columns.length}
                className="ha-empty-row"
              >
                No matching dataset records.
              </td>
            </tr>
          )}
        </tbody>
      </table>

      <div className="ha-table-foot">
        <span>
          {formatNumber(totalRecords)} matching records
        </span>

        <div
          style={{
            display: "flex",
            gap: "10px",
            alignItems: "center",
          }}
        >
          <button
            className="ha-export-button"
            disabled={page <= 1 || loading}
            onClick={() => onPageChange(page - 1)}
          >
            Previous
          </button>

          <span>
            {page} / {totalPages}
          </span>

          <button
            className="ha-export-button"
            disabled={page >= totalPages || loading}
            onClick={() => onPageChange(page + 1)}
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}

// ==================================================
// OVERVIEW
// ==================================================

function OverviewContent({
  overview,
  hospital,
  dataset,
  records,
  recordTotal,
  page,
  perPage,
  onPageChange,
  recordsLoading,
  onNavigate,
}) {
  if (!overview) return <LoadingState />;

  const stats = overview.hospital_statistics || {};

  const isUploaded = dataset?.data_type === "uploaded";

  return (
    <>
      <DataNotice isUploaded={isUploaded}>
        {isUploaded
          ? "These results are calculated from your uploaded healthcare dataset. Interpret them according to the dataset's sampling and quality limitations."
          : "These results are calculated from the project's synthetic healthcare dataset. They are for software demonstration and testing, not clinical evidence."}
      </DataNotice>

      <div className="ha-metrics-grid">
        <MetricCard
          icon={Database}
          label="Dataset records"
          value={formatNumber(overview.total_records)}
            detail={isPages ? (isUploaded ? "LOCAL FILE" : "SYNTHETIC") : "LIVE API"}
        />

        <MetricCard icon={HeartPulse} label="Average hospital stay"
          value={formatNumber(stats.average_stay, 2) + " days"} detail="MEAN" />
        <MetricCard icon={Activity} label="Readmission"
          value={formatNumber(overview.readmission_statistics?.readmission_rate, 2) + "%"} detail="RETURN VISITS" />
        <MetricCard icon={ShieldCheck} label="Recovery rate"
          value={formatNumber(overview.outcome_rates?.recovered_rate, 2) + "%"} detail="OUTCOME" />
      </div>

      <div className="ha-content-grid">
        <section className="ha-panel ha-panel-large">
          <div className="ha-panel-heading">
            <div>
              <span className="ha-panel-kicker">
                HOSPITAL UTILIZATION
              </span>

              <h3>Monthly admissions</h3>
            </div>

            <SourceBadge isUploaded={isUploaded} />
          </div>

          <TrendChart
            items={hospital?.data?.monthly_admissions}
          />
        </section>

        <section className="ha-panel">
          <div className="ha-panel-heading">
            <div>
              <span className="ha-panel-kicker">
                WORKSPACE
              </span>

              <h3>Quick access</h3>
            </div>

            <ArrowUpRight size={18} />
          </div>

          <div className="ha-quick-links">
            {[
              [
                "hospital",
                HeartPulse,
                "Hospital analytics",
                "Explore hospital performance",
              ],
              [
                "research",
                Microscope,
                "Research workspace",
                "Explore research capabilities",
              ],
              [
                "data",
                Database,
                "Data workspace",
                "Inspect dataset records",
              ],
              [
                "reports",
                FileText,
                "Reports centre",
                "Review analytical summaries",
              ],
            ].map(([id, Icon, title, description]) => (
              <button
                key={id}
                onClick={() => onNavigate(id)}
              >
                <span>
                  <Icon size={18} />
                </span>

                <div>
                  <strong>{title}</strong>
                  <small>{description}</small>
                </div>

                <ArrowUpRight size={16} />
              </button>
            ))}
          </div>
        </section>
      </div>

      <section className="ha-panel">
        <div className="ha-panel-heading">
          <div>
            <span className="ha-panel-kicker">
              DATASET INSPECTION
            </span>

            <h3>Actual dataset records</h3>
          </div>

          <SourceBadge isUploaded={isUploaded} />
        </div>

        <DataTable
          fields={dataset?.healthcare===false ? dataset.column_names : null}
          records={records}
          totalRecords={recordTotal}
          page={page}
          perPage={perPage}
          onPageChange={onPageChange}
          loading={recordsLoading}
        />
      </section>
    </>
  );
}

// ==================================================
// HOSPITAL INTELLIGENCE
// ==================================================

function HospitalContent({
  hospital,
  dataset,
}) {
  const data = hospital?.data || {};

  const stats = data.hospital_statistics || {};
  const departments = getArray(data.department_analysis);
  const monthlyAdmissions = getArray(data.monthly_admissions);
  const monthlyCosts = getArray(data.monthly_cost_trends);
  const admissionTypes = getArray(data.admission_distribution);
  const stayDistribution = getArray(data.stay_distribution);

  const utilization = data.utilization_summary || {};
  const coverage = data.data_coverage || {};

  const isUploaded = dataset?.data_type === "uploaded";

  const hasData =
    Number(stats.total_records || 0) > 0;

  const coverageItems = [
    ["Department", coverage.department_coverage],
    ["Admission date", coverage.date_coverage],
    ["Length of stay", coverage.stay_coverage],
    ["Treatment cost", coverage.cost_coverage],
  ];

  if (!hospital) {
    return <LoadingState message="Loading hospital intelligence..." />;
  }

  return (
    <>
      <DataNotice isUploaded={isUploaded}>
        {isUploaded
          ? "Hospital indicators are calculated from your uploaded dataset. These are descriptive operational statistics, not clinical quality assessments."
          : "Hospital indicators are calculated from synthetic demonstration data. They do not represent actual hospital operations."}
      </DataNotice>

      {!hasData ? (
        <EmptyState message="No hospital analytics are available. Load a valid healthcare dataset to continue." />
      ) : (
        <>
          {/* HOSPITAL METRICS */}

          <div className="ha-metrics-grid">
            <MetricCard
              icon={Activity}
              label="Total admissions"
              value={formatNumber(stats.total_records)}
              detail="RECORDS ANALYSED"
            />

            <MetricCard
              icon={HeartPulse}
              label="Average length of stay"
              value={`${formatNumber(stats.average_stay, 1)} days`}
              detail={`${formatNumber(stats.valid_stay_records)} VALID RECORDS`}
            />

            <MetricCard
              icon={BarChart3}
              label="Total treatment cost"
              value={formatCurrency(stats.total_treatment_cost)}
              detail="COMBINED COST"
            />

            <MetricCard
              icon={FileBarChart}
              label="Average treatment cost"
              value={formatCurrency(stats.average_treatment_cost)}
              detail={`${formatNumber(stats.valid_cost_records)} VALID RECORDS`}
            />
          </div>

          {/* DISTRIBUTIONS */}

          <div className="ha-content-grid">
            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    WORKLOAD ANALYSIS
                  </span>

                  <h3>Department workload</h3>
                </div>
              </div>

              <p className="ha-panel-description">
                Admission volume across hospital departments.
              </p>

              <DistributionChart
                items={departments}
                labelKey="department"
                valueKey="records"
                valueLabel="Admissions"
              />
            </section>

            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    ADMISSION ANALYSIS
                  </span>

                  <h3>Admission categories</h3>
                </div>
              </div>

              <p className="ha-panel-description">
                Distribution of admission types.
              </p>

              <DistributionChart
                items={admissionTypes}
                labelKey="admission_type"
                valueKey="count"
                valueLabel="Admissions"
              />
            </section>
          </div>

          {/* TIME AND STAY ANALYSIS */}

          <div className="ha-content-grid">
            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    TEMPORAL ANALYSIS
                  </span>

                  <h3>Monthly admissions</h3>
                </div>
              </div>

              <TrendChart items={monthlyAdmissions} />
            </section>

            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    PATIENT STAY ANALYSIS
                  </span>

                  <h3>Length of stay</h3>
                </div>
              </div>

              <DistributionChart
                items={stayDistribution}
                labelKey="stay_range"
                valueKey="count"
                valueLabel="Patients"
              />
            </section>
          </div>

          {/* MONTHLY COST ANALYSIS */}

          <section className="ha-panel">
            <div className="ha-panel-heading">
              <div>
                <span className="ha-panel-kicker">
                  FINANCIAL ANALYSIS
                </span>

                <h3>Monthly treatment costs</h3>
              </div>
            </div>

            <p className="ha-panel-description">
              Monthly expenditure, average cost and admission volume.
            </p>

            <div className="ha-table-wrap">
              <table className="ha-data-table">
                <thead>
                  <tr>
                    <th>Month</th>
                    <th>Admissions</th>
                    <th>Total cost</th>
                    <th>Average cost</th>
                  </tr>
                </thead>

                <tbody>
                  {monthlyCosts.length ? (
                    monthlyCosts.map((item, index) => (
                      <tr key={`${item.month}-${index}`}>
                        <td>{item.month}</td>
                        <td>{formatNumber(item.records)}</td>
                        <td>{formatCurrency(item.total_cost)}</td>
                        <td>{formatCurrency(item.average_cost)}</td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={4}>
                        No monthly cost data available.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {/* DEPARTMENT PERFORMANCE */}

          <section className="ha-panel">
            <div className="ha-panel-heading">
              <div>
                <span className="ha-panel-kicker">
                  DEPARTMENT BENCHMARKING
                </span>

                <h3>Department performance</h3>
              </div>
            </div>

            <p className="ha-panel-description">
              Compare workload, expenditure and patient stay across departments.
            </p>

            <div className="ha-table-wrap">
              <table className="ha-data-table">
                <thead>
                  <tr>
                    <th>Department</th>
                    <th>Admissions</th>
                    <th>Workload</th>
                    <th>Average stay</th>
                    <th>Total cost</th>
                    <th>Average cost</th>
                  </tr>
                </thead>

                <tbody>
                  {departments.length ? (
                    departments.map((item, index) => (
                      <tr key={`${item.department}-${index}`}>
                        <td>{item.department}</td>

                        <td>{formatNumber(item.records)}</td>

                        <td>
                          {getPercentage(item.workload_percentage)}
                        </td>

                        <td>
                          {formatNumber(item.average_stay, 1)} days
                        </td>

                        <td>
                          {formatCurrency(item.total_cost)}
                        </td>

                        <td>
                          {formatCurrency(item.average_cost)}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={6}>
                        No department data available.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {/* OPERATIONAL INSIGHTS AND COVERAGE */}

          <div className="ha-content-grid">
            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    OPERATIONAL INSIGHTS
                  </span>

                  <h3>Hospital utilization</h3>
                </div>
              </div>

              <div className="ha-workflow-list">
                <div className="ha-workflow-item">
                  <span>01</span>
                  <strong>Highest workload department</strong>
                  <span className="ha-workflow-status">
                    {utilization.highest_workload_department || "N/A"}
                  </span>
                </div>

                <div className="ha-workflow-item">
                  <span>02</span>
                  <strong>Highest cost department</strong>
                  <span className="ha-workflow-status">
                    {utilization.highest_cost_department || "N/A"}
                  </span>
                </div>

                <div className="ha-workflow-item">
                  <span>03</span>
                  <strong>Longest average stay</strong>
                  <span className="ha-workflow-status">
                    {utilization.longest_average_stay_department || "N/A"}
                  </span>
                </div>

                <div className="ha-workflow-item">
                  <span>04</span>
                  <strong>Departments analysed</strong>
                  <span className="ha-workflow-status">
                    {formatNumber(utilization.departments_analysed)}
                  </span>
                </div>
              </div>
            </section>

            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    DATA QUALITY
                  </span>

                  <h3>Data coverage</h3>
                </div>
              </div>

              <p className="ha-panel-description">
                Completeness of the fields used for hospital analysis.
              </p>

              <div className="ha-workflow-list">
                {coverageItems.map(([label, value], index) => (
                  <div
                    className="ha-workflow-item"
                    key={label}
                  >
                    <span>
                      {String(index + 1).padStart(2, "0")}
                    </span>

                    <strong>{label}</strong>

                    <span className="ha-workflow-status">
                      {getPercentage(value)}
                    </span>
                  </div>
                ))}
              </div>
            </section>
          </div>
        </>
      )}
    </>
  );
}

// ==================================================
// CLINICAL OUTCOMES INTELLIGENCE
// ==================================================

function OutcomesContent({ outcomes, dataset }) {
  if (!outcomes) {
    return (
      <LoadingState message="Loading clinical outcome analytics..." />
    );
  }

  const data = outcomes.data || {};

  const outcomeDistribution = getArray(
    data.outcome_distribution
  );

  const outcomeRates = data.outcome_rates || {};

  const readmission = data.readmission_distribution || {};

  const diagnosisOutcomes = getArray(
    data.outcome_by_diagnosis
  );

  const diagnosisReadmission = getArray(
    data.readmission_by_diagnosis
  );

  const summary = data.readmission_summary || {};

  const coverage = data.data_coverage || {};

  const isUploaded = dataset?.data_type === "uploaded";

  const hasOutcomeData =
    Number(data.valid_outcome_records || 0) > 0;

  const outcomeMetrics = [
    {
      label: "Recovered rate",
      value: outcomeRates.recovered_rate,
      detail: "RECORDED OUTCOMES",
    },
    {
      label: "Stable rate",
      value: outcomeRates.stable_rate,
      detail: "RECORDED OUTCOMES",
    },
    {
      label: "Critical rate",
      value: outcomeRates.critical_rate,
      detail: "RECORDED OUTCOMES",
    },
    {
      label: "Deceased rate",
      value: outcomeRates.deceased_rate,
      detail: "RECORDED OUTCOMES",
    },
  ];

  return (
    <>
      <DataNotice isUploaded={isUploaded}>
        {isUploaded
          ? "Outcome and readmission indicators are calculated from your uploaded dataset. They are descriptive statistics and should not be interpreted as individual clinical predictions."
          : "These clinical outcome and readmission results use synthetic demonstration data. They do not represent actual patient outcomes or hospital performance."}
      </DataNotice>

      {!hasOutcomeData ? (
        <EmptyState message="No valid patient outcome records are available in this dataset." />
      ) : (
        <>
          {/* OVERALL OUTCOME METRICS */}

          <div className="ha-metrics-grid">
            <MetricCard
              icon={Database}
              label="Total patient records"
              value={formatNumber(data.total_records)}
              detail="RECORDS ANALYSED"
            />

            <MetricCard
              icon={CheckCircle2}
              label="Valid outcome records"
              value={formatNumber(data.valid_outcome_records)}
              detail={`${getPercentage(coverage.outcome_coverage)} COVERAGE`}
            />

            <MetricCard
              icon={HeartPulse}
              label="Readmission rate"
              value={getPercentage(readmission.readmission_rate)}
              detail={`${formatNumber(readmission.readmitted)} READMITTED`}
            />

            <MetricCard
              icon={Activity}
              label="Not readmitted"
              value={getPercentage(readmission.not_readmitted_rate)}
              detail={`${formatNumber(readmission.not_readmitted)} RECORDS`}
            />
          </div>

          {/* OUTCOME RATE CARDS */}

          <section className="ha-panel">
            <div className="ha-panel-heading">
              <div>
                <span className="ha-panel-kicker">
                  PATIENT OUTCOME INDICATORS
                </span>

                <h3>Recorded outcome rates</h3>
              </div>

              <SourceBadge isUploaded={isUploaded} />
            </div>

            <p className="ha-panel-description">
              Percentage distribution among records with a valid outcome.
            </p>

            <div className="ha-metrics-grid">
              {outcomeMetrics.map((item) => (
                <MetricCard
                  key={item.label}
                  icon={HeartPulse}
                  label={item.label}
                  value={getPercentage(item.value)}
                  detail={item.detail}
                />
              ))}
            </div>
          </section>

          {/* OUTCOME DISTRIBUTION */}

          <div className="ha-content-grid">
            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    OUTCOME DISTRIBUTION
                  </span>

                  <h3>Patient outcome categories</h3>
                </div>
              </div>

              <p className="ha-panel-description">
                Number of records in each recorded outcome category.
              </p>

              <DistributionChart
                items={outcomeDistribution}
                labelKey="outcome"
                valueKey="count"
                valueLabel="Patient records"
              />
            </section>

            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    READMISSION ANALYSIS
                  </span>

                  <h3>Readmission distribution</h3>
                </div>
              </div>

              <p className="ha-panel-description">
                Comparison of readmitted and non-readmitted records.
              </p>

              <DistributionChart
                items={[
                  {
                    category: "Readmitted",
                    count: readmission.readmitted,
                  },
                  {
                    category: "Not readmitted",
                    count: readmission.not_readmitted,
                  },
                ]}
                labelKey="category"
                valueKey="count"
                valueLabel="Patient records"
              />

              <div className="ha-workflow-list">
                <div className="ha-workflow-item">
                  <span>01</span>
                  <strong>Valid readmission records</strong>
                  <span className="ha-workflow-status">
                    {formatNumber(readmission.valid_records)}
                  </span>
                </div>

                <div className="ha-workflow-item">
                  <span>02</span>
                  <strong>Invalid readmission records</strong>
                  <span className="ha-workflow-status">
                    {formatNumber(readmission.invalid_records)}
                  </span>
                </div>
              </div>
            </section>
          </div>

          {/* DIAGNOSIS-WISE READMISSION */}

          <section className="ha-panel">
            <div className="ha-panel-heading">
              <div>
                <span className="ha-panel-kicker">
                  DIAGNOSIS-WISE ANALYSIS
                </span>

                <h3>Readmission by diagnosis</h3>
              </div>

              <BarChart3 size={20} />
            </div>

            <p className="ha-panel-description">
              Compare recorded readmission percentages across diagnosis
              categories. These are descriptive comparisons, not adjusted
              clinical risk estimates.
            </p>

            <DistributionChart
              items={diagnosisReadmission}
              labelKey="diagnosis"
              valueKey="readmission_rate"
              valueLabel="Readmission rate (%)"
            />

            <div className="ha-table-wrap">
              <table className="ha-data-table">
                <thead>
                  <tr>
                    <th>Diagnosis</th>
                    <th>Valid records</th>
                    <th>Readmitted</th>
                    <th>Not readmitted</th>
                    <th>Readmission rate</th>
                  </tr>
                </thead>

                <tbody>
                  {diagnosisReadmission.length ? (
                    diagnosisReadmission.map((item, index) => (
                      <tr key={`${item.diagnosis}-${index}`}>
                        <td>{item.diagnosis}</td>
                        <td>{formatNumber(item.valid_records)}</td>
                        <td>{formatNumber(item.readmitted)}</td>
                        <td>{formatNumber(item.not_readmitted)}</td>
                        <td>
                          {getPercentage(item.readmission_rate)}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={5}>
                        No diagnosis-wise readmission data available.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {/* DIAGNOSIS-WISE OUTCOMES */}

          <section className="ha-panel">
            <div className="ha-panel-heading">
              <div>
                <span className="ha-panel-kicker">
                  CLINICAL OUTCOME COMPARISON
                </span>

                <h3>Outcomes across diagnoses</h3>
              </div>

              <Activity size={20} />
            </div>

            <p className="ha-panel-description">
              Recorded outcome counts and within-diagnosis percentages.
            </p>

            <div className="ha-table-wrap">
              <table className="ha-data-table">
                <thead>
                  <tr>
                    <th>Diagnosis</th>
                    <th>Total records</th>
                    <th>Recovered</th>
                    <th>Stable</th>
                    <th>Critical</th>
                    <th>Deceased</th>
                  </tr>
                </thead>

                <tbody>
                  {diagnosisOutcomes.length ? (
                    diagnosisOutcomes.map((item, index) => (
                      <tr key={`${item.diagnosis}-${index}`}>
                        <td>{item.diagnosis}</td>

                        <td>
                          {formatNumber(item.total_records)}
                        </td>

                        <td>
                          {formatNumber(item.Recovered)}
                          <small style={{ display: "block", opacity: 0.65 }}>
                            {getPercentage(item.recovered_percentage)}
                          </small>
                        </td>

                        <td>
                          {formatNumber(item.Stable)}
                          <small style={{ display: "block", opacity: 0.65 }}>
                            {getPercentage(item.stable_percentage)}
                          </small>
                        </td>

                        <td>
                          {formatNumber(item.Critical)}
                          <small style={{ display: "block", opacity: 0.65 }}>
                            {getPercentage(item.critical_percentage)}
                          </small>
                        </td>

                        <td>
                          {formatNumber(item.Deceased)}
                          <small style={{ display: "block", opacity: 0.65 }}>
                            {getPercentage(item.deceased_percentage)}
                          </small>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={6}>
                        No diagnosis-wise outcome data available.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {/* READMISSION INSIGHTS */}

          <div className="ha-content-grid">
            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    READMISSION INSIGHTS
                  </span>

                  <h3>Diagnosis comparison</h3>
                </div>
              </div>

              <div className="ha-workflow-list">
                <div className="ha-workflow-item">
                  <span>01</span>
                  <strong>Diagnoses analysed</strong>
                  <span className="ha-workflow-status">
                    {formatNumber(summary.diagnoses_analysed)}
                  </span>
                </div>

                <div className="ha-workflow-item">
                  <span>02</span>
                  <strong>Highest recorded rate</strong>
                  <span className="ha-workflow-status">
                    {summary.highest_readmission_diagnosis || "—"}
                  </span>
                </div>

                <div className="ha-workflow-item">
                  <span>03</span>
                  <strong>Highest readmission rate</strong>
                  <span className="ha-workflow-status">
                    {getPercentage(summary.highest_readmission_rate)}
                  </span>
                </div>

                <div className="ha-workflow-item">
                  <span>04</span>
                  <strong>Lowest recorded rate</strong>
                  <span className="ha-workflow-status">
                    {summary.lowest_readmission_diagnosis || "—"}
                  </span>
                </div>

                <div className="ha-workflow-item">
                  <span>05</span>
                  <strong>Lowest readmission rate</strong>
                  <span className="ha-workflow-status">
                    {getPercentage(summary.lowest_readmission_rate)}
                  </span>
                </div>
              </div>
            </section>

            <section className="ha-panel">
              <div className="ha-panel-heading">
                <div>
                  <span className="ha-panel-kicker">
                    DATA COVERAGE
                  </span>

                  <h3>Outcome data quality</h3>
                </div>

                <ShieldCheck size={20} />
              </div>

              <div className="ha-workflow-list">
                {[
                  ["Outcome coverage", coverage.outcome_coverage],
                  ["Readmission coverage", coverage.readmission_coverage],
                  ["Diagnosis coverage", coverage.diagnosis_coverage],
                ].map(([label, value], index) => (
                  <div
                    className="ha-workflow-item"
                    key={label}
                  >
                    <span>
                      {String(index + 1).padStart(2, "0")}
                    </span>

                    <strong>{label}</strong>

                    <span className="ha-workflow-status">
                      {getPercentage(value)}
                    </span>
                  </div>
                ))}

                <div className="ha-workflow-item">
                  <span>04</span>
                  <strong>Missing outcome records</strong>
                  <span className="ha-workflow-status">
                    {formatNumber(data.missing_outcome_records)}
                  </span>
                </div>
              </div>
            </section>
          </div>
        </>
      )}
    </>
  );
}

// ==================================================
// PUBLIC HEALTH
// ==================================================

function PublicHealthContent({
  patients,
  diseases,
  dataset,
}) {
  if (!patients || !diseases) {
    return <LoadingState />;
  }

  const patientData = patients.data || {};
  const diseaseData = diseases.data || {};
  const ageStats = patientData.age_statistics || {};

  const isUploaded = dataset?.data_type === "uploaded";

  return (
    <>
      <DataNotice isUploaded={isUploaded}>
        These are descriptive demographic and diagnosis distributions
        from the current dataset. They are not representative population
        statistics or disease prevalence estimates.
      </DataNotice>

      <div className="ha-metrics-grid">
        <MetricCard
          icon={Users}
          label="Patient records"
          value={formatNumber(patientData.total_records)}
          detail="DATA RECORDS"
        />

        <MetricCard
          icon={Activity}
          label="Mean patient age"
          value={`${formatNumber(ageStats.mean_age, 1)} years`}
          detail="DESCRIPTIVE"
        />

        <MetricCard
          icon={HeartPulse}
          label="Most common diagnosis"
          value={diseaseData.most_common_diagnosis || "—"}
          detail="IN THIS DATASET"
        />

        <MetricCard
          icon={Database}
          label="Valid age records"
          value={formatNumber(patientData.valid_age_records)}
          detail="DATA QUALITY"
        />
      </div>

      <div className="ha-content-grid">
        <section className="ha-panel">
          <div className="ha-panel-heading">
            <div>
              <span className="ha-panel-kicker">
                DEMOGRAPHIC ANALYSIS
              </span>

              <h3>Gender distribution</h3>
            </div>

            <SourceBadge isUploaded={isUploaded} />
          </div>

          <DistributionChart
            items={patientData.gender_distribution}
            labelKey="category"
            valueKey="count"
            valueLabel="Patient records"
          />
        </section>

        <section className="ha-panel">
          <div className="ha-panel-heading">
            <div>
              <span className="ha-panel-kicker">
                DISEASE ANALYSIS
              </span>

              <h3>Diagnosis distribution</h3>
            </div>

            <SourceBadge isUploaded={isUploaded} />
          </div>

          <DistributionChart
            items={diseaseData.diagnosis_distribution}
            labelKey="diagnosis"
            valueKey="count"
            valueLabel="Patient records"
          />
        </section>
      </div>

      <section className="ha-panel">
        <div className="ha-panel-heading">
          <div>
            <span className="ha-panel-kicker">
              AGE PROFILE
            </span>

            <h3>Age distribution</h3>
          </div>
        </div>

        <DistributionChart
          items={patientData.age_distribution}
          labelKey="age_group"
          valueKey="count"
          valueLabel="Patient records"
        />
      </section>
    </>
  );
}

// ==================================================
// DATA WORKSPACE
// ==================================================

function DataWorkspace({
  dataset,
  quality,
  records,
  recordTotal,
  page,
  perPage,
  onPageChange,
  recordsLoading,
  onUpload,
  onReset,
  uploading,
  uploadMessage,
  uploadError,
}) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [dragging, setDragging] = useState(false);

  const [issuePage, setIssuePage] = useState(1);
  const [issueSeverity, setIssueSeverity] = useState("all");
  const [issueSearch, setIssueSearch] = useState("");

  const [issueData, setIssueData] = useState([]);
  const [issueTotal, setIssueTotal] = useState(0);
  const [issuePages, setIssuePages] = useState(1);

  const [issuesLoading, setIssuesLoading] = useState(false);
  const [issuesError, setIssuesError] = useState("");

  useEffect(() => {
    let cancelled = false;

    const loadIssues = async () => {
      setIssuesLoading(true);
      setIssuesError("");

      try {
        const params = new URLSearchParams({
          page: String(issuePage),
          per_page: "20",
          severity: issueSeverity,
          search: issueSearch,
        });

        const result = await fetchJSON(
          `/api/analytics/data-quality?${params.toString()}`
        );

        if (cancelled) return;

        setIssueData(getArray(result.issues));
        setIssueTotal(Number(result.filtered_issues) || 0);

        setIssuePages(
          Math.max(
            1,
            Number(result.pagination?.total_pages) || 1
          )
        );
      } catch (error) {
        if (cancelled) return;

        setIssueData([]);
        setIssueTotal(0);
        setIssuePages(1);
        setIssuesError(getErrorMessage(error));
      } finally {
        if (!cancelled) {
          setIssuesLoading(false);
        }
      }
    };

    loadIssues();

    return () => {
      cancelled = true;
    };
  }, [issuePage, issueSeverity, issueSearch]);

  if (!dataset) return <LoadingState />;

  const report =
    quality?.report || dataset.quality_report || {};

  const columns = getArray(dataset.column_names);

  const isUploaded =
    dataset.data_type === "uploaded";

  const selectFile = (file) => {
    if (!file) return;

    if (!file.name.toLowerCase().endsWith(".csv")) {
      setSelectedFile(null);
      return;
    }

    setSelectedFile(file);
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setDragging(false);
    selectFile(event.dataTransfer.files?.[0]);
  };

  return (
    <>
      {/* DATASET STATUS */}

      <div className="ha-notice">
        <Database size={19} />

        <div>
          <strong>
            {isUploaded
              ? (isPages ? "Local dataset active" : "Uploaded dataset active")
              : "Demonstration dataset active"}
          </strong>

          <p>
            {isUploaded
              ? "Analytics are calculated from the active dataset."
              : dataset.signed_in ? "Choose a project version above or in Projects. The hospital demo is currently active." : dataset.uploads_enabled
                ? "Use a synthetic CSV to try the analysis tools. Files stay in the local uploads folder. Do not use identifiable patient data."
                : isPages ? "The simulated admissions below stay active until you approve a local file."
                : "This demonstration uses simulated records."}
          </p>
        </div>
      </div>

      {/* DATASET UPLOAD */}

      {dataset.uploads_enabled && <section className="ha-panel">
        <div className="ha-panel-heading">
          <div>
            <span className="ha-panel-kicker">
              DATA INGESTION
            </span>

            <h3>Upload healthcare dataset</h3>
          </div>

          <Download size={20} />
        </div>

        <p className="ha-panel-description">
          Upload a CSV file containing the required healthcare fields.
          Maximum file size: 50 MB.
        </p>

        <div
          className={`ha-upload-zone ${
            dragging ? "ha-upload-active" : ""
          }`}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
        >
          <Database size={30} />

          <strong>Drag and drop your CSV file here</strong>
          <span>or select a file from your computer</span>

          <input
            id="ha-dataset-file"
            type="file"
            accept=".csv,text/csv"
            onChange={(event) =>
              selectFile(event.target.files?.[0])
            }
            style={{ display: "none" }}
          />

          <label
            htmlFor="ha-dataset-file"
            className="ha-export-button"
          >
            Browse CSV files
          </label>
        </div>

        {selectedFile && (
          <div className="ha-upload-file">
            <div>
              <strong>{selectedFile.name}</strong>

              <small>
                {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB
              </small>
            </div>

            <button
              className="ha-export-button"
              onClick={() => setSelectedFile(null)}
              disabled={uploading}
            >
              <X size={15} />
              Remove
            </button>
          </div>
        )}

        <div className="ha-upload-actions">
          <button
            className="ha-export-button"
            disabled={!selectedFile || uploading}
            onClick={async () => {
              const success = await onUpload(selectedFile);

              if (success) {
                setSelectedFile(null);
                setIssuePage(1);
              }
            }}
          >
            <Database size={16} />

            {uploading
              ? "Uploading..."
              : "Upload and analyse"}
          </button>

          <button
            className="ha-export-button"
            disabled={uploading || !isUploaded}
            onClick={onReset}
          >
            <ArrowLeft size={16} />
            Restore demonstration dataset
          </button>
        </div>

        {uploading && (
          <div className="ha-upload-feedback">
            <Activity size={17} />
            Uploading and validating your dataset...
          </div>
        )}

        {uploadMessage && (
          <div className="ha-upload-success">
            <CheckCircle2 size={17} />
            {uploadMessage}
          </div>
        )}

        {uploadError && (
          <div className="ha-upload-error">
            <ShieldCheck size={17} />
            {uploadError}
          </div>
        )}

        <div className="ha-upload-requirements">
          <strong>Required CSV columns</strong>

          <p>
            patient_id, age, gender, diagnosis, department,
            admission_type, admission_date, discharge_date,
            length_of_stay, treatment_cost, readmitted, outcome
          </p>
        </div>
      </section>}

      {/* DATASET METRICS */}

      <div className="ha-metrics-grid">
        <MetricCard
          icon={Database}
          label="Total records"
          value={formatNumber(dataset.records)}
          detail="SOURCE DATASET"
        />

        <MetricCard
          icon={SlidersHorizontal}
          label="Dataset columns"
          value={formatNumber(columns.length)}
          detail="SCHEMA"
        />

        <MetricCard
          icon={ShieldCheck}
          label="Validation"
          value={report.validation_status || "—"}
          detail="QUALITY CHECK"
        />

        <MetricCard
          icon={CheckCircle2}
          label="Data issues"
          value={formatNumber(report.total_issues)}
          detail="VALIDATION REPORT"
        />
      </div>

      {/* DATASET INFORMATION */}

      <section className="ha-panel">
        <div className="ha-panel-heading">
          <div>
            <span className="ha-panel-kicker">
              DATASET INFORMATION
            </span>

            <h3>
              {dataset.dataset_name || "Healthcare dataset"}
            </h3>
          </div>

          <SourceBadge isUploaded={isUploaded} />
        </div>

        <p className="ha-panel-description">
          {dataset.description || "Healthcare dataset."}
        </p>

        <div className="ha-capability-grid">
          {columns.map((column, index) => (
            <div
              className="ha-capability"
              key={column}
            >
              <span>
                {String(index + 1).padStart(2, "0")}
              </span>

              <strong>{column}</strong>

              <small>Dataset field</small>
            </div>
          ))}
        </div>
      </section>

      {/* RECORD PREVIEW */}

      <section className="ha-panel">
        <div className="ha-panel-heading">
          <div>
            <span className="ha-panel-kicker">
              DATA PREVIEW
            </span>

            <h3>Source records</h3>
          </div>

          <SourceBadge isUploaded={isUploaded} />
        </div>

        <DataTable
          fields={dataset?.healthcare===false ? dataset.column_names : null}
          records={records}
          totalRecords={recordTotal}
          page={page}
          perPage={perPage}
          onPageChange={onPageChange}
          loading={recordsLoading}
        />
      </section>

      {/* DATA QUALITY SUMMARY */}

      <section className="ha-panel">
        <div className="ha-panel-heading">
          <div>
            <span className="ha-panel-kicker">
              VALIDATION REPORT
            </span>

            <h3>Data quality summary</h3>
          </div>

          <ShieldCheck size={20} />
        </div>

        <div className="ha-capability-grid">
          {[
            ["Total records", report.total_records],
            ["Records preserved", report.records_preserved],
            ["Total columns", report.total_columns],
            [
              "Missing values",
              Object.values(report.missing_values || {}).reduce(
                (a, b) => a + Number(b || 0),
                0
              ),
            ],
            ["Duplicate rows", report.duplicate_complete_rows],
            ["Duplicate patient IDs", report.duplicate_patient_ids],
            ["Errors", report.errors],
            ["Warnings", report.warnings],
          ].map(([label, value]) => (
            <div
              className="ha-capability"
              key={label}
            >
              <span>{label}</span>
              <strong>{formatNumber(value)}</strong>
              <small>Validation result</small>
            </div>
          ))}
        </div>
      </section>

      {/* DATA QUALITY ISSUE EXPLORER */}

      <section className="ha-panel">
        <div className="ha-panel-heading">
          <div>
            <span className="ha-panel-kicker">
              VALIDATION DETAILS
            </span>

            <h3>Data quality issue explorer</h3>
          </div>

          <ShieldCheck size={20} />
        </div>

        <p className="ha-panel-description">
          Inspect individual validation errors and warnings detected
          during preprocessing.
        </p>

        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: "12px",
            marginBottom: "20px",
          }}
        >
          <input
            type="search"
            placeholder="Search patient, column or issue..."
            value={issueSearch}
            onChange={(event) => {
              setIssueSearch(event.target.value);
              setIssuePage(1);
            }}
            style={{
              flex: "1",
              minWidth: "220px",
              padding: "12px",
              background: "#101010",
              border: "1px solid rgba(255,255,255,0.15)",
              borderRadius: "8px",
              color: "#fff",
            }}
          />

          <select
            value={issueSeverity}
            onChange={(event) => {
              setIssueSeverity(event.target.value);
              setIssuePage(1);
            }}
            style={{
              padding: "12px",
              background: "#101010",
              border: "1px solid rgba(255,255,255,0.15)",
              borderRadius: "8px",
              color: "#fff",
            }}
          >
            <option value="all">All severities</option>
            <option value="error">Errors only</option>
            <option value="warning">Warnings only</option>
          </select>
        </div>

        <p className="ha-panel-description">
          Showing {formatNumber(issueData.length)} of{" "}
          {formatNumber(issueTotal)} matching issues.
        </p>

        <div className="ha-table-wrap">
          <table className="ha-data-table">
            <thead>
              <tr>
                <th>Row index</th>
                <th>Patient ID</th>
                <th>Column</th>
                <th>Issue description</th>
                <th>Severity</th>
              </tr>
            </thead>

            <tbody>
              {issuesLoading ? (
                <tr>
                  <td colSpan={5} className="ha-empty-row">
                    Loading validation issues...
                  </td>
                </tr>
              ) : issuesError ? (
                <tr>
                  <td colSpan={5} className="ha-empty-row">
                    {issuesError}
                  </td>
                </tr>
              ) : issueData.length ? (
                issueData.map((item, index) => {
                  const isError =
                    String(item.severity).toLowerCase() === "error";

                  return (
                    <tr
                      key={`${item.row_index}-${item.column}-${index}`}
                    >
                      <td>{item.row_index ?? "—"}</td>

                      <td className="ha-record-id">
                        {item.patient_id ?? "—"}
                      </td>

                      <td>{item.column ?? "—"}</td>

                      <td>{item.issue ?? "—"}</td>

                      <td>
                        <span
                          style={{
                            display: "inline-block",
                            padding: "5px 9px",
                            borderRadius: "5px",
                            fontSize: "11px",
                            fontWeight: 700,
                            letterSpacing: "0.04em",
                            color: isError ? "#ff7565" : "#f0c46c",
                            background: isError
                              ? "rgba(255,75,36,0.12)"
                              : "rgba(240,182,75,0.12)",
                          }}
                        >
                          {String(
                            item.severity || "unknown"
                          ).toUpperCase()}
                        </span>
                      </td>
                    </tr>
                  );
                })
              ) : (
                <tr>
                  <td colSpan={5} className="ha-empty-row">
                    No validation issues match your filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div
          className="ha-table-foot"
          style={{ marginTop: "18px" }}
        >
          <span>
            Page {issuePage} of {issuePages}
          </span>

          <div style={{ display: "flex", gap: "10px" }}>
            <button
              className="ha-export-button"
              disabled={issuePage <= 1 || issuesLoading}
              onClick={() =>
                setIssuePage((current) => current - 1)
              }
            >
              Previous
            </button>

            <button
              className="ha-export-button"
              disabled={
                issuePage >= issuePages || issuesLoading
              }
              onClick={() =>
                setIssuePage((current) => current + 1)
              }
            >
              Next
            </button>
          </div>
        </div>
      </section>
    </>
  );
}

// ==================================================
// REPORTS
// ==================================================

function ReportsContent({
  overview,
  quality,
  hospital,
  dataset,
}) {
  if (!overview || !quality) {
    return <LoadingState />;
  }

  const report = quality.report || {};
  const hospitalStats =
    overview.hospital_statistics || {};

  const isUploaded =
    dataset?.data_type === "uploaded";

  const exportReport = () => {
    const reportData = {
      report_title: "HealthAnalytics Analytical Report",
      generated_at: new Date().toISOString(),
      data_source: overview.source,
      dataset_name: dataset?.dataset_name || null,
      overview,
      hospital_analysis: hospital?.data || null,
      data_quality: report,
      disclaimer: isUploaded
        ? "Descriptive analysis of the uploaded dataset. Not clinical evidence."
        : "Synthetic demonstration data. Not clinical evidence or real hospital performance.",
    };

    const blob = new Blob(
      [JSON.stringify(reportData, null, 2)],
      { type: "application/json" }
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "healthanalytics-report.json";
    link.click();

    URL.revokeObjectURL(url);
  };

  return (
    <>
      <DataNotice isUploaded={isUploaded}>
        {isUploaded
          ? "Reports summarize analytical results from your uploaded dataset."
          : "Reports summarize the synthetic demonstration dataset. They must not be interpreted as clinical or population-level evidence."}
      </DataNotice>

      <section className="ha-panel">
        <div className="ha-panel-heading">
          <div>
            <span className="ha-panel-kicker">
              GENERATED ANALYTICS
            </span>

            <h3>Dataset summary report</h3>
          </div>

          <FileBarChart size={20} />
        </div>

        <div className="ha-capability-grid">
          {[
            [
              "Dataset records",
              formatNumber(overview.total_records),
            ],
            [
              "Average patient age",
              `${formatNumber(overview.patient_statistics?.mean_age, 2)} years`,
            ],
            [
              "Average hospital stay",
              `${formatNumber(hospitalStats.average_stay, 2)} days`,
            ],
            [
              "Average treatment cost",
              formatCurrency(hospitalStats.average_treatment_cost),
            ],
            [
              "Most common diagnosis",
              overview.most_common_diagnosis || "—",
            ],
            [
              "Readmission rate",
              `${formatNumber(overview.readmission_statistics?.readmission_rate, 2)}%`,
            ],
            [
              "Data validation",
              report.validation_status || "—",
            ],
            [
              "Total data issues",
              formatNumber(report.total_issues),
            ],
          ].map(([label, value]) => (
            <div
              className="ha-capability"
              key={label}
            >
              <span>{label}</span>
              <strong>{value}</strong>

            </div>
          ))}
        </div>

        <button
          className="ha-export-button"
          onClick={exportReport}
        >
          <Download size={16} />
          Export JSON report
        </button>
        <a className="ha-export-button" href="#/statistics">Statistical reports</a>
        <a className="ha-export-button" href="#/custom-analysis">Custom reports</a>
      </section>

      <section className="ha-panel">
        <div className="ha-panel-heading">
          <div>
            <span className="ha-panel-kicker">
              DATA QUALITY
            </span>

            <h3>Validation status</h3>
          </div>

          <CheckCircle2 size={20} />
        </div>

        <p className="ha-panel-description">
          Validation status: {report.validation_status || "Not available"}.
          {" "}
          {formatNumber(report.total_issues)} total issues were reported.
        </p>
      </section>
    </>
  );
}

// ==================================================
// SETTINGS
// ==================================================

function SettingsContent({
  lightMode, setLightMode,
  compactMode,
  setCompactMode,
  apiStatus,
  dataset,
}) {
  return (
    <section className="ha-panel ha-settings-panel">
      <div className="ha-panel-heading">
        <div>
          <span className="ha-panel-kicker">
            DISPLAY PREFERENCES
          </span>

          <h3>Workspace settings</h3>
        </div>

        <Settings size={19} />
      </div>

      <div className="ha-setting-row">
        <div>
          <strong>Light workspace</strong>
          <p>Use light panels and dark text. Figures keep their own canvas settings.</p>
        </div>
        <button className={"ha-toggle "+(lightMode ? "enabled" : "")} aria-label="Toggle light workspace"
          aria-pressed={lightMode} onClick={()=>setLightMode(v=>!v)}><span /></button>
      </div>
      <div className="ha-setting-row">
        <div>
          <strong>Compact dashboard</strong>
          <p>
            Reduce spacing between dashboard components.
          </p>
        </div>

        <button
          className={`ha-toggle ${
            compactMode ? "enabled" : ""
          }`}
          onClick={() =>
            setCompactMode((value) => !value)
          }
          aria-pressed={compactMode}
          aria-label="Toggle compact dashboard"
        >
          <span />
        </button>
      </div>

      <div className="ha-setting-row">
        <div>
          <strong>Data connection</strong>
          <p>
            Connection status for the analytics API.
          </p>
        </div>

        <span className="ha-setting-tag">
          {apiStatus === "connected"
            ? "CONNECTED"
            : apiStatus === "connecting"
              ? "CONNECTING"
              : apiStatus === "partial"
                ? "PARTIAL CONNECTION"
                : "DISCONNECTED"}
        </span>
      </div>

      <div className="ha-setting-row">
        <div>
          <strong>Current dataset</strong>
          <p>
            {dataset?.dataset_name ||
              "Dataset information unavailable"}
          </p>
        </div>

        <span className="ha-setting-tag">{dataset?.data_type?.toUpperCase()}</span>
      </div>

      <div className="ha-setting-row">
        <div>
          <strong>Data privacy</strong>
          <p>
            {dataset?.accounts_enabled ? "Manage access, retention and account deletion in Projects. Use only approved de-identified or simulated data." : isPages ? "Open a file in Data Workspace to analyse it in this tab. Reloading the page clears it. Private projects are separate." : "The public showcase uses synthetic data."}
          </p>
        </div>

        <span className="ha-setting-tag">{dataset?.accounts_enabled ? "PROJECTS ENABLED" : "PUBLIC DEMO"}</span>
      </div>
    </section>
  );
}

// ==================================================
// MAIN DASHBOARD
// ==================================================

export default function Dashboard({
  initialModule = "overview",
  localFile = false,
  onReturnHome,
}) {
  const activeModule = navigation.some(item => item.id === initialModule) ? initialModule : "overview";

  const [query, setQuery] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [lightMode, setLightMode] = useState(() => {
    try { return localStorage.getItem("ha.theme") === "light"; } catch { return false; }
  });
  useEffect(() => {
    try { localStorage.setItem("ha.theme", lightMode ? "light" : "dark"); } catch { /* Session only. */ }
  }, [lightMode]);
  const [compactMode, setCompactMode] = useState(() => {
    try { return localStorage.getItem("ha.compact") === "1"; } catch { return false; }
  });
  useEffect(() => {
    try { localStorage.setItem("ha.compact", compactMode ? "1" : "0"); } catch { /* Session only. */ }
  }, [compactMode]);

  const [apiStatus, setApiStatus] = useState("connecting");
  const [apiError, setApiError] = useState("");

  const [overview, setOverview] = useState(null);
  const [hospital, setHospital] = useState(null);
  const [patients, setPatients] = useState(null);
  const [diseases, setDiseases] = useState(null);
  const [outcomes, setOutcomes] = useState(null);
  const [quality, setQuality] = useState(null);
  const [dataset, setDataset] = useState(null);

  const [records, setRecords] = useState([]);
  const [recordTotal, setRecordTotal] = useState(0);

  const [page, setPage] = useState(1);
  const perPage = 20;

  const [recordsLoading, setRecordsLoading] = useState(false);
  const [recordsError, setRecordsError] = useState("");

  const [datasetVersion, setDatasetVersion] = useState(0);

  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState("");
  const [uploadError, setUploadError] = useState("");

  const currentModule = moduleInfo[activeModule] || {
    title: navigation.find(item => item.id === activeModule).label,
    eyebrow: "RESEARCH WORKSPACE",
    description: descriptions[activeModule],
  };
  const pageHasHeader = ["research","statistics","custom-analysis"].includes(activeModule) && dataset?.healthcare !== false;

  // ==================================================
  // LOAD ANALYTICS
  // ==================================================

  const loadAnalytics = async () => {
    setApiError("");
    setApiStatus("connecting");

    let meta;
    try {
      meta = await fetchJSON(API.dataset);
      setDataset(meta);
    } catch (error) {
      setApiStatus("disconnected");
      setApiError(getErrorMessage(error));
      return;
    }
    const endpoints = meta.healthcare === false ? [["quality",API.quality,setQuality]] : [
      ["overview", API.overview, setOverview],
      ["hospital", API.hospital, setHospital],
      ["patients", API.patients, setPatients],
      ["diseases", API.diseases, setDiseases],
      ["outcomes", API.outcomes, setOutcomes],
      ["quality", API.quality, setQuality],

    ];

    const results = await Promise.allSettled(
      endpoints.map(([, url]) => fetchJSON(url))
    );

    let successful = 0;
    const errors = [];

    results.forEach((result, index) => {
      const [name, , setter] = endpoints[index];

      if (result.status === "fulfilled") {
        setter(result.value);
        successful += 1;
      } else {
        errors.push(
          `${name}: ${getErrorMessage(result.reason)}`
        );
      }
    });

    if (successful === endpoints.length) {
      setApiStatus("connected");
    } else if (successful > 0) {
      setApiStatus("partial");
      setApiError(errors.join(" | "));
    } else {
      setApiStatus("disconnected");
      setApiError(errors.join(" | "));
    }
  };

  useEffect(() => {
    const id = setTimeout(loadAnalytics, 0);
    return () => clearTimeout(id);
  }, []);

  // ==================================================
  // DATASET UPLOAD
  // ==================================================

  const handleDatasetUpload = async (file) => {
    if (!file) return false;

    setUploading(true);
    setUploadMessage("");
    setUploadError("");

    try {
      const formData = new FormData();
      formData.append("file", file);

      const response = await apiFetch(
        "/api/datasets/upload",
        {
          method: "POST",
          body: formData,
        }
      );

      const result = await response.json();

      if (!response.ok || result.status === "error") {
        throw new Error(
          result.message ||
            result.missing_columns?.join(", ") ||
            "Dataset upload failed."
        );
      }

      setUploadMessage(
        `${result.dataset_name} uploaded successfully. ${formatNumber(result.records)} records validated.`
      );

      await loadAnalytics();

      setPage(1);
      setQuery("");
      setDatasetVersion((version) => version + 1);

      return true;
    } catch (error) {
      setUploadError(getErrorMessage(error));
      return false;
    } finally {
      setUploading(false);
    }
  };

  // ==================================================
  // RESET DATASET
  // ==================================================

  const handleDatasetReset = async () => {
    setUploading(true);
    setUploadMessage("");
    setUploadError("");

    try {
      const response = await apiFetch(
        "/api/datasets/reset",
        { method: "POST" }
      );

      const result = await response.json();

      if (!response.ok || result.status === "error") {
        throw new Error(
          result.message || "Unable to restore dataset."
        );
      }

      setUploadMessage(
        "Original demonstration dataset restored."
      );

      await loadAnalytics();

      setPage(1);
      setQuery("");
      setDatasetVersion((version) => version + 1);
    } catch (error) {
      setUploadError(getErrorMessage(error));
    } finally {
      setUploading(false);
    }
  };

  // ==================================================
  // LOAD RECORDS
  // ==================================================

  useEffect(() => {
    let cancelled = false;

    const loadRecords = async () => {
      setRecordsLoading(true);
      setRecordsError("");

      try {
        const params = new URLSearchParams({
          page: String(page),
          per_page: String(perPage),
        });

        if (query.trim()) {
          params.set("search", query.trim());
        }

        const result = await fetchJSON(
          `/api/records?${params.toString()}`
        );

        if (cancelled) return;

        setRecords(getArray(result.records));
        setRecordTotal(
          Number(result.total_records) || 0
        );
      } catch (error) {
        if (cancelled) return;

        setRecords([]);
        setRecordTotal(0);
        setRecordsError(getErrorMessage(error));
      } finally {
        if (!cancelled) {
          setRecordsLoading(false);
        }
      }
    };

    if (!["overview", "data"].includes(activeModule)) return;
    const timer = setTimeout(loadRecords, query ? 250 : 0);

    return () => {
      clearTimeout(timer);
      cancelled = true;
    };
  }, [query, page, datasetVersion, activeModule]);

  // ==================================================
  // NAVIGATION
  // ==================================================

  const navigate = (id) => {
    location.hash = "/" + id;
    window.scrollTo({ top: 0, behavior: "instant" });
    setQuery("");
    setPage(1);
    setSidebarOpen(false);
  };

  const handleSearch = (value) => {
    setQuery(value);
    setPage(1);
  };

  // ==================================================
  // MODULE CONTENT
  // ==================================================

  const renderContent = () => {
    if (apiStatus === "connecting" && !overview) {
      return (
        <LoadingState message="Loading HealthAnalytics…" />
      );
    }
    
    if (apiStatus === "disconnected" && !overview) {
      return (
        <ErrorState
          message={
            apiError ||
            "The Flask backend could not be reached."
          }
          onRetry={loadAnalytics}
        />
      );
    }

    const workbench = (page = activeModule) => <Suspense fallback={<LoadingState />}>
      <Workbench key={page + datasetVersion} page={page} />
    </Suspense>;
    if (Object.hasOwn(descriptions,activeModule)) return workbench();
    if (dataset?.healthcare === false && !["data","custom-analysis","settings","reports"].includes(activeModule)) return workbench("flexible");
    if (activeModule === "overview") {
      return (
        <>
          {apiError && (
            <ErrorState
              message={apiError}
              onRetry={loadAnalytics}
            />
          )}

          {recordsError && (
            <ErrorState message={recordsError} />
          )}

          <OverviewContent
            overview={overview}
            hospital={hospital}
            dataset={dataset}
            records={records}
            recordTotal={recordTotal}
            page={page}
            perPage={perPage}
            onPageChange={setPage}
            recordsLoading={recordsLoading}
            onNavigate={navigate}
          />
        </>
      );
    }

    if (activeModule === "hospital") {
      return (
        <HospitalContent
          hospital={hospital}
          dataset={dataset}
        />
      );
    }
    
  if (activeModule === "outcomes") {
    return (
       <OutcomesContent
       outcomes={outcomes}
       dataset={dataset}
       />
    );
   }
   if(activeModule === "research") {
    return <ResearchIntelligence />;
   }
   if (activeModule === "statistics") {
     return <StatisticalResearch />;
   }
    if (activeModule === "public-health") {
      return (
        <PublicHealthContent
          patients={patients}
          diseases={diseases}
          dataset={dataset}
        />
      );
    }
    if (activeModule === "data") {
      return (
        <>
          {recordsError && (
            <ErrorState message={recordsError} />
          )}
     


          {(dataset?.accounts_enabled || isPages) && workbench("data")}
          <DataWorkspace
            key={datasetVersion}
            dataset={dataset}
            quality={quality}
            records={records}
            recordTotal={recordTotal}
            page={page}
            perPage={perPage}
            onPageChange={setPage}
            recordsLoading={recordsLoading}
            onUpload={handleDatasetUpload}
            onReset={handleDatasetReset}
            uploading={uploading}
            uploadMessage={uploadMessage}
            uploadError={uploadError}
          />
        </>
      );
    }
    if (activeModule === "custom-analysis") {
      return <CustomAnalysis />;
    }


    if (activeModule === "reports") {
      return (
        <>
        {workbench("reports")}
        {dataset?.healthcare && <ReportsContent
          overview={overview}
          quality={quality}
          hospital={hospital}
          dataset={dataset}
        />}
        </>
      );
    }

    if (activeModule === "settings") {
      return (
        <SettingsContent
          lightMode={lightMode} setLightMode={setLightMode}
          compactMode={compactMode}
          setCompactMode={setCompactMode}
          apiStatus={apiStatus}
          dataset={dataset}
        />
      );
    }

    return null;
  };

  // ==================================================
  // DASHBOARD LAYOUT
  // ==================================================

  return (
    <div
      className={`ha-dashboard ${lightMode ? "ha-light" : ""} ${
        compactMode ? "ha-compact" : ""
      }`}
    >
      {/* MOBILE OVERLAY */}

      {sidebarOpen && (
        <button
          className="ha-sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
        />
      )}
      
      {/* SIDEBAR */}

      <aside
        className={`ha-sidebar ${
          sidebarOpen ? "ha-sidebar-open" : ""
        }`}
      >
        <div className="ha-logo">
          <span className="ha-logo-icon">
            <Activity size={21} />
          </span>

          <span>
            HEALTH<span>ANALYTICS</span>
            <small>BIOMEDICAL INTELLIGENCE</small>
          </span>

          <button
            className="ha-mobile-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close menu"
          >
            <X size={19} />
          </button>
        </div>

        <div className="ha-side-label">
          WORKSPACE
        </div>

        <nav className="ha-navigation">
          {navigation.map(
            ({ id, label, icon: Icon }) => (
              <button
                key={id}
                aria-current={activeModule === id ? "page" : undefined}
                className={`ha-nav-item ${
                  activeModule === id ? "active" : ""
                }`}
                onClick={() => navigate(id)}
              >
                <Icon size={18} />

                <span>{label}</span>

                {activeModule === id && (
                  <span className="ha-nav-active-dot" />
                )}
              </button>
            )
          )}
        </nav>

        <div className="ha-sidebar-bottom">
          <div className="ha-sidebar-status">
            <span
              className="ha-online-dot"
              style={{
                background:
                  apiStatus === "connected"
                    ? "#35d49a"
                    : apiStatus === "connecting"
                      ? "#f0b64b"
                      : "#ff4b24",
              }}
            />

            <div>
              <strong>{localFile ? "LOCAL FILE" : dataset?.signed_in ? "SIGNED IN" : dataset?.accounts_enabled ? "RESEARCH WORKSPACE" : "SYNTHETIC DEMO"}</strong>

              <small>
                {apiStatus === "connected"
                  ? (localFile ? "THIS TAB ONLY" : isPages?"BROWSER DEMO":"API CONNECTED")
                  : apiStatus === "connecting"
                    ? "CONNECTING..."
                    : apiStatus === "partial"
                      ? "PARTIAL CONNECTION"
                      : "API CONNECTION ISSUE"}
              </small>
            </div>
          </div>

          <button
            className="ha-back-button"
            onClick={onReturnHome}
          >
            <ArrowLeft size={17} />
            {document.querySelector('meta[name="ha-private"]') ? "My projects" : "Back to 3D experience"}
          </button>
        </div>
      </aside>

      {/* MAIN AREA */}

      <main className="ha-main">
        {/* TOP BAR */}

        <header className="ha-topbar">
          <div className="ha-topbar-left">
            <button
              className="ha-menu-button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={21} />
            </button>

            <div className="ha-breadcrumb">
              <span>HEALTHANALYTICS</span>

              <span className="ha-breadcrumb-divider">
                /
              </span>

              <strong>{currentModule.title}</strong>
            </div>
          </div>

          <div className="ha-topbar-right">
            {["data","overview"].includes(activeModule) && <label className="ha-search">
              <Search size={17} />

              <input
                type="search"
                placeholder="Search dataset records..."
                value={query}
                onChange={(event) =>
                  handleSearch(event.target.value)
                }
              />

              {query && (
                <button
                  onClick={() => handleSearch("")}
                  aria-label="Clear search"
                >
                  <X size={15} />
                </button>
              )}
            </label>}

            <span className="ha-topbar-divider" />

            <button
              className="ha-icon-button"
              onClick={() => navigate("reports")}
              aria-label="Open reports"
              title="Reports"
            >
              <Bell size={19} />
            </button>

            <button className="ha-avatar" onClick={()=>navigate("projects")} aria-label="Open projects" title={dataset?.dataset_name}>HA</button>
          </div>
        </header>

        {/* PAGE CONTENT */}

        <div className="ha-page-content">
          {localFile && (
            <div className="ha-local-status">
              <span><Database size={16}/> Local file · {dataset?.dataset_name} · This tab only</span>
              <button onClick={() => window.location.reload()}>Clear file &amp; restore demo</button>
            </div>
          )}
          {!pageHasHeader && <div className="ha-page-heading">
            <div>
              <div className="ha-eyebrow">
                <span className="ha-eyebrow-line" />

                {currentModule.eyebrow}
              </div>

              <h1>{currentModule.title}</h1>

              <p>{currentModule.description}</p>
            </div>

            <div className="ha-heading-actions">
              <span className="ha-demo-label">
                <span />
                {localFile ? "LOCAL FILE" : dataset?.data_type === "uploaded" ? "UPLOADED DATA" : "SYNTHETIC DATA"}
              </span>

              <button
                className="ha-export-button"
                onClick={() => window.print()}
              >
                <Download size={16} />
                Print / Export
              </button>
            </div>
          </div>}

          {["hospital","public-health","research","statistics","outcomes"].includes(activeModule) && dataset?.healthcare && <div className="ha-more">
            <button onClick={()=>navigate("models")}>Define a cohort and model outcomes ↗</button>
            <button onClick={()=>navigate("population")}>Explore population and capacity ↗</button>
          </div>}
          {renderContent()}

          {/* FOOTER */}

          <footer className="ha-footer">
            <span>
              HEALTHANALYTICS // BIOMEDICAL DATA. HUMAN INSIGHT.
            </span>

            <span>
              {dataset?.software} · RESEARCH USE ONLY
            </span>
          </footer>
        </div>
      </main>
    </div>
  );
}
