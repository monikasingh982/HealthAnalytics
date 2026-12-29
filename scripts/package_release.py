"""Build a source and runtime archive from known application files."""

import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "4.0.0-rc.1"
INCLUDE = [
    "backend/*.py",
    "private.py",
    "railway.toml",
    "manage.py",
    ".env.example",
    "docker-compose.yml",
    "pytest.ini",
    "alembic.ini",
    "migrations/env.py",
    "migrations/versions/*.py",
    "DEPLOYMENT.md",
    "frontend/src/research/*.jsx",
    "frontend/src/research/*.js",
    "frontend/src/research/*.css",
    "frontend/tests/*.mjs",
    ".dockerignore",
    ".gitignore",
    ".github/workflows/checks.yml",
    ".github/workflows/pages.yml",
    "docs/overview.png",
    "web/bootstrap.py",
    "web/worker.mjs",
    "scripts/build_pages.py",
    "scripts/pages_runtime.py",
    "Dockerfile",
    "README.md",
    "SECURITY.md",
    "requirements.txt",
    "requirements-dev.txt",
    "app.py",
    "serve.py",
    "analytics/*.py",
    "data/generate_data.py",
    "data/healthcare_data.csv",
    "scripts/package_release.py",
    "scripts/verify_*.py",
    "tests/test_*.py",
    "tests/conftest.py",
    "frontend/.gitignore",
    "frontend/.oxlintrc.json",
    "frontend/README.md",
    "frontend/index.html",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/vite.config.js",
    "frontend/src/*.jsx",
    "frontend/src/*.js",
    "frontend/src/*.css",
    "frontend/src/pages/*.jsx",
    "frontend/src/pages/*.js",
    "frontend/src/pages/*.css",
    "frontend/public/favicon.svg",
    "frontend/public/font-licenses.txt",
    "frontend/tests/*.test.js",
    "frontend/dist/index.html",
    "frontend/dist/favicon.svg",
    "frontend/dist/font-licenses.txt",
    "frontend/dist/assets/*.js",
    "frontend/dist/assets/*.css",
    "frontend/dist/assets/*.woff2",
]


def package():
    sample = (ROOT / "data/healthcare_data.csv").read_bytes().replace(b"\r\n", b"\n")
    if (
        hashlib.sha256(sample).hexdigest()
        != "a836860f52225c5800b414ed22ed7e751ae3dc324820c96ec9aa5cb26b02a224"
    ):
        raise ValueError("The demo CSV differs from the verified synthetic data.")
    files = set()
    for pattern in INCLUDE:
        matches = list(ROOT.glob(pattern))
        if not matches:
            raise FileNotFoundError(pattern)
        for path in matches:
            if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
                raise ValueError(path)
            files.add(path)
    output = ROOT / "release" / f"HealthAnalytics-{VERSION}.zip"
    output.parent.mkdir(exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path in sorted(files):
            archive.write(path, "HealthAnalytics/" + path.relative_to(ROOT).as_posix())
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("Archive verification failed.")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".zip.sha256").write_text(digest + "  " + output.name + "\n", encoding="ascii")
    print(f"Verified {len(files)} files in {output}")


if __name__ == "__main__":
    package()
