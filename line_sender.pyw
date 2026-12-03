"""LINE Auto Sender — ตั้งเวลาให้กด Enter อัตโนมัติ
หน้าตาใหม่: ธีมเขียว LINE, การ์ดมุมโค้งมน, นับถอยหลังเรียลไทม์, ปุ่มยกเลิก
"""
from datetime import datetime, timedelta
import threading
import time
import socket
import struct
import os
import ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox
from tkcalendar import DateEntry
import pyautogui

# ตัด pause ของ pyautogui และ failsafe ออก ไม่ให้มีอะไรหน่วงตอนยิงคีย์
pyautogui.PAUSE = 0
pyautogui.FAILSAFE = False

# ------------------------- เวลาจาก NIMT (time1.nimt.or.th) -------------------------
NTP_HOST = "time1.nimt.or.th"
NTP_PORT = 123
NTP_DELTA = 2208988800  # NTP epoch (1900) → Unix epoch (1970)


def query_ntp(host=NTP_HOST, timeout=1.5, samples=3):
    """ถามเวลาจาก NIMT แล้วคืน offset (วินาที) ที่ต้องบวกกับเวลาเครื่อง
    ยิงหลายรอบแล้วเลือกตัวที่ latency ต่ำสุดเพื่อลด error จาก network jitter
    คืน None ถ้าติดต่อไม่ได้"""
    best_offset = None
    best_delay = None
    req = bytearray(48)
    req[0] = 0x23  # LI=0, VN=4, Mode=3 (client)
    for _ in range(samples):
        try:
            t1 = time.time()
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(timeout)
                s.sendto(bytes(req), (host, NTP_PORT))
                data, _addr = s.recvfrom(1024)
                t4 = time.time()
            if len(data) < 48 or (data[0] & 0x07) != 4:  # mode=4 (server)
                continue

            def unix_ts(pos):
                return struct.unpack("!Q", data[pos:pos + 8])[0] / 2 ** 32 - NTP_DELTA

            t2, t3 = unix_ts(32), unix_ts(40)  # receive / transmit timestamp
            if not t3:
                continue
            offset = ((t2 - t1) + (t3 - t4)) / 2.0
            delay = (t4 - t1) - (t3 - t2)
            if best_delay is None or delay < best_delay:
                best_delay, best_offset = delay, offset
        except (OSError, struct.error):
            continue
    return best_offset


# ------------------------- log การส่ง -------------------------
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "send_log.txt")
_log_lock = threading.Lock()


def _log_text(message, limit=200):
    """ข้อความใน log ให้เป็นบรรทัดเดียว (หลายบรรทัด → \\n) และตัดความยาว"""
    if not message:
        return "-"
    one = message.replace("\r", "\\r").replace("\n", "\\n")
    return one if len(one) <= limit else one[:limit] + "..."


def write_log(text):
    """เขียนต่อท้าย send_log.txt (UTF-8) — ห้ามให้ error มากระทบการส่ง"""
    try:
        with _log_lock:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(text.rstrip("\n") + "\n")
    except OSError:
        pass


def ensure_log_file():
    try:
        if not os.path.exists(LOG_FILE):
            with _log_lock:
                with open(LOG_FILE, "a", encoding="utf-8") as f:
                    f.write("# LINE Auto Sender send log — เวลาจาก time1.nimt.or.th\n")
    except OSError:
        pass


# ------------------------- จับ/โฟกัสหน้าต่างเป้าหมาย -------------------------
def get_foreground_window():
  return ctypes.windll.user32.GetForegroundWindow()


def get_window_title(hwnd):
  if not hwnd:
    return ""
  buf = ctypes.create_unicode_buffer(256)
  ctypes.windll.user32.GetWindowTextW(hwnd, buf, 256)
  return buf.value


def focus_window(hwnd):
  """นำหน้าต่างที่จับไว้กลับมาอยู่หน้าสุด (best-effort, เร็วมากถ้าอยู่หน้าอยู่แล้ว)"""
  if not hwnd:
    return False
  u = ctypes.windll.user32
  try:
    if u.IsIconic(hwnd):
      u.ShowWindow(hwnd, 9)  # SW_RESTORE
    fg = u.GetForegroundWindow()
    if fg == hwnd:
      return True
    tid_fg = u.GetWindowThreadProcessId(fg, None)
    tid_me = u.GetCurrentThreadId()
    attached = bool(u.AttachThreadInput(tid_me, tid_fg, True))
    u.BringWindowToTop(hwnd)
    u.SetForegroundWindow(hwnd)
    if attached:
      u.AttachThreadInput(tid_me, tid_fg, False)
    return u.GetForegroundWindow() == hwnd
  except Exception:
    return False


# ---------- ยิงคีย์บอร์ดด้วย SendInput ของ Windows (sub-millisecond, เร็วกว่า pyautogui มาก) ----------
_INPUT_KEYBOARD = 1
_KEYEVENTF_KEYUP = 0x0002
_VK_RETURN = 0x0D
_VK_CONTROL = 0x11
_VK_V = 0x56

