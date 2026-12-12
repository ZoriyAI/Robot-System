import { createReadStream } from "node:fs";
import { mkdir, realpath, stat } from "node:fs/promises";
import { createServer } from "node:http";
import { BlockList } from "node:net";
import { dirname, extname, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const args = process.argv.slice(2);
const [dbFile, portValue = "4268", bind = "127.0.0.1"] = args;
const port = Number(portValue);
if (!dbFile || !Number.isInteger(port) || port < 0 || port > 65535) {
  throw new Error("Usage: npm run serve:leaderboard -- <sqlite-path> [port] [bind-address]");
}
const { DatabaseSync } = await import("node:sqlite").catch(error => {
  if (error.code !== "ERR_UNKNOWN_BUILTIN_MODULE") throw error;
  console.error("Moonward leaderboard needs Node.js 22.13 or newer with node:sqlite. Node.js 26 is recommended.");
  process.exit(1);
});

const root = fileURLToPath(new URL(".", import.meta.url));
const publicDir = await realpath(resolve(root, "public"));
const compiled = await build({
  entryPoints:[resolve(root,"src/ranked.ts")], bundle:true, write:false, platform:"node", format:"esm",
});
const { RULESET, verifyAttempt } = await import("data:text/javascript;base64," +
  Buffer.from(compiled.outputFiles[0].contents).toString("base64"));

await mkdir(dirname(resolve(dbFile)),{recursive:true});
const db = new DatabaseSync(resolve(dbFile));
db.exec(`PRAGMA journal_mode=PERSIST;
  PRAGMA temp_store=MEMORY;
  CREATE TABLE IF NOT EXISTS leaderboard (
    rules TEXT NOT NULL,
    player_id TEXT NOT NULL,
    name TEXT NOT NULL,
    lives INTEGER NOT NULL,
    kills INTEGER NOT NULL,
    steps INTEGER NOT NULL,
    recorded_at TEXT NOT NULL,
    PRIMARY KEY (rules, player_id)
  ) STRICT`);
const best = db.prepare(`SELECT name,lives,kills,steps FROM leaderboard
  WHERE rules=? ORDER BY lives DESC,kills DESC,steps ASC,recorded_at ASC,player_id ASC LIMIT 30`);
const record = db.prepare(`INSERT INTO leaderboard (rules,player_id,name,lives,kills,steps,recorded_at)
  VALUES (?,?,?,?,?,?,?)
  ON CONFLICT(rules,player_id) DO UPDATE SET
    name=excluded.name,lives=excluded.lives,kills=excluded.kills,steps=excluded.steps,recorded_at=excluded.recorded_at
  WHERE excluded.lives > leaderboard.lives OR
    (excluded.lives = leaderboard.lives AND excluded.kills > leaderboard.kills) OR
    (excluded.lives = leaderboard.lives AND excluded.kills = leaderboard.kills AND excluded.steps < leaderboard.steps)`);
const types = {
  ".html":"text/html; charset=utf-8", ".js":"text/javascript; charset=utf-8",
  ".css":"text/css; charset=utf-8", ".json":"application/json",
  ".webp":"image/webp", ".png":"image/png", ".jpg":"image/jpeg",
  ".gif":"image/gif", ".mp4":"video/mp4", ".vtt":"text/vtt; charset=utf-8",
};

function reply(response, status, data) {
  response.writeHead(status,{"Content-Type":"application/json","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"});
  response.end(JSON.stringify(data));
}

async function submit(request,response) {
  if (request.headers["content-type"]?.split(";")[0] !== "application/json") {
    reply(response,415,{error:"json_required"});
    return;
  }
  let length = 0;
  const chunks = [];
  for await (const chunk of request) {
    length += chunk.length;
    if (length > 64_000) {
      reply(response,413,{error:"payload_too_large"});
      return;
    }
    chunks.push(chunk);
  }
  let supplied;
  try { supplied = JSON.parse(Buffer.concat(chunks).toString("utf8")); }
  catch { reply(response,400,{error:"invalid_json"}); return; }

  const player = supplied?.player;
  if (typeof player?.id !== "string" || !/^[a-f0-9]{32}$/u.test(player.id) ||
      typeof player?.name !== "string" || player.name.length > 96) {
    reply(response,400,{error:"invalid_player"});
    return;
  }
  const name = player.name.normalize("NFC").trim().replace(/\s+/gu," ").slice(0,24);
  if (!name || /[\p{C}]/u.test(name)) {
    reply(response,400,{error:"invalid_name"});
    return;
  }
  const score = verifyAttempt(supplied.attempt);
  if (!score) {
    reply(response,422,{error:"unverified_replay"});
    return;
  }
  const result = record.run(RULESET,player.id,name,score.lives,score.kills,score.steps,new Date().toISOString());
  reply(response,200,{score,personalBest:Number(result.changes) > 0});
}

async function serve(request,response) {
  const path = decodeURIComponent(new URL(request.url,"http://moonward.invalid").pathname);
  if (path === "/api/leaderboard") {
    if (request.method === "GET") reply(response,200,{rules:RULESET,rows:best.all(RULESET)});
    else if (request.method === "POST") await submit(request,response);
    else reply(response,405,{error:"unsupported_method"});
    return;
  }
  if (request.method !== "GET" && request.method !== "HEAD") {
    reply(response,405,{error:"unsupported_method"});
    return;
  }
  const file = resolve(publicDir,path === "/" ? "index.html" : "." + path);
  const type = types[extname(file)];
  if (!file.startsWith(publicDir + sep) || !type) {
    reply(response,404,{error:"not_found"});
    return;
  }
  const real = await realpath(file).catch(() => "");
  const info = real.startsWith(publicDir + sep) ? await stat(real).catch(() => null) : null;
  if (!info?.isFile()) {
    reply(response,404,{error:"not_found"});
    return;
  }
  response.writeHead(200,{"Content-Type":type,"Content-Length":info.size,"X-Content-Type-Options":"nosniff"});
  if (request.method === "HEAD") response.end();
  else createReadStream(real).on("error",() => response.destroy()).pipe(response);
}

const privateSubnet = process.env.MOONWARD_PEER_SUBNET;
const peers = privateSubnet ? new BlockList() : null;
if (privateSubnet) {
  const [address,prefix] = privateSubnet.split("/");
  peers.addSubnet(address,Number(prefix),"ipv4");
}

const server = createServer({ requestTimeout:12_000, maxHeaderSize:8192 },(request,response) => {
  if (peers && !peers.check(request.socket.remoteAddress,"ipv4")) {
    reply(response,403,{error:"outside_preview_network"});
    return;
  }
  void serve(request,response).catch(error => {
    if (!response.headersSent && !response.destroyed)
      reply(response,error instanceof URIError ? 400 : 500,{error:"request_failed"});
  });
});
server.listen(port,bind,() => console.log(JSON.stringify({port:server.address().port,bind,rules:RULESET})));
