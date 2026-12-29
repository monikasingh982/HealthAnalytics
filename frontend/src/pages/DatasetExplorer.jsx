import { apiFetch } from "../http";


import { useCallback, useEffect, useState } from "react";
import {
  Search,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Database,
  AlertCircle,
  TableProperties,
} from "lucide-react";
import "./DatasetExplorer.css";

const PAGE_SIZE = 10;

function normalizeResponse(payload) {
  // Support common response structures without depending on one
  // particular JSON wrapper.
  const records =
    payload.records ??
    payload.data?.records ??
    payload.data?.results ??
    payload.results ??
    (Array.isArray(payload.data) ? payload.data : []);

  const pagination = payload.pagination ?? payload.data?.pagination ?? {};

  return {
    records: Array.isArray(records) ? records : [],
    total:
      pagination.total ??
      pagination.total_records ??
      payload.total_records ??
      payload.total ??
      records.length,
    page:
      pagination.page ??
      payload.page ??
      1,
    totalPages:
      pagination.total_pages ??
      pagination.pages ??
      payload.total_pages ??
      payload.pages ??
      1,
    datasetName:
      payload.dataset_name ??
      payload.data?.dataset_name ??
      "Active dataset",
  };
}

function formatValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export default function DatasetExplorer() {
  const [records, setRecords] = useState([]);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [datasetName, setDatasetName] = useState("Active dataset");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const timeout = setTimeout(() => {
      setSearch(searchInput.trim());
      setPage(1);
    }, 350);

    return () => clearTimeout(timeout);
  }, [searchInput]);

  const fetchRecords = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const params = new URLSearchParams({
        page: String(page),
        per_page: String(PAGE_SIZE),
      });

      if (search) params.set("search", search);

      const response = await apiFetch(`/api/records?${params.toString()}`);

      if (!response.ok) {
        throw new Error(`Request failed (${response.status})`);
      }

      const payload = await response.json();
      const result = normalizeResponse(payload);

      setRecords(result.records);
      setTotal(Number(result.total) || 0);
      setTotalPages(Math.max(1, Number(result.totalPages) || 1));
      setDatasetName(result.datasetName);
    } catch (err) {
      setError(err.message || "Unable to load dataset records.");
      setRecords([]);
    } finally {
      setLoading(false);
    }
  }, [page, search]);

  useEffect(() => {
    const timer = setTimeout(fetchRecords, 0);
    return () => clearTimeout(timer);
  }, [fetchRecords]);

  const columns = records.length
    ? Object.keys(records[0]).filter((key) => key !== "_id")
    : [];

  const startRecord = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const endRecord = Math.min(page * PAGE_SIZE, total);

  return (
    <main className="de-page">
      <header className="de-header">
        <div>
          <div className="de-eyebrow">
            <Database size={14} />
            RESEARCH WORKSPACE
          </div>
          <h1>Dataset Explorer</h1>
          <p>
            Inspect, search and explore records from your active dataset.
          </p>
        </div>

        <button
          className="de-refresh"
          onClick={fetchRecords}
          disabled={loading}
        >
          <RefreshCw size={15} className={loading ? "de-spinning" : ""} />
          Refresh
        </button>
      </header>

      <section className="de-stats">
        <div className="de-stat-card">
          <span>ACTIVE DATASET</span>
          <strong>{datasetName}</strong>
        </div>

        <div className="de-stat-card">
          <span>TOTAL RECORDS</span>
          <strong>{total.toLocaleString()}</strong>
        </div>

        <div className="de-stat-card">
          <span>VISIBLE RECORDS</span>
          <strong>{records.length}</strong>
        </div>

        <div className="de-stat-card">
          <span>DATA COLUMNS</span>
          <strong>{columns.length}</strong>
        </div>
      </section>

      <section className="de-table-panel">
        <div className="de-toolbar">
          <div>
            <h2>
              <TableProperties size={18} />
              Data Records
            </h2>
            <p>Search and inspect individual dataset entries.</p>
          </div>

          <div className="de-search">
            <Search size={17} />
            <input
              type="search"
              value={searchInput}
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Search records..."
              aria-label="Search dataset records"
            />
          </div>
        </div>

        {error && (
          <div className="de-error">
            <AlertCircle size={18} />
            <span>{error}</span>
            <button onClick={fetchRecords}>Retry</button>
          </div>
        )}

        <div className="de-table-wrap">
          {loading ? (
            <div className="de-state">
              <RefreshCw className="de-spinning" size={24} />
              <span>Loading dataset records...</span>
            </div>
          ) : records.length === 0 ? (
            <div className="de-state">
              <Database size={26} />
              <strong>No records found</strong>
              <span>Try changing your search or refreshing the dataset.</span>
            </div>
          ) : (
            <table className="de-table">
              <thead>
                <tr>
                  {columns.map((column) => (
                    <th key={column}>{column.replaceAll("_", " ")}</th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {records.map((record, index) => (
                  <tr key={record.patient_id ?? record.id ?? index}>
                    {columns.map((column) => (
                      <td key={column} title={formatValue(record[column])}>
                        {formatValue(record[column])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <footer className="de-pagination">
          <span>
            Showing {startRecord}–{endRecord} of {total.toLocaleString()} records
          </span>

          <div className="de-page-controls">
            <button
              onClick={() => setPage((current) => Math.max(1, current - 1))}
              disabled={loading || page <= 1}
              aria-label="Previous page"
            >
              <ChevronLeft size={17} />
            </button>

            <span>
              Page {page} of {totalPages}
            </span>

            <button
              onClick={() =>
                setPage((current) => Math.min(totalPages, current + 1))
              }
              disabled={loading || page >= totalPages}
              aria-label="Next page"
            >
              <ChevronRight size={17} />
            </button>
          </div>
        </footer>
      </section>
    </main>
  );
}
