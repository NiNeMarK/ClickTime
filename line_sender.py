"""LINE Auto Sender — ตั้งเวลาให้กด Enter อัตโนมัติ
หน้าตาใหม่: ธีมเขียว LINE, การ์ดมุมโค้งมน, นับถอยหลังเรียลไทม์, ปุ่มยกเลิก
"""
from datetime import datetime, timedelta
import threading
import time
import ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox
from tkcalendar import DateEntry
import pyautogui

# ตัด pause ของ pyautogui และ failsafe ออก ไม่ให้มีอะไรหน่วงตอนยิงคีย์
pyautogui.PAUSE = 0
pyautogui.FAILSAFE = False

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
  """ช่องตัวเลข ชั่วโมง:นาที:วินาที แบบกล่องขอบมน"""

  def __init__(self, parent, width=62, height=44, font_size=20):
    super().__init__(parent, bg=CARD, highlightthickness=1,
                     highlightbackground=BORDER, highlightcolor=LINE_GREEN)
    self.configure(width=width, height=height)
    self.pack_propagate(False)
    self.entry = tk.Entry(self, width=3, justify="center", bd=0, bg=CARD, fg=INK,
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
    self.entry.insert(0, f"{int(value) % 60:02d}")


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

    self._build_header()
    self._build_time_card()
    self._build_countdown_card()
    self._build_option_card()
    self._build_actions()
    self._build_footer()
    self.set_status("พร้อมใช้งาน", LINE_GREEN)

    # ปรับความสูงหน้าต่างให้พอดีกับเนื้อหาทั้งหมด (รวม padding ของแต่ละส่วน)
    self.root.update()
    total = 0
    for w in self.root.winfo_children():
      pady = w.pack_info().get("pady", 0)
      if isinstance(pady, (tuple, list)):
        pady = sum(pady)
      total += w.winfo_reqheight() + pady
    self.root.geometry(f"{WIDTH}x{max(total, 600)}")
    self.root.update()

  # ------------------------- ส่วนต่าง ๆ ของหน้าจอ -------------------------
  def _build_header(self):
    head = tk.Frame(self.root, bg=LINE_GREEN, height=74)
    head.pack(fill="x")
    head.pack_propagate(False)
    tk.Label(head, text="LINE Auto Sender", bg=LINE_GREEN, fg="#FFFFFF",
             font=("Tahoma", 20, "bold")).pack(side="left", padx=24, pady=(16, 0))
    tk.Label(head, text="ตั้งเวลาให้กด Enter ทันทีที่ถึงเวลา", bg=LINE_GREEN, fg="#D8FFE7",
             font=("Tahoma", 10)).pack(side="left", padx=24)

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
    tk.Label(time_row, text="ชั่วโมง   นาที   วินาที", bg=CARD, fg=MUTED,
             font=("Tahoma", 8)).pack(side="left", padx=(12, 0))

    now = datetime.now() + timedelta(seconds=30)
    self.cal.set_date(now.date())
    self.hour.set(now.hour)
    self.minute.set(now.minute)
    self.second.set(now.second)

    chip_row = tk.Frame(card, bg=CARD)
    chip_row.pack(fill="x", padx=18, pady=(8, 12))
    for text, sec in (("+1 นาที", 60), ("+5 นาที", 300), ("+10 นาที", 600), ("+1 ชม.", 3600)):
      Chip(chip_row, text, lambda s=sec: self.add_time(s)).pack(side="left", padx=(0, 8))

  def _build_countdown_card(self):
    card = Card(self.root)
    card.pack(fill="x", padx=20, pady=8)
    tk.Label(card, text="นับถอยหลัง", bg=CARD, fg=MUTED,
             font=("Tahoma", 10)).pack(anchor="w", padx=18, pady=(10, 0))
    self.count_label = tk.Label(card, text="--:--:--", bg=CARD, fg=INK,
                                font=("Consolas", 34, "bold"))
    self.count_label.pack(pady=(0, 0))
    self.target_label = tk.Label(card, text="ยังไม่ได้ตั้งเวลา", bg=CARD, fg=MUTED,
                                 font=("Tahoma", 10))
    self.target_label.pack(pady=(0, 8))

    bar_bg = tk.Frame(card, bg="#EDF1F7", height=10)
    bar_bg.pack(fill="x", padx=18, pady=(0, 12))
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

    self.top_var = tk.IntVar(value=0)
    tk.Checkbutton(card, text="วางหน้าต่างไว้บนสุดเสมอ", variable=self.top_var,
                   bg=CARD, fg=INK, activebackground=CARD, selectcolor=CHIP,
                   font=("Tahoma", 10), command=self.toggle_topmost).pack(anchor="w", padx=14)

    self.msg_var = tk.IntVar(value=0)
    tk.Checkbutton(card, text="พิมพ์ข้อความก่อนกด Enter (ไม่บังคับ)", variable=self.msg_var,
                   bg=CARD, fg=INK, activebackground=CARD, selectcolor=CHIP,
                   font=("Tahoma", 10), command=self.toggle_msg).pack(anchor="w", padx=14)
    self.msg_entry = tk.Entry(card, bd=0, bg="#F7F9FC", fg=INK, insertbackground=INK,
                              font=("Tahoma", 11), relief="flat", state="disabled")
    self.msg_entry.pack(fill="x", padx=18, pady=(2, 12), ipady=6)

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

  # ------------------------- การทำงาน -------------------------
  def toggle_topmost(self):
    self.root.attributes("-topmost", bool(self.top_var.get()))

  def toggle_msg(self):
    self.msg_entry.configure(state="normal" if self.msg_var.get() else "disabled")
    if self.msg_var.get():
      self.msg_entry.focus_set()

  def add_time(self, seconds):
    now = datetime.now()
    new = now + timedelta(seconds=seconds)
    self.cal.set_date(new.date())
    self.hour.set(new.hour)
    self.minute.set(new.minute)
    self.second.set(new.second)
    if not self.running:
      self.count_label.configure(text=self._fmt((new - now).total_seconds()), fg=AMBER)
      self.target_label.configure(text=f"จะส่งวันที่ {new.strftime('%d/%m/%Y')} เวลา {new.strftime('%H:%M:%S')} น.")

  def _selected_datetime(self):
    try:
      d = self.cal.get_date()
      return datetime(d.year, d.month, d.day, self.hour.get(), self.minute.get(), self.second.get())
    except Exception:
      return None

  def set_status(self, text, color=LINE_GREEN):
    self.status_label.configure(text=text)
    self.status_dot.delete("all")
    self.status_dot.create_oval(1, 1, 9, 9, fill=color, outline="")

  @staticmethod
  def _fmt(seconds):
    seconds = max(0, int(round(seconds)))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

  def start(self):
    if self.running:
      return
    target = self._selected_datetime()
    if not target or target <= datetime.now():
      messagebox.showerror("เวลาไม่ถูกต้อง", "กรุณาเลือกเวลาที่มากกว่าเวลาปัจจุบัน")
      return

    # อ่านค่าจาก widget บน main thread ทั้งหมด (thread อื่นแตะ Tk ไม่ได้)
    delay = max(0, self.delay.get())
    message = self.msg_entry.get().strip() if self.msg_var.get() else ""
    if message:
      # ตั้งคลิปบอร์ดล่วงหน้า เพื่อให้ตอนถึงเวลาแค่กด Ctrl+V ทันที (ไม่ต้องรอ)
      self.root.clipboard_clear()
      self.root.clipboard_append(message)
      self.root.update_idletasks()

    self.target = target
    self.started_at = datetime.now()
    self.running = True
    self.stop_event.clear()
    self.btn_start.set_enabled(False)
    self.btn_cancel.set_enabled(True)
    self.cal.configure(state="disabled")
    self.set_status("กำลังรอเวลาส่ง...", AMBER)
    self.target_label.configure(text=f"จะส่งวันที่ {target.strftime('%d/%m/%Y')} เวลา {target.strftime('%H:%M:%S')} น.")
    threading.Thread(target=self._worker, args=(target, delay, message), daemon=True).start()
    self._tick()

  def cancel(self):
    if not self.running:
      return
    self.stop_event.set()
    self._finish("ยกเลิกการตั้งเวลาแล้ว", MUTED)
    self.count_label.configure(text="--:--:--", fg=INK)
    self.bar_ratio = 0.0
    self.bar.configure(width=0)
    self.target_label.configure(text="ยังไม่ได้ตั้งเวลา")

  def _worker(self, target, delay, message):
    """รอจนถึงเวลากด Enter — ใช้ perf_counter เพื่อความแม่นระดับเศษมิลลิวินาที
    ทำงานใน thread แยก ห้ามเรียก method ของ widget ที่นี่"""
    fine_window = 0.05  # 50 มิลลิวินาทีสุดท้ายจะ busy-wait ด้วย perf_counter

    # 1) รอแบบ sleep จนใกล้ถึงเวลา (ไม่กิน CPU)
    while not self.stop_event.is_set():
      left = (target - datetime.now()).total_seconds()
      if left <= fine_window:
        break
      self.stop_event.wait(min(0.01, left - fine_window))
    if self.stop_event.is_set():
      return

    # 2) busy-wait ด้วย perf_counter ในช่วงสุดท้าย
    #    (datetime.now() บน Windows มี granularity ~15ms จึงใช้ perf_counter ซึ่งแม่นกว่า)
    remaining = (target - datetime.now()).total_seconds()
    if remaining > 0:
      deadline = time.perf_counter() + remaining
      while time.perf_counter() < deadline:
        if self.stop_event.is_set():
          return

    # 3) ถึงเวลาแล้ว — หน่วงเพิ่มเฉพาะถ้าผู้ใช้ตั้งไว้
    if delay > 0:
      end = time.perf_counter() + delay
      while time.perf_counter() < end:
        if self.stop_event.is_set():
          return

    try:
      if message:
        press_paste_fast()
        time.sleep(0.05)  # รอให้ LINE รับข้อความก่อน (ใช้เฉพาะตอนพิมพ์ข้อความ)
      press_enter_fast()
      self.root.after(0, lambda: self._finish("ส่งข้อความเรียบร้อยแล้ว!", LINE_GREEN))
    except Exception as exc:
      self.root.after(0, lambda: self._finish(f"เกิดข้อผิดพลาด: {exc}", RED))

  def _tick(self):
    if not self.running:
      return
    left = (self.target - datetime.now()).total_seconds()
    if left > 0:
      self.count_label.configure(text=self._fmt(left), fg=AMBER)
      ratio = max(0.0, min(1.0, 1 - left / max((self.target - self.started_at).total_seconds(), 0.001)))
      self.bar_ratio = ratio
      self.bar.configure(width=int(self.bar_width * ratio))
      self.root.after(100, self._tick)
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
