#!/usr/bin/env python3
import subprocess, html
from pathlib import Path
from typing import Tuple, List, Dict
from flask import Flask, request, render_template, send_from_directory, abort, jsonify
import requests
from minio import Minio
from minio.error import S3Error
import os

ROOT_DIR = Path(os.environ.get("DASH_ROOT", "/workspace/fooocus-proj")).resolve()
SUPERVISOR_PROGRAMS = [p.strip() for p in os.environ.get("DASH_PROGRAMS", "fooocus,dashboard,nginx,minio").split(",") if p.strip()]
FOO_PROGRAM = os.environ.get("FOO_PROGRAM", "fooocus")
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", 12 * 1024 * 1024 * 1024))
SECRET_KEY = os.environ.get("DASH_SECRET", "change-me")

MINIO_ENDPOINT = os.environ.get("MINIO_ENDPOINT", f"127.0.0.1:{os.environ.get('MINIO_API_PORT','9000')}")
MINIO_USE_SSL = os.environ.get("MINIO_USE_SSL", "false").lower() in ("1","true","yes")
MINIO_ACCESS_KEY = os.environ.get("MINIO_ACCESS_KEY", "admin")
MINIO_SECRET_KEY = os.environ.get("MINIO_SECRET_KEY", "supersecret123")
MINIO_DEFAULT_BUCKET = os.environ.get("MINIO_BUCKET", "models")

app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
app.secret_key = SECRET_KEY
ROOT_DIR.mkdir(parents=True, exist_ok=True)

def supctl(*args) -> Tuple[int, str]:
    p = subprocess.run(["supervisorctl", *args], capture_output=True, text=True)
    return p.returncode, (p.stdout or p.stderr)

def sup_status_all() -> List[Dict[str,str]]:
    code, out = supctl("status")
    items = []
    for line in (out or "").splitlines():
        parts = line.split()
        if not parts: continue
        name = parts[0]
        state = parts[1] if len(parts) > 1 else "UNKNOWN"
        items.append({"name": name, "state": state, "raw": line})
    return items

def foo_status() -> str:
    _, out = supctl("status", FOO_PROGRAM)
    line = (out or "").strip()
    if "RUNNING" in line:   return "RUNNING"
    if "STOPPED" in line:   return "STOPPED"
    if "STARTING" in line:  return "STARTING"
    if any(k in line for k in ("BACKOFF","FATAL","EXITED")): return "ERROR"
    return line or "UNKNOWN"

def safe_path(rel: str) -> Path:
    base = ROOT_DIR.resolve()
    p = (base / rel).resolve()
    if not str(p).startswith(str(base)):
        abort(403)
    return p

def human_size(n: int) -> str:
    for unit in ("B","KB","MB","GB","TB","PB"):
        if n < 1024: return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.0f} EB"

def crumbs_for(cur: str) -> List[Dict[str,str]]:
    parts = [seg for seg in cur.split("/") if seg]
    crumbs, acc = [], ""
    for seg in parts:
        acc = f"{acc}/{seg}".strip("/")
        crumbs.append({"name": seg, "p": acc})
    return crumbs

def minio_client() -> Minio:
    return Minio(MINIO_ENDPOINT, access_key=MINIO_ACCESS_KEY, secret_key=MINIO_SECRET_KEY, secure=MINIO_USE_SSL)

@app.get("/")
@app.get("/dashboard/")
def index(): return browse()

