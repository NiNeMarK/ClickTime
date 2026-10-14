# LINE Auto Sender

เครื่องมือตั้งเวลาให้กด Enter อัตโนมัติใน LINE (Windows) — เหมาะกับการส่งข้อความ
ตรงเวลาพอดี เช่น นับถอยหลังวันเกิด, ส่งข้อความหลายรอบ, หรือรอเวลาเปิดขาย

## วิธีเปิดใช้งาน

ดับเบิลคลิก **`LINE Auto Sender.lnk`** บนเดสก์ท็อป → เปิดแค่หน้าต่างแอป (ไม่มี console สีดำ)

โครงสร้างการเปิด:

```
LINE Auto Sender.lnk
  └─ base pythonw.exe (GUI binary จริง จาก uv Python)
       └─ run_gui.pyw          # ใส่ site-packages ของ venv ลง sys.path
            └─ line_sender.pyw # แอปหลัก
```

> shortcut ไม่ได้ชี้ไปที่ `pythonw.exe` ของ venv โดยตรง เพราะ venv ตัวนี้ (uv เป็นคนสร้าง)
> มีบั๊ก: `pythonw.exe` ถูกก๊อปมาจาก `python.exe` (md5 เหมือนกันเป๊ะ) จึงเป็น console
> binary → เปิดเมื่อไหร่ก็มีหน้าต่างดำตามมา เลยใช้ base interpreter แทน

## ฟีเจอร์

- **ตั้งเวลาส่ง** — เลือกวัน/ชั่วโมง/นาที/วินาที + ปุ่มด่วน +1 นาที / +5 นาที / +10 นาที / +1 ชม.
- **นับถอยหลังเรียลไทม์** พร้อมแถบความคืบหน้า
- **ส่งซ้ำหลายครั้ง** — ตั้งจำนวนครั้ง + เว้นระยะระหว่างแต่ละครั้ง (วินาที)
  ระยะห่างระหว่างการกด Enter จริงเท่ากับที่ตั้งไว้เป๊ะ (หักค่า overhead ของการวางข้อความออกแล้ว)
- **ข้อความหลายบรรทัด** — กด Enter ในช่อง = ขึ้นบรรทัดใหม่, copy/paste ได้ปกติ
  (Ctrl+C/V/A + เมนูคลิกขวา ตัด/คัดลอก/วาง/เลือกทั้งหมด), checkbox "พิมพ์ข้อความ"
  ติ๊ก/เอาออกให้อัตโนมัติตามเนื้อหาในช่อง
- **หน่วงเวลาก่อนกด Enter** (วินาที), **วางหน้าต่างไว้บนสุดเสมอ**, **ยกเลิกระหว่างรอได้**
- ยิงคีย์ด้วย **Win32 SendInput** (sub-millisecond) — เร็วและแม่นกว่า pyautogui,
  fallback เป็น pyautogui ถ้า SendInput ล้มเหลว

## ความแม่น

- รอแบบ sleep จนใกล้ถึงเวลา แล้ว busy-wait ด้วย `time.perf_counter()` ใน 50 มิลลิวินาทีสุดท้าย
  (เพราะ `datetime.now()` บน Windows มี granularity ~15ms)
- คำนวณความสูงหน้าต่างจาก `winfo_reqheight()` เพื่อให้เนื้อหาแสดงครบทุกส่วน

## ไฟล์ในโปรเจกต์

| ไฟล์ | หน้าที่ |
|---|---|
| `line_sender.pyw` | **แอปหลัก** (GUI ธีมเขียว LINE) |
| `run_gui.pyw` | ตัวเรียกสำหรับ shortcut — ใส่ venv site-packages แล้วรันแอป |
| `make_shortcut.ps1` | สร้าง shortcut `LINE Auto Sender.lnk` บนเดสก์ท็อป |
| `line_gui.py`, `line_gui.pyw` | GUI เวอร์ชันแรก (พื้นฐาน) — เก็บไว้เป็นอ้างอิง |
| `line_sender.py` | สำเนาเก่าของ line_sender |
| `click.py`, `enter.py` | สคริปต์ส่งข้อความแบบคำสั่งเดียว (time → type → Enter) |
| `get_pos.py` | เช็คพิกัดเมาส์ X/Y |
| `line_sender.ico`, `preview_line_sender.png` | ไอคอนและภาพตัวอย่าง |

## ข้อจำกัด

- `pyautogui.write` ไม่รองรับพิมพ์ไทย → ตอนส่งข้อความใช้วิธีวาง (Ctrl+V) ผ่านคลิปบอร์ดแทน
  ซึ่งรองรับไทยและหลายบรรทัดครบถ้วน
- ช่วงเว้นระยะระหว่างรอบเป็นวินาทีเต็ม (ไม่รองรับเศษวินาที)
- ต้องเปิดหน้าต่าง LINE และเตรียมกล่องข้อความไว้ก่อนถึงเวลา (โฟกัสอยู่ที่ช่องพิมพ์)

## ทดสอบ

ไม่มี test suite แยก — ตรวจสอบด้วยการรันโค้ดจริงดังนี้ (ต้องใช้ venv ของ hermes-agent):

```bash
VENV="/c/Users/NiNeMarK/AppData/Local/hermes/hermes-agent/.venv/Lib/site-packages"
PYTHONPATH="$VENV" PYTHONIOENCODING=utf-8 python <สคริปต์ทดสอบ>
PYTHONPATH="$VENV" python -m py_compile line_sender.pyw
```

รายละเอียดการแก้ไขแต่ละรอบดูที่ `docs/CHANGELOG.md`
