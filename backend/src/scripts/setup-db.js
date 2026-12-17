const { settings } = require("../config");
const { createPool, initializeSchema } = require("../database");

async function main() {
  const pool = createPool();
  try {
    await initializeSchema(pool, settings.schemaPath);
    console.log("ConflictRadar database schema is ready.");
  } finally {
    await pool.end();
  }
}

main().catch((error) => {
  console.error("Database schema setup failed.", error);
  process.exitCode = 1;
});
