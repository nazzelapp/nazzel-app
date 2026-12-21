"""Tiny local web server for the media downloader (stdlib only).

Run:  python3 server.py [--port 8765] [--lan]
"""

import json
import mimetypes
import os
import queue
import re
import shutil
import socket
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core  # noqa: E402

APP_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(APP_DIR, "web")
LIB_PATH = os.path.join(APP_DIR, "library.json")
WORK_ROOT = os.path.join(tempfile.gettempdir(), "dlapp-work")
os.makedirs(WORK_ROOT, exist_ok=True)

JOBS = {}
JOBS_LOCK = threading.Lock()
JOB_QUEUE = queue.Queue()
JOB_TTL = 3 * 3600
LIB_MAX = 60
LIB_KEEP_DAYS = 7


# ---------------------------------------------------------------- library
LIB_LOCK = threading.Lock()


def lib_load():
    try:
        with open(LIB_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def lib_save(items):
    try:
        with open(LIB_PATH, "w", encoding="utf-8") as f:
            json.dump(items[:LIB_MAX], f, ensure_ascii=False)
    except Exception:
        pass


def lib_add(entry):
    with LIB_LOCK:
        items = lib_load()
        items.insert(0, entry)
        # drop old entries and their files
        keep, drop = items[:LIB_MAX], items[LIB_MAX:]
        for d in drop:
            try:
                os.remove(d.get("path") or "")
            except Exception:
                pass
        lib_save(keep)
    return entry


def lib_remove(entry_id):
    with LIB_LOCK:
        items = lib_load()
        rest = []
        for it in items:
            if it.get("id") == entry_id:
                try:
                    os.remove(it.get("path") or "")
                except Exception:
                    pass
            else:
                rest.append(it)
        lib_save(rest)
    return True


def lib_prune():
    cutoff = time.time() - LIB_KEEP_DAYS * 86400
    with LIB_LOCK:
        items = lib_load()
        keep = []
        for it in items:
            if it.get("ts", 0) < cutoff or not os.path.exists(it.get("path") or ""):
                try:
                    os.remove(it.get("path") or "")
                except Exception:
                    pass
            else:
                keep.append(it)
        lib_save(keep)


# ---------------------------------------------------------------- jobs
def new_job(title="", spec=None):
    jid = "%x%04x" % (int(time.time() * 1000), int.from_bytes(os.urandom(2), "big"))
    job = {
        "id": jid, "status": "queued", "pct": 0.0, "speed": "", "eta": "",
        "title": title, "note": "", "error": "", "filename": "", "size": 0,
        "path": "", "created": time.time(), "mode": "", "files": [],
        "_spec": spec or {},
    }
    with JOBS_LOCK:
        JOBS[jid] = job
    JOB_QUEUE.put(jid)
    return jid


def job_dir(jid):
    d = os.path.join(WORK_ROOT, jid)
    os.makedirs(d, exist_ok=True)
    return d


def _progress(jid):
    def cb(pct, speed, eta):
        with JOBS_LOCK:
            j = JOBS.get(jid)
            if j:
                j["pct"] = round(pct, 1)
                if speed:
                    j["speed"] = speed
                if eta:
                    j["eta"] = eta
    return cb


def _finish(jid, files, title, mode, note="", save=True):
    """Record one finished download (single file, or a zip of many)."""
    d = job_dir(jid)
    if len(files) > 1:
        zip_path = os.path.join(d, (title or "الملفات")[:60] + ".zip")
        core.zip_files([f["path"] for f in files], zip_path)
        path, filename = zip_path, os.path.basename(zip_path)
    else:
        path, filename = files[0]["path"], files[0]["filename"]
    size = os.path.getsize(path) if os.path.exists(path) else 0
    with JOBS_LOCK:
        job = JOBS[jid]
        job.update(status="done", pct=100.0, path=path, filename=filename,
                   note=note, title=title or job["title"], mode=mode,
                   size=size, files=[f["filename"] for f in files])
        job.pop("_spec", None)
    if save:
        lib_add({"id": jid, "title": title or filename, "filename": filename,
                 "path": path, "size": size, "mode": mode, "ts": time.time(),
                 "count": len(files)})


def worker():
    while True:
        jid = JOB_QUEUE.get()
        with JOBS_LOCK:
            job = JOBS.get(jid)
            if not job:
                continue
            job["status"] = "running"
            spec = job.get("_spec") or {}
        try:
            d = job_dir(jid)
            kind = spec.get("kind")
            if kind == "quran":
                reciters = core.quran_reciters()
                rec = next((r for r in reciters
                            if r["reciter_id"] == spec["reciter_id"]
                            and r["moshaf_id"] == spec["moshaf_id"]), None)
                if not rec:
                    raise RuntimeError("القارئ مش موجود")
                surah = core.find_surah(spec["surah"])
                fname = f"{surah['name']} - {rec['name']}.mp3"
                res = core.quran_download(rec, surah, os.path.join(d, fname), _progress(jid))
                _finish(jid, [res], res["title"], "audio")
            elif kind == "convert":
                res = core.convert(spec["src"], spec["target"], d, _progress(jid))
                base = os.path.splitext(os.path.basename(spec["src"]))[0]
                _finish(jid, [{"path": res["path"], "filename": res["filename"]}],
                        base + (" - MP3" if spec["target"] == "mp3" else " - مضغوط"),
                        "audio" if spec["target"] == "mp3" else "video")
            else:
                res = core.download(spec["url"], spec["option"], d, _progress(jid),
                                    start=spec.get("start"), end=spec.get("end"),
                                    playlist_limit=spec.get("playlist_limit"))
                _finish(jid, res["files"], res.get("title") or job["title"],
                        res.get("mode", "video"), res.get("note", ""),
                        save=spec.get("save", True))
        except Exception as e:  # noqa: BLE001
            msg = str(e) or "حصل خطأ غير متوقع"
            with JOBS_LOCK:
                job = JOBS.get(jid)
                if job:
                    job.update(status="error", error=msg)
                    job.pop("_spec", None)
            print("[job %s] %s" % (jid, msg), flush=True)
            traceback.print_exc()
        finally:
            JOB_QUEUE.task_done()


def cleaner():
    while True:
        time.sleep(900)
        now = time.time()
        with JOBS_LOCK:
            dead = [k for k, v in JOBS.items()
                    if v["status"] in ("done", "error") and now - v["created"] > JOB_TTL]
            for k in dead:
                JOBS.pop(k, None)
        for k in dead:
            shutil.rmtree(os.path.join(WORK_ROOT, k), ignore_errors=True)
        lib_prune()


# ---------------------------------------------------------------- http
def _content_disposition(filename):
    # Header values must stay latin-1. \w matches Arabic letters in Python 3,
    # so the ASCII fallback is built from an explicit character set instead.
    ascii_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename).strip("_") or "file"
    quoted = urllib.parse.quote(filename, safe="")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quoted}"