@app.get("/browse")
def browse():
    cur = request.args.get("p", "").strip().lstrip("/")
    abspath = safe_path(cur)
    if not abspath.exists():
        abspath.mkdir(parents=True, exist_ok=True)
        cur = ""
        abspath = ROOT_DIR

    parent = "/".join(cur.split("/")[:-1]) if cur else ""
    entries = []
    for child in sorted(abspath.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        try: size = "-" if child.is_dir() else human_size(child.stat().st_size)
        except Exception: size = "?"
        entries.append({"name": child.name, "rel": str((Path(cur)/child.name)).lstrip("/"), "is_dir": child.is_dir(), "size": size})

    services = sup_status_all()
    return render_template("index.html",
        status=foo_status(), root=str(ROOT_DIR), abspath=str(abspath), cur=cur, parent=parent,
        crumbs=crumbs_for(cur), entries=entries, services=services,
        minio_endpoint=MINIO_ENDPOINT, minio_bucket=MINIO_DEFAULT_BUCKET)

@app.get("/logs")
def logs_page():
    services = [s["name"] for s in sup_status_all()]
    return render_template("logs.html", status=foo_status(), services=services)

@app.get("/download/<path:p>")
def download(p):
    ap = safe_path(p)
    if not ap.exists() or ap.is_dir(): abort(404)
    return send_from_directory(ap.parent, ap.name, as_attachment=False)

@app.post("/upload")
def upload():
    cur = request.form.get("p","").strip().lstrip("/")
    dest = safe_path(cur); dest.mkdir(parents=True, exist_ok=True)
    f = request.files.get("file")
    if not f or f.filename=="": return jsonify({"ok":False,"error":"no_file"}),400
    tmp = dest / (".upload."+Path(f.filename).name); target = dest / Path(f.filename).name
    f.save(tmp);  target.exists() and target.unlink(); tmp.replace(target)
    return jsonify({"ok":True})

@app.post("/delete")
def delete():
    cur = request.form.get("p","").strip().lstrip("/")
    name = request.form.get("name",""); ap = safe_path(str(Path(cur)/name))
    if not ap.exists() or ap.is_dir(): return jsonify({"ok":False,"error":"not_found_or_dir"}),400
    ap.unlink(); return jsonify({"ok":True})

@app.post("/action/<op>")
def action(op):
    if op in ("start","restart","stop"): supctl(op, FOO_PROGRAM)
    else: abort(400)
    return jsonify({"ok":True})

@app.get("/api/services")
def api_services(): return jsonify({"services": sup_status_all()})

@app.post("/api/services/<name>/<op>")
def api_service_op(name,op):
    if op not in ("start","stop","restart"): abort(400)
    supctl(op,name); return jsonify({"ok":True})

@app.get("/api/logs/<name>")
def api_logs(name):
    def tail(s): c,out = supctl("tail", name, s); return out
    return jsonify({"stdout": html.escape(tail("stdout") or ""), "stderr": html.escape(tail("stderr") or "")})

# HTTP fetch to local dir
@app.post("/fetch_url")
def fetch_url():
    cur = request.form.get("p","").strip().lstrip("/")
    url = request.form.get("url","").strip()
    if not url: return jsonify({"ok":False,"error":"no_url"}),400
    dest = safe_path(cur); dest.mkdir(parents=True, exist_ok=True)
    fn = url.split("/")[-1].split("?")[0] or "download.bin"; target = dest / fn
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(target,"wb") as f:
                for ch in r.iter_content(65536):
                    if ch: f.write(ch)
        return jsonify({"ok":True,"file":fn})
    except Exception as e: return jsonify({"ok":False,"error":str(e)}),500

# MinIO list/copy/upload
@app.get("/api/minio/buckets")
def minio_buckets():
    try:
        c = minio_client()
        return jsonify({"ok":True,"buckets":[{"name":b.name} for b in c.list_buckets()]})
    except Exception as e: return jsonify({"ok":False,"error":str(e)}),500

@app.get("/api/minio/list")
def minio_list():
    b = request.args.get("bucket", MINIO_DEFAULT_BUCKET); prefix = request.args.get("prefix","")
    try:
        c = minio_client(); objs=[]
        for o in c.list_objects(b, prefix=prefix, recursive=True):
            if getattr(o,"is_dir",False): continue
            objs.append({"key":o.object_name,"size":getattr(o,"size",0)})
        return jsonify({"ok":True,"objects":objs[:1000]})
    except S3Error as e: return jsonify({"ok":False,"error":f"S3: {e.code} {e.message}"}),500
    except Exception as e: return jsonify({"ok":False,"error":str(e)}),500

@app.post("/api/minio/copy")
def minio_copy():
    cur = request.form.get("p","").strip().lstrip("/")
    b = request.form.get("bucket", MINIO_DEFAULT_BUCKET); key = request.form.get("key","")
    if not key: return jsonify({"ok":False,"error":"no_key"}),400
    dest = safe_path(cur); dest.mkdir(parents=True, exist_ok=True); target = dest / Path(key).name
    try: c=minio_client(); c.fget_object(b,key,str(target)); return jsonify({"ok":True,"file":str(target)})
    except Exception as e: return jsonify({"ok":False,"error":str(e)}),500

@app.post("/api/minio/upload")
def minio_upload():
    cur = request.form.get("p","").strip().lstrip("/")
    name = request.form.get("name",""); b = request.form.get("bucket", MINIO_DEFAULT_BUCKET)
    if not name: return jsonify({"ok":False,"error":"no_file"}),400
    src = safe_path(str(Path(cur)/name))
    if not src.exists() or src.is_dir(): return jsonify({"ok":False,"error":"not_found"}),404
    try: c=minio_client(); c.fput_object(b, src.name, str(src)); return jsonify({"ok":True,"key":src.name,"bucket":b})
    except Exception as e: return jsonify({"ok":False,"error":str(e)}),500

if __name__ == "__main__":
    app.run("127.0.0.1", 5000, debug=False)
