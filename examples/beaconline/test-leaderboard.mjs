import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdir, mkdtemp } from "node:fs/promises";
import { join, resolve } from "node:path";
import { createInterface } from "node:readline";
import { build } from "esbuild";

const compiled = await build({entryPoints:["tests/ranked.fixture.ts"],bundle:true,write:false,platform:"node",format:"esm"});
const {winningAttempt} = await import("data:text/javascript;base64,"+Buffer.from(compiled.outputFiles[0].contents).toString("base64"));
const outRoot = resolve("../../.runs/leaderboard-test");
await mkdir(outRoot,{recursive:true});
const directory = await mkdtemp(join(outRoot,"run-"));
const db = join(directory,"scores.sqlite");

async function start() {
  const child = spawn(process.execPath,["serve-leaderboard.mjs",db,"0","127.0.0.1"],{stdio:["ignore","pipe","inherit"]});
  const lines = createInterface({input:child.stdout});
  const port = await new Promise((resolve,reject) => {
    lines.once("line",line => resolve(JSON.parse(line).port));
    child.once("exit",code => reject(new Error("Server stopped with code "+code)));
  });
  return {
    url:"http://127.0.0.1:"+port+"/api/leaderboard",
    close:() => new Promise(resolve => { child.once("exit",resolve); child.kill("SIGTERM"); }),
  };
}

const first = await start();
const attempt = winningAttempt();
const competition = [
  {id:"5".repeat(32),name:"Лея"},
  {id:"a".repeat(32),name:"Ян"},
];
const submit = (url,payload) => fetch(url,{
  method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload),
});
const launched = [];
try {
  assert.deepEqual((await (await fetch(first.url)).json()).rows,[]);
  const forged = await submit(first.url,{player:competition[0],attempt:{...attempt,orders:[]}});
  assert.equal(forged.status,422);
  for (const player of competition) {
    const result = await (await submit(first.url,{player,attempt})).json();
    assert.equal(result.personalBest,true);
    assert.deepEqual(result.score,{lives:16,kills:30,steps:attempt.steps});
    launched.push(result.score);
  }
  const repeated = await (await submit(first.url,{player:competition[0],attempt})).json();
  assert.equal(repeated.personalBest,false);
} finally {
  await first.close();
}
const reopened = await start();
try {
  const board = await (await fetch(reopened.url)).json();
  assert.deepEqual(board.rows.map(row=>row.name),["Лея","Ян"]);
  assert.ok(board.rows.every(row=>row.lives===16 && !("player_id" in row)));
} finally {
  await reopened.close();
}
console.log(JSON.stringify({persistence:"verified",forgedReplay:"rejected",sharedPlayers:2,score:launched[0]}));
