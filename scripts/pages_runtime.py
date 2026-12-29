"""Fetch the exact WebAssembly runtime and dependent wheels for the Pages artifact."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
VERSION = "314.0.8"
BASE = f"https://cdn.jsdelivr.net/pyodide/v{VERSION}/full/"
FILES = {
    "pyodide.mjs":"1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    "pyodide.asm.wasm":"e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    "pyodide.asm.mjs":"22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    "python_stdlib.zip":"2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
    "pyodide-lock.json":"5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010",
}
PACKAGES = ["numpy","scipy","pandas","sqlalchemy","markupsafe","threadpoolctl","pillow",
            "matplotlib","statsmodels","scikit-learn","lxml","tzdata"]
CACHE = ROOT / "tmp" / ("pyodide-"+VERSION)


def download(item):
    filename,digest=item
    assert Path(filename).name==filename
    path=CACHE/filename
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest:
        return path
    for retry in range(4):
        try:
            with urlopen(BASE+filename,timeout=75) as res:
                data=res.read()
            if hashlib.sha256(data).hexdigest()!=digest:
                raise ValueError(f"Digest mismatch for {filename}")
            path.write_bytes(data)
            print("Verified",filename,flush=True)
            return path
        except (OSError,ValueError) as exc:
            if retry==3:raise
            print(filename,exc,flush=True)
            time.sleep(1+retry*2)


def runtime(output=None):
    CACHE.mkdir(parents=True,exist_ok=True)
    lock=download(("pyodide-lock.json",FILES["pyodide-lock.json"]))
    packages=json.loads(lock.read_bytes())["packages"]
    files=FILES.copy()
    def include(name):
        entry=packages[name]
        if entry["file_name"] in files:return
        files[entry["file_name"]]=entry["sha256"]
        for dep in entry["depends"]:include(dep)
    for name in PACKAGES:include(name)
    with ThreadPoolExecutor(max_workers=5) as pool:
        paths=list(pool.map(download,files.items()))
    if output:
        dest=output/"runtime"
        dest.mkdir(parents=True,exist_ok=True)
        for path in paths:shutil.copyfile(path,dest/path.name)
    print(len(paths),"verified runtime files,",sum(f.stat().st_size for f in paths)//1_000_000,"MB")


if __name__=="__main__":
    runtime()
