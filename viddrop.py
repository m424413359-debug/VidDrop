"""
VidDrop — واجهة رسومية أنيقة لأداة yt-dlp
A modern GUI for yt-dlp (CustomTkinter)

الميزات:
  • جلب معلومات الفيديو (العنوان، الصورة المصغرة، المدة) واختيار الجودة
  • الترجمة: بدون / أصلية / تلقائية (مترجمة آلياً) + اللغة + الصيغة + طريقة الحفظ
  • قائمة انتظار تتحمّل بالترتيب مع إيقاف واستئناف
  • استئناف تلقائي عند انقطاع الإنترنت، وحفظ القائمة عند إغلاق البرنامج
  • مراقبة الحافظة: انسخ رابطاً من المتصفح فيظهر لك اقتراح التحميل
  • واجهة عربية / إنجليزية، ووضع داكن / فاتح
  • تحديث البرنامج من داخله عند صدور نسخة جديدة على GitHub
  • يجهّز نفسه على أي جهاز Windows: ينزّل Deno (مطلوب ليوتيوب) تلقائياً في أول تشغيل
"""

import io
import json
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
import uuid
import webbrowser
import zipfile
from tkinter import filedialog, messagebox, TclError

import customtkinter as ctk
from PIL import Image
import yt_dlp
from yt_dlp.utils import DownloadCancelled, DownloadError

# ─────────────────────────── إعدادات عامة ───────────────────────────

APP_NAME = "VidDrop"
APP_VERSION = "1.3.1"
GITHUB_REPO = "m424413359-debug/VidDrop"
UPDATE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{GITHUB_REPO}/releases/latest"
DENO_URL = "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip"
IS_FROZEN = getattr(sys, "frozen", False)  # True عند التشغيل كـ VidDrop.exe
IS_WINDOWS = sys.platform.startswith("win")
NO_WINDOW = 0x08000000 if IS_WINDOWS else 0  # CREATE_NO_WINDOW — لا تظهر نافذة سوداء عند تشغيل برنامج مساعد


def set_config_dir(path):
    """مكان الإعدادات والقائمة والملفات المساعدة (~/.viddrop)."""
    global CONFIG_DIR, SETTINGS_FILE, QUEUE_FILE, UPDATE_DIR, BIN_DIR, ERROR_LOG
    CONFIG_DIR = path
    SETTINGS_FILE = os.path.join(path, "settings.json")
    QUEUE_FILE = os.path.join(path, "queue.json")
    UPDATE_DIR = os.path.join(path, "update")
    BIN_DIR = os.path.join(path, "bin")      # Deno الذي ينزّله البرنامج
    ERROR_LOG = os.path.join(path, "error.log")


set_config_dir(os.path.join(os.path.expanduser("~"), ".viddrop"))
DEFAULT_FOLDER = os.path.join(os.path.expanduser("~"), "Downloads", "VidDrop")

ACCENT = "#7C5CFF"
ACCENT_HOVER = "#6747F5"
SUCCESS = "#22C55E"
DANGER = "#EF4444"
WARNING = "#F59E0B"
MUTED = ("#6B7280", "#9CA3AF")
CARD = ("#FFFFFF", "#1C1D24")
CARD_2 = ("#F3F4F8", "#24252E")
BG = ("#EEF0F5", "#121318")

FONT_FAMILY = "Segoe UI" if sys.platform.startswith("win") else None

DEFAULT_SETTINGS = {
    "language": "ar",
    "appearance": "dark",
    "folder": DEFAULT_FOLDER,
    "clipboard": True,
    "queue_running": True,
    "quick_quality": "1080",
    "auto_update_check": True,
}

# ─────────────────────────── النصوص (عربي / إنجليزي) ───────────────────────────

TEXTS = {
    "ar": {
        "subtitle": "حمّل فيديوهاتك بالجودة التي تريدها — بسهولة",
        "link": "رابط الفيديو",
        "url_ph": "الصق رابط الفيديو هنا…",
        "paste": "لصق",
        "fetch": "جلب المعلومات",
        "fetching": "جارٍ جلب المعلومات…",
        "options": "خيارات التحميل",
        "quality": "الجودة",
        "best": "أفضل جودة متاحة",
        "audio": "صوت فقط (MP3)",
        "subs": "الترجمة",
        "sub_none": "بدون",
        "sub_manual": "أصلية",
        "sub_auto": "تلقائية / آلية",
        "sub_lang": "اللغة",
        "sub_fmt": "الصيغة",
        "sub_mode": "طريقة الحفظ",
        "mode_file": "ملف منفصل",
        "mode_embed": "داخل الفيديو",
        "mode_both": "الاثنين",
        "no_subs": "لا توجد ترجمة من هذا النوع",
        "save_to": "مكان الحفظ",
        "browse": "تغيير",
        "add": "⬇   أضف إلى التحميل",
        "queue": "قائمة التحميل",
        "empty": "لا توجد تحميلات بعد.\nالصق رابطاً، أو انسخه من المتصفح وسيظهر هنا اقتراح.",
        "clip": "مراقبة الحافظة",
        "pause_all": "إيقاف القائمة",
        "resume_all": "تشغيل القائمة",
        "clear_done": "مسح المكتمل",
        "st_pending": "في الانتظار",
        "st_downloading": "جارٍ التحميل",
        "st_processing": "جارٍ المعالجة (دمج / تحويل)…",
        "st_done": "اكتمل ✓",
        "st_error": "فشل: {e}",
        "st_paused": "متوقف مؤقتاً",
        "st_retry": "انقطع الاتصال — محاولة جديدة خلال {s} ث",
        "st_offline": "لا يوجد إنترنت — بانتظار عودة الاتصال…",
        "st_queue_off": "القائمة متوقفة",
        "pause": "إيقاف",
        "resume": "استئناف",
        "remove": "حذف",
        "retry": "إعادة",
        "open": "فتح المجلد",
        "detected": "رابط جديد في الحافظة",
        "details": "عرض الخيارات",
        "quick": "تحميل سريع",
        "ignore": "تجاهل",
        "invalid": "الرابط غير صالح",
        "fetch_fail": "تعذّر جلب المعلومات: {e}",
        "playlist": "هذا رابط قائمة تشغيل — الإصدار الحالي يدعم الفيديو الواحد.",
        "ffmpeg_missing": "تنبيه: FFmpeg غير موجود — الجودات العالية وتحويل MP3 ودمج الترجمة لن تعمل.",
        "deno_missing": "تنبيه: Deno غير مثبّت — قد لا تظهر كل الجودات من يوتيوب.",
        "deno_downloading": "تجهيز لمرة واحدة: تنزيل مكوّن يوتيوب (Deno)…   {p}",
        "deno_failed": "تعذّر تنزيل مكوّن يوتيوب — قد لا تظهر كل الجودات",
        "progress": "{p}   •   {speed}   •   متبقٍ {eta}",
        "duration": "المدة",
        "added": "✓ أُضيف إلى القائمة",
        "ph_video": "الفيديو",
        "ph_audio": "الصوت",
        "ph_subs": "تحميل الترجمة…",
        "confirm_title": "إلغاء التحميل",
        "confirm_remove": "التحميل لم يكتمل بعد.\nسيُحذف من القائمة وتُحذف كل الملفات التي نزلت منه (فيديو أو صوت أو ترجمة).\n\nهل أنت متأكد؟",
        "count": "{n} عنصر",
        "lang_btn": "English",
        "dark": "داكن",
        "light": "فاتح",
        "upd_auto": "تحديث تلقائي",
        "upd_available": "نسخة جديدة متوفرة: v{v}",
        "upd_notes": "ما الجديد؟",
        "upd_install": "تحديث",
        "upd_page": "افتح صفحة التحميل",
        "upd_later": "لاحقاً",
        "upd_downloading": "جارٍ تنزيل التحديث v{v}…   {p}",
        "upd_failed": "توقف تنزيل التحديث: {e}",
        "upd_retry": "حاول مجدداً",
        "upd_bad_size": "الملف الذي نزل ناقص",
        "upd_ready": "التحديث v{v} جاهز ✓ — أعد تشغيل البرنامج لتثبيته",
        "upd_restart": "أعد التشغيل الآن",
        "upd_notes_title": "ما الجديد في v{v}",
        "upd_no_notes": "لا توجد ملاحظات لهذه النسخة.",
        "upd_confirm_title": "إعادة التشغيل للتحديث",
        "upd_confirm": "هناك تحميل جارٍ الآن.\nسيتوقف، ثم يكمل من حيث توقف بعد فتح النسخة الجديدة.\n\nهل تريد المتابعة؟",
    },
    "en": {
        "subtitle": "Download your videos in the quality you want — effortlessly",
        "link": "Video link",
        "url_ph": "Paste a video link here…",
        "paste": "Paste",
        "fetch": "Fetch info",
        "fetching": "Fetching info…",
        "options": "Download options",
        "quality": "Quality",
        "best": "Best available",
        "audio": "Audio only (MP3)",
        "subs": "Subtitles",
        "sub_none": "None",
        "sub_manual": "Original",
        "sub_auto": "Auto / translated",
        "sub_lang": "Language",
        "sub_fmt": "Format",
        "sub_mode": "Save as",
        "mode_file": "Separate file",
        "mode_embed": "Inside video",
        "mode_both": "Both",
        "no_subs": "No subtitles of this type",
        "save_to": "Save to",
        "browse": "Change",
        "add": "⬇   Add to downloads",
        "queue": "Downloads",
        "empty": "No downloads yet.\nPaste a link, or copy one in your browser and a suggestion will pop up.",
        "clip": "Watch clipboard",
        "pause_all": "Pause queue",
        "resume_all": "Start queue",
        "clear_done": "Clear finished",
        "st_pending": "Waiting",
        "st_downloading": "Downloading",
        "st_processing": "Processing (merge / convert)…",
        "st_done": "Completed ✓",
        "st_error": "Failed: {e}",
        "st_paused": "Paused",
        "st_retry": "Connection lost — retrying in {s}s",
        "st_offline": "No internet — waiting for connection…",
        "st_queue_off": "Queue paused",
        "pause": "Pause",
        "resume": "Resume",
        "remove": "Remove",
        "retry": "Retry",
        "open": "Open folder",
        "detected": "New link in clipboard",
        "details": "Show options",
        "quick": "Quick download",
        "ignore": "Ignore",
        "invalid": "Invalid link",
        "fetch_fail": "Couldn't fetch info: {e}",
        "playlist": "This is a playlist link — this version supports single videos.",
        "ffmpeg_missing": "Warning: FFmpeg not found — high qualities, MP3 and embedded subtitles won't work.",
        "deno_missing": "Warning: Deno is not installed — some YouTube qualities may be missing.",
        "deno_downloading": "One-time setup: downloading the YouTube component (Deno)…   {p}",
        "deno_failed": "Couldn't download the YouTube component — some qualities may be missing",
        "progress": "{p}   •   {speed}   •   {eta} left",
        "duration": "Duration",
        "added": "✓ Added to downloads",
        "ph_video": "Video",
        "ph_audio": "Audio",
        "ph_subs": "Downloading subtitles…",
        "confirm_title": "Cancel download",
        "confirm_remove": "This download isn't finished yet.\nIt will be removed from the list and every file downloaded for it (video, audio or subtitles) will be deleted.\n\nAre you sure?",
        "count": "{n} items",
        "lang_btn": "عربي",
        "dark": "Dark",
        "light": "Light",
        "upd_auto": "Auto-update",
        "upd_available": "A new version is available: v{v}",
        "upd_notes": "What's new?",
        "upd_install": "Update",
        "upd_page": "Open download page",
        "upd_later": "Later",
        "upd_downloading": "Downloading update v{v}…   {p}",
        "upd_failed": "Update download stopped: {e}",
        "upd_retry": "Try again",
        "upd_bad_size": "the downloaded file is incomplete",
        "upd_ready": "Update v{v} is ready ✓ — restart the app to install it",
        "upd_restart": "Restart now",
        "upd_notes_title": "What's new in v{v}",
        "upd_no_notes": "No notes for this version.",
        "upd_confirm_title": "Restart to update",
        "upd_confirm": "A download is running right now.\nIt will stop, then continue where it left off once the new version opens.\n\nContinue?",
    },
}

