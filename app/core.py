"""Core fetching logic for the media downloader.

No HTTP server code lives here: everything is a plain function so a second
front end (bot, desktop UI, CLI) can reuse it unchanged.

One rule runs through the whole file: take the cleanest copy the source itself
offers. Nothing is ever post-processed to hide a watermark - if the owner
burned it into the video, that is what the file contains.
"""

import json
import os
import re
import shutil
import subprocess
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(APP_DIR, "cache")
os.makedirs(CACHE_DIR, exist_ok=True)

YTDLP = shutil.which("yt-dlp") or shutil.which("yt-dlp.exe") or "yt-dlp"
FFMPEG = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe") or ""
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")

IMAGE_EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
             "image/gif": ".gif", "image/avif": ".avif"}

DOC_MIME = {
    "application/pdf": ".pdf", "application/x-pdf": ".pdf",
    "application/msword": ".doc",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.ms-excel": ".xls",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.ms-powerpoint": ".ppt",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
    "application/zip": ".zip", "application/x-zip-compressed": ".zip",
    "application/epub+zip": ".epub", "text/plain": ".txt", "text/csv": ".csv",
}
DOC_EXT = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip",
           ".rar", ".7z", ".epub", ".txt", ".csv")
MEDIA_EXT = (".mp4", ".m4v", ".mov", ".webm", ".mkv", ".mp3", ".m4a", ".aac",
             ".ogg", ".opus", ".wav", ".flac")
MEDIA_MIME = {"video/mp4": ".mp4", "video/webm": ".webm", "video/quicktime": ".mov",
              "video/x-matroska": ".mkv", "audio/mpeg": ".mp3", "audio/mp4": ".m4a",
              "audio/x-m4a": ".m4a", "audio/aac": ".aac", "audio/ogg": ".ogg",
              "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/flac": ".flac"}
PLATFORMS = ("youtube.com", "youtu.be", "tiktok.com", "instagram.com", "facebook.com",
             "fb.watch", "twitter.com", "x.com", "soundcloud.com", "vimeo.com",
             "dailymotion.com", "twitch.tv", "t.me", "snapchat.com", "threads.net")
LOCKED_MSG = ("الصفحة دي بتعرض الملف جوه عارض أو محتاجة تسجيل دخول، والتطبيق مش بيفتح "
              "متصفح كامل. ابعت اللينك للمطور على واتساب وهو ينزّلهولك. "
              "ولو الملف ورا حسابك أو دفع، ده كمان شغل المطور مش التطبيق.")


# ---------------------------------------------------------------- helpers
def _http_json(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _short_err(stderr, fallback="تعذّر إتمام الطلب"):
    """Turn yt-dlp noise into one readable Arabic line."""
    text = (stderr or "").strip()
    low = text.lower()
    table = [
        ("unsupported url", "الموقع ده مش مدعوم"),
        ("is not a valid url", "اللينك مش صحيح"),
        ("private video", "المحتوى خاص مش متاح"),
        ("video unavailable", "المحتوى مش متاح"),
        ("unexpected response from webpage request",
         "الموقع رافض الطلبات من الشبكة دي (غالباً حجب IP). جرّب من نت الموبايل أو بعد شوية"),
        ("unexpected response", "الموقع رفض الطلب، جرّب تاني بعد شوية"),
        ("http error 429", "الموقع محدّد عدد الطلبات (429)، استنى دقيقة وجرّب تاني"),
        ("too many requests", "الموقع محدّد عدد الطلبات، استنى دقيقة وجرّب تاني"),
        ("rate limit", "الموقع محدّد عدد الطلبات، استنى دقيقة وجرّب تاني"),
        ("temporarily blocked", "الموقع حاجب الشبكة دي مؤقتاً، جرّب من نت تاني"),
        ("blocked", "الموقع حاجب الطلبات من الشبكة دي، جرّب من نت تاني"),
        ("this video is unavailable", "المحتوى مش متاح"),
        ("empty media response", "إنستجرام مرجّعش أي ملف: البوست غالباً خاص أو محتاج تسجيل دخول"),
        ("check if this post is accessible", "البوست مش متاح من غير تسجيل دخول"),
        ("sign in to confirm", "الموقع طالب تحقق من الشبكة دي (بيحصل مع IP السيرفرات). جرّب من نت الموبايل أو بعد شوية"),
        ("confirm you're not a bot", "الموقع طالب تحقق، جرّب تاني بعد شوية"),
        ("login required", "المحتوى ده محتاج تسجيل دخول"),
        ("age-restricted", "المحتوى ده مقيّد بالعمر"),
        ("confirm your age", "المحتوى ده مقيّد بالعمر"),
        ("geo", "المحتوى ده محجوب جغرافياً"),
        ("http error 404", "اللينك مش موجود (404)"),
        ("http error 403", "الموقع رفض الطلب (403)"),
        ("timed out", "الاتصال أخد وقت طويل، جرّب تاني"),
        ("urlopen error", "مفيش اتصال بالإنترنت"),
        ("requested format", "الجودة المطلوبة مش متاحة في اللينك ده"),
        ("ffmpeg", "محتاج ffmpeg للحاجة دي (pkg install ffmpeg)"),
    ]
    for key, msg in table:
        if key in low:
            return msg
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("ERROR:"):
            return "خطأ: " + line[6:].strip()[:160]
    return fallback


def _fmt_duration(sec):
    try:
        sec = int(sec or 0)
    except (TypeError, ValueError):
        return ""
    if sec <= 0:
        return ""
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def parse_time(text):
    """'90' | '1:30' | '01:02:03' -> seconds (or None)."""
    t = str(text or "").strip()
    if not t:
        return None
    parts = t.split(":")
    try:
        parts = [float(p) for p in parts]
    except ValueError:
        return None
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return int(round(sec)) if sec > 0 else None


def _thumb(info):
    t = info.get("thumbnail")
    if t:
        return t
    for th in reversed(info.get("thumbnails") or []):
        if th.get("url"):
            return th["url"]
    return ""


def _head_type(url):
    """Content-Type of the URL itself, or '' when it cannot be read."""
    headers = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "ar,en;q=0.8"}
    for method, extra in (("GET", {"Range": "bytes=0-0"}), ("HEAD", {})):
        try:
            h = dict(headers)
            h.update(extra)
            req = urllib.request.Request(url, headers=h, method=method)
            with urllib.request.urlopen(req, timeout=15) as r:
                ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if ctype:
                    return ctype
        except Exception:
            continue
    return ""


