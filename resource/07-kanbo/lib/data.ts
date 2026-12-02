// ─────────────────────────────────────────────────────────────
// Kanbo — all demo data lives here. Swap freely.
// ─────────────────────────────────────────────────────────────

export type Tone = "peach" | "mint" | "sky" | "lilac" | "butter" | "rose";

/** Literal class strings (so Tailwind can see them) + raw hex for SVG/inline styles. */
export const TONE: Record<Tone, { chip: string; soft: string; col: string; dot: string; hex: string; deep: string; ink: string }> = {
  peach: { col: "bg-gradient-to-b from-peach/70 to-peach/25", chip: "bg-peach text-peach-ink", soft: "bg-peach/45", dot: "bg-peach-deep", hex: "#FFD6C2", deep: "#F08B5E", ink: "#A8461C" },
  mint: { col: "bg-gradient-to-b from-mint/75 to-mint/25", chip: "bg-mint text-mint-ink", soft: "bg-mint/45", dot: "bg-mint-deep", hex: "#CDEFD9", deep: "#2F9A63", ink: "#1D6B42" },
  sky: { col: "bg-gradient-to-b from-sky/80 to-sky/25", chip: "bg-sky text-sky-ink", soft: "bg-sky/50", dot: "bg-sky-deep", hex: "#CFE3FF", deep: "#4F8FEA", ink: "#2257A8" },
  lilac: { col: "bg-gradient-to-b from-lilac/80 to-lilac/25", chip: "bg-lilac text-lilac-ink", soft: "bg-lilac/50", dot: "bg-lilac-deep", hex: "#E2D9FF", deep: "#8A68EE", ink: "#5A3CC2" },
  butter: { col: "bg-gradient-to-b from-butter/90 to-butter/30", chip: "bg-butter text-butter-ink", soft: "bg-butter/60", dot: "bg-butter-deep", hex: "#FFF1B8", deep: "#D9A62B", ink: "#85620A" },
  rose: { col: "bg-gradient-to-b from-rose/75 to-rose/25", chip: "bg-rose text-rose-ink", soft: "bg-rose/50", dot: "bg-rose-deep", hex: "#FFD3DD", deep: "#E0466E", ink: "#A82147" },
};

/* ───────────────────────── People ───────────────────────── */
export type PersonId = "priya" | "mia" | "leo" | "jonas" | "hana" | "sam" | "elif" | "noah";
export type Person = { id: PersonId; name: string; first: string; role: string; avatar: string; tone: Tone; online?: boolean };

export const PEOPLE: Record<PersonId, Person> = {
  priya: { id: "priya", name: "Priya Nair", first: "Priya", role: "Product lead", avatar: "/avatars/priya-nair.svg", tone: "peach", online: true },
  mia: { id: "mia", name: "Mia Okafor", first: "Mia", role: "Product designer", avatar: "/avatars/mia-okafor.svg", tone: "mint", online: true },
  leo: { id: "leo", name: "Leo Martins", first: "Leo", role: "Android engineer", avatar: "/avatars/leo-martins.svg", tone: "sky", online: true },
  jonas: { id: "jonas", name: "Jonas Weber", first: "Jonas", role: "Backend engineer", avatar: "/avatars/jonas-weber.svg", tone: "lilac", online: true },
  hana: { id: "hana", name: "Hana Sato", first: "Hana", role: "QA engineer", avatar: "/avatars/hana-sato.svg", tone: "butter" },
  sam: { id: "sam", name: "Sam Rivera", first: "Sam", role: "iOS engineer", avatar: "/avatars/sam-rivera.svg", tone: "peach", online: true },
  elif: { id: "elif", name: "Elif Demir", first: "Elif", role: "Content designer", avatar: "/avatars/elif-demir.svg", tone: "mint" },
  noah: { id: "noah", name: "Noah Fischer", first: "Noah", role: "Data analyst", avatar: "/avatars/noah-fischer.svg", tone: "sky" },
};

export const ME: PersonId = "priya";
export const TEAM_STACK: PersonId[] = ["mia", "leo", "jonas", "sam", "hana"];