# ─────────────────────────── أدوات مساعدة ───────────────────────────


def find_ffmpeg():
    """يبحث عن FFmpeg في النظام، وإن لم يجده يستخدم النسخة المرفقة مع imageio-ffmpeg."""
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def find_deno():
    """Deno المثبّت في النظام، أو الذي نزّله البرنامج في ~/.viddrop/bin."""
    path = shutil.which("deno")
    if path:
        return path
    local = os.path.join(BIN_DIR, "deno.exe")
    return local if os.path.isfile(local) else None


def download_file(url, part, total=0, on_progress=None):
    """ينزّل url إلى الملف part، ويكمل من حيث توقف إن كان جزء منه موجوداً."""
    have = os.path.getsize(part) if os.path.isfile(part) else 0
    if total and have > total:
        have = 0
    if total and have == total:
        return
    headers = {"User-Agent": f"{APP_NAME}/{APP_VERSION}"}
    if have:
        headers["Range"] = f"bytes={have}-"
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30)
    except urllib.error.HTTPError as e:
        if e.code == 416 and have and not total:
            return  # لا يوجد ما يُكمَل — الملف كان قد نزل كاملاً
        raise
    with r:
        if have and r.status != 206:
            have = 0  # السيرفر لم يقبل الاستكمال — نبدأ من جديد
        total = total or have + int(r.headers.get("Content-Length") or 0)
        last = 0
        with open(part, "ab" if have else "wb") as f:
            while True:
                chunk = r.read(64 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                have += len(chunk)
                if on_progress and time.time() - last > 0.3:
                    last = time.time()
                    on_progress(have, total)


def install_deno(on_progress=None):
    """ينزّل Deno إلى ~/.viddrop/bin (مرة واحدة) ويرجع مساره."""
    os.makedirs(BIN_DIR, exist_ok=True)
    part = os.path.join(BIN_DIR, "deno.zip.part")
    exe = os.path.join(BIN_DIR, "deno.exe")
    download_file(DENO_URL, part, 0, on_progress)
    try:
        with zipfile.ZipFile(part) as z, z.open("deno.exe") as src, open(exe + ".tmp", "wb") as dst:
            shutil.copyfileobj(src, dst)
    except (zipfile.BadZipFile, KeyError):
        os.remove(part)  # ملف تالف — يبدأ من جديد في المحاولة القادمة
        raise
    os.replace(exe + ".tmp", exe)
    os.remove(part)
    return exe


def log_error(text):
    """يحفظ تفاصيل الخطأ في ~/.viddrop/error.log (البرنامج بدون نافذة أوامر تظهر فيها الأخطاء)."""
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if os.path.isfile(ERROR_LOG) and os.path.getsize(ERROR_LOG) > 500_000:
            os.remove(ERROR_LOG)
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] VidDrop v{APP_VERSION}\n{text.rstrip()}\n")
    except Exception:
        pass


def already_running(wait=0):
    """
    True إذا كانت نسخة أخرى من البرنامج مفتوحة (Windows) — ويُظهر نافذتها.
    wait: ثوانٍ ننتظر فيها إغلاق النسخة الأخرى (بعد التحديث تبدأ النسخة الجديدة والقديمة ما زالت تُغلق).
    """
    if not IS_WINDOWS:
        return False
    import ctypes
    global _instance_mutex
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    deadline = time.time() + wait
    while True:
        _instance_mutex = kernel32.CreateMutexW(None, False, "VidDrop_single_instance")
        if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
            return False
        if time.time() >= deadline:
            break
        kernel32.CloseHandle(_instance_mutex)
        time.sleep(0.5)
    user32 = ctypes.windll.user32
    hwnd = user32.FindWindowW(None, APP_NAME)
    if hwnd:
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
    return True


def can_self_update():
    """التحديث التلقائي يحتاج صلاحية الكتابة بجانب VidDrop.exe (غير ممكن مثلاً داخل Program Files)."""
    if not IS_FROZEN:
        return False
    probe = os.path.join(os.path.dirname(sys.executable), f".viddrop-{os.getpid()}.tmp")
    try:
        open(probe, "w").close()
        os.remove(probe)
        return True
    except OSError:
        return False


def close_splash():
    """يغلق صورة "جارٍ التشغيل" التي تظهر أثناء فك ملفات VidDrop.exe."""
    try:
        import pyi_splash
        pyi_splash.close()
    except Exception:
        pass


def is_online(timeout=3):
    for host in (("1.1.1.1", 53), ("8.8.8.8", 53)):
        try:
            socket.create_connection(host, timeout=timeout).close()
            return True
        except OSError:
            continue
    return False


NETWORK_HINTS = (
    "timed out", "timeout", "temporary failure", "getaddrinfo", "connection",
    "network", "unreachable", "remote end closed", "incompleteread",
    "10054", "10060", "11001", "errno 104", "ssl", "http error 5",
)


def looks_like_network_error(msg):
    m = msg.lower()
    return any(h in m for h in NETWORK_HINTS)


def fmt_bytes(n):
    if not n:
        return "—"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def fmt_time(sec):
    if sec is None:
        return "—"
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


def shorten(text, n):
    text = text or ""
    return text if len(text) <= n else text[: n - 1] + "…"


def clean_error(msg):
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(msg))
    msg = msg.replace("ERROR:", "").strip()
    return shorten(msg.splitlines()[0] if msg else "", 90)


def open_in_explorer(path):
    try:
        if sys.platform.startswith("win"):
            if os.path.isfile(path):
                subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')
            else:
                os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path] if os.path.isfile(path) else ["open", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path) if os.path.isfile(path) else path])
    except Exception:
        pass


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except Exception:
        pass


