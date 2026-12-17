const fs = require("node:fs/promises");
const { Pool } = require("pg");

function createPool(env = process.env) {
  const ssl = env.PGSSL === "true" ? { rejectUnauthorized: true } : false;
  const common = { ssl, connectionTimeoutMillis: 5000 };

  if (env.DATABASE_URL) {
    return new Pool({
      ...common,
      connectionString: env.DATABASE_URL,
    });
  }

  return new Pool({
    ...common,
    host: env.PGHOST || "127.0.0.1",
    port: Number.parseInt(env.PGPORT || "5432", 10),
    database: env.PGDATABASE || "conflictradar",
    user: env.PGUSER || "conflictradar",
    password: env.PGPASSWORD,
  });
}

async function initializeSchema(pool, schemaPath) {
  const sql = await fs.readFile(schemaPath, "utf8");
  await pool.query(sql);
}

async function checkDatabase(pool) {
  await pool.query("SELECT 1");
}

module.exports = { checkDatabase, createPool, initializeSchema };
