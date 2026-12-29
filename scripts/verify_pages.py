"""Test the actual Pages artifact under the repository subpath without Flask."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from io import BytesIO
from base64 import b64encode
from openpyxl import Workbook
from pathlib import Path
import subprocess
import threading

ROOT=Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        return


def verify():
    xlsx = BytesIO()
    book = Workbook()
    for row in (["score", "site"], [10, "alpha"], [20, "beta"]):
        book.active.append(row)
    book.save(xlsx)
    book.close()
    with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT/"tmp"/"pages"))) as http:
        thread=threading.Thread(target=http.serve_forever,daemon=True)
        thread.start()
        try:
            subprocess.run(["node","tests/browser.mjs"],cwd=ROOT/"frontend",check=True,
                env=dict(os.environ,HA_PAGES="1",HA_PUBLIC="1",HA_TEST_WORKSPACE="",PORT=str(http.server_port),
                         HA_XLSX_FIXTURE=b64encode(xlsx.getvalue()).decode("ascii")))
        finally:
            http.shutdown()


if __name__=="__main__":
    verify()