/* ───────────────────────── Projects (left column) ───────────────────────── */
export type Project = {
  id: string;
  name: string;
  tone: Tone;
  progress: number; // %
  open: number; // open tasks
  sprint: string;
  dates: string;
  daysLeft: number;
  pointsDone: number;
  pointsTotal: number;
};

export const PROJECTS: Project[] = [
  { id: "mobile", name: "Mobile app 2.0", tone: "peach", progress: 68, open: 12, sprint: "Sprint 14", dates: "Oct 19 – Oct 30", daysLeft: 5, pointsDone: 42, pointsTotal: 62 },
  { id: "onboarding", name: "Onboarding flow", tone: "mint", progress: 82, open: 5, sprint: "Sprint 9", dates: "Oct 12 – Oct 30", daysLeft: 5, pointsDone: 37, pointsTotal: 45 },
  { id: "billing", name: "Billing v3", tone: "sky", progress: 41, open: 21, sprint: "Sprint 6", dates: "Oct 19 – Nov 6", daysLeft: 10, pointsDone: 29, pointsTotal: 71 },
  { id: "design", name: "Design system", tone: "lilac", progress: 57, open: 14, sprint: "Cycle 3", dates: "Oct 5 – Nov 13", daysLeft: 15, pointsDone: 33, pointsTotal: 58 },
  { id: "help", name: "Help center", tone: "butter", progress: 23, open: 9, sprint: "Sprint 2", dates: "Oct 26 – Nov 6", daysLeft: 10, pointsDone: 6, pointsTotal: 26 },
];

/* ───────────────────────── Board ───────────────────────── */
export type ColumnId = "backlog" | "progress" | "review" | "done";
export const COLUMNS: { id: ColumnId; title: string; tone: Tone }[] = [
  { id: "backlog", title: "Backlog", tone: "lilac" },
  { id: "progress", title: "In progress", tone: "sky" },
  { id: "review", title: "Review", tone: "butter" },
  { id: "done", title: "Done", tone: "mint" },
];

export type Tag = "Design" | "iOS" | "Android" | "Backend" | "Bug" | "Copy" | "Data" | "Research";
export const TAG_TONE: Record<Tag, Tone> = {
  Design: "lilac",
  iOS: "sky",
  Android: "mint",
  Backend: "sky",
  Bug: "rose",
  Copy: "butter",
  Data: "peach",
  Research: "butter",
};

export type Task = {
  id: string;
  key: string;
  title: string;
  column: ColumnId;
  tags: Tag[];
  due: string;
  dueTone?: "soon" | "today" | "late";
  checklist: [number, number];
  assignees: PersonId[];
  comments: number;
  files?: number;
  priority?: "high" | "urgent";
  cover?: "carousel" | "settings";
  editing?: PersonId; // live presence on the card
  points?: number; // estimate the copilot adds
};