# ---------------------------------------------------------------- documents
def _normalise_link(url):
    """Rewrite the few share links whose real file is one known endpoint away."""
    m = re.match(r"https?://drive\.google\.com/file/d/([\w-]{10,})", url)
    if m:
        return f"https://drive.google.com/uc?export=download&confirm=t&id={m.group(1)}"
    m = re.match(r"https?://docs\.google\.com/(document|spreadsheets|presentation)/d/([\w-]{10,})", url)
    if m:
        kind = {"document": "document", "spreadsheets": "spreadsheets", "presentation": "presentation"}[m.group(1)]
        return f"https://docs.google.com/{kind}/d/{m.group(2)}/export?format=pdf"
    return url


def _doc_name(doc_url):
    path = urllib.parse.urlparse(doc_url).path
    name = urllib.parse.unquote(os.path.basename(path)) or "ملف"
    if "." not in name:
        name += ".pdf" if "pdf" in doc_url.lower() else ""
    return name


def _doc_result(doc_url, page_url="", title=""):
    name = _doc_name(doc_url)
    if title:
        ext = os.path.splitext(name)[1].lower()
        if ext not in DOC_EXT:
            ext = ".pdf"
        name = re.sub(r'[\\/:*?"<>|]+', " ", title).strip()[:90] + ext
    ext = os.path.splitext(name)[1].lstrip(".").upper() or "ملف"
    return {
        "url": doc_url, "page_url": page_url or doc_url, "title": name,
        "duration": "", "duration_s": 0, "uploader": "", "thumbnail": "",
        "heights": [], "kind": "document", "extractor": "ملف مباشر",
        "options": [{"id": "doc", "kind": "document", "label": "الملف", "sub": ext}],
    }


def _page_title(raw):
    m = re.search(r"<title[^>]*>(.*?)</title>", raw or "", re.I | re.S)
    if not m:
        return ""
    t = re.sub(r"\s+", " ", m.group(1)).strip()
    return t[:120]


