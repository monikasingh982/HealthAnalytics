"""Build a public, self-contained Pages demo using only immutable synthetic inputs."""
from pathlib import Path
import hashlib
from html import escape
import json
from importlib.metadata import distribution
import os
import shutil
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from pages_runtime import runtime

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"tmp"/"pages"/"HealthAnalytics"
sys.path.insert(0,str(ROOT))
os.environ.pop("HA_REDIS_URL",None)

# Pure Python packages for the browser Flask adapter. Binary wheels are fetched
# independently from the digest-checked WebAssembly lock in pages_runtime.py.
PURE = {"flask":"flask","Werkzeug":"werkzeug","jinja2":"jinja2","itsdangerous":"itsdangerous",
        "click":"click","blinker":"blinker","reportlab":"reportlab","charset-normalizer":"charset_normalizer",
        "openpyxl":"openpyxl","et_xmlfile":"et_xmlfile","python-docx":"docx","defusedxml":"defusedxml"}

def pack_backend():
    with ZipFile(OUT/"research.zip","w",ZIP_DEFLATED) as z:
        for name in ("app.py","data/healthcare_data.csv","web/bootstrap.py"):
            z.write(ROOT/name,name)
        for module in ("analytics","backend"):
            for file in (ROOT/module).glob("*.py"):
                z.write(file,file.relative_to(ROOT).as_posix())
        for pkg,folder in PURE.items():
            dist=distribution(pkg)
            for item in dist.files:
                if ".." in item.parts or item.is_absolute():
                    continue
                if item.parts[0]==folder and "__pycache__" not in item.parts:
                    if item.suffix in (".pyc",".so",".pyd",".dll",".exe",".dylib"):continue
                elif not (item.parts[0].endswith(".dist-info") and
                          (item.name in ("METADATA","COPYING","NOTICE") or "LICENSE" in item.name.upper())):
                    continue
                z.write(item.locate(),item.as_posix())


def snapshots():
    from app import app
    assert not app.config.get("ALLOW_UPLOADS") and not app.config.get("ACCOUNTS_ENABLED")
    client=app.test_client()
    static=OUT/"demo"
    static.mkdir(exist_ok=True)
    def save(path,name,body=None):
        response=client.get("/api/"+path) if body is None else client.post("/api/"+path,json=body)
        if response.status_code!=200:raise ValueError((path,response.status_code))
        (static/name).write_bytes(response.data)
        return response
    for path in ["workspace","dataset","schema","analytics/custom-statistics/variables"]+[
        "analytics/"+topic for topic in ("overview","hospital","patients","diseases","outcomes","research","data-quality","statistics")]:
        save(path,path.split("/")[-1]+".json")
    save("schema?source=study","study.json")
    for fmt in ("csv","pdf"):
        save("reports/statistics/"+fmt,"statistics."+("zip" if fmt=="csv" else fmt))
    variables=json.loads((static/"variables.json").read_bytes())
    selection={"numeric_variables":variables["numeric_variables"],"group_variables":variables["categorical_variables"],"confidence":0.95}
    for confidence in (90,95,99):
        selection["confidence"]=confidence/100
        result=save("analytics/custom-statistics",f"custom-{confidence}.json",selection)
        assert result.json["records_analysed"]==1500
        for fmt in ("pdf","csv","json"):
            save("reports/custom-statistics/"+fmt,f"custom-{confidence}-export."+("zip" if fmt=="csv" else fmt),selection)
    rows=[]
    for i in range(1,16):
        rows.extend(client.get(f"/api/records?page={i}&per_page=100").json["records"])
    assert len(rows)==1500
    (static/"rows.json").write_text(json.dumps(rows,separators=(",",":")),encoding="utf-8")
    save("figures/preview","departments.png",{"figure":{"kind":"Horizontal bar","x":"department"}})
    for name in ("png","svg","pdf","tiff"):
        save("figures/"+name,"departments."+("print.png" if name=="png" else name),{"figure":{"kind":"Horizontal bar","x":"department"}})


def main():
    if hashlib.sha256((ROOT/"data/healthcare_data.csv").read_bytes().replace(b"\r\n",b"\n")).hexdigest()!="a836860f52225c5800b414ed22ed7e751ae3dc324820c96ec9aa5cb26b02a224":
        raise ValueError("Publish only the verified synthetic hospital file")
    if not (OUT/"index.html").exists():raise RuntimeError("Build the Pages frontend first.")
    runtime(OUT)
    pack_backend()
    snapshots()
    shutil.copyfile(ROOT/"web"/"worker.mjs",OUT/"worker.mjs")
    shutil.copyfile(ROOT/"docs"/"overview.png",OUT/"overview.png")
    if os.environ.get("SITE_URL"):
        url = escape(os.environ["SITE_URL"].rstrip("/") + "/")
        index = OUT / "index.html"
        preview = (
            f'<meta property="og:url" content="{url}" />\n'
            f'<meta property="og:image" content="{url}overview.png" />\n'
            '<meta property="og:image:alt" content="HealthAnalytics dashboard for 1,500 simulated admissions" />\n'
            '<meta name="twitter:card" content="summary_large_image" />\n'
        )
        index.write_text(index.read_text(encoding="utf-8").replace("</head>", preview + "</head>"), encoding="utf-8")
    print("Pages build ready",OUT)


if __name__=="__main__":
    main()