export const TASKS: Task[] = [
  // Backlog
  { id: "t151", key: "KAN-151", title: "Empty states for saved lists", column: "backlog", tags: ["Design", "Copy"], due: "Nov 4", checklist: [1, 4], assignees: ["mia", "elif"], comments: 2, points: 3 },
  { id: "t153", key: "KAN-153", title: "Offline mode for task drafts", column: "backlog", tags: ["iOS", "Android"], due: "Nov 6", checklist: [0, 6], assignees: ["sam", "leo"], comments: 7, priority: "high", points: 8 },
  { id: "t149", key: "KAN-149", title: "Analytics events for onboarding funnel", column: "backlog", tags: ["Data"], due: "Nov 3", checklist: [2, 5], assignees: ["noah", "priya"], comments: 3, files: 1, points: 5 },
  { id: "t155", key: "KAN-155", title: "Haptics on swipe actions", column: "backlog", tags: ["iOS"], due: "Nov 7", checklist: [0, 3], assignees: ["sam"], comments: 0, points: 2 },
  { id: "t157", key: "KAN-157", title: "Today widget for the home screen", column: "backlog", tags: ["iOS", "Design"], due: "Nov 9", checklist: [0, 5], assignees: ["sam", "mia"], comments: 4, points: 5 },

  // In progress
  { id: "t142", key: "KAN-142", title: "Notification settings screen", column: "progress", tags: ["iOS", "Design"], due: "Tomorrow", dueTone: "soon", checklist: [4, 6], assignees: ["sam", "mia"], comments: 5, files: 2, editing: "mia", points: 5 },
  { id: "t140", key: "KAN-140", title: "Sign in with passkeys", column: "progress", tags: ["Backend", "iOS"], due: "Oct 27", checklist: [5, 5], assignees: ["jonas", "sam"], comments: 9, priority: "high", points: 8 },
  { id: "t144", key: "KAN-144", title: "Android parity for settings", column: "progress", tags: ["Android"], due: "Oct 29", checklist: [2, 7], assignees: ["leo"], comments: 4, points: 5 },
  { id: "t146", key: "KAN-146", title: "Copy pass for permission prompts", column: "progress", tags: ["Copy"], due: "Oct 28", checklist: [3, 4], assignees: ["elif", "priya"], comments: 1, points: 2 },

  // Review
  { id: "t136", key: "KAN-136", title: "Onboarding carousel v2", column: "review", tags: ["Design", "iOS"], due: "Today", dueTone: "today", checklist: [6, 6], assignees: ["mia", "sam", "priya"], comments: 12, files: 4, cover: "carousel", points: 5 },
  { id: "t133", key: "KAN-133", title: "Rate limiting on auth API", column: "review", tags: ["Backend", "Bug"], due: "Oct 25", dueTone: "late", checklist: [4, 4], assignees: ["jonas", "hana"], comments: 6, priority: "urgent", points: 3 },

  // Done
  { id: "t129", key: "KAN-129", title: "Dark launch flag for new nav", column: "done", tags: ["Android"], due: "Oct 23", checklist: [3, 3], assignees: ["leo"], comments: 2 },
  { id: "t127", key: "KAN-127", title: "Fix crash on avatar upload", column: "done", tags: ["Bug", "iOS"], due: "Oct 22", checklist: [4, 4], assignees: ["sam", "hana"], comments: 8 },
  { id: "t125", key: "KAN-125", title: "User interview synthesis", column: "done", tags: ["Research"], due: "Oct 21", checklist: [5, 5], assignees: ["elif", "priya"], comments: 3, files: 6 },
  { id: "t122", key: "KAN-122", title: "App icon refresh", column: "done", tags: ["Design"], due: "Oct 20", checklist: [2, 2], assignees: ["mia"], comments: 14 },
  { id: "t120", key: "KAN-120", title: "Migrate push tokens to v2 table", column: "done", tags: ["Backend"], due: "Oct 20", checklist: [3, 3], assignees: ["jonas"], comments: 1 },
];

/* ───────────────────────── Copilot (Board hero) ───────────────────────── */
export const PLAN = {
  prompt: "Plan sprint 15 from the backlog",
  steps: ["Read 14 backlog items", "Estimated 47 pts", "Moved 3 tasks", "Balanced 6 people"],
  summary:
    "Pulled offline drafts and onboarding analytics into progress and sent passkeys to review. Jonas is at capacity, so Leo picks up push retries next week.",
  points: 53,
  capacity: 62,
  /** card moves the copilot performs (in order) */
  moves: [
    { id: "t153", to: "progress" as const },
    { id: "t149", to: "progress" as const },
    { id: "t140", to: "review" as const },
  ],
};

export type BoardFilter = "All" | "Mine" | "Bugs";
export const BOARD_FILTERS: BoardFilter[] = ["All", "Mine", "Bugs"];

/* ───────────────────────── Timeline ───────────────────────── */
// Day 0 = Mon Oct 12. Today = Mon Oct 26 (day 14).
export const TL_START = { month: 9, day: 12, year: 2026 }; // JS month index (9 = October)
export const TL_DAYS = 28;
export const TODAY_INDEX = 14;

export type TLRow = { id: string; title: string; start: number; length: number; done: number; who: PersonId; tone: Tone };
export type TLGroup = { id: string; title: string; tone: Tone; rows: TLRow[] };