def _page_doc_links(url):
    """Look inside a normal web page for a document it embeds or links to."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read(700_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    found = []
    for m in re.finditer(r'<meta[^>]+(?:name|property)=["\'](?:citation_pdf_url|og:pdf)["\'][^>]+'
                         r'content=["\']([^"\']+)', raw, re.I):
        found.append(m.group(1))
    for tag, attr in (("iframe", "src"), ("embed", "src"), ("object", "data"), ("a", "href"), ("source", "src")):
        for m in re.finditer(r"<%s[^>]+%s=[\"']([^\"']+)[\"']" % (tag, attr), raw, re.I):
            u = m.group(1)
            low = u.split("?")[0].lower()
            if low.endswith(DOC_EXT) or "/pdf/" in low or low.endswith("/pdf"):
                found.append(u)
    for m in re.finditer(r'["\']([^"\']*viewer[^"\']*[?&]url=([^"\'&]+))', raw, re.I):
        found.append(urllib.parse.unquote(m.group(2)))
    out = []
    for u in found:
        full = urllib.parse.urljoin(url, u.strip())
        if full.startswith("http") and full not in out:
            out.append(full)
    return out[:3], raw


def _find_document(url, ctype, _depth=0):
    """A page that is not media: is there a document we can hand over?"""
    if ctype in DOC_MIME:
        return _doc_result(url)
    path_low = urllib.parse.urlparse(url).path.lower()
    if path_low.endswith(DOC_EXT):
        return _doc_result(url)
    try:
        links, raw = _page_doc_links(url)
    except Exception:
        links, raw = [], ""
    if links:
        return _doc_result(links[0], page_url=url, title=_page_title(raw))
    media = _page_media(raw, url)
    if media and media["kind"] in ("video", "audio", "stream") and _depth < 1:
        # the page points at a real stream: let the extractor open it properly
        # (a .mpd/.m3u8 manifest is not a file you can just save).
        try:
            return probe(media["url"], _depth + 1)
        except RuntimeError:
            if media["kind"] == "stream":
                media = None      # a manifest we cannot open is not a file to save
    if media:
        if media["kind"] == "image":
            res = _image_result(media["url"], "")
            res["title"] = _page_title(raw) or res["title"]
            res["page_url"] = url
            return res
        return _direct_media_result(media["url"], media["kind"] + "/")
    low = (raw or "").lower()
    if ctype.startswith("text/html") or low:
        return {"kind": "locked", "url": url, "title": "مش قادر أوصل للملف من هنا",
                "message": LOCKED_MSG, "options": [], "thumbnail": "", "duration": "",
                "uploader": "", "heights": []}
    raise RuntimeError("مفيش ملف أقدر أنزّله من اللينك ده")


def _download_file(url, outdir, on_progress=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype.startswith("text/html"):
            raise RuntimeError("الملف طلب تسجيل دخول أو الصفحة رجّعت صفحة ويب بدل الملف")
        cd = r.headers.get("Content-Disposition") or ""
        name = ""
        m = re.search(r"filename\*=UTF-8''([^;]+)", cd, re.I)
        if m:
            name = urllib.parse.unquote(m.group(1))
        else:
            m = re.search(r'filename="?([^";]+)"?', cd, re.I)
            if m:
                name = m.group(1)
        if not name:
            name = _doc_name(url)
        if not os.path.splitext(name)[1]:
            name += DOC_MIME.get(ctype, "") or MEDIA_MIME.get(ctype, "") or IMAGE_EXT.get(ctype, "")
        name = re.sub(r"[^\w\u0600-\u06FF.\- ()]+", "_", name).strip() or "ملف"
        path = os.path.join(outdir, name)
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        with open(path + ".part", "wb") as f:
            while True:
                chunk = r.read(262144)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if on_progress and total:
                    on_progress(min(99.0, done * 100.0 / total), "", "")
        os.replace(path + ".part", path)
    if on_progress:
        on_progress(100.0, "", "")
    return {"path": path, "filename": name, "note": "", "title": name,
            "mode": "document", "height": None}


def _download_image(url, outdir, on_progress=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        ext = IMAGE_EXT.get(ctype, os.path.splitext(urllib.parse.urlparse(url).path)[1] or ".jpg")
        base = os.path.basename(urllib.parse.urlparse(url).path) or "image"
        base = re.sub(r"[^\w\u0600-\u06FF.\-]+", "_", base)
        if not base.lower().endswith(ext):
            base += ext
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        path = os.path.join(outdir, base)
        with open(path + ".part", "wb") as f:
            while True:
                chunk = r.read(262144)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if on_progress and total:
                    on_progress(min(99.0, done * 100.0 / total), "", "")
        os.replace(path + ".part", path)
    if on_progress:
        on_progress(100.0, "", "")
    return {"path": path, "filename": os.path.basename(path), "note": "",
            "title": base, "mode": "image", "height": None}


# ---------------------------------------------------------------- probe
def _raw_info(url, flat=False):
    cmd = [YTDLP, "-J", "--no-warnings", "--socket-timeout", "20"]
    cmd += ["--flat-playlist"] if flat else ["--no-playlist"]
    cmd.append(url)
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=180,
                       encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(_short_err(p.stderr))
    try:
        data = json.loads(p.stdout or "{}")
    except Exception:
        data = {}
    return data or {}


def _is_platform(url):
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in PLATFORMS)


def _direct_media_result(url, ctype=""):
    """A link that already points at a media file: no extraction needed."""
    name = urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(url).path)) or "ملف"
    ext = os.path.splitext(name)[1].lower().lstrip(".")
    if not ext:
        ext = MEDIA_MIME.get(ctype, "").lstrip(".") or ("mp3" if ctype.startswith("audio/") else "mp4")
        name = name + "." + ext
    is_audio = ctype.startswith("audio/") or ext in ("mp3", "m4a", "aac", "ogg", "opus", "wav", "flac")
    kind = "audio" if is_audio else "video"
    return {
        "url": url, "title": name, "duration": "", "duration_s": 0,
        "uploader": "", "thumbnail": "", "heights": [], "kind": kind,
        "extractor": "ملف مباشر",
        "options": [{"id": "a:direct" if is_audio else "v:direct", "kind": kind,
                     "label": "الأصلي", "sub": ext.upper()}],
    }


def _page_media(raw, base):
    """Pull a playable media file out of a page's own og/twitter/video tags."""
    if not raw:
        return None
    metas = {}
    for m in re.finditer(r"<meta\b[^>]*>", raw, re.I):
        tag = m.group(0)
        k = re.search(r'(?:property|name|itemprop)\s*=\s*["\']([^"\']+)', tag, re.I)
        v = re.search(r'content\s*=\s*["\']([^"\']+)', tag, re.I)
        if k and v:
            metas.setdefault(k.group(1).strip().lower(), v.group(1).strip())
    cands = []
    for key in ("og:video:secure_url", "og:video:url", "og:video", "twitter:player:stream",
                "og:audio", "og:audio:url"):
        if metas.get(key):
            cands.append(metas[key])
    for m in re.finditer(r"<(?:video|source|audio)\b[^>]*src\s*=\s*[\"']([^\"']+)", raw, re.I):
        cands.append(m.group(1))
    for m in re.finditer(r'"contentUrl"\s*:\s*"([^"]+)"', raw, re.I):
        cands.append(m.group(1).replace("\\/", "/"))
    images = [metas[k] for k in ("og:image:secure_url", "og:image", "twitter:image") if metas.get(k)]
    for m in re.finditer(r'"thumbnailUrl"\s*:\s*"([^"]+)"', raw, re.I):
        images.append(m.group(1).replace("\\/", "/"))

    def classify(u):
        low = u.split("?")[0].lower()
        if low.endswith((".m3u8", ".mpd")):
            return "stream"
        if low.endswith((".mp4", ".m4v", ".mov", ".webm", ".mkv")):
            return "video"
        if low.endswith((".mp3", ".m4a", ".aac", ".ogg", ".opus", ".wav", ".flac")):
            return "audio"
        if low.endswith((".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif")):
            return "image"
        return ""

    checked = 0
    for u in cands:
        full = urllib.parse.urljoin(base, (u or "").strip())
        if not full.startswith("http"):
            continue
        kind = classify(full)
        if kind in ("video", "audio") and checked < 3:
            # a page often advertises its own viewer URL as og:video; only take
            # something that really answers as a media file.
            checked += 1
            ct = _head_type(full)
            if not (ct.startswith("video/") or ct.startswith("audio/")
                    or ct == "application/octet-stream"):
                continue
        elif not kind and checked < 3:
            checked += 1
            ct = _head_type(full)
            if ct.startswith("video/"):
                kind = "video"
            elif ct.startswith("audio/"):
                kind = "audio"
            elif ct.startswith("image/"):
                kind = "image"
        if kind in ("video", "audio", "stream"):
            return {"kind": kind, "url": full}
    for u in images:
        full = urllib.parse.urljoin(base, (u or "").strip())
        if full.startswith("http"):
            return {"kind": "image", "url": full}
    return None


