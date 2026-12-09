"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { cardKind, emptyDeck, deckText, validateDeck, parseDeck } = require("../docs/deck-builder.js");

const catalog = [
  { card_id: "P004", type: "パートナー", type_en: "Partner" },
  { card_id: "0132", type: "事件", type_en: "Incident" },
  ...Array.from({ length: 14 }, (_, i) => ({
    card_id: String(i + 1).padStart(4, "0"), type: i === 0 ? "イベント" : "キャラ", type_en: "",
  })),
];

test("generates sorted text with exact string IDs and optional special lines", () => {
  const deck = { partner: "P004", case: "0132", cards: [
    { id: "0120", quantity: 2 }, { id: "0047", quantity: 1 }, { id: "0119", quantity: 3 },
  ] };
  assert.equal(deckText(deck), "partner: P004\ncase: 0132\n0047 x1\n0119 x3\n0120 x2");
  assert.equal(deckText({ ...deck, partner: "", case: "" }), "0047 x1\n0119 x3\n0120 x2");
  assert.equal(deckText(emptyDeck()), "");
  assert.equal(deck.cards[0].id, "0120");
});

test("validates an exact 40-card deck and reports missing selections and totals", () => {
  const cards = catalog.slice(2).map((card, i) => ({ id: card.card_id, quantity: i === 13 ? 1 : 3 }));
  const deck = { partner: "P004", case: "0132", cards };
  assert.deepEqual(validateDeck(deck, catalog), []);
  assert.deepEqual(validateDeck(emptyDeck(), catalog), ["0 / 40 cards", "No partner selected", "No case selected"]);
  assert.deepEqual(validateDeck({ ...deck, case: "", cards: cards.slice(0, 13) }, catalog),
    ["39 / 40 cards", "No case selected"]);
  assert.ok(validateDeck({ ...deck, cards: [...cards, { id: "0001", quantity: 1 }] }, catalog).includes("41 / 40 cards"));
});

test("warns about copy limits, duplicate IDs and invalid card types", () => {
  const deck = { partner: "0132", case: "P004", cards: [
    { id: "0001", quantity: 4 }, { id: "0001", quantity: 0 }, { id: "P004", quantity: 1 },
  ] };
  assert.deepEqual(validateDeck(deck, catalog), [
    "5 / 40 cards", "Invalid partner selected", "Invalid case selected",
    "Deck cards must be Characters or Events", "Each card must have 1 to 3 copies", "Duplicate card IDs",
  ]);
  assert.throws(() => parseDeck(JSON.stringify(deck)), /invalid format/);
  assert.deepEqual(parseDeck(JSON.stringify(emptyDeck())), emptyDeck());
});

test("recognizes Japanese card types when translations are absent", () => {
  assert.equal(cardKind({ type: "事件", type_en: "" }), "case");
  assert.equal(cardKind({ type: "", type_en: "Events" }), "card");
  assert.equal(cardKind({ type: "", type_en: "Unknown" }), "");
});