export const TIMELINE: TLGroup[] = [
  {
    id: "discovery",
    title: "Discovery",
    tone: "butter",
    rows: [
      { id: "r1", title: "User interviews", start: 0, length: 5, done: 100, who: "elif", tone: "butter" },
      { id: "r2", title: "Competitive audit", start: 2, length: 6, done: 100, who: "priya", tone: "butter" },
    ],
  },
  {
    id: "design",
    title: "Design",
    tone: "lilac",
    rows: [
      { id: "r3", title: "Onboarding flows", start: 5, length: 7, done: 100, who: "mia", tone: "lilac" },
      { id: "r4", title: "Notification UI", start: 12, length: 6, done: 60, who: "mia", tone: "lilac" },
    ],
  },
  {
    id: "build",
    title: "Build",
    tone: "sky",
    rows: [
      { id: "r5", title: "Passkeys API", start: 7, length: 9, done: 85, who: "jonas", tone: "sky" },
      { id: "r6", title: "Push service", start: 10, length: 11, done: 45, who: "jonas", tone: "sky" },
      { id: "r7", title: "iOS settings screen", start: 13, length: 7, done: 40, who: "sam", tone: "peach" },
      { id: "r8", title: "Android parity", start: 14, length: 8, done: 10, who: "leo", tone: "mint" },
    ],
  },
  {
    id: "launch",
    title: "QA & launch",
    tone: "mint",
    rows: [
      { id: "r9", title: "Regression pass", start: 21, length: 3, done: 0, who: "hana", tone: "mint" },
      { id: "r10", title: "Beta rollout · 10%", start: 24, length: 4, done: 0, who: "priya", tone: "peach" },
    ],
  },
];

export const MILESTONES: { id: string; title: string; day: number; tone: Tone; side: "left" | "right" }[] = [
  { id: "m1", title: "Design freeze", day: 11, tone: "lilac", side: "left" },
  { id: "m2", title: "Sprint review", day: 18, tone: "sky", side: "right" },
  { id: "m3", title: "Beta launch", day: 25, tone: "peach", side: "left" },
];

/** dependency arrows: from row end → to row start */
export const DEPENDENCIES: [string, string][] = [
  ["r1", "r3"],
  ["r3", "r4"],
  ["r6", "r9"],
  ["r9", "r10"],
];

/* ───────────────────────── Team ───────────────────────── */
export type WorkKey = "mobile" | "billing" | "meetings" | "design";
export const WORK_KEYS: { key: WorkKey; label: string; color: string }[] = [
  { key: "mobile", label: "Mobile app 2.0", color: "#F08B5E" },
  { key: "billing", label: "Billing v3", color: "#4F8FEA" },
  { key: "meetings", label: "Meetings", color: "#D9A62B" },
  { key: "design", label: "Design system", color: "#A27CF0" },
];

export type Availability = "available" | "focus" | "partial" | "away";
export const AVAIL: Record<Availability, { label: string; chip: string; dot: string }> = {
  available: { label: "Available", chip: "bg-mint text-mint-ink", dot: "bg-mint-deep" },
  focus: { label: "Focus mode", chip: "bg-lilac text-lilac-ink", dot: "bg-lilac-deep" },
  partial: { label: "Off Friday", chip: "bg-butter text-butter-ink", dot: "bg-butter-deep" },
  away: { label: "Out Wed–Thu", chip: "bg-peach text-peach-ink", dot: "bg-peach-deep" },
};

export type Week = "This week" | "Next week";
export type Load = { who: PersonId; capacity: number; status: Availability; hours: Record<Week, Record<WorkKey, number>>; days: ("in" | "half" | "off")[] };