def parse_version(v):
    """'v1.2' → (1, 2, 0) — لمقارنة أرقام النسخ."""
    nums = [int(n) for n in re.findall(r"\d+", v or "")[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def fetch_latest_release():
    """يرجع معلومات آخر نسخة على GitHub، أو None إن لم تكن أحدث من النسخة الحالية."""
    req = urllib.request.Request(UPDATE_API, headers={
        "Accept": "application/vnd.github+json", "User-Agent": f"{APP_NAME}/{APP_VERSION}"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.load(r)
    tag = data.get("tag_name") or ""
    if parse_version(tag) <= parse_version(APP_VERSION):
        return None
    asset = next((a for a in data.get("assets", []) if a.get("name", "").lower() == "viddrop.exe"), None)
    return {
        "version": tag.lstrip("vV"),
        "notes": (data.get("body") or "").split("\n---")[0].strip(),  # بدون تذييل "طريقة التشغيل"
        "url": asset["browser_download_url"] if asset else "",
        "size": asset.get("size", 0) if asset else 0,
    }


# يستبدل VidDrop.exe بعد إغلاق البرنامج:  %1 = البرنامج الحالي، %2 = النسخة الجديدة
UPDATER_BAT = r"""@echo off
set "OLD=%~1"
set "NEW=%~2"
set "BAK=%~dpn1.old.exe"
set /a N=0
:wait
move /y "%OLD%" "%BAK%" >nul 2>&1 && goto swap
set /a N+=1
if %N% geq 30 goto run
ping -n 2 127.0.0.1 >nul
goto wait
:swap
move /y "%NEW%" "%OLD%" >nul 2>&1 || move /y "%BAK%" "%OLD%" >nul 2>&1
:run
start "" "%OLD%" --updated
(goto) 2>nul & del "%~f0"
"""


def child_env():
    """بيئة نظيفة لتشغيل النسخة الجديدة — بدون متغيرات PyInstaller الخاصة بالنسخة الحالية."""
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("_PYI", "_MEI")) and k.upper() not in ("TCL_LIBRARY", "TK_LIBRARY")}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


class _QuietLogger:
    """يمنع yt-dlp من طباعة الرسائل في الطرفية ويحتفظ بآخر خطأ."""

    def __init__(self):
        self.last_error = ""

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        self.last_error = msg


SUB_EXTS = ("vtt", "srt", "ass", "ttml", "srv1", "srv2", "srv3", "json3")


class StopRequested(DownloadCancelled):
    msg = "stopped by user"


# ─────────────────────────── نموذج عنصر التحميل ───────────────────────────


class Item:
    def __init__(self, url, title, opts, status="pending", filepath="", error="", id=None, files=None):
        self.id = id or uuid.uuid4().hex[:10]
        self.url = url
        self.title = title or url
        self.opts = opts           # quality / sub_type / sub_lang / sub_fmt / sub_mode / folder
        self.status = status       # pending, downloading, processing, done, error, paused, retry, offline
        self.filepath = filepath
        self.error = error
        self.progress = 1.0 if status == "done" else 0.0
        self.speed = None
        self.eta = None
        self.retry_in = 0
        self.phase = ""            # المرحلة الحالية: الفيديو (1/2) / الصوت (2/2) / subs
        self.files = list(files or [])  # الملفات المؤقتة التي نزلت لهذا العنصر (لحذفها عند الإلغاء)
        self.stop_reason = None    # "pause" | "remove"
        self.widgets = {}

    def to_dict(self):
        status = self.status
        if status in ("downloading", "processing", "retry", "offline"):
            status = "pending"  # عند فتح البرنامج من جديد يكمل من حيث توقف
        return {"id": self.id, "url": self.url, "title": self.title, "opts": self.opts,
                "status": status, "filepath": self.filepath, "error": self.error,
                "files": self.files}


# ─────────────────────────── التطبيق ───────────────────────────


class VidDropApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.settings = {**DEFAULT_SETTINGS, **load_json(SETTINGS_FILE, {})}
        ctk.set_appearance_mode(self.settings["appearance"])
        ctk.set_default_color_theme("blue")

        self.title(APP_NAME)
        # حجم النافذة لا يتجاوز الشاشة (شاشات صغيرة أو تكبير Windows 125%/150%)
        scale = ctk.ScalingTracker.get_window_scaling(self)
        w = int(min(1180, self.winfo_screenwidth() / scale - 40))
        h = int(min(740, self.winfo_screenheight() / scale - 100))
        self.geometry(f"{w}x{h}")
        self.minsize(min(1000, w), min(640, h))
        self.configure(fg_color=BG)

        self.ffmpeg = find_ffmpeg()
        self.deno = find_deno()
        self.deno_stage = ""       # downloading / failed
        self.deno_text = ""
        self.deno_frac = 0.0

        # الحالة
        self.items = [Item(**d) for d in load_json(QUEUE_FILE, []) if d.get("url")]
        self.current_url = ""
        self.current_info = None
        self.quality_map = {}
        self.ui_events = queue.Queue()
        self.dirty = set()
        self.queue_dirty = False
        self.wake = threading.Event()
        self.last_clip = None
        self.extractors = None
        self.toast = None
        self.thumb_image = None
        self.update_info = None    # معلومات النسخة الجديدة إن وُجدت
        self.update_stage = ""     # available / downloading / failed / ready
        self.update_hidden = False
        self.update_text = ""
        self.update_frac = 0.0
        self.update_file = ""

        self.build_ui()
        self.wake.set()

        threading.Thread(target=self.worker_loop, daemon=True).start()
        threading.Thread(target=self._load_extractors, daemon=True).start()
        self.after(120, self.poll_events)
        self.after(1200, self.poll_clipboard)
        if self.settings["auto_update_check"]:
            self.after(3000, self.start_update_check)
        if IS_WINDOWS and not self.deno:
            self.after(1500, self.start_deno_install)
        if IS_FROZEN:  # حذف النسخة القديمة التي تركها التحديث السابق
            try:
                os.remove(os.path.splitext(sys.executable)[0] + ".old.exe")
            except OSError:
                pass
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        close_splash()

    # ───── أدوات ─────

    def t(self, key, **kw):
        s = TEXTS[self.settings["language"]].get(key, key)
        return s.format(**kw) if kw else s

    @property
    def rtl(self):
        return self.settings["language"] == "ar"

    @property
    def side(self):
        return "right" if self.rtl else "left"

    @property
    def opp(self):
        return "left" if self.rtl else "right"

    @property
    def anchor(self):
        return "e" if self.rtl else "w"

    def font(self, size=13, weight="normal"):
        return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)

    def save_settings(self):
        save_json(SETTINGS_FILE, self.settings)

    def save_queue(self):
        save_json(QUEUE_FILE, [i.to_dict() for i in self.items])

    def card(self, master, **kw):
        return ctk.CTkFrame(master, fg_color=CARD, corner_radius=16, **kw)

    def section_title(self, master, text):
        ctk.CTkLabel(master, text=text, font=self.font(15, "bold"), anchor=self.anchor).pack(
            fill="x", padx=18, pady=(14, 6))

    def field_label(self, master, text):
        ctk.CTkLabel(master, text=text, font=self.font(12), text_color=MUTED,
                     anchor=self.anchor).pack(fill="x", padx=18, pady=(8, 2))

    # ───── بناء الواجهة ─────

    def build_ui(self):
        for w in self.winfo_children():
            w.destroy()
        self.toast = None
        for it in self.items:
            it.widgets = {}

        root = ctk.CTkFrame(self, fg_color="transparent")
        root.pack(fill="both", expand=True, padx=20, pady=16)

        self._build_header(root)

        body = ctk.CTkFrame(root, fg_color="transparent")
        body.pack(fill="both", expand=True, pady=(14, 0))
        self.body = body
        self.render_deno_bar()
        self.render_update_bar()
        left_col, right_col = (1, 0) if self.rtl else (0, 1)
        body.grid_columnconfigure(left_col, weight=5, uniform="c")
        body.grid_columnconfigure(right_col, weight=6, uniform="c")
        body.grid_rowconfigure(0, weight=1)

        form = ctk.CTkScrollableFrame(body, fg_color="transparent")
        form.grid(row=0, column=left_col, sticky="nsew",
                  padx=(0, 8) if not self.rtl else (8, 0))
        self._build_form(form)

        qcard = self.card(body)
        qcard.grid(row=0, column=right_col, sticky="nsew",
                   padx=(8, 0) if not self.rtl else (0, 8))
        self._build_queue(qcard)

        self.refresh_form()
        self.rebuild_queue_cards()

    def _build_header(self, root):
        head = ctk.CTkFrame(root, fg_color="transparent")
        head.pack(fill="x")

        logo = ctk.CTkFrame(head, fg_color=ACCENT, corner_radius=14, width=48, height=48)
        logo.pack(side=self.side)
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="⬇", font=self.font(24, "bold"), text_color="white").pack(expand=True)

        titles = ctk.CTkFrame(head, fg_color="transparent")
        titles.pack(side=self.side, padx=12)
        name_row = ctk.CTkFrame(titles, fg_color="transparent")
        name_row.pack(fill="x")
        ctk.CTkLabel(name_row, text=APP_NAME, font=self.font(24, "bold")).pack(side=self.side)
        ctk.CTkLabel(name_row, text=f"v{APP_VERSION}", font=self.font(12), text_color=MUTED).pack(
            side=self.side, padx=6, pady=(8, 0))
        ctk.CTkLabel(titles, text=self.t("subtitle"), font=self.font(12), text_color=MUTED,
                     anchor=self.anchor).pack(fill="x")

        ctk.CTkButton(head, text=self.t("lang_btn"), width=90, height=34, corner_radius=10,
                      fg_color=CARD_2, text_color=("#111", "#EEE"), hover_color=("#E2E4EC", "#30313C"),
                      font=self.font(13, "bold"), command=self.toggle_language).pack(side=self.opp)

        self.theme_seg = ctk.CTkSegmentedButton(
            head, values=[self.t("dark"), self.t("light")], font=self.font(12),
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER, command=self.on_theme)
        self.theme_seg.set(self.t("dark") if self.settings["appearance"] == "dark" else self.t("light"))
        self.theme_seg.pack(side=self.opp, padx=10)

        self.upd_auto_var = ctk.BooleanVar(value=self.settings["auto_update_check"])
        ctk.CTkSwitch(head, text=self.t("upd_auto"), variable=self.upd_auto_var, font=self.font(12),
                      progress_color=ACCENT, command=self.on_update_toggle).pack(side=self.opp, padx=6)

        warnings = []
        if not self.ffmpeg:
            warnings.append(self.t("ffmpeg_missing"))
        if not self.deno and not IS_WINDOWS:  # على Windows ينزّله البرنامج بنفسه
            warnings.append(self.t("deno_missing"))
        for w in warnings:
            ctk.CTkLabel(root, text=w, font=self.font(12), text_color=WARNING,
                         anchor=self.anchor).pack(fill="x", pady=(8, 0))

        self.deno_bar = ctk.CTkFrame(root, fg_color=CARD, corner_radius=12)    # يظهر أثناء تنزيل Deno
        self.update_bar = ctk.CTkFrame(root, fg_color=CARD, corner_radius=12)  # يظهر عند وجود تحديث

    def _build_form(self, form):
        # بطاقة الرابط
        c1 = self.card(form)
        c1.pack(fill="x", pady=(0, 12))
        self.section_title(c1, self.t("link"))

        row = ctk.CTkFrame(c1, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 6))
        self.url_entry = ctk.CTkEntry(row, placeholder_text=self.t("url_ph"), height=42,
                                      corner_radius=10, font=self.font(13))
        self.url_entry.pack(side=self.side, fill="x", expand=True)
        self.url_entry.bind("<Return>", lambda e: self.fetch_info())
        if self.current_url:
            self.url_entry.insert(0, self.current_url)
        ctk.CTkButton(row, text=self.t("paste"), width=70, height=42, corner_radius=10,
                      fg_color=CARD_2, text_color=("#111", "#EEE"), hover_color=("#E2E4EC", "#30313C"),
                      font=self.font(13), command=self.paste_url).pack(side=self.side, padx=8)

        self.fetch_btn = ctk.CTkButton(c1, text=self.t("fetch"), height=40, corner_radius=10,
                                       fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                       font=self.font(14, "bold"), command=self.fetch_info)
        self.fetch_btn.pack(fill="x", padx=18, pady=(4, 6))
        self.form_msg = ctk.CTkLabel(c1, text="", font=self.font(12), text_color=MUTED,
                                     anchor=self.anchor, wraplength=420,
                                     justify="right" if self.rtl else "left")
        self.form_msg.pack(fill="x", padx=18, pady=(0, 6))

        # المعاينة
        self.preview = ctk.CTkFrame(c1, fg_color=CARD_2, corner_radius=12)
        self.thumb_label = ctk.CTkLabel(self.preview, text="", width=176, height=99,
                                        fg_color=("#DDE0E8", "#2E2F3A"), corner_radius=8)
        self.thumb_label.pack(side=self.side, padx=10, pady=10)
        info_box = ctk.CTkFrame(self.preview, fg_color="transparent")
        info_box.pack(side=self.side, fill="both", expand=True, padx=(0, 10), pady=10)
        self.pv_title = ctk.CTkLabel(info_box, text="", font=self.font(14, "bold"), anchor=self.anchor,
                                     wraplength=250, justify="right" if self.rtl else "left")
        self.pv_title.pack(fill="x")
        self.pv_meta = ctk.CTkLabel(info_box, text="", font=self.font(12), text_color=MUTED,
                                    anchor=self.anchor)
        self.pv_meta.pack(fill="x", pady=(6, 0))

        # بطاقة الخيارات
        self.opt_card = self.card(form)
        self.opt_card.pack(fill="x", pady=(0, 12))
        oc = self.opt_card
        self.section_title(oc, self.t("options"))

        self.field_label(oc, self.t("quality"))
        self.quality_menu = ctk.CTkOptionMenu(oc, values=[self.t("best")], height=38, corner_radius=10,
                                              fg_color=CARD_2, button_color=ACCENT,
                                              button_hover_color=ACCENT_HOVER, text_color=("#111", "#EEE"),
                                              font=self.font(13), dropdown_font=self.font(13),
                                              command=lambda _: self.update_sub_state())
        self.quality_menu.pack(fill="x", padx=18)

        self.field_label(oc, self.t("subs"))
        self.sub_keys = ["none", "manual", "auto"]
        sub_vals = [self.t("sub_none"), self.t("sub_manual"), self.t("sub_auto")]
        self.sub_seg = ctk.CTkSegmentedButton(oc, values=sub_vals, font=self.font(13), height=34,
                                              selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
                                              command=lambda _: self.update_sub_options())
        self.sub_seg.set(self.t("sub_none"))
        self.sub_seg.pack(fill="x", padx=18)

        self.sub_box = ctk.CTkFrame(oc, fg_color="transparent")
        self.sub_box.pack(fill="x")
        grid = ctk.CTkFrame(self.sub_box, fg_color="transparent")
        grid.pack(fill="x", padx=18, pady=(8, 0))
        lang_col, fmt_col = (1, 0) if self.rtl else (0, 1)
        grid.grid_columnconfigure(lang_col, weight=3)
        grid.grid_columnconfigure(fmt_col, weight=1)
        ctk.CTkLabel(grid, text=self.t("sub_lang"), font=self.font(12), text_color=MUTED,
                     anchor=self.anchor).grid(row=0, column=lang_col, sticky="ew")
        ctk.CTkLabel(grid, text=self.t("sub_fmt"), font=self.font(12), text_color=MUTED,
                     anchor=self.anchor).grid(row=0, column=fmt_col, sticky="ew", padx=8)
        self.lang_menu = ctk.CTkOptionMenu(grid, values=["—"], height=36, corner_radius=10,
                                           fg_color=CARD_2, button_color=ACCENT,
                                           button_hover_color=ACCENT_HOVER, text_color=("#111", "#EEE"),
                                           font=self.font(13), dropdown_font=self.font(12))
        self.lang_menu.grid(row=1, column=lang_col, sticky="ew")
        self.fmt_menu = ctk.CTkOptionMenu(grid, values=["SRT", "VTT", "ASS"], height=36, width=90,
                                          corner_radius=10, fg_color=CARD_2, button_color=ACCENT,
                                          button_hover_color=ACCENT_HOVER, text_color=("#111", "#EEE"),
                                          font=self.font(13))
        self.fmt_menu.grid(row=1, column=fmt_col, sticky="ew", padx=8)

        ctk.CTkLabel(self.sub_box, text=self.t("sub_mode"), font=self.font(12), text_color=MUTED,
                     anchor=self.anchor).pack(fill="x", padx=18, pady=(8, 2))
        self.mode_keys = ["file", "embed", "both"]
        self.mode_seg = ctk.CTkSegmentedButton(
            self.sub_box, values=[self.t("mode_file"), self.t("mode_embed"), self.t("mode_both")],
            font=self.font(13), height=34, selected_color=ACCENT, selected_hover_color=ACCENT_HOVER)
        self.mode_seg.set(self.t("mode_file"))
        self.mode_seg.pack(fill="x", padx=18)

        self.field_label(oc, self.t("save_to"))
        frow = ctk.CTkFrame(oc, fg_color=CARD_2, corner_radius=10)
        frow.pack(fill="x", padx=18)
        self.folder_label = ctk.CTkLabel(frow, text=shorten(self.settings["folder"], 48),
                                         font=self.font(12), anchor="w")
        self.folder_label.pack(side=self.side, fill="x", expand=True, padx=10, pady=6)
        ctk.CTkButton(frow, text=self.t("browse"), width=70, height=30, corner_radius=8,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER, font=self.font(12),
                      command=self.choose_folder).pack(side=self.opp, padx=6, pady=6)

        self.add_btn = ctk.CTkButton(oc, text=self.t("add"), height=48, corner_radius=12,
                                     fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                     font=self.font(16, "bold"), command=self.add_current)
        self.add_btn.pack(fill="x", padx=18, pady=(16, 18))

    def _build_queue(self, qcard):
        top = ctk.CTkFrame(qcard, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 4))
        ctk.CTkLabel(top, text=self.t("queue"), font=self.font(15, "bold")).pack(side=self.side)
        self.count_label = ctk.CTkLabel(top, text="", font=self.font(12), text_color=MUTED)
        self.count_label.pack(side=self.side, padx=10)

        self.clip_var = ctk.BooleanVar(value=self.settings["clipboard"])
        ctk.CTkSwitch(top, text=self.t("clip"), variable=self.clip_var, font=self.font(12),
                      progress_color=ACCENT, command=self.on_clip_toggle).pack(side=self.opp)

        bar = ctk.CTkFrame(qcard, fg_color="transparent")
        bar.pack(fill="x", padx=18, pady=(2, 8))
        self.run_btn = ctk.CTkButton(bar, text="", width=120, height=30, corner_radius=8,
                                     font=self.font(12), command=self.toggle_queue)
        self.run_btn.pack(side=self.side)
        ctk.CTkButton(bar, text=self.t("clear_done"), width=110, height=30, corner_radius=8,
                      fg_color=CARD_2, text_color=("#111", "#EEE"), hover_color=("#E2E4EC", "#30313C"),
                      font=self.font(12), command=self.clear_done).pack(side=self.side, padx=8)
        self.update_run_btn()

        self.queue_frame = ctk.CTkScrollableFrame(qcard, fg_color="transparent")
        self.queue_frame.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        self.empty_label = ctk.CTkLabel(self.queue_frame, text=self.t("empty"), font=self.font(13),
                                        text_color=MUTED, justify="center")

    # ───── بطاقات قائمة التحميل ─────

    def rebuild_queue_cards(self):
        for it in self.items:
            if it.widgets.get("card"):
                it.widgets["card"].destroy()
            it.widgets = {}
        for it in self.items:
            self.create_item_card(it)
        self.update_queue_meta()

    def create_item_card(self, it):
        cardf = ctk.CTkFrame(self.queue_frame, fg_color=CARD_2, corner_radius=12)
        cardf.pack(fill="x", padx=6, pady=5)
        w = {"card": cardf}

        top = ctk.CTkFrame(cardf, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(10, 4))
        w["title"] = ctk.CTkLabel(top, text=shorten(it.title, 58), font=self.font(13, "bold"),
                                  anchor=self.anchor)
        w["title"].pack(side=self.side, fill="x", expand=True)
        w["badge"] = ctk.CTkLabel(top, text=self.quality_badge(it), font=self.font(11, "bold"),
                                  fg_color=ACCENT, text_color="white", corner_radius=6, width=60, height=22)
        w["badge"].pack(side=self.opp)

        w["bar"] = ctk.CTkProgressBar(cardf, height=8, corner_radius=4, progress_color=ACCENT)
        w["bar"].pack(fill="x", padx=12, pady=4)

        bottom = ctk.CTkFrame(cardf, fg_color="transparent")
        bottom.pack(fill="x", padx=12, pady=(2, 10))
        w["status"] = ctk.CTkLabel(bottom, text="", font=self.font(12), text_color=MUTED, anchor=self.anchor)
        w["status"].pack(side=self.side, fill="x", expand=True)
        w["btns"] = ctk.CTkFrame(bottom, fg_color="transparent")
        w["btns"].pack(side=self.opp)
        it.widgets = w
        self.update_item_card(it)

    def quality_badge(self, it):
        q = it.opts.get("quality")
        if q == "audio":
            return "MP3"
        if q == "best":
            return "BEST"
        return f"{q}p"

    def small_btn(self, master, text, cmd, color=None):
        b = ctk.CTkButton(master, text=text, width=64, height=26, corner_radius=7, font=self.font(11),
                          fg_color=color or ("#D9DCE6", "#363746"), text_color=("#111", "#EEE") if not color else "white",
                          hover_color=("#C9CCD8", "#44455A"), command=cmd)
        b.pack(side=self.opp, padx=3)
        return b

    def update_item_card(self, it):
        w = it.widgets
        if not w:
            return
        st = it.status
        bar = w["bar"]
        bar.set(max(0.0, min(1.0, it.progress)))
        color = {"done": SUCCESS, "error": DANGER, "paused": WARNING,
                 "retry": WARNING, "offline": WARNING}.get(st, ACCENT)
        bar.configure(progress_color=color)

        if st == "downloading" and it.phase == "subs":
            txt = self.t("ph_subs")
        elif st == "downloading":
            txt = (f"{it.phase}   •   " if it.phase else "") + self.t("progress", p=f"{it.progress * 100:.1f}%",
                         speed=(fmt_bytes(it.speed) + "/s") if it.speed else "—", eta=fmt_time(it.eta))
        elif st == "error":
            txt = self.t("st_error", e=it.error)
        elif st == "retry":
            txt = self.t("st_retry", s=it.retry_in)
        elif st == "offline":
            txt = self.t("st_offline")
        elif st == "pending" and not self.settings["queue_running"]:
            txt = self.t("st_queue_off")
        else:
            txt = self.t("st_" + st)
        w["status"].configure(text=txt, text_color=DANGER if st == "error" else (SUCCESS if st == "done" else MUTED))

        # الأزرار حسب الحالة
        key = st
        if w.get("btn_state") == key:
            return
        w["btn_state"] = key
        for b in w["btns"].winfo_children():
            b.destroy()
        self.small_btn(w["btns"], self.t("remove"), lambda: self.remove_item(it))
        if st in ("pending", "downloading", "retry", "offline"):
            self.small_btn(w["btns"], self.t("pause"), lambda: self.pause_item(it))
        elif st == "paused":
            self.small_btn(w["btns"], self.t("resume"), lambda: self.resume_item(it), ACCENT)
        elif st == "error":
            self.small_btn(w["btns"], self.t("retry"), lambda: self.resume_item(it), ACCENT)
        elif st == "done":
            self.small_btn(w["btns"], self.t("open"),
                           lambda: open_in_explorer(it.filepath or it.opts.get("folder", "")), SUCCESS)

    def update_queue_meta(self):
        n = len(self.items)
        self.count_label.configure(text=self.t("count", n=n) if n else "")
        if n == 0:
            self.empty_label.pack(pady=60)
        else:
            self.empty_label.pack_forget()

    def update_run_btn(self):
        if self.settings["queue_running"]:
            self.run_btn.configure(text=self.t("pause_all"), fg_color=CARD_2,
                                   text_color=("#111", "#EEE"), hover_color=("#E2E4EC", "#30313C"))
        else:
            self.run_btn.configure(text=self.t("resume_all"), fg_color=ACCENT,
                                   text_color="white", hover_color=ACCENT_HOVER)

    # ───── أحداث الواجهة ─────

    def toggle_language(self):
        self.current_url = self.url_entry.get().strip()
        self.settings["language"] = "en" if self.rtl else "ar"
        self.save_settings()
        self.build_ui()

    def on_theme(self, value):
        mode = "dark" if value == self.t("dark") else "light"
        self.settings["appearance"] = mode
        ctk.set_appearance_mode(mode)
        self.save_settings()

    def on_clip_toggle(self):
        self.settings["clipboard"] = bool(self.clip_var.get())
        self.last_clip = self._read_clipboard()  # تجاهل ما هو موجود حالياً
        self.save_settings()

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.settings["folder"])
        if folder:
            self.settings["folder"] = folder
            self.folder_label.configure(text=shorten(folder, 48))
            self.save_settings()

    def paste_url(self):
        text = self._read_clipboard() or ""
        self.url_entry.delete(0, "end")
        self.url_entry.insert(0, text.strip())
        self.fetch_info()

    def show_msg(self, text, color=None):
        self.form_msg.configure(text=text, text_color=color or MUTED)

    # ───── جلب المعلومات ─────

    def fetch_info(self, url=None):
        url = (url or self.url_entry.get()).strip()
        if not re.match(r"^https?://\S+$", url):
            self.show_msg(self.t("invalid"), DANGER)
            return
        self.current_url = url
        self.current_info = None
        self.fetch_btn.configure(state="disabled", text=self.t("fetching"))
        self.show_msg("")
        self.preview.pack_forget()
        threading.Thread(target=self._fetch_thread, args=(url,), daemon=True).start()

    def _fetch_thread(self, url):
        opts = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True,
                "logger": _QuietLogger(), "socket_timeout": 20}
        if self.deno:
            opts["js_runtimes"] = {"deno": {"path": self.deno}}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            if info.get("_type") == "playlist":
                self.ui_events.put(("fetch_error", url, self.t("playlist")))
                return
            thumb = None
            if info.get("thumbnail"):
                try:
                    req = urllib.request.Request(info["thumbnail"], headers={"User-Agent": "Mozilla/5.0"})
                    data = urllib.request.urlopen(req, timeout=10).read()
                    thumb = Image.open(io.BytesIO(data)).convert("RGB")
                except Exception:
                    thumb = None
            self.ui_events.put(("fetched", url, info, thumb))
        except Exception as e:
            self.ui_events.put(("fetch_error", url, self.t("fetch_fail", e=clean_error(e))))

    def on_fetched(self, url, info, thumb):
        if url != self.current_url:
            return
        self.current_info = info
        self.fetch_btn.configure(state="normal", text=self.t("fetch"))
        self.show_msg("")
        self.refresh_form(thumb)

    def refresh_form(self, thumb=None):
        info = self.current_info
        if not info:
            self.quality_map = {self.t("best"): "best", self.t("audio"): "audio"}
            self.quality_menu.configure(values=list(self.quality_map))
            self.quality_menu.set(self.t("best"))
            self.update_sub_options()
            return

        # المعاينة
        if thumb is not None:
            self.thumb_image = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=(176, 99))
        if self.thumb_image is not None:
            self.thumb_label.configure(image=self.thumb_image)
        self.pv_title.configure(text=shorten(info.get("title"), 90))
        meta = [info.get("uploader") or info.get("channel") or "",
                f"{self.t('duration')}: {fmt_time(info.get('duration'))}" if info.get("duration") else ""]
        self.pv_meta.configure(text="   •   ".join(m for m in meta if m))
        self.preview.pack(fill="x", padx=18, pady=(0, 16))

        # الجودات
        formats = info.get("formats") or []
        audio_sizes = [f.get("filesize") or f.get("filesize_approx") or 0
                       for f in formats if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none")]
        best_audio = max(audio_sizes) if audio_sizes else 0
        heights = {}
        for f in formats:
            h = f.get("height")
            if not h or f.get("vcodec") in (None, "none"):
                continue
            size = f.get("filesize") or f.get("filesize_approx") or 0
            if f.get("acodec") in (None, "none"):
                size = size + best_audio if size else 0
            heights[h] = max(heights.get(h, 0), size)

        names = {2160: " (4K)", 1440: " (2K)", 1080: " (Full HD)", 720: " (HD)"}
        self.quality_map = {self.t("best"): "best"}
        for h in sorted(heights, reverse=True):
            label = f"{h}p{names.get(h, '')}"
            if heights[h]:
                label += f"   ~{fmt_bytes(heights[h])}"
            self.quality_map[label] = str(h)
        audio_label = self.t("audio") + (f"   ~{fmt_bytes(best_audio)}" if best_audio else "")
        self.quality_map[audio_label] = "audio"
        values = list(self.quality_map)
        self.quality_menu.configure(values=values)
        self.quality_menu.set(values[1] if len(values) > 2 else values[0])
        self.update_sub_options()

    def on_fetch_error(self, url, msg):
        if url != self.current_url:
            return
        self.fetch_btn.configure(state="normal", text=self.t("fetch"))
        self.show_msg(msg, DANGER)

    # ───── الترجمة ─────

    def sub_type(self):
        vals = [self.t("sub_none"), self.t("sub_manual"), self.t("sub_auto")]
        v = self.sub_seg.get()
        return self.sub_keys[vals.index(v)] if v in vals else "none"

    def update_sub_options(self):
        st = self.sub_type()
        if st == "none":
            self.sub_box.pack_forget()
            return
        self.sub_box.pack(fill="x", after=self.sub_seg)
        info = self.current_info or {}
        source = info.get("subtitles" if st == "manual" else "automatic_captions") or {}
        langs = {}
        for code, tracks in source.items():
            if code == "live_chat":
                continue
            name = (tracks[0].get("name") if tracks else None) or code
            langs[f"{name} ({code})"] = code
        # العربية والإنجليزية أولاً
        def order(item):
            code = item[1]
            base = code.split("-")[0]
            return (0 if base == "ar" else 1 if base == "en" else 2, item[0].lower())
        self.lang_map = dict(sorted(langs.items(), key=order))
        if self.lang_map:
            self.lang_menu.configure(values=list(self.lang_map), state="normal")
            self.lang_menu.set(next(iter(self.lang_map)))
        else:
            self.lang_menu.configure(values=[self.t("no_subs")], state="disabled")
            self.lang_menu.set(self.t("no_subs") if self.current_info else "—")
        self.update_sub_state()

    def update_sub_state(self):
        # مع "صوت فقط" لا يمكن دمج الترجمة داخل الملف
        q = self.quality_map.get(self.quality_menu.get(), "best")
        self.mode_seg.configure(state="disabled" if q == "audio" else "normal")

    # ───── إضافة للقائمة ─────

    def collect_opts(self):
        opts = {
            "quality": self.quality_map.get(self.quality_menu.get(), "best"),
            "sub_type": self.sub_type(),
            "sub_lang": None,
            "sub_fmt": self.fmt_menu.get().lower(),
            "sub_mode": "file",
            "folder": self.settings["folder"],
        }
        if opts["sub_type"] != "none":
            opts["sub_lang"] = getattr(self, "lang_map", {}).get(self.lang_menu.get())
            if not opts["sub_lang"]:
                opts["sub_type"] = "none"
            mode_vals = [self.t("mode_file"), self.t("mode_embed"), self.t("mode_both")]
            m = self.mode_seg.get()
            opts["sub_mode"] = self.mode_keys[mode_vals.index(m)] if m in mode_vals else "file"
        return opts

    def add_current(self):
        url = self.url_entry.get().strip()
        if not re.match(r"^https?://\S+$", url):
            self.show_msg(self.t("invalid"), DANGER)
            return
        title = self.current_info.get("title") if (self.current_info and url == self.current_url) else url
        self.add_item(url, title, self.collect_opts())
        self.show_msg(self.t("added"), SUCCESS)

    def add_item(self, url, title, opts):
        it = Item(url, title, opts)
        self.items.append(it)
        self.create_item_card(it)
        self.update_queue_meta()
        self.save_queue()
        self.wake.set()

    def pause_item(self, it):
        if it.status in ("downloading", "retry", "offline", "processing"):
            it.stop_reason = "pause"
        else:
            it.status = "paused"
            self.update_item_card(it)
            self.save_queue()

    def resume_item(self, it):
        it.status = "pending"
        it.error = ""
        it.stop_reason = None
        self.update_item_card(it)
        self.save_queue()
        self.wake.set()

    def remove_item(self, it, confirm=True):
        active = it.status in ("downloading", "retry", "offline", "processing")
        unfinished = it.status != "done" and (active or it.files)
        if confirm and unfinished:
            if not messagebox.askyesno(self.t("confirm_title"), self.t("confirm_remove"), parent=self):
                return
        if active:
            it.stop_reason = "remove"   # عامل التحميل يوقفه ثم يحذف ملفاته
        elif unfinished:
            threading.Thread(target=self.delete_item_files, args=(it,), daemon=True).start()
        if it in self.items:
            self.items.remove(it)
        if it.widgets.get("card"):
            it.widgets["card"].destroy()
        it.widgets = {}
        self.update_queue_meta()
        self.save_queue()

    def clear_done(self):
        for it in [i for i in self.items if i.status == "done"]:
            self.remove_item(it, confirm=False)

    def toggle_queue(self):
        self.settings["queue_running"] = not self.settings["queue_running"]
        self.save_settings()
        self.update_run_btn()
        for it in self.items:
            if it.status == "pending":
                self.update_item_card(it)
        self.wake.set()

    # ───── عامل التحميل (خيط منفصل) ─────

    def worker_loop(self):
        while True:
            self.wake.wait(2)
            self.wake.clear()
            while self.settings["queue_running"]:
                nxt = next((i for i in list(self.items) if i.status == "pending"), None)
                if not nxt:
                    break
                self.download(nxt)

    def notify(self, it):
        self.ui_events.put(("item", it))

    def build_ydl_opts(self, it):
        o = it.opts
        folder = o.get("folder") or DEFAULT_FOLDER
        os.makedirs(folder, exist_ok=True)
        q = o.get("quality", "best")
        ff = self.ffmpeg
        pps = []

        opts = {
            "outtmpl": os.path.join(folder, "%(title).150B [%(id)s].%(ext)s"),
            "noplaylist": True,
            "continuedl": True,          # يكمل الملف الجزئي .part
            "retries": 10,
            "fragment_retries": 10,
            "socket_timeout": 30,
            "windowsfilenames": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "logger": _QuietLogger(),
            "progress_hooks": [lambda d: self._progress_hook(it, d)],
            "postprocessor_hooks": [lambda d: self._pp_hook(it, d)],
            "post_hooks": [lambda path: setattr(it, "filepath", path)],
        }
        if ff:
            opts["ffmpeg_location"] = ff
        if self.deno:
            opts["js_runtimes"] = {"deno": {"path": self.deno}}

        if q == "audio":
            if ff:
                opts["format"] = "bestaudio/best"
                pps.append({"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"})
            else:
                opts["format"] = "bestaudio[ext=m4a]/bestaudio/best"
        elif ff:
            h = "" if q == "best" else f"[height<={q}]"
            opts["format"] = f"bv*{h}[ext=mp4]+ba[ext=m4a]/bv*{h}+ba/b{h}/b"
            opts["merge_output_format"] = "mp4"
        else:
            h = "" if q == "best" else f"[height<={q}]"
            opts["format"] = f"b{h}[acodec!=none][vcodec!=none]/b"

        st = o.get("sub_type", "none")
        if st != "none" and o.get("sub_lang"):
            fmt = o.get("sub_fmt") or "srt"
            opts["writesubtitles"] = st == "manual"
            opts["writeautomaticsub"] = st == "auto"
            opts["subtitleslangs"] = [o["sub_lang"]]
            opts["subtitlesformat"] = f"{fmt}/best"
            if ff:
                pps.append({"key": "FFmpegSubtitlesConvertor", "format": fmt, "when": "before_dl"})
                mode = o.get("sub_mode", "file")
                if q != "audio" and mode in ("embed", "both"):
                    pps.append({"key": "FFmpegEmbedSubtitle", "already_have_subtitle": mode == "both"})
        if pps:
            opts["postprocessors"] = pps
        return opts

    def _track_file(self, it, path):
        if path and path not in it.files:
            it.files.append(path)
            self.queue_dirty = True

    def _progress_hook(self, it, d):
        """
        يوتيوب يرسل الجودات العالية كملفين: فيديو بدون صوت + صوت، ثم يدمجهما yt-dlp.
        نحسب هنا تقدّماً واحداً للملفين معاً حتى لا يبدو أن الفيديو يتحمّل مرتين.
        """
        if it.stop_reason:
            raise StopRequested()
        info = d.get("info_dict") or {}
        status = d.get("status")

        if status == "downloading":
            # نسجّل أسماء الملفات التي تنزل فعلاً، لنحذفها إذا ألغى المستخدم التحميل
            self._track_file(it, d.get("tmpfilename"))
            self._track_file(it, d.get("filename"))

        # ملف الترجمة: لا يحرّك شريط التقدّم
        if info.get("ext") in SUB_EXTS and info.get("vcodec") is None and "requested_formats" not in info:
            if status == "downloading":
                it.status = "downloading"
                it.phase = "subs"
                self.notify(it)
            return

        parts = info.get("requested_formats") or []
        ids = [f.get("format_id") for f in parts]
        idx = ids.index(info.get("format_id")) if info.get("format_id") in ids else 0
        n = len(parts)
        sizes = [f.get("filesize") or f.get("filesize_approx") or 0 for f in parts]

        def overall(frac):
            if n < 2:
                return frac
            if all(sizes):
                return (sum(sizes[:idx]) + frac * sizes[idx]) / sum(sizes)
            return (idx + frac) / n

        if n >= 2:
            kind = self.t("ph_audio") if info.get("vcodec") == "none" else self.t("ph_video")
            it.phase = f"{kind} ({idx + 1}/{n})"
        else:
            it.phase = ""

        if status == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            done = d.get("downloaded_bytes") or 0
            if total:
                it.progress = max(it.progress, overall(done / total))
            it.speed = d.get("speed")
            it.eta = d.get("eta")
            it.status = "downloading"
            self.notify(it)
        elif status == "finished":
            it.progress = max(it.progress, overall(1.0))
            self.notify(it)

    def delete_item_files(self, it):
        """يحذف كل ما نزل لعنصر أُلغي: الملفات الجزئية .part وملفات الفيديو/الصوت/الترجمة."""
        targets = {it.filepath} if it.filepath else set()
        for f in it.files:
            targets.update({f, f + ".part", f + ".ytdl"})
            stem, ext = os.path.splitext(f)
            if ext.lstrip(".") in SUB_EXTS:  # الترجمة بعد تحويلها لصيغة أخرى (مثلاً vtt → srt)
                targets.update(stem + "." + e for e in ("srt", "vtt", "ass"))
            folder, base = os.path.split(f)
            try:
                for name in os.listdir(folder or "."):
                    if name.startswith(base + ".part-Frag") or name.startswith(base + "-Frag"):
                        targets.add(os.path.join(folder, name))
            except OSError:
                pass
        for path in targets:
            for _ in range(10):  # ويندوز قد يُبقي الملف مقفولاً لحظات بعد الإيقاف
                try:
                    if os.path.exists(path):
                        os.remove(path)
                    break
                except OSError:
                    time.sleep(0.5)
        it.files = []
        it.filepath = ""

    def _pp_hook(self, it, d):
        if d.get("status") == "started" and it.status != "processing":
            it.status = "processing"
            self.notify(it)

    def _wait(self, it, seconds, status):
        """ينتظر مع إمكانية الإيقاف. يعيد False إذا طلب المستخدم الإيقاف."""
        it.status = status
        end = time.time() + seconds
        while time.time() < end:
            if it.stop_reason:
                return False
            it.retry_in = int(end - time.time()) + 1
            self.notify(it)
            time.sleep(0.5)
        return True

    def download(self, it):
        it.status = "downloading"
        it.error = ""
        it.progress = 0.0
        it.phase = ""
        self.notify(it)
        failures = 0
        while True:
            try:
                with yt_dlp.YoutubeDL(self.build_ydl_opts(it)) as ydl:
                    code = ydl.download([it.url])
                if code:
                    raise DownloadError("download failed")
                it.status = "done"
                it.progress = 1.0
                it.files = []   # اكتمل: الملفات المؤقتة حذفها yt-dlp بعد الدمج
                break
            except DownloadCancelled:
                break
            except Exception as e:
                if it.stop_reason:
                    break
                msg = clean_error(e)
                # انقطاع الإنترنت: انتظر حتى يعود ثم أكمل من حيث توقف
                if not is_online():
                    while not is_online():
                        if not self._wait(it, 5, "offline"):
                            break
                    if it.stop_reason:
                        break
                    continue
                if looks_like_network_error(msg) and failures < 8:
                    failures += 1
                    if not self._wait(it, min(5 * failures, 30), "retry"):
                        break
                    continue
                it.status = "error"
                it.error = msg
                break

        if it.stop_reason == "pause":
            it.status = "paused"
        elif it.stop_reason == "remove":
            self.delete_item_files(it)
        it.stop_reason = None
        it.phase = ""
        it.speed = it.eta = None
        self.notify(it)
        self.queue_dirty = True

    # ───── حلقة تحديث الواجهة ─────

    def poll_events(self):
        try:
            for _ in range(300):
                ev = self.ui_events.get_nowait()
                kind = ev[0]
                if kind == "item":
                    self.dirty.add(ev[1])
                elif kind == "fetched":
                    self.on_fetched(*ev[1:])
                elif kind == "fetch_error":
                    self.on_fetch_error(*ev[1:])
                elif kind == "update":
                    self.on_update_event(*ev[1:])
                elif kind == "deno":
                    self.on_deno_event(*ev[1:])
        except queue.Empty:
            pass
        for it in self.dirty:
            if it in self.items:
                self.update_item_card(it)
        self.dirty.clear()
        if self.queue_dirty:
            self.queue_dirty = False
            self.save_queue()
        self.after(150, self.poll_events)

    # ───── مراقبة الحافظة ─────

    def _load_extractors(self):
        try:
            self.extractors = [ie for ie in yt_dlp.extractor.gen_extractor_classes()
                               if ie.ie_key() != "Generic"]
        except Exception:
            self.extractors = []

    def _read_clipboard(self):
        try:
            return self.clipboard_get()
        except (TclError, Exception):
            return None

    def is_supported(self, url):
        if not self.extractors:
            return bool(re.search(r"(youtube\.com|youtu\.be)/", url))
        return any(ie.suitable(url) for ie in self.extractors)

    def poll_clipboard(self):
        try:
            if self.settings["clipboard"]:
                text = self._read_clipboard()
                if self.last_clip is None:
                    self.last_clip = text  # لا نقترح ما كان منسوخاً قبل فتح البرنامج
                elif text and text != self.last_clip:
                    self.last_clip = text
                    url = text.strip()
                    if re.match(r"^https?://\S+$", url) and len(url) < 500 and self.is_supported(url) \
                            and url != self.url_entry.get().strip() \
                            and not any(i.url == url and i.status != "done" for i in self.items):
                        self.show_toast(url)
        finally:
            self.after(1000, self.poll_clipboard)

    def show_toast(self, url):
        if self.toast is not None:
            self.toast.destroy()
        toast = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14, border_width=2, border_color=ACCENT)
        self.toast = toast
        ctk.CTkLabel(toast, text="📋  " + self.t("detected"), font=self.font(13, "bold"),
                     anchor=self.anchor).pack(fill="x", padx=14, pady=(10, 0))
        ctk.CTkLabel(toast, text=shorten(url, 60), font=self.font(11), text_color=MUTED,
                     anchor="w").pack(fill="x", padx=14)
        row = ctk.CTkFrame(toast, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=10)

        def close():
            if self.toast is toast:
                self.toast = None
            toast.destroy()

        def details():
            close()
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, url)
            self.fetch_info()

        def quick():
            close()
            q = self.settings.get("quick_quality", "1080")
            self.add_item(url, url, {"quality": q, "sub_type": "none", "sub_lang": None,
                                     "sub_fmt": "srt", "sub_mode": "file", "folder": self.settings["folder"]})
            threading.Thread(target=self._fill_title, args=(url,), daemon=True).start()

        for text, cmd, color in ((self.t("quick"), quick, ACCENT), (self.t("details"), details, None),
                                 (self.t("ignore"), close, None)):
            ctk.CTkButton(row, text=text, height=30, width=96, corner_radius=8, font=self.font(12),
                          fg_color=color or CARD_2, hover_color=ACCENT_HOVER if color else ("#E2E4EC", "#30313C"),
                          text_color="white" if color else ("#111", "#EEE"),
                          command=cmd).pack(side=self.side, padx=4)
        toast.place(relx=0.02 if self.rtl else 0.98, rely=0.97, anchor="sw" if self.rtl else "se")
        toast.lift()
        self.after(15000, lambda: toast.winfo_exists() and close())

    def _fill_title(self, url):
        """يجلب عنوان الفيديو للتحميل السريع ليظهر بشكل أجمل في القائمة."""
        try:
            with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "noplaylist": True,
                                   "logger": _QuietLogger(), "extract_flat": True}) as ydl:
                info = ydl.extract_info(url, download=False)
            title = info.get("title")
            if title:
                for it in self.items:
                    if it.url == url and it.title == url:
                        it.title = title
                        self.after(0, lambda i=it: i.widgets.get("title") and
                                   i.widgets["title"].configure(text=shorten(title, 58)))
                self.queue_dirty = True
        except Exception:
            pass

    # ───── تجهيز Deno (مطلوب ليوتيوب) ─────

    def start_deno_install(self):
        if self.deno or self.deno_stage == "downloading":
            return
        self.deno_stage = "downloading"
        self.deno_frac = 0.0
        self.deno_text = ""
        self.render_deno_bar()
        threading.Thread(target=self._deno_install_thread, daemon=True).start()

    def _deno_install_thread(self):
        try:
            path = install_deno(lambda have, total: self.ui_events.put(("deno", "progress", (have, total))))
            self.ui_events.put(("deno", "ready", path))
        except Exception:
            log_error("Deno download failed:\n" + traceback.format_exc())
            self.ui_events.put(("deno", "failed", ""))

    def on_deno_event(self, stage, data):
        if stage == "progress":
            have, total = data
            self.deno_frac = have / total if total else 0.0
            self.deno_text = f"{self.deno_frac * 100:.0f}%   ({fmt_bytes(have)} / {fmt_bytes(total)})"
            if self.deno_stage == "downloading" and self.deno_progress:
                try:
                    self.deno_label.configure(text=self.t("deno_downloading", p=self.deno_text))
                    self.deno_progress.set(self.deno_frac)
                except TclError:
                    pass
            return
        if stage == "ready":
            self.deno, self.deno_stage = data, ""
        elif stage == "failed":
            self.deno_stage, self.deno_text = "failed", data
        else:  # "لاحقاً" — يحاول مجدداً عند فتح البرنامج القادم
            self.deno_stage = ""
        self.render_deno_bar()

    def render_deno_bar(self):
        bar = self.deno_bar
        for w in bar.winfo_children():
            w.destroy()
        self.deno_label = self.deno_progress = None
        if not self.deno_stage:
            bar.pack_forget()
            return
        bar.pack(fill="x", pady=(10, 0), before=self.body)
        row = ctk.CTkFrame(bar, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=10)
        if self.deno_stage == "failed":
            self.small_btn(row, self.t("upd_later"), lambda: self.on_deno_event("hide", ""))
            self.small_btn(row, self.t("upd_retry"), self.start_deno_install, ACCENT)
            text, color = self.t("deno_failed"), WARNING
        else:
            text, color = self.t("deno_downloading", p=self.deno_text), None
        self.deno_label = ctk.CTkLabel(row, text=text, font=self.font(13, "bold"), text_color=color,
                                       anchor=self.anchor)
        self.deno_label.pack(side=self.side, fill="x", expand=True)
        if self.deno_stage == "downloading":
            self.deno_progress = ctk.CTkProgressBar(bar, height=8, progress_color=ACCENT)
            self.deno_progress.set(self.deno_frac)
            self.deno_progress.pack(fill="x", padx=14, pady=(0, 12))

    # ───── التحديثات ─────

    def on_update_toggle(self):
        self.settings["auto_update_check"] = bool(self.upd_auto_var.get())
        self.save_settings()
        if self.settings["auto_update_check"] and not self.update_stage:
            self.start_update_check()

    def start_update_check(self):
        threading.Thread(target=self._check_update_thread, daemon=True).start()

    def update_paths(self, info):
        done = os.path.join(UPDATE_DIR, f"VidDrop-{info['version']}.exe")
        return done, done + ".part"

    def _check_update_thread(self):
        try:
            info = fetch_latest_release()
        except Exception:
            return  # لا إنترنت أو GitHub لا يرد — نحاول بصمت في المرة القادمة
        keep = os.path.basename(self.update_paths(info)[0]) if info else None
        try:  # حذف ملفات تحديثات قديمة لم تعد لازمة
            for name in os.listdir(UPDATE_DIR):
                if not keep or not name.startswith(keep):
                    os.remove(os.path.join(UPDATE_DIR, name))
        except OSError:
            pass
        if info:
            self.ui_events.put(("update", "available", info))

    def start_update_download(self):
        if self.update_stage == "downloading":
            return
        self.update_stage = "downloading"
        self.update_frac = 0.0
        self.update_text = ""
        self.render_update_bar()
        threading.Thread(target=self._download_update_thread, args=(self.update_info,), daemon=True).start()

    def _download_update_thread(self, info):
        done, part = self.update_paths(info)
        total = info["size"]
        try:
            os.makedirs(UPDATE_DIR, exist_ok=True)
            if os.path.isfile(done) and (not total or os.path.getsize(done) == total):
                self.ui_events.put(("update", "ready", done))  # نزل كاملاً من قبل
                return
            download_file(info["url"], part, total,
                          lambda have, total: self.ui_events.put(("update", "progress", (have, total))))
            size = os.path.getsize(part)
            if info["size"] and size != info["size"]:
                if size > info["size"]:
                    os.remove(part)
                raise IOError(self.t("upd_bad_size"))
            os.replace(part, done)
            self.ui_events.put(("update", "ready", done))
        except Exception as e:
            self.ui_events.put(("update", "failed", clean_error(e)))

    def on_update_event(self, stage, data):
        if stage == "progress":
            have, total = data
            self.update_frac = have / total if total else 0.0
            self.update_text = f"{self.update_frac * 100:.0f}%   ({fmt_bytes(have)} / {fmt_bytes(total)})"
            if self.update_stage == "downloading" and self.upd_progress:
                try:
                    self.upd_label.configure(text=self.t("upd_downloading", v=self.update_info["version"],
                                                         p=self.update_text))
                    self.upd_progress.set(self.update_frac)
                except TclError:
                    pass
            return
        if stage == "available":
            if self.update_stage:
                return
            self.update_info = data
            done = self.update_paths(data)[0]
            if data["url"] and can_self_update() and os.path.isfile(done) and \
                    (not data["size"] or os.path.getsize(done) == data["size"]):
                stage, self.update_file = "ready", done  # نزل في مرة سابقة
        elif stage == "failed":
            self.update_text = data
        elif stage == "ready":
            self.update_file = data
        self.update_stage = stage
        self.render_update_bar()

    def render_update_bar(self):
        bar = self.update_bar
        for w in bar.winfo_children():
            w.destroy()
        self.upd_label = self.upd_progress = None
        if not self.update_stage or self.update_hidden:
            bar.pack_forget()
            return
        bar.pack(fill="x", pady=(10, 0), before=self.body)

        st, v = self.update_stage, self.update_info["version"]
        row = ctk.CTkFrame(bar, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=10)

        if st != "downloading":
            self.small_btn(row, self.t("upd_later"), self.hide_update_bar)
        if st == "available":
            if self.update_info["url"] and can_self_update():
                self.small_btn(row, self.t("upd_install"), self.start_update_download, ACCENT)
            else:
                self.small_btn(row, self.t("upd_page"), lambda: webbrowser.open(RELEASES_PAGE), ACCENT)
            self.small_btn(row, self.t("upd_notes"), self.show_update_notes)
            text, color = self.t("upd_available", v=v), ACCENT
        elif st == "downloading":
            text, color = self.t("upd_downloading", v=v, p=self.update_text), None
        elif st == "failed":
            self.small_btn(row, self.t("upd_retry"), self.start_update_download, ACCENT)
            text, color = self.t("upd_failed", e=self.update_text), DANGER
        else:
            self.small_btn(row, self.t("upd_restart"), self.install_update, SUCCESS)
            text, color = self.t("upd_ready", v=v), SUCCESS

        self.upd_label = ctk.CTkLabel(row, text=text, font=self.font(13, "bold"), text_color=color,
                                      anchor=self.anchor)
        self.upd_label.pack(side=self.side, fill="x", expand=True)
        if st == "downloading":
            self.upd_progress = ctk.CTkProgressBar(bar, height=8, progress_color=ACCENT)
            self.upd_progress.set(self.update_frac)
            self.upd_progress.pack(fill="x", padx=14, pady=(0, 12))

    def hide_update_bar(self):
        self.update_hidden = True
        self.render_update_bar()

    def show_update_notes(self):
        info = self.update_info
        messagebox.showinfo(self.t("upd_notes_title", v=info["version"]),
                            info["notes"] or self.t("upd_no_notes"), parent=self)

    def install_update(self):
        busy = any(i.status in ("downloading", "processing") for i in self.items)
        if busy and not messagebox.askyesno(self.t("upd_confirm_title"), self.t("upd_confirm"), parent=self):
            return
        try:
            bat = os.path.join(UPDATE_DIR, "update.bat")
            with open(bat, "w", encoding="ascii", newline="\r\n") as f:
                f.write(UPDATER_BAT)
            # الأقواس الخارجية الإضافية لأن cmd /c يحذف أول وآخر علامة تنصيص
            subprocess.Popen(f'cmd /c ""{bat}" "{sys.executable}" "{self.update_file}""',
                             env=child_env(), creationflags=NO_WINDOW)
        except Exception as e:
            self.on_update_event("failed", clean_error(e))
            return
        self.on_close()

    # ───── الإغلاق ─────

    def report_callback_exception(self, exc, val, tb):
        log_error("".join(traceback.format_exception(exc, val, tb)))

    def on_close(self):
        self.save_queue()
        self.save_settings()
        self.destroy()
        os._exit(0)  # ينهي خيوط التحميل؛ الملفات الجزئية تبقى ويكمل منها لاحقاً


