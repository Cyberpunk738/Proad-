"""Exercise the same local HTTP requests made by the workspace."""
from io import BytesIO
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from proad import EXAMPLE


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        with socket.socket() as reserved:
            reserved.bind(("127.0.0.1",0))
            port = reserved.getsockname()[1]
        self.origin = f"http://127.0.0.1:{port}"
        process = subprocess.Popen([sys.executable,str(ROOT/"proad.py"),"serve","--port",str(port),
                                    "--output",work.name],
                                   stdout=subprocess.PIPE,text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(self.shutdown,process)
        self.assertIn(self.origin,process.stdout.readline())

    @staticmethod
    def shutdown(process):
        process.terminate()
        process.wait(timeout=5)

    def request(self, path, payload=None, method="GET", origin=None):
        headers = {"Content-Type":"application/json"}
        if origin:
            headers["Origin"] = origin
        request = Request(self.origin+path,data=payload,headers=headers,method=method)
        with urlopen(request,timeout=5) as response:
            return response.read()

    def start(self):
        data = json.dumps({"brief":EXAMPLE}).encode()
        record = self.request("/api/runs",data,"POST",self.origin)
        return "/api/runs/"+json.loads(record)["id"]

    def wait(self, path):
        deadline = time.monotonic()+30
        seen = set()
        while time.monotonic() < deadline:
            run = json.loads(self.request(path))
            seen.add(run["stage"])
            if run["status"] not in ("queued","running"):
                return run,seen
            time.sleep(0.04)
        self.fail("Run failed to finish before the test deadline.")

    def test_workspace_endpoints_and_export(self):
        self.assertEqual(json.loads(self.request("/health")),{"status":"ok"})
        self.assertIn(b'href="/workspace"',self.request("/"))
        self.assertIn(b"Design workspace",self.request("/workspace"))
        self.assertTrue(self.request("/app.js"))
        self.assertIn(b"<svg",self.request("/example-board.svg"))
        path = self.start()
        result,stages = self.wait(path)
        self.assertEqual(result["status"],"passed",result["events"])
        self.assertEqual(stages,{"Design","Route","Verify"})
        self.assertEqual(result["report"]["attempt"],2)
        self.assertIn(b"<svg",self.request(path+"/board"))
        self.assertIn(b"<svg",self.request(path+"/before"))
        self.assertIn(b"Tool finished",self.request(path+"/trace"))
        with ZipFile(BytesIO(self.request(path+"/download"))) as export:
            self.assertIn("proad.kicad_pcb",export.namelist())
            self.assertIn("audit.jsonl",export.namelist())
            self.assertIn("repair-source-drc.json",export.namelist())
            self.assertIsNone(export.testzip())

    def test_stop_during_routing_withholds_package(self):
        path = self.start()
        deadline = time.monotonic()+15
        while time.monotonic()<deadline:
            result = json.loads(self.request(path))
            if any(event["message"]=="Tool started" and event.get("tool")=="route" for event in result["events"]):
                break
            time.sleep(0.02)
        else:
            self.fail("Router did not start.")
        self.request(path+"/stop",b"","POST",self.origin)
        result,_ = self.wait(path)
        self.assertEqual(result["status"],"cancelled")
        with self.assertRaises(HTTPError) as failure:
            self.request(path+"/download")
        self.assertEqual(failure.exception.code,409)

    def test_other_origins_cannot_start_runs(self):
        with self.assertRaises(HTTPError) as failure:
            self.request("/api/runs",b'{}',"POST","http://example.org")
        self.assertEqual(failure.exception.code,403)


if __name__ == "__main__":
    unittest.main()
