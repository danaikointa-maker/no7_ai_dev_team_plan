# No7 Officer Team — ตรวจ Ollama แบบ local

รันจากโฟลเดอร์โปรเจกต์บน VM ที่รัน Ollama หรือบน Windows ที่เปิด VS Code Remote-SSH
forward `127.0.0.1:11434` ไปยัง VM ที่ได้รับอนุญาตแล้ว ใช้ Python 3.11+ ไม่ต้องติดตั้งไลบรารีเพิ่ม:

```bash
python scripts/ollama_check.py
python scripts/ollama_check.py generate qwen3.5:4b
python scripts/ollama_check.py generate qwen3.5:9b
```

คำสั่งแรกตรวจ version และ model inventory เท่านั้น (`inference: not_run`).
`generate` ส่งคำถามคงที่ `2 + 2` หนึ่งครั้ง ไม่ส่งข้อมูลโปรเจกต์และไม่พิมพ์คำตอบดิบ
อาจโหลดโมเดลและใช้ทรัพยากรของ VM; เริ่มจาก 4B ก่อน แล้วจึงทดสอบ 9B แยกกัน
ผลสำเร็จ exit 0; ข้อผิดพลาด exit 1 พร้อม `stage` (`version`, `models`, `generate`) และ `error`.
`generation_not_verified` หมายถึงผลไม่ตรงเกณฑ์ ไม่ได้แปลว่า network เสียเสมอไป

เครื่องมือติดต่อเฉพาะ loopback พอร์ต 11434 ไม่ตาม redirect และไม่ใช้ HTTP proxy จาก environment.
ใช้เฉพาะ Ollama ที่เชื่อถือได้และปิด cloud ฝั่งเซิร์ฟเวอร์ การตรวจนี้ไม่ใช่หลักฐานว่า VM ถูกแยก WAN
และไม่ยืนยันว่า Claude Code, Officer planner หรือ API ภายนอกทำงานแล้ว