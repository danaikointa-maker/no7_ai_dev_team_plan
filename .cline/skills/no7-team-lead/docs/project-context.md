# บริบทโปรเจกต์และคำสั่งตรวจ

ข้อมูลนี้อ้างอิง repository ณ วันที่ 4 ธันวาคม 2026 ต้องตรวจ source/config ปัจจุบันอีกครั้งก่อนใช้ ไม่ใช่ผลทดสอบ

## แหล่งข้อมูลหลัก
Path ในเอกสารนี้สัมพันธ์กับ project root ปัจจุบัน ให้ resolve เป็น absolute path ก่อนอ่าน/รัน:
- `README.md`: สถานะและข้อจำกัด ไม่ถือว่า test counts ใน README เป็นผลรันปัจจุบัน
- `pyproject.toml`, `requirements-dev.lock`, `requirements.lock`: Python >=3.11; FastAPI, SQLAlchemy async, Alembic, PyJWT, Redis; pytest/Ruff สำหรับ dev
- `package.json`, `apps/dashboard/package.json`, `package-lock.json`: React 19, TypeScript, Vite; Node strip-types test runner ไม่มี Playwright/Vitest ที่ประกาศไว้
- `.github/workflows/ci.yml`: baseline Python 3.11 / Node 22, PostgreSQL 16 / Redis 7 ใน CI
- `apps/api/no7_api/`, `apps/api/tests/`: API และ tests; `apps/dashboard/src/`: UI/helpers/tests
- `docs/SECURITY_NOTES.md`, `docs/ARCHITECTURE_DECISIONS.md`: actual controls และ ADR Proposed
- `docs/PROJECT_ONBOARDING.md`: onboarding อ่านอย่างเดียว ไม่ clone/execute; ห้ามเปลี่ยนโดยไม่ออกแบบ executor แยก
- `docs/COMPOSE_BRINGUP.md`, `docs/OPERATOR_RUNBOOK.md`: ขั้นตอน operator ไม่ใช่สิทธิ์ให้ agent ยก stack เอง

## สถานะที่ต้องไม่กล่าวเกินจริง
README ระบุว่ายังไม่มี worker/orchestration, login/session และ target Compose verification ครบถ้วน
ตรวจสถานะล่าสุดก่อนตอบเสมอ ไม่เปิด runtime agent execution ด้วย Skills ชุดนี้
Dashboard ใช้ relative paths, token ใน memory; API ต้องคง fail-closed และ tenant/project RBAC

## คำสั่งตรวจหลังยืนยัน environment
ใช้ working directory เป็น project root; คำสั่งนี้ไม่ใช่รายการที่อนุมัติให้รันอัตโนมัติ
ถ้า `.venv` ไม่มีหรือขาดเครื่องมือ ให้รายงาน blocked ไม่ติดตั้ง dependencies เงียบ ๆ

PowerShell บน Windows (Python ของ virtualenv ที่เตรียมไว้):
```powershell
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe -m ruff check apps/api scripts
& .\.venv\Scripts\python.exe -m ruff format --check apps/api scripts
npm run dashboard:test
npm run dashboard:build
```

Linux/macOS (virtualenv ที่เตรียมไว้):
```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check apps/api scripts
.venv/bin/python -m ruff format --check apps/api scripts
npm run dashboard:test
npm run dashboard:build
```

เริ่มจาก focused test file ของส่วนที่แก้ก่อน full suite เช่นเพิ่ม path หลัง `-m pytest`
Redis/PostgreSQL integration tests อาจ skip หากไม่ได้ opt-in; ห้ามอ้างว่าฐานข้อมูลผ่านจากผล unit tests
ห้ามตั้ง opt-in env หรือใช้ DB credentials จริงโดยไม่ตรวจปลายทางและการอนุญาต

## ตรวจเฉพาะ Skill Pack (standard library)
จาก project root บน Windows/Linux/macOS:
```sh
python -B .cline/skills/no7-team-lead/scripts/validate_skills.py
python -B -m unittest discover -s .cline/skills/no7-team-lead/tests -v
```
Validator ใช้ path ของตัวเองหา root จึงรันผ่าน absolute script path จาก directory อื่นได้ด้วย
ตรวจ 8 SKILL.md, metadata, หัวข้อ และ local links ภายใน SKILL.md เท่านั้น ไม่ใช่ YAML parser เต็มรูปแบบ
ไม่ตรวจความปลอดภัยของคำสั่ง ไม่ได้ทดสอบ model behavior หรือยืนยันว่า Cline UI โหลดสกิลแล้ว