def _image_result(url, ctype):
    name = os.path.basename(urllib.parse.urlparse(url).path) or "image"
    return {
        "url": url, "title": name, "duration": "", "duration_s": 0,
        "uploader": "", "thumbnail": url, "heights": [], "kind": "image",
        "extractor": "صورة مباشرة",
        "options": [{"id": "img", "kind": "image", "label": "الصورة", "sub": "أعلى دقة"}],
    }


def probe(url, _depth=0):
    """Inspect a link and list only the options it really has."""
    url = (url or "").strip()
    if not re.match(r"^https?://", url, re.I):
        raise ValueError("اكتب لينك كامل يبدأ بـ http")

    url = _normalise_link(url)

    ctype = _head_type(url)
    if ctype.startswith("image/"):
        return _image_result(url, ctype)
    if ctype in DOC_MIME:
        return _doc_result(url)
    path_low = urllib.parse.urlparse(url).path.lower()
    if path_low.endswith(DOC_EXT):
        return _doc_result(url)
    if ctype.startswith("video/") or ctype.startswith("audio/"):
        return _direct_media_result(url, ctype)
    if path_low.endswith(MEDIA_EXT) and not _is_platform(url):
        return _direct_media_result(url, ctype)

    try:
        info = _raw_info(url, flat=True)
    except RuntimeError as err:
        # a known platform that refuses us means its own network answer, not a
        # page with a document hidden in it: keep that error, it is the truth.
        if _is_platform(url):
            raise err
        try:
            return _find_document(url, ctype, _depth)
        except RuntimeError:
            raise err

    hint = _playlist_hint(info)
    if info.get("_type") in ("playlist", "multi_video") and info.get("entries"):
        entries = [e for e in (info.get("entries") or []) if e]
        first = (entries[0] if entries else {}) or {}
        if first.get("formats"):
            info = first
        else:
            entry_url = first.get("url") or first.get("webpage_url") or ""
            if not entry_url.startswith("http") and first.get("id"):
                entry_url = "https://www.youtube.com/watch?v=" + first["id"]
            try:
                info = _raw_info(entry_url) if entry_url else {}
            except RuntimeError:
                info = first

    if info.get("is_live"):
        raise RuntimeError("ده بث مباشر، مش ممكن تنزيله كملف")

    if hint and not info.get("formats"):
        # a playlist we could enumerate but not open item by item: offer the
        # standard ladder and let the download itself report what it got.
        return {
            "url": url, "title": info.get("title") or hint.get("title") or "قائمة",
            "duration": "", "duration_s": 0, "uploader": "", "thumbnail": "",
            "heights": [], "kind": "video", "extractor": "قائمة", "playlist": hint,
            "options": [
                {"id": "v:1080", "kind": "video", "label": "1080p", "sub": "MP4"},
                {"id": "v:720", "kind": "video", "label": "720p", "sub": "MP4"},
                {"id": "v:480", "kind": "video", "label": "480p", "sub": "MP4"},
                {"id": "a:mp3", "kind": "audio", "label": "MP3", "sub": "صوت"},
            ],
        }

    formats = info.get("formats") or []
    heights = sorted({f.get("height") for f in formats
                      if f.get("height") and f.get("vcodec") not in (None, "none")}, reverse=True)
    has_audio = (any(f.get("acodec") not in (None, "none") for f in formats)
                 or info.get("acodec") not in (None, "none"))
    is_image = info.get("vcodec") == "none" and info.get("ext") in ("jpg", "png", "webp") and not heights

    options = []
    if heights:
        shown = [h for h in (1080, 720, 480, 360) if h in heights] or heights[:2]
        for h in shown[:3]:
            options.append({"id": f"v:{h}", "kind": "video", "label": f"{h}p", "sub": "MP4"})
    if has_audio:
        options.append({"id": "a:mp3", "kind": "audio", "label": "MP3", "sub": "صوت"})
    if is_image:
        options.append({"id": "img", "kind": "image", "label": "الصورة", "sub": "أعلى دقة"})
    if not options:
        # yt-dlp's generic extractor says yes to almost any page; if it has
        # nothing we can actually save, try it as a document instead.
        return _find_document(url, ctype, _depth)

    kind = "video" if heights else ("image" if is_image else "audio")
    return {
        "url": info.get("webpage_url") or url,
        "title": info.get("title") or "بدون عنوان",
        "duration": _fmt_duration(info.get("duration")),
        "duration_s": info.get("duration") or 0,
        "uploader": info.get("uploader") or info.get("channel") or "",
        "thumbnail": _thumb(info),
        "heights": heights,
        "kind": kind,
        "extractor": info.get("extractor_key") or "",
        "options": options,
        "playlist": hint,
    }