class Handler(BaseHTTPRequestHandler):
    server_version = "MediaDL/1.1"

    def log_message(self, fmt, *args):
        pass

    # -- helpers
    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def _static(self, rel):
        path = os.path.normpath(os.path.join(WEB_DIR, rel.lstrip("/")))
        if not path.startswith(WEB_DIR) or not os.path.isfile(path):
            return self._json({"error": "not found"}, 404)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith(".js"):
            ctype = "application/javascript"
        if path.endswith(".webmanifest"):
            ctype = "application/manifest+json"
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text/") or "javascript" in ctype else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _file(self, jid):
        with JOBS_LOCK:
            job = dict(JOBS.get(jid) or {})
        path = job.get("path")
        if not path or not os.path.isfile(path):
            # fall back to the library, so an old entry keeps working
            for it in lib_load():
                if it.get("id") == jid and os.path.isfile(it.get("path") or ""):
                    path = it["path"]
                    job = it
                    break
        if not path or not os.path.isfile(path):
            return self._json({"error": "الملف مش موجود"}, 404)
        size = os.path.getsize(path)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        # Range support: players need 206 so they can seek without pulling the
        # whole file, and iOS refuses audio streams that never answer a Range.
        start, end, status = 0, size - 1, 200
        rng = (self.headers.get("Range") or "").strip()
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)$", rng)
            if m:
                first, last = m.group(1), m.group(2)
                if first:
                    start = int(first)
                    end = int(last) if last else size - 1
                elif last:
                    start = max(0, size - int(last))
                if start >= size or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                end = min(end, size - 1)
                status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Disposition", _content_disposition(job.get("filename") or os.path.basename(path)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(256 * 1024, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    # -- routes
    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path in ("/", "/index.html"):
                return self._static("index.html")
            if path.startswith("/api/job/"):
                jid = path.split("/")[-1]
                with JOBS_LOCK:
                    job = JOBS.get(jid)
                    if not job:
                        return self._json({"error": "مش موجود"}, 404)
                    out = {k: v for k, v in job.items() if not k.startswith("_")}
                out["size_text"] = core.human_size(out.get("size"))
                return self._json(out)
            if path.startswith("/api/file/"):
                return self._file(path.split("/")[-1])
            if path == "/api/library":
                q = (urllib.parse.parse_qs(parsed.query).get("q") or [""])[0].strip()
                items = lib_load()
                if q:
                    items = [i for i in items if q in (i.get("title") or "") or q in (i.get("filename") or "")]
                for i in items:
                    i["size_text"] = core.human_size(i.get("size"))
                    i["date"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(i.get("ts", 0)))
                    i["exists"] = os.path.exists(i.get("path") or "")
                return self._json({"items": items})
            if path == "/api/quran/surahs":
                return self._json({"surahs": core.quran_surahs()})
            if path == "/api/quran/reciters":
                return self._json({"reciters": core.quran_reciters()})
            if path == "/api/health":
                return self._json({"ok": True, "ytdlp": core.YTDLP, "ffmpeg": core.FFMPEG})
            return self._static(path)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._json({"error": str(e)}, 500)

    def do_DELETE(self):
        path = urllib.parse.urlparse(self.path).path
        if path.startswith("/api/library/"):
            lib_remove(path.split("/")[-1])
            return self._json({"deleted": True})
        return self._json({"error": "not found"}, 404)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        body = self._body()
        try:
            if path == "/api/probe":
                return self._json(core.probe(body.get("url", "")))
            if path == "/api/search":
                return self._json({"results": core.search(
                    body.get("q", ""), body.get("n") or 10, body.get("offset") or 0)})
            if path == "/api/convert":
                jid = body.get("job_id") or ""
                src = ""
                with JOBS_LOCK:
                    j = JOBS.get(jid)
                    if j:
                        src = j.get("path") or ""
                if not src:
                    for it in lib_load():
                        if it.get("id") == jid:
                            src = it.get("path") or ""
                if not src or not os.path.exists(src):
                    return self._json({"error": "الملف الأصلي مش موجود"}, 400)
                target = body.get("target")
                if target not in ("mp3", "compress"):
                    return self._json({"error": "تحويل غير معروف"}, 400)
                njid = new_job("تحويل", {"kind": "convert", "src": src, "target": target})
                return self._json({"job_id": njid})
            if path == "/api/download":
                kind = body.get("kind") or "url"
                if kind == "quran":
                    surah = core.find_surah(body.get("surah", ""))
                    rec = body.get("reciter") or {}
                    jid = new_job(f"{surah['name']} - {rec.get('name', '')}",
                                  {"kind": "quran", "surah": str(surah["id"]),
                                   "reciter_id": rec.get("reciter_id"),
                                   "moshaf_id": rec.get("moshaf_id")})
                    return self._json({"job_id": jid, "title": JOBS[jid]["title"]})
                option = body.get("option")
                if not option:
                    q = str(body.get("quality") or "720")
                    option = "a:mp3" if q == "mp3" else f"v:{q}"
                url = (body.get("url") or "").strip()
                if not url:
                    return self._json({"error": "مفيش لينك"}, 400)
                spec = {"kind": "url", "url": url, "option": option,
                        "start": body.get("start") or None,
                        "end": body.get("end") or None,
                        "save": body.get("save") is not False}
                if body.get("playlist_limit"):
                    try:
                        spec["playlist_limit"] = max(1, min(50, int(body["playlist_limit"])))
                    except (TypeError, ValueError):
                        pass
                jid = new_job(body.get("title") or "", spec)
                return self._json({"job_id": jid})
            return self._json({"error": "not found"}, 404)
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        except RuntimeError as e:
            return self._json({"error": str(e)}, 502)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._json({"error": str(e) or "خطأ غير متوقع"}, 500)


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return None


def main():
    port = 8765
    host = "127.0.0.1"
    args = sys.argv[1:]
    if "--port" in args:
        port = int(args[args.index("--port") + 1])
    if "--lan" in args:
        host = "0.0.0.0"
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=cleaner, daemon=True).start()
    srv = ThreadingHTTPServer((host, port), Handler)
    print("\n  محمّل الوسائط شغال")
    print(f"  افتح في المتصفح:  http://localhost:{port}")
    if host == "0.0.0.0":
        ip = lan_ip()
        if ip:
            print(f"  من الموبايل على نفس الواي فاي:  http://{ip}:{port}")
    print("  (سيبه شغال، واقفل النافذة لما تخلص)\n", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n  اتقفل")


if __name__ == "__main__":
    main()