try:
  _ULONG_PTR = ctypes.c_size_t if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

  class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", _ULONG_PTR)]

  class _MOUSEINPUT(ctypes.Structure):
    # ต้องนิยามด้วย เพราะ union ของ Windows INPUT ต้องมีขนาดเท่ากับ MOUSEINPUT (32 ไบต์บน x64)
    # ถ้าขนาด union ไม่ตรง sizeof(INPUT) จะเป็น 32 แทนที่จะเป็น 40 ทำให้ SendInput คืน ERROR_INVALID_PARAMETER
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", _ULONG_PTR)]

  class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("mi", _MOUSEINPUT)]

  class _INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]

  _user32 = ctypes.WinDLL("user32", use_last_error=True)
  _HAS_SENDINPUT = True
except Exception:
  _HAS_SENDINPUT = False


def _send_events(events):
  """ส่งหลาย key-event ในคำสั่ง SendInput เดียว (เชื่อถือได้และเร็วกว่าหลายคำสั่ง)
  events = [(vk, flags), ...] คืน True ถ้าส่งครบ"""
  n = len(events)
  arr = (_INPUT * n)()
  for i, (vk, flags) in enumerate(events):
    arr[i].type = _INPUT_KEYBOARD
    arr[i].ki = _KEYBDINPUT(wVk=vk, dwFlags=flags)
  sent = _user32.SendInput(n, ctypes.byref(arr), ctypes.sizeof(_INPUT))
  return sent == n


def _send_key(vk, flags=0):
  """ยิงคีย์เดียว คืน True ถ้าสำเร็จ (เหลือไว้ใช้อ้างอิง/เท스트)"""
  return _send_events([(vk, flags)])


def press_enter_fast():
  """กด Enter ทันที (sub-ms) — ส่ง down+up ในคำสั่งเดียว ถ้าล้มเหลว fallback pyautogui"""
  if _HAS_SENDINPUT:
    if _send_events([(_VK_RETURN, 0), (_VK_RETURN, _KEYEVENTF_KEYUP)]):
      return True
  pyautogui.press("enter")
  return True


def press_paste_fast():
  """กด Ctrl+V ทันที (sub-ms) — ทั้ง sequence ในคำสั่งเดียว ถ้าล้มเหลว fallback pyautogui"""
  if _HAS_SENDINPUT:
    if _send_events([(_VK_CONTROL, 0), (_VK_V, 0),
                     (_VK_V, _KEYEVENTF_KEYUP), (_VK_CONTROL, _KEYEVENTF_KEYUP)]):
      return True
  pyautogui.hotkey("ctrl", "v")
  return True

# ------------------------- โทนสี / ธีม -------------------------
PAGE = "#F3F5F9"        # พื้นหลังหน้าต่าง
CARD = "#FFFFFF"        # พื้นการ์ด
BORDER = "#E4E8F0"      # เส้นขอบการ์ด
LINE_GREEN = "#06C755"  # สีเขียว LINE
LINE_DARK = "#05A646"   # เขียวเข้ม (ตอน hover)
INK = "#1B2432"         # ตัวอักษรหลัก
MUTED = "#8A94A6"       # ตัวอักษรองค์ประกอบ
CHIP = "#EEF2F8"        # พื้นปุ่มเล็ก
RED = "#E5484D"         # ปุ่มยกเลิก
RED_SOFT = "#FDECEC"
RED_HOVER = "#FBD9D9"
AMBER = "#F5A524"       # สถานะกำลังรอ

WIDTH = 470


def rounded_rect(canvas, x1, y1, x2, y2, r=14, **kw):
  """วาดรูปสี่เหลี่ยมมุมโค้งบน Canvas"""
  pts = [
      x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
      x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
      x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
  ]
  return canvas.create_polygon(pts, smooth=True, **kw)