def _playlist_hint(info):
    """Say whether the link is a playlist/account and how many items it holds."""
    if info.get("_type") not in ("playlist", "multi_video"):
        return None
    n = info.get("playlist_count") or info.get("n_entries") or len(info.get("entries") or [])
    return {"count": int(n or 0), "title": info.get("title") or ""}


# ---------------------------------------------------------------- search
_SEARCH_CACHE = {}
_SEARCH_TTL = 600


def _yt_innertube_search(q, limit=20):
    """YouTube's own JSON search endpoint: about half a second instead of 25."""
    body = json.dumps({
        "context": {"client": {"clientName": "WEB",
                               "clientVersion": "2.20240101.00.00",
                               "hl": "ar", "gl": "EG"}},
        "query": q,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://www.youtube.com/youtubei/v1/search", data=body,
        headers={"Content-Type": "application/json", "User-Agent": UA,
                 "Accept-Language": "ar-EG,ar;q=0.9"})
    with urllib.request.urlopen(req, timeout=12) as r:
        data = json.loads(r.read().decode("utf-8", "replace"))
    out = []

    def walk(node):
        if isinstance(node, dict):
            v = node.get("videoRenderer")
            if v and len(out) < limit:
                title = "".join(x.get("text", "") for x in ((v.get("title") or {}).get("runs") or []))
                byline = "".join(x.get("text", "") for x in ((v.get("ownerText") or {}).get("runs") or []))
                thumbs = ((v.get("thumbnail") or {}).get("thumbnails") or [])
                vid = v.get("videoId") or ""
                if vid:
                    out.append({
                        "url": "https://www.youtube.com/watch?v=" + vid,
                        "title": title,
                        "duration": (v.get("lengthText") or {}).get("simpleText") or "",
                        "uploader": byline,
                        "thumbnail": thumbs[-1]["url"] if thumbs else "",
                    })
            for x in node.values():
                walk(x)
        elif isinstance(node, list):
            for x in node:
                walk(x)

    walk(data)
    return out


def _yt_search_slow(q, want):
    """The old yt-dlp path, kept as a fallback when the JSON endpoint answers nothing."""
    search_url = ("https://www.youtube.com/results?search_query="
                  + urllib.parse.quote(q)
                  + "&gl=EG&hl=ar&sp=EgIQAQ%253D%253D")
    p = subprocess.run(
        [YTDLP, "-J", "--flat-playlist", "--no-warnings", "--socket-timeout", "20", search_url],
        capture_output=True, text=True, timeout=180, encoding="utf-8", errors="replace",
    )
    if p.returncode != 0:
        raise RuntimeError(_short_err(p.stderr, "البحث مش شغال دلوقتي"))
    data = json.loads(p.stdout or "{}")
    out = []
    for e in (data.get("entries") or []):
        if not e:
            continue
        vid = e.get("id")
        out.append({
            "url": e.get("url") or (f"https://www.youtube.com/watch?v={vid}" if vid else ""),
            "title": e.get("title") or "",
            "duration": _fmt_duration(e.get("duration")),
            "uploader": e.get("uploader") or e.get("channel") or "",
            "thumbnail": _thumb(e),
        })
    return out[:want]


def search(query, n=10, offset=0):
    """Search by name; returns a list the person picks from."""
    q = (query or "").strip()
    if not q:
        raise ValueError("اكتب اسم الأغنية أو المقطع")
    want = max(1, int(n or 10)) + max(0, int(offset or 0))
    key = q.lower()
    hit = _SEARCH_CACHE.get(key)
    if hit and time.time() - hit[0] < _SEARCH_TTL:
        out = list(hit[1])
    else:
        try:
            out = _yt_innertube_search(q, max(want, 15))
        except Exception:
            out = []
        if not out:
            out = _yt_search_slow(q, want)
        _SEARCH_CACHE[key] = (time.time(), list(out))
        if len(_SEARCH_CACHE) > 300:
            for k in sorted(_SEARCH_CACHE, key=lambda k: _SEARCH_CACHE[k][0])[:150]:
                _SEARCH_CACHE.pop(k, None)
    out = out[:want]
    arabic_query = any("\u0600" <= ch <= "\u06FF" for ch in q)

    def rank(item):
        score = 0
        if arabic_query and any("\u0600" <= ch <= "\u06FF" for ch in (item["title"] or "")):
            score -= 2
        up = item["uploader"] or ""
        if any(k in up for k in ("مصر", "Egypt", "Masr", "مزيكا", "Mazzika", "Egyptian")):
            score -= 2
        if any(k in up for k in ("السعودية", "Saudi", "الخليج", "Gulf", "Kuwait", "الكويت")):
            score += 1
        return score

    out = [it for _, it in sorted(enumerate(out), key=lambda pair: (rank(pair[1]), pair[0]))]
    return out[max(0, int(offset or 0)):]


# ---------------------------------------------------------------- download
_PROG = re.compile(r"PROG\s+([\d.]+)%(?:\s+of\s+\S+)?\s+at\s+(\S+)\s+ETA\s+(\S+)")


def download(url, option, outdir, on_progress=None, info=None,
             start=None, end=None, playlist_limit=None):
    """Download into outdir. Returns dict with a files list (one or many)."""
    os.makedirs(outdir, exist_ok=True)
    if option == "img":
        one = _download_image(url, outdir, on_progress)
        return {"files": [one], "note": "", "title": one["title"], "mode": "image"}
    if option == "doc":
        one = _download_file(url, outdir, on_progress)
        return {"files": [one], "note": "", "title": one["title"], "mode": "document"}
    if option in ("v:direct", "a:direct"):
        one = _download_file(url, outdir, on_progress)
        mode = "audio" if option.startswith("a:") else "video"
        one["mode"] = mode
        return {"files": [one], "note": "", "title": one["title"], "mode": mode}

    bulk = bool(playlist_limit)
    if bulk:
        info = info or {}
        heights = None          # unknown until yt-dlp picks, so no audio downgrade
    else:
        info = info or _raw_info(url)
        heights = sorted({f.get("height") for f in (info.get("formats") or [])
                          if f.get("height") and f.get("vcodec") not in (None, "none")}, reverse=True)

    cmd = [YTDLP, "--newline", "--no-warnings", "--socket-timeout", "20",
           "--concurrent-fragments", "4", "--no-mtime", "--continue",
           "--progress-template",
           "download:PROG %(progress._percent_str)s of %(progress._total_bytes_str)s "
           "at %(progress._speed_str)s ETA %(progress._eta_str)s",
           "-o", os.path.join(outdir, "%(title).90B.%(ext)s")]

    if playlist_limit:
        cmd += ["--yes-playlist", "--playlist-end", str(int(playlist_limit))]
    else:
        cmd += ["--no-playlist"]

    s_sec, e_sec = parse_time(start), parse_time(end)
    if s_sec is not None or e_sec is not None:
        if not FFMPEG:
            raise RuntimeError("القص محتاج ffmpeg (pkg install ffmpeg)")
        section = f"*{s_sec or 0}-{e_sec if e_sec else ''}"
        cmd += ["--download-sections", section, "--force-keyframes-at-cuts"]

    used_h = None
    mode = "video"
    fallback_note = ""
    if option.startswith("a:"):
        mode = "audio"
        fmt = option.split(":", 1)[1]
        if fmt not in ("mp3", "m4a"):
            raise ValueError("صيغة صوت غير معروفة")
        if "tiktok" in url.lower():
            cmd += ["-x", "--audio-format", fmt, "--audio-quality", "0",
                    "-f", "ba[format_id!*=watermark][format_id!*=download]/ba"]
        else:
            cmd += ["-x", "--audio-format", fmt, "--audio-quality", "0", "-f", "ba/b"]
    elif option.startswith("v:") and heights is not None and not heights:
        mode = "audio"
        cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "0", "-f", "ba/b"]
        option = "a:mp3"
        fallback_note = "المصدر صوت بس، نزّلناه MP3"
    elif option.startswith("v:"):
        want = int(option.split(":", 1)[1])
        have = [h for h in (heights or []) if h <= want]
        used_h = max(have) if have else (min(heights) if heights else want)
        if "tiktok" in url.lower():
            # never hand over the watermarked copy: if the clean stream is not
            # there, the whole link fails instead of silently succeeding.
            sel = (f"bv*[height<={want}][format_id!*=watermark][format_id!*=download]"
                   f"+ba[format_id!*=watermark][format_id!*=download]"
                   f"/b[height<={want}][format_id!*=watermark][format_id!*=download]")
            cmd += ["-f", sel]
        else:
            cmd += ["-f", f"bv*[height<={want}]+ba/b[height<={want}]/b"]
        cmd += ["-S", f"res:{used_h},ext:mp4:m4a",
                "--merge-output-format", "mp4", "--remux-video", "mp4"]
    else:
        raise ValueError("اختيار غير معروف")
    cmd.append(url)

    before = set(os.listdir(outdir))
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace", bufsize=1)
    for line in proc.stdout:
        m = _PROG.search(line)
        if m and on_progress:
            try:
                on_progress(float(m.group(1)), m.group(2).strip(), m.group(3).strip())
            except Exception:
                pass
    stderr = proc.stderr.read()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(_short_err(stderr))

    files = [os.path.join(outdir, f) for f in sorted(set(os.listdir(outdir)) - before)]
    files = [f for f in files if not f.endswith((".part", ".ytdl", ".temp"))]
    if not files:
        files = [os.path.join(outdir, f) for f in os.listdir(outdir)]
        files = [f for f in files if not f.endswith((".part", ".ytdl", ".temp"))]
    if not files:
        raise RuntimeError("اللينك مافيهوش ملف وسائط (يمكن يكون منشور نصي أو صورة)")
    files.sort(key=os.path.getmtime)

    note = fallback_note
    if mode == "video" and used_h and heights and used_h < int(option.split(":")[1]):
        note = (note + " · " if note else "") + \
               f"المصدر مافيهوش {option.split(':')[1]}p، نزّلناه بـ {used_h}p"
    if on_progress:
        on_progress(100.0, "", "")
    out = [{"path": p, "filename": os.path.basename(p), "note": note,
            "title": info.get("title") or "", "mode": mode, "height": used_h} for p in files]
    return {"files": out, "note": note, "title": info.get("title") or "",
            "mode": mode, "height": used_h}


