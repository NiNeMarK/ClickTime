from datetime import datetime, timedelta
import time
import pyautogui

# กำหนดเวลาเป้าหมายที่ต้องการส่ง (ปี, เดือน, วัน, ชั่วโมง, นาที, วินาที, มิลลิวินาที)
# แนะนำให้เปิดหน้าจอ LINE และเตรียมกล่องข้อความรอไว้ให้พร้อมก่อนรันโปรแกรม
target_time = datetime(2026, 10, 12, 12, 0, 0, 0)

print(f"กำลังรอเวลาเป้าหมาย: {target_time}")

while True:
  now = datetime.now()
  if now >= target_time:
    break
  # ถ้ายังไม่ถึง ให้วนลูปเช็คถี่ๆ (หรือ sleep สั้นๆ เพื่อไม่ให้กินซีพียูมากเกินไป)
  time.sleep(0.001)

# เมื่อถึงเวลา: คลิกตำแหน่งช่องพิมพ์ข้อความ (ตัวอย่างพิกัด x=500, y=800 ต้องปรับตามหน้าจดจริง)
pyautogui.click(x=500, y=800)

# พิมพ์ข้อความที่ต้องการส่ง
pyautogui.write("ข้อความที่ต้องการส่ง", interval=0.01)

# กดปุ่ม Enter เพื่อส่ง
pyautogui.press("enter")

print("ส่งข้อความเรียบร้อยแล้ว!")