export const WORKLOAD: Load[] = [
  { who: "priya", capacity: 40, status: "available", hours: { "This week": { mobile: 14, billing: 8, meetings: 12, design: 2 }, "Next week": { mobile: 16, billing: 6, meetings: 10, design: 0 } }, days: ["in", "in", "in", "in", "half"] },
  { who: "mia", capacity: 40, status: "focus", hours: { "This week": { mobile: 22, billing: 0, meetings: 6, design: 12 }, "Next week": { mobile: 14, billing: 4, meetings: 6, design: 14 } }, days: ["in", "in", "in", "in", "in"] },
  { who: "jonas", capacity: 40, status: "available", hours: { "This week": { mobile: 20, billing: 18, meetings: 6, design: 0 }, "Next week": { mobile: 12, billing: 20, meetings: 5, design: 0 } }, days: ["in", "in", "in", "in", "in"] },
  { who: "sam", capacity: 40, status: "available", hours: { "This week": { mobile: 26, billing: 0, meetings: 5, design: 2 }, "Next week": { mobile: 28, billing: 0, meetings: 5, design: 3 } }, days: ["in", "in", "half", "in", "in"] },
  { who: "leo", capacity: 40, status: "available", hours: { "This week": { mobile: 18, billing: 10, meetings: 5, design: 0 }, "Next week": { mobile: 24, billing: 8, meetings: 5, design: 0 } }, days: ["in", "in", "in", "in", "in"] },
  { who: "hana", capacity: 32, status: "partial", hours: { "This week": { mobile: 14, billing: 6, meetings: 4, design: 0 }, "Next week": { mobile: 20, billing: 6, meetings: 4, design: 0 } }, days: ["in", "in", "in", "in", "off"] },
  { who: "elif", capacity: 40, status: "away", hours: { "This week": { mobile: 8, billing: 0, meetings: 4, design: 6 }, "Next week": { mobile: 12, billing: 4, meetings: 6, design: 10 } }, days: ["in", "in", "off", "off", "in"] },
];

/** Burndown — story points remaining, 10 working days (Oct 19 → Oct 30). Today = index 5. */
export const BURNDOWN = {
  days: ["19", "20", "21", "22", "23", "26", "27", "28", "29", "30"],
  total: 62,
  actual: [62, 58, 53, 47, 33, 20],
  projected: [20, 15, 10, 5, 0],
  todayIndex: 5,
};

/* ───────────────────────── Inbox ───────────────────────── */
export type Msg = { from: PersonId; time: string; text: string; attachment?: { name: string; size: string } };
export type Thread = {
  id: string;
  from: PersonId;
  action: string;
  taskKey: string;
  taskTitle: string;
  status: ColumnId;
  time: string;
  unread: boolean;
  mention?: boolean;
  messages: Msg[];
  typing?: PersonId;
  autoReply?: string;
  summary: string;
  draft: string;
};

