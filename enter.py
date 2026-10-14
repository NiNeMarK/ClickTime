from datetime import datetime, timedelta
import time
import pyautogui

# กำหนดเวลาเป้าหมาย (ตัวอย่างนี้เซ็ตให้รอ 1 นาทีจากเวลาปัจจุบัน เพื่อทดสอบ)
#target_time = datetime.now() + timedelta(minutes=1)
target_time = datetime(2026, 10, 16, 14, 0, 0, 0)
print(f"เวลาปัจจุบัน: {datetime.now().strftime('%H:%M:%S')}")
print(f"กำลังรอเวลาเป้าหมาย: {target_time.strftime('%H:%M:%S')}")

# ลูปเช็คเวลาให้แม่นยำที่สุด
while True:
  now = datetime.now()
  if now >= target_time:
    break
  time.sleep(0.0001)  # ลดเวลา sleep ให้สั้นลง เพื่อความแม่นยำระดับมิลลิวินาที

# เมื่อถึงเวลาเป้าหมาย: พิมพ์ข้อความและกด Enter ทันที
# (แนะนำให้เอา Cursor ไปคลิกแช่รอไว้ที่ช่องพิมพ์ของ LINE ก่อนจะถึงเวลา)
pyautogui.write("ข้อความที่ต้องการส่ง", interval=0.001)
pyautogui.press("enter")

print("ส่งข้อความเรียบร้อยแล้ว!")