def zip_files(paths, dest):
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_STORED) as z:
        for p in paths:
            z.write(p, os.path.basename(p))
    return dest


# ---------------------------------------------------------------- convert
def convert(src, target, outdir, on_progress=None):
    """mp4 -> mp3, or a smaller mp4. ffmpeg only, no re-download."""
    if not FFMPEG:
        raise RuntimeError("التحويل محتاج ffmpeg (pkg install ffmpeg)")
    base = os.path.splitext(os.path.basename(src))[0]
    if target == "mp3":
        out = os.path.join(outdir, base + ".mp3")
        cmd = [FFMPEG, "-y", "-i", src, "-vn", "-acodec", "libmp3lame", "-q:a", "2", out]
    elif target == "compress":
        out = os.path.join(outdir, base + " - مضغوط.mp4")
        cmd = [FFMPEG, "-y", "-i", src, "-c:v", "libx264", "-crf", "30", "-preset", "veryfast",
               "-vf", "scale=-2:min(720\\,ih)", "-c:a", "aac", "-b:a", "96k", out]
    else:
        raise ValueError("تحويل غير معروف")
    if on_progress:
        on_progress(5.0, "", "")
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=3600,
                       encoding="utf-8", errors="replace")
    if p.returncode != 0 or not os.path.exists(out):
        raise RuntimeError(_short_err(p.stderr, "التحويل فشل"))
    if on_progress:
        on_progress(100.0, "", "")
    return {"path": out, "filename": os.path.basename(out),
            "size": os.path.getsize(out), "target": target}


