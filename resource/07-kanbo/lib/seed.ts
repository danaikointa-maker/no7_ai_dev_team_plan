import { db, id, now } from "./db";
import { PEOPLE, PROJECTS, TASKS, THREADS, WORKLOAD, type PersonId } from "./data";
import { hashPassword } from "./password";

const DATE = "2026-10-26";

// Seed runs during database initialization, so it must use the raw client.
// Calling the public helpers here would await the same initialization promise.
async function one<T>(sql: string, args: unknown[] = []): Promise<T | null> {
  const result = await db().execute({ sql, args: args as never[] });
  return (result.rows[0] as T | undefined) ?? null;
}
async function run(sql: string, args: unknown[] = []) {
  return db().execute({ sql, args: args as never[] });
}
async function batch(statements: { sql: string; args?: unknown[] }[]) {
  return db().batch(statements.map((statement) => ({ sql: statement.sql, args: (statement.args ?? []) as never[] })), "write");
}

export async function seedDemo() {
  const existing = await one<{ count: number }>("SELECT COUNT(*) AS count FROM users");
  if (Number(existing?.count ?? 0) > 0) return;

  const timestamp = now();
  const demoPassword = process.env.DEMO_PASSWORD || (process.env.NODE_ENV === "production" ? "" : "demo123456");
  if (!demoPassword) throw new Error("DEMO_PASSWORD is required when SEED_DEMO=true in production");
  const passwordHash = hashPassword(demoPassword);
  const workspaceId = id("wsp");
  const userIds = {} as Record<PersonId, string>;

  const statements: { sql: string; args?: unknown[] }[] = [
    { sql: "INSERT INTO workspaces (id,name,created_at,updated_at) VALUES (?,?,?,?)", args: [workspaceId, "Pebble Labs", timestamp, timestamp] },
  ];

  for (const person of Object.values(PEOPLE)) {
    const userId = id("usr");
    userIds[person.id] = userId;
    statements.push(
      {
        sql: `INSERT INTO users (id,email,name,password_hash,title,tone,capacity_hours,created_at,updated_at)
              VALUES (?,?,?,?,?,?,?,?,?)`,
        args: [userId, `${person.id}@kanbo.local`, person.name, passwordHash, person.role, person.tone, person.id === "hana" ? 32 : 40, timestamp, timestamp],
      },
      {
        sql: "INSERT INTO workspace_members (workspace_id,user_id,role,created_at) VALUES (?,?,?,?)",
        args: [workspaceId, userId, person.id === "priya" ? "owner" : "member", timestamp],
      },
    );
  }

  const projectIds: Record<string, string> = {};
  PROJECTS.forEach((project, index) => {
    const projectId = id("prj");
    projectIds[project.id] = projectId;
    statements.push({
      sql: `INSERT INTO projects (id,workspace_id,name,key_prefix,task_seq,tone,sprint,start_date,end_date,position,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`,
      args: [projectId, workspaceId, project.name, "KAN", 157, project.tone, project.sprint, "2026-10-19", "2026-11-06", index, timestamp, timestamp],
    });
  });

  const taskIds: Record<string, string> = {};
  TASKS.forEach((task, index) => {
    const taskId = id("tsk");
    taskIds[task.id] = taskId;
    const dueDate = parseDemoDate(task.due);
    const checklist = Array.from({ length: task.checklist[1] }, (_, i) => ({ id: id("chk"), done: i < task.checklist[0] }));
    statements.push({
      sql: `INSERT INTO tasks (id,project_id,number,title,description,column_id,tags,due_date,start_date,priority,points,progress,position,created_by,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
      args: [
        taskId,
        projectIds.mobile,
        Number(task.key.split("-")[1]),
        task.title,
        `${task.title} — รายละเอียดและขอบเขตงานสำหรับทีม`,
        task.column,
        JSON.stringify(task.tags),
        dueDate,
        "2026-10-19",
        task.priority ?? null,
        task.points ?? null,
        task.column === "done" ? 100 : task.checklist[1] ? Math.round((task.checklist[0] / task.checklist[1]) * 100) : 0,
        index,
        userIds.priya,
        timestamp,
        timestamp,
      ],
    });
    for (const assignee of task.assignees) {
      statements.push({ sql: "INSERT INTO task_assignees (task_id,user_id) VALUES (?,?)", args: [taskId, userIds[assignee]] });
    }
    checklist.forEach((item, itemIndex) => {
      statements.push({
        sql: "INSERT INTO checklist_items (id,task_id,title,done,position,created_at) VALUES (?,?,?,?,?,?)",
        args: [item.id, taskId, `ขั้นตอนที่ ${itemIndex + 1}`, item.done ? 1 : 0, itemIndex, timestamp],
      });
    });
    if (task.column === "done") {
      statements.push({
        sql: `INSERT INTO task_status_events (id,task_id,from_column,to_column,points,actor_id,created_at) VALUES (?,?,?,?,?,?,?)`,
        args: [id("evt"), taskId, "review", "done", task.points ?? 0, userIds.priya, `${dueDate}T12:00:00.000Z`],
      });
    }
    if (task.comments > 0) {
      statements.push({
        sql: "INSERT INTO comments (id,task_id,author_id,body,created_at) VALUES (?,?,?,?,?)",
        args: [id("cmt"), taskId, userIds[task.assignees[0]], "อัปเดตล่าสุดอยู่ในงานนี้แล้วครับ/ค่ะ", timestamp],
      });
    }
  });

  THREADS.forEach((thread, index) => {
    const threadId = id("thd");
    const participants = new Set<PersonId>([thread.from, ...thread.messages.map((message) => message.from), "priya"]);
    statements.push({
      sql: `INSERT INTO threads (id,workspace_id,project_id,task_id,title,status,created_by,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?)`,
      args: [threadId, workspaceId, projectIds.mobile, Object.entries(taskIds).find(([key]) => TASKS.find((task) => task.id === key)?.key === thread.taskKey)?.[1] ?? null, thread.taskTitle, thread.status, userIds[thread.from], timestamp, timestamp],
    });
    for (const participant of participants) {
      statements.push({
        sql: "INSERT INTO thread_participants (thread_id,user_id,last_read_at) VALUES (?,?,?)",
        args: [threadId, userIds[participant], participant === "priya" && thread.unread ? null : timestamp],
      });
    }
    thread.messages.forEach((message, messageIndex) => {
      statements.push({
        sql: "INSERT INTO messages (id,thread_id,sender_id,body,created_at) VALUES (?,?,?,?,?)",
        args: [id("msg"), threadId, userIds[message.from], message.text, new Date(Date.parse(timestamp) - (index * 10 + messageIndex) * 60_000).toISOString()],
      });
    });
  });

  for (const load of WORKLOAD) {
    for (const [weekIndex, week] of ["This week", "Next week"].entries()) {
      const hours = load.hours[week as keyof typeof load.hours];
      for (const [key, value] of Object.entries(hours)) {
        if (!value) continue;
        const projectId = key === "meetings" ? null : projectIds[key === "design" ? "design" : key];
        statements.push({
          sql: `INSERT INTO time_entries (id,workspace_id,project_id,task_id,user_id,minutes,entry_date,note,created_at)
                VALUES (?,?,?,?,?,?,?,?,?)`,
          args: [id("tim"), workspaceId, projectId, null, userIds[load.who], value * 60, `2026-${weekIndex ? "11-02" : "10-26"}`, key, timestamp],
        });
      }
    }
  }

  statements.push({
    sql: `INSERT INTO notifications (id,user_id,actor_id,type,title,body,link,created_at) VALUES (?,?,?,?,?,?,?,?)`,
    args: [id("ntf"), userIds.priya, userIds.mia, "mention", "Mia mentioned you", "@Priya final frames are in Review", "/?view=Inbox", timestamp],
  });

  await batch(statements);
  await run("UPDATE projects SET task_seq = 157 WHERE workspace_id = ?", [workspaceId]);
}

function parseDemoDate(value: string): string {
  if (value === "Today") return DATE;
  if (value === "Tomorrow") return "2026-10-27";
  const [month, day] = value.split(" ");
  const monthNumber = month === "Nov" ? "11" : "10";
  return `2026-${monthNumber}-${day.padStart(2, "0")}`;
}