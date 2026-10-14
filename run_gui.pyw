"""ตัวเรียกสำหรับ shortcut — ใช้ base pythonw.exe (GUI จริง) รันแอป

ทำไมต้องมีไฟล์นี้:
  pythonw.exe ใน venv ของ hermes-agent ถูกสร้างผิด (เป็นสำเนาของ python.exe
  ประเภท console) ทำให้ตอนเปิดผ่าน shortcut แล้วมีหน้าต่าง console สีดำโผล่
  วิธีแก้คือชี้ shortcut ไปที่ pythonw.exe ตัว base (windowed จริง) แล้วใช้ไฟล์นี้
  ใส่ site-packages ของ venv ลง sys.path เพื่อให้ import tkinter/tkcalendar/pyautogui ได้
"""
import os
import runpy
import sys

# site-packages ของ venv ที่มี tkcalendar + pyautogui
VENV_SITE = r"C:\Users\NiNeMarK\AppData\Local\hermes\hermes-agent\venv\Lib\site-packages"
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "line_sender.pyw")

if os.path.isdir(VENV_SITE) and VENV_SITE not in sys.path:
  sys.path.insert(0, VENV_SITE)

runpy.run_path(APP, run_name="__main__")
