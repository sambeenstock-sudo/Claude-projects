import { resolve } from "node:path";
import { openDb } from "./db/index.ts";
import { createApp } from "./app.ts";
import { createAnthropicServices } from "./ai/anthropic.ts";
import { createFakeServices } from "./ai/fake.ts";
import type { AiServices } from "./ai/types.ts";

function selectAi(): AiServices {
  if (process.env.AI_FAKE === "1") {
    console.log("AI_FAKE=1: using fake profile generator and narrator.");
    return createFakeServices();
  }
  const key = process.env.ANTHROPIC_API_KEY;
  if (!key) {
    console.error("ANTHROPIC_API_KEY is not set. Copy server/.env.example to server/.env, or run with AI_FAKE=1.");
    process.exit(1);
  }
  return createAnthropicServices(key);
}

const port = Number(process.env.PORT ?? 3001);
const dbPath = resolve(process.env.DB_PATH ?? "data/rpg.db");
const app = createApp(openDb(dbPath), selectAi());

app.listen(port, "127.0.0.1", () => {
  console.log(`RPG server listening on http://127.0.0.1:${port} (db: ${dbPath})`);
});
