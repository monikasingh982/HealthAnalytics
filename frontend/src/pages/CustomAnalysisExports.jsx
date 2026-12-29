import { apiFetch } from "../http";

import { useState } from "react";
import {
  FileText,
  FileSpreadsheet,
  FileJson,
  Download,
} from "lucide-react";

export default function CustomAnalysisExports({
  configuration,
}) {
  const [loading, setLoading] = useState(null);
  const [error, setError] = useState("");

  const formats = [
    {
      id: "pdf",
      label: "PDF Report",
      icon: FileText,
      filename: "custom_statistics_report.pdf",
    },
    {
      id: "csv",
      label: "CSV Results",
      icon: FileSpreadsheet,
      filename: "custom_statistics_results.zip",
    },
    {
      id: "json",
      label: "Save JSON",
      icon: FileJson,
      filename: "analysis_configuration.json",
    },
  ];

  async function downloadReport(format) {
    setLoading(format.id);
    setError("");

    try {
      const response = await apiFetch(
        `/api/reports/custom-statistics/${format.id}`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(configuration),
        }
      );

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(
          data.message || "Export failed."
        );
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");

      link.href = url;
      link.download = format.filename;

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(() => URL.revokeObjectURL(url), 1000);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(null);
    }
  }

  return (
    <section className="ca-export-panel">
      <h3>
        <Download size={19} />
        Export Research Results
      </h3>

      <p>
        Save the settings as JSON to repeat this analysis on a compatible dataset.
      </p>

      <div className="ca-export-actions">
        {formats.map((format) => {
          const Icon = format.icon;

          return (
            <button
              key={format.id}
              disabled={loading !== null}
              onClick={() => downloadReport(format)}
            >
              <Icon size={18} />
              {loading === format.id
                ? "Generating..."
                : format.label}
            </button>
          );
        })}
      </div>

      {error && (
        <p className="ca-export-error">{error}</p>
      )}
    </section>
  );
}
