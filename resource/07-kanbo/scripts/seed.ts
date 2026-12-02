// Explicit development/demo seed command. Production environments should leave
// SEED_DEMO unset and create their first owner through /setup instead.
export {};

process.env.SEED_DEMO = "true";

async function main() {
  const { ready } = await import("../lib/db");
  await ready();
  console.log(`Demo data is ready in ${process.env.DATABASE_URL || "file:./data/kanbo.db"}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
