import { GameController, insertionFromGap } from "./game.mjs";

const PALETTE = [
  ["Rot", "#580000", "#f3f3f3"],
  ["Orange", "#806c00", "#f5f5f5"],
  ["Grün", "#006c58", "#f1f1f1"],
  ["Blau", "#000080", "#f2f2f2"],
];
const DRAG_THRESHOLD = 6;
const game = new GameController();
const board = document.querySelector("#board");
const band = document.querySelector("#selection-band");
const row = document.querySelector("#card-row");
const marker = document.querySelector("#marker");
const marquee = document.querySelector("#marquee");
const gaps = document.querySelector("#gaps");
const status = document.querySelector("#status");
const moves = document.querySelector("#moves");
const restart = document.querySelector("#restart");
const error = document.querySelector("#error");
const hint = document.querySelector("#hint");

let selection = null;
let anchor = null;
let gesture = null;
let cardButtons = [];

function paintDigit(canvas, value, color) {
  const context = canvas.getContext("2d");
  context.font = '600 100px "Helvetica Neue", Arial, sans-serif';
  const bounds = context.measureText(value);
  // Center the visible ink and scale its height to 60% of the card.
  const scale = canvas.height * 0.6
    / (bounds.actualBoundingBoxAscent + bounds.actualBoundingBoxDescent);
  context.translate(canvas.width / 2, canvas.height / 2);
  context.scale(scale, scale);
  context.fillStyle = color;
  context.fillText(
    value,
    (bounds.actualBoundingBoxLeft - bounds.actualBoundingBoxRight) / 2,
    (bounds.actualBoundingBoxAscent - bounds.actualBoundingBoxDescent) / 2,
  );
}

function makeCard([color, value], index, playing) {
  const [name, background, foreground] = PALETTE[color];
  const digit = String(value + 1);
  const card = document.createElement("button");
  const canvas = document.createElement("canvas");
  card.type = "button";
  card.className = "card";
  card.dataset.index = index;
  card.disabled = !playing;
  card.style.setProperty("--card-background", background);
  card.setAttribute("aria-label", `${name} ${digit}, Position ${index + 1}`);
  canvas.width = 216;
  canvas.height = 324;
  canvas.setAttribute("aria-hidden", "true");
  paintDigit(canvas, digit, foreground);
  card.append(canvas);
  card.addEventListener("click", () => selectEndpoint(index));
  return card;
}

function render(view) {
  selection = null;
  anchor = null;
  status.textContent = view.status;
  status.dataset.status = view.status;
  moves.textContent = view.moveCount === 1 ? "1 Zug" : `${view.moveCount} Züge`;
  cardButtons = view.visibleCards.map((card, index) => makeCard(card, index, view.status === "PLAYING"));
  row.replaceChildren(marker, ...cardButtons);
  updateSelection();
}

function selected(index) {
  return selection && index >= selection.start && index < selection.start + selection.length;
}

function selectEndpoint(index) {
  if (game.view.status !== "PLAYING") return;
  if (selection?.length === 1 && selection.start === index) {
    clearSelection();
    return;
  }
  if (anchor === null) {
    anchor = index;
    selection = { start: index, length: 1 };
  } else {
    selection = { start: Math.min(anchor, index), length: Math.abs(anchor - index) + 1 };
    anchor = null;
  }
  updateSelection();
}

function clearSelection() {
  selection = null;
  anchor = null;
  updateSelection();
}

function updateSelection() {
  cardButtons.forEach((card, index) => card.setAttribute("aria-pressed", Boolean(selected(index))));
  gaps.replaceChildren();
  const view = game.view;
  if (view.status === "SOLVED" || view.status === "PERFECT") {
    hint.textContent = "Partie beendet. Wähle „Neue Hand“.";
    return;
  }

  if (!selection) {
    hint.textContent = "Ziehe eine Karte oder tippe sie an.";
    return;
  }
  const { start, length } = selection;
  hint.textContent = length === cardButtons.length
    ? "Die ganze Reihe hat keine andere Einfügeposition. Wähle einen kürzeren Block."
    : anchor === null
      ? "Wähle einen Pfeil als Einfügeposition."
      : "Wähle einen Pfeil oder die zweite Endkarte eines Blocks.";

  for (let gap = 0; gap <= cardButtons.length; gap += 1) {
    const insertion = insertionFromGap(cardButtons.length, start, length, gap);
    if (insertion === null) continue;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "gap";
    button.style.setProperty("--slot", gap);
    button.textContent = "↑";
    const label = gap === cardButtons.length ? "am Ende" : `vor Karte ${gap + 1}`;
    button.setAttribute("aria-label", `Einfügen ${label}`);
    button.addEventListener("click", () => {
      if (commit(view, start, length, insertion)) {
        const focus = game.view.status === "PLAYING" ? cardButtons[insertion] : restart;
        focus.focus();
      }
    });
    gaps.append(button);
  }
}

