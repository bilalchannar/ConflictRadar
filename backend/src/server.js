const { createApp } = require("./app");
const { settings } = require("./config");
const { initializeSchema } = require("./database");

async function start() {
  const { app, pool } = createApp();
  await initializeSchema(pool, settings.schemaPath);
  const server = app.listen(settings.port, settings.host, () => {
    console.log(`ConflictRadar API listening on http://${settings.host}:${settings.port}`);
  });

  const shutdown = () => {
    server.close(async () => {
      await pool.end();
      process.exit(0);
    });
  };
  process.once("SIGINT", shutdown);
  process.once("SIGTERM", shutdown);
}

start().catch((error) => {
  console.error("Failed to start ConflictRadar API.", error);
  process.exitCode = 1;
});