class RoundedButton(tk.Canvas):
  """ปุ่มมุมโค้งมนพร้อมเอฟเฟกต์ hover/กด"""

  def __init__(self, parent, text, command=None, bg=LINE_GREEN, fg="#FFFFFF",
               hover=None, width=380, height=48, font_size=13):
    super().__init__(parent, width=width, height=height, bg=parent.cget("bg"),
                     highlightthickness=0, bd=0, cursor="hand2")
    self._bg, self._fg = bg, fg
    self._hover = hover or LINE_DARK
    self._cw, self._ch = width, height
    self._command = command
    self._enabled = True
    self._pressed = False
    self._text = text
    self._font = ("Tahoma", font_size, "bold")
    self._draw(bg)
    self.bind("<Enter>", lambda e: self._draw(self._hover if self._pressed else bg))
    self.bind("<Leave>", lambda e: self._draw(self._bg))
    self.bind("<ButtonPress-1>", lambda e: self._press())
    self.bind("<ButtonRelease-1>", lambda e: self._release())
    self.bind("<Configure>", self._on_resize)

  def _on_resize(self, event):
    if event.width != self._cw:
      self._cw = event.width
      self._draw(self._hover if self._pressed else self._bg)

  def _draw(self, bg):
    self.delete("all")
    w, h = self._cw, self._ch
    rounded_rect(self, 2, 2, w - 2, h - 2, r=h // 2 - 2, fill=bg, outline="")
    self.create_text(w // 2, h // 2, text=self._text, fill=self._fg, font=self._font)

  def _press(self):
    if not self._enabled:
      return
    self._pressed = True
    self._draw(self._hover)

  def _release(self):
    was = self._pressed
    self._pressed = False
    self._draw(self._bg)
    if was and self._enabled and self._command:
      self.after(60, self._command)

  def set_enabled(self, enabled):
    self._enabled = enabled
    self.configure(cursor="hand2" if enabled else "arrow")


class Chip(tk.Canvas):
  """ปุ่มตั้งเวลาด่วน เช่น +1 นาที"""

  def __init__(self, parent, text, command, width=94, height=32):
    super().__init__(parent, width=width, height=height, bg=parent.cget("bg"),
                     highlightthickness=0, bd=0, cursor="hand2")
    self._text, self._command = text, command
    self._cw, self._ch = width, height
    self._draw(CHIP)
    self.bind("<Enter>", lambda e: self._draw("#DCE6F5"))
    self.bind("<Leave>", lambda e: self._draw(CHIP))
    self.bind("<ButtonRelease-1>", lambda e: self._command())

  def _draw(self, bg):
    self.delete("all")
    rounded_rect(self, 1, 1, self._cw - 1, self._ch - 1, r=self._ch // 2 - 1, fill=bg, outline="")
    self.create_text(self._cw // 2, self._ch // 2, text=self._text, fill=INK,
                     font=("Tahoma", 10, "bold"))


class SpinTime(tk.Frame):
  """ช่องตัวเลข (ชม./นาที/วิ/มิลลิวิ) แบบกล่องขอบมน"""

  def __init__(self, parent, width=62, height=44, font_size=20, mod=60, digits=2):
    super().__init__(parent, bg=CARD, highlightthickness=1,
                     highlightbackground=BORDER, highlightcolor=LINE_GREEN)
    self.mod, self.digits = mod, digits
    self.configure(width=width, height=height)
    self.pack_propagate(False)
    self.entry = tk.Entry(self, width=digits + 1, justify="center", bd=0, bg=CARD, fg=INK,
                          insertbackground=INK, font=("Tahoma", font_size, "bold"),
                          relief="flat")
    self.entry.place(relx=0.5, rely=0.5, anchor="center")

  def get(self):
    try:
      return int(self.entry.get().strip() or 0)
    except ValueError:
      return 0

  def set(self, value):
    self.entry.delete(0, tk.END)
    self.entry.insert(0, f"{int(value) % self.mod:0{self.digits}d}")


class Card(tk.Frame):
  """การ์ดพื้นขาวขอบบาง"""

  def __init__(self, parent, **kw):
    super().__init__(parent, bg=CARD, highlightthickness=1,
                     highlightbackground=BORDER, **kw)


class App:
  def __init__(self, root):
    self.root = root
    self.root.title("LINE Auto Sender")
    self.root.geometry(f"{WIDTH}x600")
    self.root.configure(bg=PAGE)
    self.root.resizable(True, True)
    self.root.minsize(WIDTH, 600)

    self.running = False
    self.stop_event = threading.Event()
    self.target = None
    self.started_at = None
    self.target_hwnd = None  # หน้าต่างเป้าหมายที่จับไว้ (Focus กันหลุด)

    # เวลาอ้างอิงจาก NIMT — sync ก่อนสร้าง UI เพื่อให้ค่าเริ่มต้นตรงกับเวลาจริง
    self.time_offset = 0.0
    self.ntp_ok = self._sync_time(samples=1, timeout=1.5)
    ensure_log_file()

    self._build_header()
    self._build_time_card()
    self._build_countdown_card()
    self._build_option_card()
    self._build_actions()
    self._build_footer()
    self.set_status("พร้อมใช้งาน", LINE_GREEN)
    self._update_time_label()
    self._clock_tick()
    threading.Thread(target=self._ntp_loop, daemon=True).start()

    # ปรับความสูงหน้าต่างให้พอดีกับเนื้อหาทั้งหมด
    # ใช้ winfo_reqheight() ของ root โดยตรง — การนับเองผิดพลาดเพราะ pady แบบตัวเลขทศนิยม/จำนวนเต็ม
    # ถูกใช้ทั้งด้านบนและด้านล่าง (นับครั้งเดียว → สั้นไป 16px → แถบสถานะด้านล่างโดนตัด)
    self.root.update()
    needed = self.root.winfo_reqheight()
    self.root.geometry(f"{WIDTH}x{needed}")
    self.root.minsize(WIDTH, needed)  # ห้ามย่อจนต่ำกว่าเนื้อหา ไม่งั้นแถบล่างโดนตัดอีก
    self.root.update()

  # ------------------------- ส่วนต่าง ๆ ของหน้าจอ -------------------------
  def _build_header(self):
    # ป้ายสองบรรทัดซ้อนกันแนวตั้ง (แบบวาง side-by-side จะล้นความกว้าง 470px แล้วตัดข้อความ)
    head = tk.Frame(self.root, bg=LINE_GREEN)
    head.pack(fill="x")
    tk.Label(head, text="LINE Auto Sender", bg=LINE_GREEN, fg="#FFFFFF",
             font=("Tahoma", 20, "bold")).pack(anchor="w", padx=24, pady=(12, 0))
    tk.Label(head, text="ตั้งเวลาให้กด Enter ทันทีที่ถึงเวลา (เวลา NIMT)", bg=LINE_GREEN, fg="#D8FFE7",
             font=("Tahoma", 10)).pack(anchor="w", padx=24, pady=(0, 12))

  def _build_time_card(self):
    card = Card(self.root)
    card.pack(fill="x", padx=20, pady=(18, 8))
    tk.Label(card, text="เวลาที่ต้องการส่ง", bg=CARD, fg=INK,
             font=("Tahoma", 12, "bold")).pack(anchor="w", padx=18, pady=(12, 6))

    row = tk.Frame(card, bg=CARD)
    row.pack(fill="x", padx=18)
    tk.Label(row, text="วันที่", bg=CARD, fg=MUTED, font=("Tahoma", 10)).pack(anchor="w")
    self.cal = DateEntry(row, width=12, background=LINE_GREEN, foreground="white",
                         borderwidth=0, font=("Tahoma", 11), date_pattern="dd/mm/yyyy")
    self.cal.pack(anchor="w", pady=(2, 8))

    time_row = tk.Frame(card, bg=CARD)
    time_row.pack(fill="x", padx=18, pady=(0, 4))
    self.hour = SpinTime(time_row)
    self.hour.pack(side="left")
    tk.Label(time_row, text=":", bg=CARD, fg=INK, font=("Tahoma", 18, "bold")).pack(side="left", padx=4)
    self.minute = SpinTime(time_row)
    self.minute.pack(side="left")
    tk.Label(time_row, text=":", bg=CARD, fg=INK, font=("Tahoma", 18, "bold")).pack(side="left", padx=4)
    self.second = SpinTime(time_row)
    self.second.pack(side="left")
    tk.Label(time_row, text=".", bg=CARD, fg=INK, font=("Tahoma", 18, "bold")).pack(side="left", padx=2)
    self.milli = SpinTime(time_row, width=72, font_size=16, mod=1000, digits=3)
    self.milli.pack(side="left")
    tk.Label(time_row, text="ชม.   นาที   วิ   มิลลิวิ", bg=CARD, fg=MUTED,
             font=("Tahoma", 7)).pack(side="left", padx=(8, 0))

    now = self.now() + timedelta(seconds=30)
    self.cal.set_date(now.date())
    self.hour.set(now.hour)
    self.minute.set(now.minute)
    self.second.set(now.second)
    self.milli.set(now.microsecond // 1000)

    chip_row = tk.Frame(card, bg=CARD)
    chip_row.pack(fill="x", padx=18, pady=(8, 12))
    for text, sec in (("+1 นาที", 60), ("+5 นาที", 300), ("+10 นาที", 600), ("+1 ชม.", 3600)):
      Chip(chip_row, text, lambda s=sec: self.add_time(s)).pack(side="left", padx=(0, 8))

  def _build_countdown_card(self):
    card = Card(self.root)
    card.pack(fill="x", padx=20, pady=8)
    tk.Label(card, text="นับถอยหลัง", bg=CARD, fg=MUTED,
             font=("Tahoma", 10)).pack(anchor="w", padx=18, pady=(10, 0))
    self.clock_label = tk.Label(card, text="เวลาตอนนี้ (NIMT): --", bg=CARD, fg=LINE_DARK,
                                font=("Tahoma", 11, "bold"))
    self.clock_label.pack(anchor="w", padx=18, pady=(2, 0))
    self.count_label = tk.Label(card, text="--:--:--", bg=CARD, fg=INK,
                                font=("Consolas", 34, "bold"))
    self.count_label.pack(pady=(0, 0))
    self.target_label = tk.Label(card, text="ยังไม่ได้ตั้งเวลา", bg=CARD, fg=MUTED,
                                 font=("Tahoma", 10))
    self.target_label.pack(pady=(0, 8))

    bar_bg = tk.Frame(card, bg="#EDF1F7", height=10)
    bar_bg.pack(fill="x", padx=18, pady=(0, 8))
    bar_bg.pack_propagate(False)
    self.bar_bg = bar_bg
    self.bar_width = WIDTH - 76
    self.bar = tk.Frame(bar_bg, bg=LINE_GREEN, width=0, height=10)
    self.bar.place(x=0, y=0, relheight=1)
    self.bar_ratio = 0.0
    bar_bg.bind("<Configure>", self._on_bar_resize)

  def _on_bar_resize(self, event=None):
    if event is not None and event.width > 0:
      self.bar_width = event.width
    self.bar.configure(width=int(self.bar_width * self.bar_ratio))

  def _build_option_card(self):
    card = Card(self.root)
    card.pack(fill="x", padx=20, pady=8)
    tk.Label(card, text="ตั้งเพิ่มเติม", bg=CARD, fg=INK,
             font=("Tahoma", 12, "bold")).pack(anchor="w", padx=18, pady=(10, 4))

    row = tk.Frame(card, bg=CARD)
    row.pack(fill="x", padx=18, pady=(0, 2))
    tk.Label(row, text="หน่วงเวลาก่อนกด Enter (วินาที)", bg=CARD, fg=INK,
             font=("Tahoma", 10)).pack(side="left")
    self.delay = SpinTime(row, width=52, height=32, font_size=14)
    self.delay.pack(side="right")
    self.delay.set(0)  # กดทันทีที่ถึงเวลา (ค่าเริ่มต้น = ไม่หน่วง)

    rep_row = tk.Frame(card, bg=CARD)
    rep_row.pack(fill="x", padx=18, pady=(4, 2))
    tk.Label(rep_row, text="จำนวนครั้งที่ส่ง", bg=CARD, fg=INK,
             font=("Tahoma", 10)).pack(side="left")
    self.repeat = SpinTime(rep_row, width=52, height=32, font_size=14)
    self.repeat.pack(side="right")
    self.repeat.set(1)  # ค่าเริ่มต้น = ส่ง 1 ครั้ง (เหมือนเดิม)

    gap_row = tk.Frame(card, bg=CARD)
    gap_row.pack(fill="x", padx=18, pady=(2, 2))
    tk.Label(gap_row, text="เว้นระยะระหว่างแต่ละครั้ง (วินาที)", bg=CARD, fg=INK,
             font=("Tahoma", 10)).pack(side="left")
    self.gap = SpinTime(gap_row, width=52, height=32, font_size=14)
    self.gap.pack(side="right")
    self.gap.set(0)  # ค่าเริ่มต้น = ส่งต่อเนื่องทันที

    # วางข้อความล่วงหน้า → ตอนถึงเวลาเหลือแค่กด Enter (เร็วที่สุด)
    prep_row = tk.Frame(card, bg=CARD)
    prep_row.pack(fill="x", padx=18, pady=(6, 2))
    self.prep_var = tk.IntVar(value=1)
    tk.Checkbutton(prep_row, text="วางข้อความล่วงหน้า", variable=self.prep_var,
                   bg=CARD, fg=INK, activebackground=CARD, selectcolor=CHIP,
                   font=("Tahoma", 9)).pack(side="left")
    self.prep_sec = SpinTime(prep_row, width=52, height=32, font_size=14)
    self.prep_sec.pack(side="left", padx=(6, 2))
    self.prep_sec.set(2)
    tk.Label(prep_row, text="วิก่อนส่ง", bg=CARD, fg=MUTED, font=("Tahoma", 9)).pack(side="left")

    # ปรับจังหวะเทียบ NIMT (ติดลบ = ส่งเร็วขึ้นเล็กน้อย)
    adj_row = tk.Frame(card, bg=CARD)
    adj_row.pack(fill="x", padx=18, pady=(2, 4))
    tk.Label(adj_row, text="ปรับจังหวะ (ms, ติดลบ = เร็วขึ้น)", bg=CARD, fg=INK,
             font=("Tahoma", 9)).pack(side="left")
    self.timing_ms = SpinTime(adj_row, width=72, height=32, font_size=14, mod=1000, digits=3)
    self.timing_ms.pack(side="right")
    self.timing_ms.set(0)

    self.top_var = tk.IntVar(value=0)
    tk.Checkbutton(card, text="วางหน้าต่างไว้บนสุดเสมอ", variable=self.top_var,
                   bg=CARD, fg=INK, activebackground=CARD, selectcolor=CHIP,
                   font=("Tahoma", 10), command=self.toggle_topmost).pack(anchor="w", padx=14)

    self.msg_var = tk.IntVar(value=0)
    tk.Checkbutton(card, text="พิมพ์ข้อความก่อนกด Enter (ไม่บังคับ)", variable=self.msg_var,
                   bg=CARD, fg=INK, activebackground=CARD, selectcolor=CHIP,
                   font=("Tahoma", 10), command=self.toggle_msg).pack(anchor="w", padx=14)
    # เปิดช่องให้พิมพ์/วางได้ตลอดเวลา และรองรับหลายบรรทัด (ขึ้นบรรทัดใหม่ด้วย Enter)
    # ถ้ามีข้อความให้ติ๊ก checkbox อัตโนมัติ และถ้าลบจนว่างให้เอาออกให้เอง
    txt_frame = tk.Frame(card, bg="#F7F9FC", highlightthickness=0)
    self.msg_entry = tk.Text(txt_frame, bd=0, bg="#F7F9FC", fg=INK, insertbackground=INK,
                             font=("Tahoma", 11), relief="flat", height=2, wrap="word",
                             padx=8, pady=6)
    scroll = tk.Scrollbar(txt_frame, command=self.msg_entry.yview)
    self.msg_entry.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    self.msg_entry.pack(fill="both", expand=True)
    txt_frame.pack(fill="x", padx=18, pady=(2, 4))
    hint = tk.Label(card, text="กด Enter เพื่อขึ้นบรรทัดใหม่", bg=CARD, fg=MUTED,
                    font=("Tahoma", 8))
    hint.pack(anchor="w", padx=20, pady=(0, 2))
    self.msg_entry.bind("<KeyRelease>", self._auto_check_msg)
    self.msg_entry.bind("<<Paste>>", lambda e: self.root.after(1, self._auto_check_msg))
    # เมนูคลิกขวาสำหรับ ตัด/คัดลอก/วาง/เลือกทั้งหมด
    self._entry_menu = tk.Menu(self.root, tearoff=0, font=("Tahoma", 10))
    self._entry_menu.add_command(label="ตัด (Ctrl+X)", command=lambda: self._entry_action("<<Cut>>"))
    self._entry_menu.add_command(label="คัดลอก (Ctrl+C)", command=lambda: self._entry_action("<<Copy>>"))
    self._entry_menu.add_command(label="วาง (Ctrl+V)", command=lambda: self._entry_action("<<Paste>>"))
    self._entry_menu.add_separator()
    self._entry_menu.add_command(label="เลือกทั้งหมด (Ctrl+A)",
                                 command=lambda: self.msg_entry.tag_add("sel", "1.0", "end-1c"))
    self.msg_entry.bind("<Button-3>", self._show_entry_menu)

  def _build_actions(self):
    box = tk.Frame(self.root, bg=PAGE)
    box.pack(fill="x", padx=20, pady=(8, 0))
    self.btn_start = RoundedButton(box, "▶   เริ่มตั้งเวลาส่ง", command=self.start,
                                   width=WIDTH - 40, height=46, font_size=14)
    self.btn_start.pack(fill="x")
    self.btn_cancel = RoundedButton(box, "✕   ยกเลิก", command=self.cancel, bg=RED_SOFT,
                                    fg=RED, hover=RED_HOVER, width=WIDTH - 40, height=40,
                                    font_size=12)
    self.btn_cancel.pack(fill="x", pady=(8, 0))
    self.btn_cancel.set_enabled(False)
    link_row = tk.Frame(box, bg=PAGE)
    link_row.pack(fill="x", pady=(6, 0))
    focus_link = tk.Label(link_row, text="จับหน้าต่างเป้าหมาย", bg=PAGE, fg=LINE_DARK,
                          font=("Tahoma", 9, "underline"), cursor="hand2")
    focus_link.pack(side="left")
    focus_link.bind("<Button-1>", lambda e: self._capture_window())
    self.focus_label = tk.Label(link_row, text="(ยังไม่ได้จับ)", bg=PAGE, fg=MUTED,
                                font=("Tahoma", 8))
    self.focus_label.pack(side="left", padx=(6, 0))
    log_link = tk.Label(link_row, text="ดู log การส่ง", bg=PAGE, fg=LINE_DARK,
                        font=("Tahoma", 9, "underline"), cursor="hand2")
    log_link.pack(side="right")
    log_link.bind("<Button-1>", lambda e: self._open_log())

  def _build_footer(self):
    footer = tk.Frame(self.root, bg=PAGE)
    footer.pack(fill="x", side="bottom", pady=(0, 10))
    self.status_dot = tk.Canvas(footer, width=10, height=10, bg=PAGE,
                                highlightthickness=0, bd=0)
    self.status_dot.create_oval(1, 1, 9, 9, fill=LINE_GREEN, outline="")
    self.status_dot.pack(side="left", padx=(20, 6))
    self.status_label = tk.Label(footer, text="พร้อมใช้งาน", bg=PAGE, fg=MUTED,
                                 font=("Tahoma", 10))
    self.status_label.pack(side="left")
    self.time_label = tk.Label(footer, text="", bg=PAGE, fg=MUTED, font=("Tahoma", 9))
    self.time_label.pack(side="right", padx=(0, 20))

  # ------------------------- การทำงาน -------------------------
  def toggle_topmost(self):
    self.root.attributes("-topmost", bool(self.top_var.get()))

  def toggle_msg(self):
    if self.msg_var.get():
      self.msg_entry.focus_set()

  # ------------------------- เวลาจาก NIMT -------------------------
  def now(self):
    """เวลาปัจจุบันตาม NIMT = เวลาเครื่อง + offset จาก NTP"""
    return datetime.fromtimestamp(time.time() + self.time_offset)

  def _sync_time(self, samples=3, timeout=1.5):
    offset = query_ntp(timeout=timeout, samples=samples)
    if offset is None:
      return False
    self.time_offset = offset
    self.ntp_ok = True
    return True

  def _ntp_loop(self):
    """sync ซ้ำเพื่อกัน clock drift (และลองใหม่ถ้าตอนเปิดติดต่อไม่ได้)"""
    while True:
      ok = self._sync_time(samples=3, timeout=1.5)
      self.root.after(0, self._update_time_label)
      time.sleep(300 if ok else 30)

  def _update_time_label(self):
    if self.ntp_ok:
      t = self.now()
      self.time_label.configure(
        text="เวลา: NIMT NTP ✓ " + t.strftime("%H:%M:%S") + f".{t.microsecond // 1000:03d}",
        fg=LINE_DARK)
    else:
      self.time_label.configure(text="เวลา: เครื่อง (NTP ไม่ได้)", fg=AMBER)

  def _clock_tick(self):
    """โชว์เวลาปัจจุบันแบบ realtime ทุก 0.1 วิ (ทำงานแม้ยังไม่ได้กดเริ่ม)"""
    prefix = "เวลาตอนนี้ (NIMT): " if self.ntp_ok else "เวลาตอนนี้ (เครื่อง): "
    t = self.now()
    self.clock_label.configure(
      text=prefix + t.strftime("%d/%m/%Y  %H:%M:%S") + f".{t.microsecond // 1000:03d}")
    self.root.after(20, self._clock_tick)

  def _open_log(self):
    try:
      os.startfile(LOG_FILE)
    except OSError:
      messagebox.showerror("เปิด log ไม่ได้", f"หาไฟล์ไม่พบ: {LOG_FILE}")

  def _capture_window(self):
    if self.running:
      return
    self.set_status("คลิกหน้าต่างเป้าหมายภายใน 3 วิ...", AMBER)
    self.root.after(3000, self._do_capture)

  def _do_capture(self):
    self.target_hwnd = get_foreground_window()
    title = get_window_title(self.target_hwnd)
    self.focus_label.configure(text=f"({title[:22]})" if title else "(จับไม่ได้)")
    if self.target_hwnd and not self.running:
      self.set_status(f"จับหน้าต่างแล้ว: {title[:40]}", LINE_GREEN)

  def _auto_check_msg(self, event=None):
    """ติ๊ก/เอาออก checkbox ตามเนื้อหาในช่องข้อความ อัตโนมัติ"""
    has_text = 1 if self.msg_entry.get("1.0", "end-1c").strip() else 0
    if self.msg_var.get() != has_text:
      self.msg_var.set(has_text)

  def _entry_action(self, seq):
    self.msg_entry.focus_set()
    self.msg_entry.event_generate(seq)

  def _show_entry_menu(self, event):
    self.msg_entry.focus_set()
    self._entry_menu.tk_popup(event.x_root, event.y_root)

  def add_time(self, seconds):
    now = self.now()
    new = now + timedelta(seconds=seconds)
    self.cal.set_date(new.date())
    self.hour.set(new.hour)
    self.minute.set(new.minute)
    self.second.set(new.second)
    self.milli.set(new.microsecond // 1000)
    if not self.running:
      self.count_label.configure(text=self._fmt((new - now).total_seconds()), fg=AMBER)
      self.target_label.configure(text=f"จะส่งวันที่ {new.strftime('%d/%m/%Y')} เวลา {new.strftime('%H:%M:%S')}.{new.microsecond // 1000:03d} น.")

  def _selected_datetime(self):
    try:
      d = self.cal.get_date()
      return datetime(d.year, d.month, d.day, self.hour.get(), self.minute.get(),
                      self.second.get(), self.milli.get() * 1000)
    except Exception:
      return None

  def set_status(self, text, color=LINE_GREEN):
    self.status_label.configure(text=text)
    self.status_dot.delete("all")
    self.status_dot.create_oval(1, 1, 9, 9, fill=color, outline="")

  @staticmethod
  def _fmt(seconds):
    """นับถอยหลังแบบ HH:MM:SS.mmm (มิลลิวินาที)"""
    ms = max(0, int(round(seconds * 1000)))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"

  def start(self):
    if self.running:
      return
    target = self._selected_datetime()
    if not target:
      messagebox.showerror("เวลาไม่ถูกต้อง", "กรุณาเลือกเวลาที่มากกว่าเวลาปัจจุบัน")
      return
    offset_ms = self.timing_ms.get()  # ติดลบ = ส่งเร็วขึ้น (ชดเชย latency/NTP)
    target += timedelta(milliseconds=offset_ms)
    if target <= self.now():
      messagebox.showerror("เวลาไม่ถูกต้อง", "กรุณาเลือกเวลาที่มากกว่าเวลาปัจจุบัน")
      return

    # อ่านค่าจาก widget บน main thread ทั้งหมด (thread อื่นแตะ Tk ไม่ได้)
    delay = max(0, self.delay.get())
    repeat = max(1, self.repeat.get())
    gap = max(0, self.gap.get())
    message = self.msg_entry.get("1.0", "end-1c").strip() if self.msg_var.get() else ""
    prep = bool(message and self.prep_var.get() and self.prep_sec.get() > 0)
    prep_sec = self.prep_sec.get()
    if message:
      # ตั้งคลิปบอร์ดล่วงหน้า เพื่อให้ตอนถึงเวลาแค่กด Ctrl+V ทันที (ไม่ต้องรอ)
      self.root.clipboard_clear()
      self.root.clipboard_append(message)
      self.root.update_idletasks()

    write_log(f"[{self.now():%Y-%m-%d %H:%M:%S.%f}] เริ่มตั้งเวลา "
              f"เป้าหมาย {target:%d/%m/%Y %H:%M:%S}.{target.microsecond // 1000:03d} | ส่ง {repeat} ครั้ง "
              f"เว้น {gap} วิ หน่วง {delay} วิ | ปรับจังหวะ {offset_ms} ms | "
              f"วางล่วงหน้า {prep_sec if prep else 0} วิ | ข้อความ: {_log_text(message)}")

    self.target = target
    self.started_at = self.now()
    self.running = True
    self.stop_event.clear()
    self.btn_start.set_enabled(False)
    self.btn_cancel.set_enabled(True)
    self.cal.configure(state="disabled")
    self.set_status("กำลังรอเวลาส่ง...", AMBER)
    self.target_label.configure(text=f"จะส่งวันที่ {target.strftime('%d/%m/%Y')} เวลา {target.strftime('%H:%M:%S')}.{target.microsecond // 1000:03d} น.")
    threading.Thread(target=self._worker,
                     args=(target, delay, repeat, gap, message, prep, prep_sec),
                     daemon=True).start()
    self._tick()

  def cancel(self):
    if not self.running:
      return
    write_log(f"[{self.now():%Y-%m-%d %H:%M:%S.%f}] ยกเลิกการตั้งเวลา "
              f"(เป้าหมาย {self.target:%H:%M:%S}.{self.target.microsecond // 1000:03d})")
    self.stop_event.set()
    self._finish("ยกเลิกการตั้งเวลาแล้ว", MUTED)
    self.count_label.configure(text="--:--:--", fg=INK)
    self.bar_ratio = 0.0
    self.bar.configure(width=0)
    self.target_label.configure(text="ยังไม่ได้ตั้งเวลา")

  def _wait_until(self, when):
    """รอจนถึงเวลา 'when' ตามนาฬิกา NIMT (sub-millisecond)
    คืน True ถ้าถึงเวลา, False ถ้าโดนยกเลิก — ห้ามแตะ widget ที่นี่"""
    fine_window = 0.05  # 50 มิลลิวินาทีสุดท้ายจะ busy-wait ด้วย perf_counter

    # ผูกเวลา NIMT เข้ากับนาฬิกา monotonic (perf_counter) ครั้งเดียวตอนเริ่มรอ
    started = time.perf_counter()
    deadline = started + (when - self.now()).total_seconds()
    next_resync = started + 30.0

    # 1) รอแบบ sleep จนใกล้ถึงเวลา (ไม่กิน CPU)
    while not self.stop_event.is_set():
      pc = time.perf_counter()
      left = deadline - pc
      if left <= fine_window:
        break
      # re-anchor ทุก 30 วิ เผื่อ offset จาก NTP อัปเดต หรือ clock ของเครื่อง drift
      if pc >= next_resync:
        deadline = pc + (when - self.now()).total_seconds()
        next_resync = pc + 30.0
        left = deadline - pc
      if left > fine_window:
        self.stop_event.wait(min(0.01, left - fine_window))
    if self.stop_event.is_set():
      return False

    # 2) busy-wait ด้วย perf_counter ในช่วงสุดท้าย
    #    (self.now() บน Windows มี granularity ~15ms จึงใช้ perf_counter ซึ่งแม่นกว่า)
    while time.perf_counter() < deadline:
      if self.stop_event.is_set():
        return False
    return True

  def _worker(self, target, delay, repeat, gap, message, prep=False, prep_sec=0):
    """รอจนถึงเวลากด Enter — ส่งซ้ำได้หลายครั้ง
    ถ้า prep=True จะวางข้อความก่อนถึงเวลา ทำให้ตอน 14:00 เหลือแค่กด Enter (เร็วสุด)"""
    try:
      send_at = target
      for i in range(1, repeat + 1):
        pasted_early = False
        # วางข้อความล่วงหน้า (ไม่ใช่การส่ง — กด Ctrl+V เฉยเอง)
        if message and prep and (send_at - self.now()).total_seconds() > prep_sec:
          if not self._wait_until(send_at - timedelta(seconds=prep_sec)):
            return
          if self.target_hwnd:
            focus_window(self.target_hwnd)
          press_paste_fast()
          pasted_early = True
          write_log(f"[{self.now():%Y-%m-%d %H:%M:%S.%f}] วางข้อความล่วงหน้ารอบที่ {i}/{repeat} "
                    f"({prep_sec} วิก่อนส่ง)")
          self.root.after(0, lambda i=i: self.set_status(
            f"ข้อความรอบที่ {i} พร้อมแล้ว — รอเวลาส่ง...", AMBER))

        # รอจนถึงเวลากด Enter ของรอบนี้
        if not self._wait_until(send_at):
          return
        if self.target_hwnd:
          focus_window(self.target_hwnd)

        # หน่วงเพิ่มเฉพาะถ้าผู้ใช้ตั้งไว้
        if delay > 0:
          end = time.perf_counter() + delay
          while time.perf_counter() < end:
            if self.stop_event.is_set():
              return

        if message and not pasted_early:
          press_paste_fast()
          time.sleep(0.05)  # รอให้ LINE รับข้อความก่อน (ใช้เฉพาะตอนพิมพ์ข้อความตรงเวลา)
        press_enter_fast()

        # อัปเดตสถานะบน main thread (thread อื่นแตะ Tk ไม่ได้)
        sent_at = self.now()
        write_log(f"[{sent_at:%Y-%m-%d %H:%M:%S.%f}] ส่งครั้งที่ {i}/{repeat} "
                  f"| ตั้งไว้ {send_at:%H:%M:%S}.{send_at.microsecond // 1000:03d} | ข้อความ: {_log_text(message)}")
        if i < repeat:
          self.root.after(0, lambda i=i: self.set_status(f"ส่งแล้ว {i}/{repeat} ครั้ง — กำลังรอรอบถัดไป...", AMBER))
          # วางล่วงหน้าแล้วไม่มี overhead ตอนส่ง → ไม่ต้องหัก ; ยังวางตรงเวลาอยู่ให้หัก 0.055 วิ
          overhead = 0.0 if pasted_early else (0.055 if message else 0.0)
          send_at = sent_at + timedelta(seconds=max(gap - overhead, 0))

      write_log(f"[{self.now():%Y-%m-%d %H:%M:%S.%f}] ส่งครบทั้งหมด {repeat} ครั้งเรียบร้อย")
      self.root.after(0, lambda: self._finish(f"ส่งข้อความเรียบร้อยแล้ว! (ทั้งหมด {repeat} ครั้ง)", LINE_GREEN))
    except Exception as exc:
      write_log(f"[{self.now():%Y-%m-%d %H:%M:%S.%f}] เกิดข้อผิดพลาด: {exc}")
      self.root.after(0, lambda: self._finish(f"เกิดข้อผิดพลาด: {exc}", RED))

  def _tick(self):
    if not self.running:
      return
    left = (self.target - self.now()).total_seconds()
    if left > 0:
      self.count_label.configure(text=self._fmt(left), fg=AMBER)
      ratio = max(0.0, min(1.0, 1 - left / max((self.target - self.started_at).total_seconds(), 0.001)))
      self.bar_ratio = ratio
      self.bar.configure(width=int(self.bar_width * ratio))
      self.root.after(20, self._tick)  # อัปเดตถี่พอให้เห็นมิลลิวินาที
    else:
      self.count_label.configure(text="00:00:00", fg=LINE_GREEN)
      self.bar_ratio = 1.0
      self.bar.configure(width=self.bar_width)

  def _finish(self, text, color):
    self.running = False
    self.btn_start.set_enabled(True)
    self.btn_cancel.set_enabled(False)
    self.cal.configure(state="normal")
    self.set_status(text, color)


if __name__ == "__main__":
  root = tk.Tk()
  app = App(root)
  root.mainloop()
