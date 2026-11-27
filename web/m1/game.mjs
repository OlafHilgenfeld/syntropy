const COLORS = 4;
const VALUES = 8;
const HAND_SIZE = 10;
const START_ATTEMPTS = 100;

function rank([color, value]) {
  return color * VALUES + value;
}

function canonicalize(cards) {
  const mirrored = rank(cards.at(-1)) < rank(cards[0]);
  return { cards: mirrored ? cards.slice().reverse() : cards, mirrored };
}

function statusOfCanonical(cards) {
  // Python's a_is_perfect tests for zero rank inversions on the canonical hand.
  if (cards.every((card, index) => index === 0 || rank(cards[index - 1]) < rank(card))) {
    return "PERFECT";
  }

  // a_is_solved requires one run per color and strict monotonicity within each run.
  const seen = new Set([cards[0][0]]);
  let direction = 0;
  for (let index = 1; index < cards.length; index += 1) {
    const [color, value] = cards[index];
    const [previousColor, previousValue] = cards[index - 1];
    if (color !== previousColor) {
      if (seen.has(color)) return "PLAYING";
      seen.add(color);
      direction = 0;
    } else {
      const step = Math.sign(value - previousValue);
      if (step === 0 || (direction !== 0 && step !== direction)) return "PLAYING";
      direction = step;
    }
  }
  return "SOLVED";
}

export function classifyHand(cards) {
  return statusOfCanonical(canonicalize(cards).cards);
}

export function drawHand(random = Math.random) {
  const deck = Array.from({ length: COLORS * VALUES }, (_, index) => [
    Math.floor(index / VALUES), index % VALUES,
  ]);
  for (let index = 0; index < HAND_SIZE; index += 1) {
    const next = index + Math.floor(random() * (deck.length - index));
    [deck[index], deck[next]] = [deck[next], deck[index]];
  }
  return deck.slice(0, HAND_SIZE);
}

// A visible gap includes the moving block. The command index is in the remainder.
export function insertionFromGap(count, start, length, gap) {
  if (!Number.isInteger(gap) || gap < 0 || gap > count) return null;
  if (gap < start) return gap;
  if (gap > start + length) return gap - length;
  return null;
}

export class GameController {
  #draw;
  #gameNumber = 0;
  #cards;
  #mirrored;
  #view = null;

  constructor(draw = drawHand) {
    this.#draw = draw;
  }

  get view() {
    return this.#view;
  }

  newGame() {
    for (let attempt = 0; attempt < START_ATTEMPTS; attempt += 1) {
      const hand = this.#draw().map((card) => Object.freeze([...card]));
      const { cards, mirrored } = canonicalize(hand);
      if (statusOfCanonical(cards) === "PLAYING") {
        this.#gameNumber += 1;
        return this.#publish(cards, mirrored, 0, "PLAYING");
      }
    }
    throw new Error("Keine spielbare Starthand gezogen.");
  }

  submitMove(start, length, insertion, gameId, revision) {
    if (this.#view?.status !== "PLAYING") return null;
    if (gameId !== this.#view.gameId || revision !== this.#view.revision) return null;
    if (![start, length, insertion].every(Number.isInteger)) return null;

    const count = this.#cards.length;
    const last = count - length;
    if (length < 1 || length > count || start < 0 || start > last
        || insertion < 0 || insertion > last || start === insertion) return null;

    if (this.#mirrored) {
      start = last - start;
      insertion = last - insertion;
    }
    const block = this.#cards.slice(start, start + length);
    const rest = [...this.#cards.slice(0, start), ...this.#cards.slice(start + length)];
    rest.splice(insertion, 0, ...block);
    const { cards, mirrored } = canonicalize(rest);
    return this.#publish(
      cards, this.#mirrored !== mirrored, revision + 1, statusOfCanonical(cards),
    );
  }

  #publish(cards, mirrored, revision, status) {
    this.#cards = cards;
    this.#mirrored = mirrored;
    this.#view = Object.freeze({
      visibleCards: Object.freeze(mirrored ? cards.slice().reverse() : cards),
      moveCount: revision,
      status,
      gameId: String(this.#gameNumber),
      revision,
    });
    return this.#view;
  }
}
