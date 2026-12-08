"use strict";

const grid = document.querySelector("#card-grid");
const search = document.querySelector("#search");
const filters = document.querySelector("#deck-filters");
const message = document.querySelector("#message");
const count = document.querySelector("#result-count");
const resultsTitle = document.querySelector("#results-title");
const dialog = document.querySelector("#card-dialog");
const detailImage = document.querySelector("#detail-image");
const detailImageEmpty = document.querySelector("#detail-image-empty");
let cards = [];
let selectedDeck = null;
const abilityFields = ["feature", "hirameki", "cut_in", "henso"];

function abilityText(card, translated) {
  const abilities = abilityFields.filter(field => card[field]);
  if (!abilities.length) return "No ability recorded.";
  return abilities.map(field => translated
    ? card[`${field}_en`] || "Translation not available. Check the original text."
    : card[field]).join("\n\n");
}

function safeUrl(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : "";
  } catch {
    return "";
  }
}

function safeLocalUrl(value) {
  if (!value) return "";
  try {
    const url = new URL(value, document.baseURI);
    return url.origin === location.origin && (url.protocol === "https:" || url.protocol === "http:") ? url.href : "";
  } catch {
    return "";
  }
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function showImage(image, placeholder, card, label) {
  const local = safeLocalUrl(card.local_image_url);
  const original = safeUrl(card.image_url);
  const initial = local || original;
  image.hidden = !initial;
  placeholder.hidden = Boolean(initial);
  image.alt = label;
  image.onerror = () => {
    if (original && image.src !== original) {
      image.src = original;
      return;
    }
    image.hidden = true;
    placeholder.hidden = false;
  };
  if (initial) image.src = initial;
  else image.removeAttribute("src");
}

function renderFilters() {
  const decks = [...new Set(cards.flatMap(card => card.mazos))].sort((a, b) => a.localeCompare(b, "es"));
  filters.replaceChildren();
  for (const [value, label] of [["", "Loose cards"], ...decks.map(deck => [deck, deck])]) {
    const button = element("button", "deck-button", label);
    button.type = "button";
    button.dataset.deck = value;
    button.setAttribute("aria-pressed", String(selectedDeck === value));
    button.addEventListener("click", () => {
      selectedDeck = value;
      search.disabled = false;
      for (const filter of filters.querySelectorAll("button")) {
        filter.setAttribute("aria-pressed", String(filter.dataset.deck === selectedDeck));
      }
      renderCards();
    });
    filters.append(button);
  }
}

function openCard(card) {
  document.querySelector("#dialog-title").textContent = card.name_en || card.name || card.card_id;
  showImage(detailImage, detailImageEmpty, card, `Card ${card.card_id}`);
  const meta = document.querySelector("#detail-meta");
  meta.replaceChildren();
  for (const value of [card.card_id, card.type_en || card.type, card.color_en || card.color, card.category_en || card.category]) {
    if (value) meta.append(element("span", "meta-pill", value));
  }
  document.querySelector("#detail-ability").textContent = abilityText(card, true);
  document.querySelector("#detail-original").textContent = abilityText(card, false);
  document.querySelector(".original-block").open = false;
  const source = document.querySelector("#detail-source");
  const sourceUrl = safeUrl(card.source_url);
  source.hidden = !sourceUrl;
  if (sourceUrl) source.href = sourceUrl;
  else source.removeAttribute("href");
  dialog.showModal();
}

function cardTile(card) {
  const button = element("button", "card-tile");
  button.type = "button";
  button.setAttribute("aria-label", `View card ${card.card_id}${card.type_en ? `, ${card.type_en}` : ""}`);
  const art = element("div", "card-art");
  const image = element("img");
  image.loading = "lazy";
  image.referrerPolicy = "no-referrer";
  const placeholder = element("span", "image-empty", "Image not available");
  showImage(image, placeholder, card, "");
  art.append(image, placeholder, element("span", "card-index", card.card_id), element("span", "card-arrow", "↗"));
  const info = element("div", "card-info");
  const top = element("div", "card-info-top");
  top.append(element("span", "card-id", card.card_id), element("span", "type-badge", card.type_en || card.type || "CARD"));
  const name = element("p", "card-name", card.name_en || card.name || card.card_id);
  const summary = element("p", "card-description", abilityText(card, true));
  const bottom = element("div", "card-bottom");
  bottom.append(element("span", "", card.color_en || card.color || "NO COLOR"), element("span", "", "VIEW CARD ↗"));
  info.append(top, name, summary, bottom);
  button.append(art, info);
  button.addEventListener("click", () => openCard(card));
  return button;
}

function renderCards() {
  if (selectedDeck === null) {
    resultsTitle.textContent = "Select your cards";
    count.textContent = "";
    grid.replaceChildren();
    message.hidden = false;
    message.textContent = cards.length
      ? "Choose a deck or Loose cards to view the cards."
      : "There are no cards in the catalog yet.";
    return;
  }
  const query = search.value.trim().toLocaleLowerCase();
  const visible = cards.filter(card => {
    if (selectedDeck && !card.mazos.includes(selectedDeck)) return false;
    return card.card_id.toLocaleLowerCase().includes(query);
  });
  resultsTitle.textContent = selectedDeck || "Loose cards";
  count.textContent = `${visible.length} ${visible.length === 1 ? "CARD" : "CARDS"}`;
  grid.replaceChildren(...visible.map(cardTile));
  message.hidden = visible.length > 0;
  if (!visible.length) message.textContent = cards.length
    ? "No cards found. Try another ID or deck."
    : "There are no cards in the catalog yet.";
}

function validateCards(data) {
  const fields = ["card_id", "type", "type_en", "color", "color_en", "category",
    "category_en", "feature", "feature_en", "image_url", "source_url"];
  const optionalFields = ["name", "name_en", "local_image_url",
    ...abilityFields.slice(1).flatMap(field => [field, `${field}_en`])];
  if (!Array.isArray(data) || data.some(card => !card || typeof card !== "object"
      || fields.some(field => typeof card[field] !== "string")
      || optionalFields.some(field => field in card && typeof card[field] !== "string")
      || !Array.isArray(card.mazos) || card.mazos.some(deck => typeof deck !== "string"))) {
    throw new Error("The cartas.json format is not valid.");
  }
  return data;
}

search.addEventListener("input", renderCards);
document.querySelector("#close-dialog").addEventListener("click", () => dialog.close());
dialog.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    event.preventDefault();
    dialog.close();
  }
});
dialog.addEventListener("click", event => {
  if (event.target === dialog) dialog.close();
});

async function loadCards() {
  try {
    const response = await fetch("cartas.json", { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    cards = validateCards(await response.json());
    renderFilters();
    renderCards();
  } catch (error) {
    count.textContent = "ERROR";
    message.hidden = false;
    message.textContent = `Could not load cartas.json (${error.message}). Make sure the file is next to the page and open it from a web server.`;
  }
}

loadCards();