# ---------------------------------------------------------------- Quran
QURAN_API = "https://mp3quran.net/api/v3/"
POPULAR = ["عبد الباسط عبد الصمد", "محمد صديق المنشاوي", "محمود خليل الحصري",
           "محمد الطبلاوي", "مشاري راشد العفاسي", "ماهر المعيقلي", "ياسر الدوسري",
           "سعد الغامدي", "أحمد بن علي العجمي", "عبد الرحمن السديس"]


def _cached(name, url, ttl=7 * 86400):
    path = os.path.join(CACHE_DIR, name)
    try:
        if os.path.exists(path) and time.time() - os.path.getmtime(path) < ttl:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    data = _http_json(url)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return data


def quran_surahs():
    d = _cached("suwar.json", QURAN_API + "suwar?language=ar")
    return [{"id": s["id"], "name": s["name"]} for s in d.get("suwar", [])]


def quran_reciters():
    d = _cached("reciters.json", QURAN_API + "reciters?language=ar")
    out = []
    for r in d.get("reciters", []):
        for m in r.get("moshaf", []):
            surahs = [int(x) for x in (m.get("surah_list") or "").split(",") if x.strip().isdigit()]
            if len(surahs) < 114:
                continue
            out.append({
                "reciter_id": r["id"],
                "name": r["name"],
                "moshaf_id": m["id"],
                "moshaf_name": m.get("name") or "",
                "server": m["server"] if m["server"].endswith("/") else m["server"] + "/",
            })

    def _key(n):
        return re.sub(r"[\s\u0640]", "", n or "")

    def rank(item):
        k = _key(item["name"])
        for i, name in enumerate(POPULAR):
            if _key(name) == k or _key(name) in k or k in _key(name):
                return i
        return len(POPULAR)

    out.sort(key=lambda i: (rank(i), i["name"]))
    return out


