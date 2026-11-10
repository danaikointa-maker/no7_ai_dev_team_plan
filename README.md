# No7 AI Dev Team V2 — Implementation Package

โครงแผนพัฒนา (ไม่ใช่ระบบที่ติดตั้งสำเร็จ) สำหรับ VS Code + AI Coding Agents

## เริ่มต้นใช้งาน
1. สำรองข้อมูล และเปิดโฟลเดอร์ `no7_ai_dev_team_plan` ใน VS Code
2. อ่าน `docs/01_MASTER_BLUEPRINT.md`, `docs/02_PHASE_PLAN.md`, `docs/03_ACCEPTANCE_AND_SECURITY.md`
3. เปิด AI Chat แล้วส่งเนื้อหา `prompts/00_MASTER_ORCHESTRATOR_PROMPT.md`
4. ส่งคำสั่ง `prompts/01_PHASE_0_DISCOVERY.md` เพื่อทำ Phase 0 ตรวจเครื่องและไฟล์ก่อน
5. ให้ AI ทำตาม Phase 1 เป็นต้นไป โดยเปลี่ยนแปลงครั้งละส่วนและทดสอบทุกครั้ง
6. ไฟล์ `.github/agents/no7-planner.agent.md` ใช้เป็น Custom Agent ตัวอย่าง ใน VS Code ที่รองรับรูปแบบนี้
7. `config/team.example.yaml` และ `config/event-schema.json` เป็นสัญญา/ตัวอย่างต้นแบบ ต้องพัฒนา loader และ validator ก่อนจึงจะใช้งานจริง

## ขอบเขต
- Multi-project AI Software Development Team
- Worker orchestration, model routing, skills, memory, approvals
- Animated Virtual Office 2.5D ที่สะท้อนสถานะจริง
- Dashboard, Task Board, QA, Logs, History, Cost, Replay

## หลักความปลอดภัย
- ไม่เปิดทางให้โมเดลรัน Shell/Deploy/ลบข้อมูลโดยไม่มีนโยบายสิทธิ์
- ห้ามแสดงสถานะจำลองเป็นสถานะจริง
- ใช้ worktree แยกงาน ไม่ให้ AI แก้ไฟล์ร่วมกันโดยตรง
- ปิดใช้งาน production deployment โดยค่าเริ่มต้น

## แนะนำติดตั้งในเครื่อง
โฟลเดอร์ส่วนกลาง เช่น `C:\\app\\no7-ai-team` และเชื่อมโปรเจกต์ด้วย `NO7_TEAM_HOME` + project registry โดยไม่ hardcode path.
