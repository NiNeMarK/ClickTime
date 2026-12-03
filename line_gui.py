from datetime import datetime
import threading
import time
import tkinter as tk
from tkinter import messagebox
from tkcalendar import DateEntry
import pyautogui


def run_sender():
  try:
    # ดึงค่าจากหน้าจอ GUI
    selected_date = cal.get_date()
    hour = int(hour_spin.get())
    minute = int(minute_spin.get())
    second = int(second_spin.get())
    message = msg_entry.get()

    if not message:
      messagebox.showwarning("แจ้งเตือน", "กรุณาใส่ข้อความที่ต้องการส่ง")
      return

    # รวมวันและเวลาเป้าหมาย
    target_time = datetime(
        selected_date.year,
        selected_date.month,
        selected_date.day,
        hour,
        minute,
        second,
    )

    now = datetime.now()
    if target_time <= now:
      messagebox.showerror(
          "ข้อผิดพลาด", "เวลาเป้าหมายต้องมากกว่าเวลาปัจจุบัน!"
      )
      return

    status_label.config(
        text=f"สถานะ: กำลังรอเวลา {target_time.strftime('%H:%M:%S')}...",
        fg="blue",
    )
    btn_start.config(state=tk.DISABLED)

    # ลูปเช็คเวลา (รันใน Background Thread เพื่อไม่ให้หน้าต่างค้าง)
    def wait_and_send():
      while True:
        if datetime.now() >= target_time:
          break
        time.sleep(0.0001)

      # ถึงเวลา ส่งข้อความ
      pyautogui.write(message, interval=0.001)
      pyautogui.press("enter")

      status_label.config(text="สถานะ: ส่งข้อความเรียบร้อยแล้ว!", fg="green")
      btn_start.config(state=tk.NORMAL)
      messagebox.สำเร็จ("สำเร็จ", "ส่งข้อความเรียบร้อยแล้ว!")

    threading.Thread(target=wait_and_send, daemon=True).start()

  except Exception as e:
    messagebox.showerror("เกิดข้อผิดพลาด", str(e))
    btn_start.config(state=tk.NORMAL)


# สร้างหน้าต่างโปรแกรม
root = tk.Tk()
root.title("LINE Auto Sender by Time")
root.geometry("360x380")
root.resizable(False, False)

# 1. เลือกวันที่
tk.Label(root, text="เลือกวันที่ส่ง:", font=("Tahoma", 10)).pack(pady=(15, 0))
cal = DateEntry(root, width=15, background="darkblue", foreground="white", borderwidth=2, font=("Tahoma", 10))
cal.pack(pady=5)

# 2. เลือกเวลา (ชั่วโมง, นาที, วินาที)
time_frame = tk.Frame(root)
time_frame.pack(pady=10)

tk.Label(time_frame, text="เวลา:", font=("Tahoma", 10)).pack(side=tk.LEFT, padx=5)

hour_spin = tk.Spinbox(time_frame, from_=0, to=23, width=3, format="%02.0f", font=("Tahoma", 10))
hour_spin.pack(side=tk.LEFT, padx=2)
hour_spin.delete(0, tk.END)
hour_spin.insert(0, datetime.now().strftime("%H"))

tk.Label(time_frame, text=":", font=("Tahoma", 10)).pack(side=tk.LEFT)

minute_spin = tk.Spinbox(time_frame, from_=0, to=59, width=3, format="%02.0f", font=("Tahoma", 10))
minute_spin.pack(side=tk.LEFT, padx=2)
minute_spin.delete(0, tk.END)
minute_spin.insert(0, datetime.now().strftime("%M"))

tk.Label(time_frame, text=":", font=("Tahoma", 10)).pack(side=tk.LEFT)

second_spin = tk.Spinbox(time_frame, from_=0, to=59, width=3, format="%02.0f", font=("Tahoma", 10))
second_spin.pack(side=tk.LEFT, padx=2)
second_spin.delete(0, tk.END)
second_spin.insert(0, "00")

# 3. ช่องกรอกข้อความ
tk.Label(root, text="ข้อความที่ต้องการส่ง:", font=("Tahoma", 10)).pack(pady=(5, 0))
msg_entry = tk.Entry(root, width=35, font=("Tahoma", 10))
msg_entry.pack(pady=5)
msg_entry.insert(0, "สวัสดีครับ")

# 4. ปุ่มเริ่มทำงาน
btn_start = tk.Button(
    root,
    text="เริ่มตั้งเวลาส่ง",
    command=run_sender,
    bg="green",
    fg="white",
    font=("Tahoma", 11, "bold"),
    width=20,
    height=2,
)
btn_start.pack(pady=15)

# 5. แสดงสถานะ
status_label = tk.Label(root, text="สถานะ: พร้อมใช้งาน", font=("Tahoma", 9), fg="gray")
status_label.pack(pady=5)

root.mainloop()