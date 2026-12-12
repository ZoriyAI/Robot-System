import assert from "node:assert/strict";
import { issue, rankedGrove, RULESET, type Attempt, type Order } from "../src/ranked";

const placements: Order[][] = [
  [["build",1,"arc"],["build",3,"pulse"]],
  [["build",5,"barracks"],["build",0,"frost"]],
  [["build",2,"arc"]],
  [["build",4,"pulse"],["build",6,"barracks"]],
];

export function winningAttempt(): Attempt {
  const game = rankedGrove();
  const attempt: Attempt = {rules:RULESET,steps:0,orders:[]};
  for (const wave of placements) {
    for (const order of [...wave,["wave"] as Order]) {
      assert.ok(issue(game,order),JSON.stringify(order));
      attempt.orders.push({at:attempt.steps,order});
    }
    while (game.phase === "wave" && attempt.steps < 8000) {
      game.tick(1/60);
      attempt.steps++;
    }
  }
  assert.equal(game.phase,"won");
  return attempt;
}