def _norm_ar(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
    s = s.replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    s = re.sub(r"^(سوره|سورة)\s+", "", s.strip())
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def find_surah(text):
    """Resolve 'الكهف', 'سورة الكهف' or '18' to one surah."""
    raw = (text or "").strip()
    if not raw:
        raise ValueError("اكتب اسم السورة أو رقمها")
    surahs = quran_surahs()
    if raw.isdigit():
        n = int(raw)
        for s in surahs:
            if s["id"] == n:
                return s
        raise ValueError("رقم السورة لازم يكون من 1 لـ 114")
    want = _norm_ar(raw)
    for s in surahs:
        if _norm_ar(s["name"]) == want:
            return s
    for s in surahs:
        if want and want in _norm_ar(s["name"]):
            return s
    raise ValueError(f"مفيش سورة اسمها «{raw}»")


def quran_url(reciter, surah_id):
    return f"{reciter['server']}{int(surah_id):03d}.mp3"


def quran_download(reciter, surah, dest_path, on_progress=None):
    url = quran_url(reciter, surah["id"])
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    tmp = dest_path + ".part"
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(262144)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if on_progress and total:
                on_progress(min(99.0, done * 100.0 / total), "", "")
    os.replace(tmp, dest_path)
    if on_progress:
        on_progress(100.0, "", "")
    return {"path": dest_path, "filename": os.path.basename(dest_path),
            "title": f"{surah['name']} - {reciter['name']}", "mode": "audio", "note": ""}


def human_size(n):
    n = float(n or 0)
    for unit in ("بايت", "ك.ب", "م.ب", "ج.ب"):
        if n < 1024 or unit == "ج.ب":
            return f"{n:.0f} {unit}" if unit == "بايت" else f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} ج.ب"
