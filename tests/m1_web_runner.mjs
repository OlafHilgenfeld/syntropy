import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { classifyHand, drawHand, GameController, insertionFromGap } from "../web/m1/game.mjs";

function snapshot(view) {
  return view && [view.visibleCards, view.moveCount, view.status, view.revision];
}

function runGame({ draws, commands }) {
  const controller = new GameController(() => draws.shift());
  const starts = [];
  let previous;
  return commands.map((command) => {
    if (command === null) {
      previous = controller.view;
      const view = controller.newGame();
      assert.notEqual(view.gameId, previous?.gameId);
      starts.push(view);
      return snapshot(view);
    }
    const before = controller.view;
    const [start, length, target, version] = command;
    const origin = version === "previous" ? previous : version === "start" ? starts.at(-1) : before;
    const next = controller.submitMove(start, length, target, origin?.gameId, origin?.revision);
    assert.equal(controller.view, next ?? before);
    return snapshot(next);
  });
}

const { games = [], hands = [], gaps = [], draws = false } = JSON.parse(readFileSync(0, "utf8"));
let randomSeed = 42;
function random() {
  randomSeed = (Math.imul(1664525, randomSeed) + 1013904223) >>> 0;
  return randomSeed / 2 ** 32;
}

process.stdout.write(JSON.stringify({
  games: games.map(runGame),
  statuses: hands.map(classifyHand),
  insertions: gaps.map((gap) => insertionFromGap(...gap)),
  hands: draws ? Array.from({ length: 64 }, () => drawHand(random)) : [],
}));