# ─────────────────────────── الفحص الذاتي ───────────────────────────

def selftest(report_path):
    """
    VidDrop.exe --selftest report.json
    يُشغَّل على GitHub قبل نشر كل نسخة: يتأكد أن FFmpeg و Deno و yt-dlp تعمل من داخل البرنامج،
    وأن تحميل فيديو وتحويله إلى MP3 يكتمل عبر قائمة التحميل الحقيقية. لا يلمس إعدادات المستخدم.
    """
    import functools
    import http.server

    work = tempfile.mkdtemp(prefix="viddrop-selftest-")
    set_config_dir(os.path.join(work, "config"))
    out = os.path.join(work, "out")
    report = {"version": APP_VERSION, "frozen": IS_FROZEN, "yt_dlp": yt_dlp.version.__version__}
    failed = []

    def check(name, fn, fatal=True):
        try:
            report[name] = fn()
        except Exception as e:
            report[name] = f"FAILED: {type(e).__name__}: {e}"
            if fatal:
                failed.append(name)

    def run(cmd):
        r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=180,
                           creationflags=NO_WINDOW)
        if r.returncode:
            raise RuntimeError(r.stderr.decode(errors="replace")[-300:])
        return r.stdout.decode(errors="replace")

    def ffmpeg_check():
        return run([find_ffmpeg(), "-version"]).splitlines()[0]

    def deno_check():
        if not IS_WINDOWS:
            return "skipped (not Windows)"
        return run([install_deno(), "--version"]).splitlines()[0]

    def make_samples():
        for name in ("video.mp4", "audio.mp4"):
            run([find_ffmpeg(), "-y", "-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=15",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                 "-c:v", "mpeg4", "-c:a", "aac", "-shortest", os.path.join(work, name)])
        return "ok"

    def queue_check():
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=work))
        srv.handle_error = lambda *args: None  # yt-dlp يقطع بعض الطلبات عمداً
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}/"
        save_json(SETTINGS_FILE, {"clipboard": False, "auto_update_check": False, "folder": out})
        app = VidDropApp()
        opts = {"sub_type": "none", "sub_lang": None, "sub_fmt": "srt", "sub_mode": "file", "folder": out}
        app.add_item(base + "video.mp4", "selftest video", {**opts, "quality": "best"})
        app.add_item(base + "audio.mp4", "selftest audio", {**opts, "quality": "audio"})
        deadline = time.time() + 180

        def poll():
            if all(i.status in ("done", "error") for i in app.items) or time.time() > deadline:
                app.quit()
            else:
                app.after(300, poll)

        app.after(300, poll)
        app.mainloop()
        result = {i.title: f"{i.status} {i.error} {os.path.basename(i.filepath)}".strip() for i in app.items}
        exts = sorted(os.path.splitext(i.filepath)[1] for i in app.items
                      if i.status == "done" and os.path.isfile(i.filepath))
        if exts != [".mp3", ".mp4"]:
            raise RuntimeError(str(result))
        return result

    def youtube_check():
        opts = {"quiet": True, "no_warnings": True, "skip_download": True, "logger": _QuietLogger(),
                "socket_timeout": 20}
        if find_deno():
            opts["js_runtimes"] = {"deno": {"path": find_deno()}}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info("https://www.youtube.com/watch?v=jNQXAC9IVRw", download=False)
        heights = sorted({f["height"] for f in info["formats"] if f.get("height")})
        return f"{len(info['formats'])} formats, heights {heights}"

    check("ffmpeg", ffmpeg_check)
    check("deno", deno_check)
    check("samples", make_samples)
    check("queue", queue_check)
    check("youtube (info only)", youtube_check, fatal=False)  # يوتيوب قد يحظر سيرفرات GitHub
    report["result"] = "FAILED: " + ", ".join(failed) if failed else "PASSED"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    shutil.rmtree(work, ignore_errors=True)
    return 1 if failed else 0


# ─────────────────────────── التشغيل ───────────────────────────

def main():
    if "--selftest" in sys.argv:
        path = (sys.argv[sys.argv.index("--selftest") + 1:] or ["viddrop-selftest.json"])[0]
        os._exit(selftest(path))
    os.makedirs(CONFIG_DIR, exist_ok=True)
    threading.excepthook = lambda a: log_error(
        "".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
    if already_running(wait=20 if "--updated" in sys.argv else 0):
        return
    VidDropApp().mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log_error(traceback.format_exc())
        close_splash()
        msg = ("حدث خطأ غير متوقع وتوقف البرنامج.\nتفاصيل الخطأ محفوظة في الملف:\n"
               f"{ERROR_LOG}\n\nVidDrop stopped because of an unexpected error.\n"
               "The details were saved to the file above.")
        if IS_WINDOWS:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, msg, APP_NAME, 0x10)
        else:
            print(msg, file=sys.stderr)
        sys.exit(1)
