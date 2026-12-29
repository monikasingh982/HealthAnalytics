# HealthAnalytics 4.0.0-rc.1

[Open the public demo](https://monikasingh982.github.io/HealthAnalytics/) · [Dashboard](https://monikasingh982.github.io/HealthAnalytics/#/overview) · [Custom Analysis](https://monikasingh982.github.io/HealthAnalytics/#/custom-analysis) · [Advanced Modelling](https://monikasingh982.github.io/HealthAnalytics/#/models)

Explore 1,500 simulated hospital admissions in a dark, interactive dashboard. The sample covers patient demographics, hospital utilization, diagnoses, outcomes and readmissions. All records are synthetic. Do not enter identifiable health information or use the results for clinical decisions.

This release candidate combines the public demonstration, private research projects, scientific workflows and exploratory modelling. See the [operator guide](DEPLOYMENT.md) for deployment boundaries, roles, keys and recovery. No real hospital data ships with the software.

![Dashboard with 1,500 synthetic admissions, hospital stays, readmissions and monthly trends](docs/overview.png)

## Try it in a browser

Open **Custom Analysis**, choose **Select all** and run the analysis at 95% confidence. Compare the groups and download a PDF, CSV bundle or JSON. For a survival analysis, open **Advanced Modelling** and choose **Try follow-up study**.

The hosted demo needs no installation or sign-in. Common sample views use precomputed results. File imports and other analyses load a WebAssembly runtime and scientific libraries on demand, which can take a little longer on first use.

### Analyse a file in this tab

1. Open [Data Workspace](https://monikasingh982.github.io/HealthAnalytics/#/data). Use synthetic or approved de-identified data. Choose UTF-8 CSV or TSV, an Excel workbook (.xlsx, first sheet) or a JSON array of records. Files can contain up to 5 MiB, 20,000 rows, 60 columns and 600,000 cells. Large expanded files can also reach memory limits.
2. Choose **Inspect in browser**, review the field roles, then select **Preview changes** and **Use file in this tab**. Explore rows, compare groups, run a model or export a chart. Hospital-specific views require all 12 hospital fields and normalization.
3. Download results before you leave. **Clear file & restore demo**, reloading or closing the tab ends the session. The site processes the file in browser memory. It does not send the file to GitHub Pages or the research service. Downloads remain on your device.

### Save a private project

Open **Private workspace** to sign in on the separate research site. Registration requires a one-time code. Create a project, choose a file and select **Upload to project** to store the original for project members. Each private import is independent of the file you opened in the public site.

## Choose a workflow

| Goal | Where to start |
| --- | --- |
| Review admissions, outcomes or public health | Overview, Hospital Intelligence, Clinical Outcomes and Public Health |
| Inspect your own research data | Projects → Data Workspace → Dataset Explorer → Data Quality |
| Compare variables and inspect uncertainty | Statistical Research and Custom Analysis |
| Fit models or plan a study | Advanced Modelling and Research Assistant |
| Prepare a scientific illustration | Visualization Studio |
| Reuse a cohort, analysis and report | Workflow Builder → Projects |
| Review methods or export files | Guides & Methods and Reports |

### Private projects

The hosted [invitation-only pilot](DEPLOYMENT.md#railway-pilot) opens at a sign-in page. Choose **Register**, use your invited email and one-time registration code, then create a new project. Existing projects require a separate collaborator invitation. Use only approved de-identified or synthetic data. See [security notes](SECURITY.md) for the pilot limits and checks.

#### Workstation edition

Start the local server and open [Projects](http://127.0.0.1:5000/#/projects). Register using a test account, create a project and open Data Workspace. Try the 480-row follow-up sample or import CSV, TSV, XLSX, JSON, FHIR JSON or Parquet. Administrators can configure a read-only SQL source. Files are limited to 50 MB per request, 200,000 rows, 160 fields and approximately 120 MB in memory. Additional workbook and Parquet limits apply. The first worksheet is used for XLSX.

Column roles can change types, rename fields or exclude them from the working copy. Preview normalization and review identifiers. Approve a version to store an encrypted Parquet copy. The original is kept. Choose a previous version in Projects to restore it without overwriting later work. Explorer offers search, sort, filters, summaries and CSV export. Quality offers imputation, scaling, category encoding, masking and derived variables. Masking is a transformation, without a guarantee of anonymization.

All 12 roles from the hospital sample and explicit normalization are required for predefined hospital metrics. Other datasets use the flexible research tools. Event rates, follow-up change, diagnostic co-occurrence, capacity and population denominators require the matching fields. A geographic chart is a coordinate grid. It does not infer boundaries or disease prevalence.

### Scientific analysis

- Select **Try follow-up study** in Advanced Modelling for a separate, simulated survival study. Use duration, event and group for Kaplan-Meier and log-rank. Select measured covariates for Cox. Check censoring and proportional hazards assumptions before drawing conclusions.
- Choose continuous, binary or count regression, paired or independent comparisons, rank tests, PCA, factor analysis, clustering, anomaly detection, matched comparisons or power calculations. See [the methods registry](backend/science.py) and [the tests](tests/test_science.py). Numerical analyses generally use complete cases per method. Results include limitations and applicable estimates. Subgroup results require careful multiple-testing and study design review.
- Held-out prediction uses a seeded 75/25 split with logistic or ridge regression, training-only scaling, baseline comparison, calibration groups, permutation importance and optional subgroup errors. ROC and precision-recall figures use the held-out classifier. Use a single independent observation per person. Avoid features measured after the outcome or learned on the entire study. This is internal validation only.
- The offline assistant ranks a small English question library with TF-IDF. It proposes settings for review, exports workflow templates and assembles a descriptive draft from computed results after approval. No external LLM is called. Users are responsible for feature timing, confounding, diagnosis definitions and statistical appropriateness.
- In Workflow Builder, order stages, configure the cohort, optionally transform the temporary copy and run the analysis. Queue up to four additional configurations for comparison on the same dataset. The background input limit is 50,000 records. Reuse a saved configuration on another version after reviewing the field mapping. The run JSON includes the software version, inputs, seed, log, results and any figure.
- Export reports in PDF, CSV, JSON, HTML, Word or Excel. Figures support PNG, TIFF, SVG and PDF. Project archives retain generated artifacts. CSV tables contain textual results. Image-bearing reports include a preview, and the studio provides separate publication-resolution figure exports.

## Try the analysis

Open **Custom Analysis**, choose **Select all**, keep **95%**, and select **Run Analysis**. The demo produces six correlation pairs and 23 group comparisons. Readmitted works as both a measurement and a group. The engine skips its comparison with itself.

- Inspect distributions and select Pearson or Spearman heatmap cells to see the sample size and p-values.
- Choose a group comparison to see box plots, summary statistics, tests and effect sizes. Violin plots are available for groups with more than two distinct measurements.
- Download the PDF, a ZIP with CSV tables and full JSON results, or choose **Save JSON** for reusable settings.
- Use **Import JSON** on a compatible dataset. The app checks the settings before replacing the selections. A configuration contains the dataset name and analysis settings without patient rows.

Correlations use complete observations for each pair. The engine runs Welch and Mann–Whitney tests for two groups, and ANOVA, Kruskal–Wallis and Levene tests for larger comparisons. Benjamini–Hochberg adjustment is applied by test family. Pairwise comparisons use Holm adjustment. Group tests require two or more observations per eligible group. Skipped comparisons display the reason.

## Start locally

Use Python 3.13. The release ZIP includes the built frontend. For a source checkout, build the frontend first with Node.js 24 or 26.

~~~sh
npm --prefix frontend ci
npm --prefix frontend run build
~~~

On Windows, run these commands from the project root.

~~~powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe app.py
~~~

Open [the dashboard](http://127.0.0.1:5000/#/overview) or [Custom Analysis](http://127.0.0.1:5000/#/custom-analysis). Stop a foreground server with Ctrl+C.

The local launcher binds to loopback only. For a guest session, Data Workspace accepts UTF-8 CSV files with the headers shown in [the sample](data/healthcare_data.csv). The request limit is 50 MB. Each browser session has its own selection. Guest uploads are stored in plaintext under uploads/ until the operator removes them. Reset or restart to return to the demonstration. Signed-in projects persist independently. Use the same local directory and storage key when upgrading.

For frontend development, start the Python server and run **npm --prefix frontend run dev**. Vite proxies API requests to port 5000.

## Hosting the showcase

The [GitHub Pages workflow](.github/workflows/pages.yml) builds and tests the browser version on each push to main. See [deployment instructions](DEPLOYMENT.md#github-pages) for details.

### Optional Python server

Use the repository root as the build context. The public entry point is **serve.py**. It serves the built client and API together with Waitress, disables CSV upload and reset, and uses the synthetic sample. The default host is loopback. The container sets HOST to 0.0.0.0 and defaults PORT to 5000. The host can supply PORT at runtime.

~~~sh
docker build -t healthanalytics:4.0.0-rc.1 .
docker run --rm -p 127.0.0.1:5000:5000 healthanalytics:4.0.0-rc.1
~~~

For a host without Docker, run the frontend build above and install Python dependencies with **python -m pip install -r requirements.txt**. Start **python serve.py**. Set HOST and PORT for the chosen host. Use a Python-capable host with HTTPS and request limits. A static host can serve the browser edition. The HTTP API requires a Python server.

Before sharing a URL, check the homepage, **/api/health**, **/api/dataset** and **/#/custom-analysis**. The public dataset response should show **uploads_enabled** as false. Only the generated sample belongs in a public release. The Release checks workflow tests the container separately from the Pages deployment.

## Verify and package

~~~sh
python -m pip install -r requirements-dev.txt
python -m pytest -q tests
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run build
python scripts/verify_runtime.py --browser
python scripts/verify_runtime.py --public --browser
python scripts/package_release.py
~~~

The optional headless browser checks need Chrome, or set HA_BROWSER to msedge for Microsoft Edge. They run against a disposable loopback server with temporary storage. The production build emits a size advisory for the separate 3D scene, which is lazy-loaded only on the landing page.

The packaging script checks the synthetic sample and collects the application, built frontend, source, tests and deployment files under **release/**. It excludes environments, dependency folders, user uploads, backups, generated reports and local configuration.

Space Grotesk and DM Mono are bundled locally. See the [font licenses](frontend/public/font-licenses.txt).
