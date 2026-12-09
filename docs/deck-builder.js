"use strict";

const DeckBuilder = (() => {
  function cardKind(card) {
    const japanese = new Map([["パートナー", "partner"], ["事件", "case"], ["キャラ", "card"], ["イベント", "card"]]);
    if (japanese.has(card.type)) return japanese.get(card.type);
    const english = (card.type_en || "").trim().toLowerCase();
    if (english === "partner") return "partner";
    if (english === "incident" || english === "case" || english === "incident/case") return "case";
    if (english === "character" || english === "event" || english === "events") return "card";
    return "";
  }

  function emptyDeck() {
    return { partner: "", case: "", cards: [] };
  }

  function deckText(deck) {
    const lines = [];
    if (deck.partner) lines.push(`partner: ${deck.partner}`);
    if (deck.case) lines.push(`case: ${deck.case}`);
    const sorted = [...deck.cards].sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    for (const card of sorted) lines.push(`${card.id} x${card.quantity}`);
    return lines.join("\n");
  }

  function validateDeck(deck, catalog) {
    const byId = new Map(catalog.map(card => [card.card_id, card]));
    const messages = [];
    const total = deck.cards.reduce((sum, card) => sum + card.quantity, 0);
    if (total !== 40) messages.push(`${total} / 40 cards`);
    if (!deck.partner) messages.push("No partner selected");
    else if (!byId.has(deck.partner) || cardKind(byId.get(deck.partner)) !== "partner") messages.push("Invalid partner selected");
    if (!deck.case) messages.push("No case selected");
    else if (!byId.has(deck.case) || cardKind(byId.get(deck.case)) !== "case") messages.push("Invalid case selected");
    if (deck.cards.some(card => !byId.has(card.id) || cardKind(byId.get(card.id)) !== "card")) {
      messages.push("Deck cards must be Characters or Events");
    }
    if (deck.cards.some(card => !Number.isInteger(card.quantity) || card.quantity < 1 || card.quantity > 3)) {
      messages.push("Each card must have 1 to 3 copies");
    }
    if (new Set(deck.cards.map(card => card.id)).size !== deck.cards.length) messages.push("Duplicate card IDs");
    return messages;
  }

  function parseDeck(value) {
    const deck = JSON.parse(value);
    if (!deck || typeof deck !== "object" || typeof deck.partner !== "string"
        || typeof deck.case !== "string" || !Array.isArray(deck.cards)
        || deck.cards.some(card => !card || typeof card.id !== "string" || !card.id
          || !Number.isInteger(card.quantity) || card.quantity < 1 || card.quantity > 3)
        || new Set(deck.cards.map(card => card.id)).size !== deck.cards.length) {
      throw new Error("Saved deck has an invalid format.");
    }
    return deck;
  }

  return { cardKind, emptyDeck, deckText, validateDeck, parseDeck };
})();

if (typeof module !== "undefined" && module.exports) module.exports = DeckBuilder;
