import time
import pyautogui

print("--- โปรแกรมเช็คพิกัดเมาส์ ---")
print("เลื่อนเมาส์ไปชี้ตำแหน่งที่ต้องการ แล้วดูตัวเลข X กับ Y")
print("กด Ctrl + C เพื่อหยุดการทำงาน\n")

try:
  while True:
    # ดึงพิกัด X และ Y ปัจจุบันของเมาส์
    x, y = pyautogui.position()
    
    # แสดงผลแบบทับบรรทัดเดิม เพื่อไม่ให้หน้าจอรัวยาวเกินไป
    print(f"พิกัดปัจจุบัน -> X: {x}, Y: {y}    ", end="\r")
    
    time.sleep(0.1)
except KeyboardInterrupt:
  print("\nจบการทำงาน")