function commit(view, start, length, insertion) {
  const next = game.submitMove(start, length, insertion, view.gameId, view.revision);
  if (!next) return false;
  render(next);
  return true;
}

function updateMarquee(clientX) {
  const area = band.getBoundingClientRect();
  const left = Math.max(area.left, Math.min(gesture.x, clientX));
  const right = Math.min(area.right, Math.max(gesture.x, clientX));
  const covered = cardButtons.filter((card) => {
    const bounds = card.getBoundingClientRect();
    return Math.max(left, bounds.left) < Math.min(right, bounds.right);
  });
  const start = covered.length ? Number(covered[0].dataset.index) : 0;
  selection = covered.length ? { start, length: covered.length } : null;
  anchor = null;
  marquee.hidden = left >= right;
  marquee.style.left = `${left - area.left}px`;
  marquee.style.width = `${right - left}px`;
  updateSelection();
}

function updateMarker(event) {
  const bounds = row.getBoundingClientRect();
  const count = cardButtons.length;
  const pitch = bounds.width / count;
  const extra = Math.min(pitch / 2, 18);
  const inside = event.clientY >= bounds.top && event.clientY < bounds.bottom
    && event.clientX >= bounds.left - extra && event.clientX <= bounds.right + extra;
  const gap = Math.round((event.clientX - bounds.left) / pitch);
  const { start, length } = gesture.block;
  const insertion = inside ? insertionFromGap(count, start, length, gap) : null;
  marker.hidden = insertion === null;
  marker.style.setProperty("--slot", gap);
  return insertion;
}

function cancelGesture() {
  const previous = gesture;
  gesture = null;
  marker.hidden = true;
  marquee.hidden = true;
  board.classList.remove("dragging");
  if (previous && board.hasPointerCapture(previous.id)) board.releasePointerCapture(previous.id);
}

board.addEventListener("pointerdown", (event) => {
  if (!event.isPrimary || event.button !== 0 || gesture || game.view?.status !== "PLAYING") return;
  if (event.target.closest(".gap")) return;
  const card = event.target.closest(".card");
  const selecting = event.target === band;
  if (!card && !selecting) {
    clearSelection();
    return;
  }

  const index = card ? Number(card.dataset.index) : null;
  gesture = {
    id: event.pointerId, x: event.clientX, y: event.clientY,
    view: game.view, selecting, block: selecting ? null
      : selected(index) ? selection : { start: index, length: 1 },
    dragging: false,
  };
});

window.addEventListener("pointermove", (event) => {
  if (gesture?.id !== event.pointerId) return;
  if (!gesture.dragging) {
    const dx = Math.abs(event.clientX - gesture.x);
    const dy = Math.abs(event.clientY - gesture.y);
    if ((gesture.selecting ? dx : dx + dy) < DRAG_THRESHOLD) return;
    gesture.dragging = true;
    board.setPointerCapture(event.pointerId);
    if (!gesture.selecting && gesture.block !== selection) clearSelection();
    board.classList.toggle("dragging", !gesture.selecting);
  }
  if (gesture.selecting) updateMarquee(event.clientX);
  else updateMarker(event);
});

window.addEventListener("pointerup", (event) => {
  if (gesture?.id !== event.pointerId) return;
  const { dragging, selecting, block, view } = gesture;
  let insertion = null;
  if (dragging && selecting) updateMarquee(event.clientX);
  if (dragging && !selecting) insertion = updateMarker(event);
  // The implicit release after pointerup keeps the subsequent click on the board.
  gesture = null;
  cancelGesture();
  if (insertion !== null) commit(view, block.start, block.length, insertion);
});

for (const name of ["pointercancel", "lostpointercapture"]) {
  window.addEventListener(name, (event) => {
    if (gesture?.id === event.pointerId && (name === "pointercancel" || event.target === board)) {
      cancelGesture();
    }
  });
}

document.addEventListener("click", (event) => {
  if (selection && !board.contains(event.target)) clearSelection();
});

board.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && selection) {
    const focusedGap = gaps.contains(document.activeElement);
    const first = cardButtons[selection.start];
    cancelGesture();
    clearSelection();
    if (focusedGap) first.focus();
  }
});

function newGame() {
  cancelGesture();
  error.hidden = true;
  try {
    render(game.newGame());
  } catch {
    error.hidden = false;
  }
}

restart.addEventListener("click", newGame);
newGame();
