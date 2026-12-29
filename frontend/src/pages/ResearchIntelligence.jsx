import { apiFetch } from "../http";

import { useEffect, useState } from "react";
import {
  Microscope, Database, Activity, TrendingUp,
  Users, HeartPulse, RefreshCw
} from "lucide-react";
import "./ResearchIntelligence.css";

const API = "/api/analytics/research";

const number = (value) =>
  value == null ? "N/A" : Number(value).toLocaleString("en-IN");

const currency = (value) =>
  value == null ? "N/A" :
    `₹${Number(value).toLocaleString("en-IN", {
      maximumFractionDigits: 0
    })}`;

function Metric({ label, value, icon: Icon, detail }) {
  return (
    <article className="ri-metric">
      <div className="ri-metric-top">
        <span>{label}</span>
        <Icon size={19} />
      </div>
      <strong>{value ?? "N/A"}</strong>
      <small>{detail}</small>
    </article>
  );
}

function Panel({ title, subtitle, children }) {
  return (
    <section className="ri-panel">
      <div className="ri-panel-heading">
        <h3>{title}</h3>
        {subtitle && <span>{subtitle}</span>}
      </div>
      {children}
    </section>
  );
}

function HorizontalBars({ items, labelKey, valueKey, suffix = "" }) {
  if (!items?.length) return <p className="ri-empty">No data available.</p>;

  const maximum = Math.max(
    1,
    ...items.map(item => Number(item[valueKey]) || 0)
  );

  return (
    <div className="ri-bars">
      {items.map((item, index) => {
        const value = Number(item[valueKey]) || 0;
        return (
          <div className="ri-bar-row" key={`${item[labelKey]}-${index}`}>
            <div className="ri-bar-label">
              <span>{item[labelKey]}</span>
              <strong>{number(value)}{suffix}</strong>
            </div>
            <div className="ri-bar-track">
              <div
                className="ri-bar-fill"
                style={{ width: `${(value / maximum) * 100}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function DataTable({ columns, rows }) {
  if (!rows?.length) return <p className="ri-empty">No data available.</p>;

  return (
    <div className="ri-table-wrap">
      <table className="ri-table">
        <thead>
          <tr>{columns.map(col => <th key={col.key}>{col.label}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {columns.map(col => (
                <td key={col.key}>
                  {col.render ? col.render(row[col.key]) :
                    number(row[col.key])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function ResearchIntelligence() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadData() {
    setLoading(true);
    setError("");

    try {
      const response = await apiFetch(API);
      const result = await response.json();

      if (!response.ok || result.status !== "success") {
        throw new Error(result.message || "Unable to load research analytics.");
      }

      setData(result.data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const timer = setTimeout(loadData, 0);
    return () => clearTimeout(timer);
  }, []);

  if (loading) {
    return <div className="ri-state">Loading research intelligence...</div>;
  }

  if (error) {
    return (
      <div className="ri-state ri-error">
        <p>{error}</p>
        <button onClick={loadData}><RefreshCw size={15} /> Retry</button>
      </div>
    );
  }

  if (!data) return null;

  const summary = data.summary || {};

  return (
    <main className="ri-page">
      <header className="ri-header">
        <div>
          <span className="ri-eyebrow">
            <Microscope size={14} /> RESEARCH ANALYTICS
          </span>
          <h1>Research Intelligence</h1>
          <p>
            Explore patient cohorts, healthcare patterns,
            treatment costs and research data distributions.
          </p>
        </div>
        <button className="ri-refresh" onClick={loadData}>
          <RefreshCw size={15} /> Refresh
        </button>
      </header>

      <div className="ri-disclaimer">
        <Database size={17} />
        Descriptive analysis of the currently active dataset.
        Associations and distributions do not establish causation.
      </div>

      <div className="ri-metrics">
        <Metric label="Records Analysed" value={number(summary.total_records)}
          icon={Database} detail="Active dataset" />
        <Metric label="Diagnoses" value={number(summary.unique_diagnoses)}
          icon={HeartPulse} detail="Distinct diagnosis categories" />
        <Metric label="Average Patient Age"
          value={summary.average_age == null ? "N/A" : `${summary.average_age} yrs`}
          icon={Users} detail="Valid age records" />
        <Metric label="Average Treatment Cost"
          value={currency(summary.average_treatment_cost)}
          icon={TrendingUp} detail="Valid cost records" />
        <Metric label="Average Stay"
          value={summary.average_length_of_stay == null
            ? "N/A" : `${summary.average_length_of_stay} days`}
          icon={Activity} detail="Valid stay records" />
        <Metric label="Readmission Rate"
          value={summary.readmission_rate == null
            ? "N/A" : `${summary.readmission_rate}%`}
          icon={HeartPulse} detail="Valid readmission records" />
      </div>

      <div className="ri-grid">
        <Panel title="Diagnosis Distribution" subtitle="Patient records">
          <HorizontalBars items={data.diagnosis_distribution}
            labelKey="category" valueKey="count" />
        </Panel>

        <Panel title="Department Distribution" subtitle="Patient records">
          <HorizontalBars items={data.department_distribution}
            labelKey="category" valueKey="count" />
        </Panel>

        <Panel title="Age Cohort Analysis" subtitle="Patient groups">
          <DataTable
            columns={[
              { key: "age_group", label: "Age Group" },
              { key: "records", label: "Records" },
              { key: "average_cost", label: "Avg. Cost", render: currency },
              { key: "average_stay", label: "Avg. Stay (days)" }
            ]}
            rows={data.age_cohorts}
          />
        </Panel>

        <Panel title="Treatment Cost by Diagnosis" subtitle="Cost comparison">
          <DataTable
            columns={[
              { key: "diagnosis", label: "Diagnosis" },
              { key: "records", label: "Records" },
              { key: "average_cost", label: "Average Cost", render: currency },
              { key: "average_stay", label: "Average Stay" }
            ]}
            rows={data.cost_by_diagnosis}
          />
        </Panel>

        <Panel title="Monthly Admission Trends" subtitle="Admissions by month">
          <HorizontalBars items={data.monthly_trends}
            labelKey="month" valueKey="admissions" />
        </Panel>

        <Panel title="Department Cost Analysis" subtitle="Department comparison">
          <DataTable
            columns={[
              { key: "department", label: "Department" },
              { key: "records", label: "Records" },
              { key: "average_cost", label: "Average Cost", render: currency },
              { key: "average_stay", label: "Average Stay" }
            ]}
            rows={data.cost_by_department}
          />
        </Panel>

        <Panel title="Diagnosis-wise Readmissions" subtitle="Readmission rates">
          <HorizontalBars items={data.diagnosis_readmissions}
            labelKey="diagnosis" valueKey="readmission_rate" suffix="%" />
        </Panel>

        <Panel title="Diagnosis-wise Outcomes" subtitle="Outcome records">
          <DataTable
            columns={[
              { key: "diagnosis", label: "Diagnosis" },
              { key: "total_records", label: "Total Records" },
              { key: "Recovered", label: "Recovered" },
              { key: "Stable", label: "Stable" },
              { key: "Critical", label: "Critical" },
              { key: "Deceased", label: "Deceased" }
            ]}
            rows={data.diagnosis_outcomes}
          />
        </Panel>
      </div>

      <Panel title="Research Data Coverage" subtitle="Available data completeness">
        <div className="ri-coverage">
          {Object.entries(data.coverage || {}).map(([key, value]) => (
            <div className="ri-coverage-row" key={key}>
              <div>
                <span>{key.replaceAll("_", " ")}</span>
                <strong>{value}%</strong>
              </div>
              <div className="ri-bar-track">
                <div className="ri-bar-fill" style={{ width: `${value}%` }} />
              </div>
            </div>
          ))}
        </div>
      </Panel>
    </main>
  );
}