export const THREADS: Thread[] = [
  {
    id: "th1",
    summary: "Sam shipped the first settings screen and Mia aligned spacing with the design system. Open issue: the quiet-hours picker clips on small screens; Leo suggests a bottom sheet.",
    draft: "Good catch Leo! Sam, can we swap the quiet-hours picker for a bottom sheet and ship a new build before QA tomorrow?",
    from: "leo",
    action: "commented on",
    taskKey: "KAN-142",
    taskTitle: "Notification settings screen",
    status: "progress",
    time: "4m",
    unread: true,
    typing: "sam",
    autoReply: "On it — swapping the picker for a bottom sheet now. New build in ~30 min.",
    messages: [
      { from: "sam", time: "Yesterday · 4:12 PM", text: "Pushed the first pass of the settings screen: toggles, quiet hours and per-project channels.", attachment: { name: "settings-v3.png", size: "1.2 MB" } },
      { from: "mia", time: "Yesterday · 5:03 PM", text: "Love it. I nudged the toggle rows to 16 px spacing so they match the design system." },
      { from: "leo", time: "4 min ago", text: "Toggle states look great on Pixel. One thing: the quiet-hours picker clips on small screens. Could it be a bottom sheet?" },
    ],
  },
  {
    id: "th2",
    summary: "Mia finished the carousel frames and Sam wired the animations behind the onboarding_v2 flag. Mia needs your sign-off before standup.",
    draft: "Looks lovely, Mia. Signed off! Sam, please roll it out to the internal cohort after standup.",
    from: "mia",
    action: "mentioned you in",
    taskKey: "KAN-136",
    taskTitle: "Onboarding carousel v2",
    status: "review",
    time: "18m",
    unread: true,
    mention: true,
    typing: "mia",
    autoReply: "Thank you! Merging the frames and handing off to Sam.",
    messages: [
      { from: "mia", time: "Today · 9:41 AM", text: "@Priya final frames are in Review. Can you sign off before standup?", attachment: { name: "carousel-final.fig", size: "8.4 MB" } },
      { from: "sam", time: "Today · 9:55 AM", text: "Animations are wired up behind the onboarding_v2 flag, ready to test." },
    ],
  },
  {
    id: "th3",
    summary: "Rate limiting is live on staging and held 1.2k req/s at 84 ms p95. Hana is adding 429 cases to the regression pass.",
    draft: "Great numbers, Jonas. Let's ship it once Hana gives the green light on the 429 cases.",
    from: "jonas",
    action: "moved to Review",
    taskKey: "KAN-133",
    taskTitle: "Rate limiting on auth API",
    status: "review",
    time: "1h",
    unread: true,
    typing: "hana",
    autoReply: "Running the auth regression suite against staging now.",
    messages: [
      { from: "jonas", time: "Today · 8:52 AM", text: "Rate limiting is live on staging. Load test held 1.2k req/s with p95 at 84 ms." },
      { from: "hana", time: "Today · 9:10 AM", text: "Nice. I'll add the 429 cases to the regression pass." },
    ],
  },
  {
    id: "th4",
    summary: "Elif shortened the notification permission prompt to two lines with a friendlier tone and wants your review.",
    draft: "Much better, Elif! Approved. Can you also share the Android variant?",
    from: "elif",
    action: "replied in",
    taskKey: "KAN-146",
    taskTitle: "Copy pass for permission prompts",
    status: "progress",
    time: "3h",
    unread: true,
    mention: true,
    typing: "elif",
    autoReply: "Great, I'll ship the final strings to the localization queue.",
    messages: [
      { from: "elif", time: "Today · 7:30 AM", text: "Shortened the notification prompt to two lines. @Priya the tone feels a lot friendlier now, have a look?" },
    ],
  },
  {
    id: "th5",
    summary: "The avatar upload crash only happens on iOS 17.4 with HEIC images. Repro steps and a crash log are attached.",
    draft: "Thanks Hana. Sam, could you take a look at the HEIC conversion path today?",
    from: "hana",
    action: "reported a bug in",
    taskKey: "KAN-127",
    taskTitle: "Fix crash on avatar upload",
    status: "done",
    time: "5h",
    unread: false,
    typing: "sam",
    autoReply: "Patched in build 418, can you re-test on 17.4?",
    messages: [
      { from: "hana", time: "Today · 5:12 AM", text: "Repro steps attached: crash only happens on iOS 17.4 with HEIC images.", attachment: { name: "crash-log.txt", size: "36 KB" } },
    ],
  },
  {
    id: "th6",
    summary: "Build 418 is ready for QA with passkeys enabled for the internal cohort. Jonas confirmed tokens rotate every 24 h.",
    draft: "Nice work! Hana, can you start the passkeys test plan on build 418?",
    from: "sam",
    action: "shared a build in",
    taskKey: "KAN-140",
    taskTitle: "Sign in with passkeys",
    status: "review",
    time: "Yesterday",
    unread: false,
    typing: "jonas",
    autoReply: "Backend is ready, tokens rotate every 24 h.",
    messages: [
      { from: "sam", time: "Yesterday · 6:40 PM", text: "Build 2.0.0 (418) is up for QA with passkeys enabled for the internal cohort." },
    ],
  },
  {
    id: "th7",
    summary: "Noah sees an 18% drop at onboarding step 3 and proposes an A/B test on the copy.",
    draft: "Yes, let's run it. Elif can draft two copy variants by Thursday.",
    from: "noah",
    action: "commented on",
    taskKey: "KAN-149",
    taskTitle: "Analytics events for onboarding funnel",
    status: "backlog",
    time: "Yesterday",
    unread: false,
    mention: true,
    typing: "noah",
    autoReply: "I'll set up the experiment with a 50/50 split.",
    messages: [
      { from: "noah", time: "Yesterday · 2:18 PM", text: "Funnel drop at step 3 is 18%. @Priya worth an A/B on the copy?" },
    ],
  },
];

export const QUICK_REPLIES = ["Looks great!", "Ship it", "Can we sync at 2?"];

export const INBOX_FILTERS = ["All", "Mentions", "Unread"] as const;
export type InboxFilter = (typeof INBOX_FILTERS)[number];

export const VIEWS = ["Board", "Timeline", "Team", "Inbox"] as const;
export type View = (typeof VIEWS)[number];
