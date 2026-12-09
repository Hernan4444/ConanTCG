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
const catalogFilters = document.querySelector("#catalog-filters");
const selectedColors = new Set();
const selectedTypes = new Set();
let cards = [];
let decks = {};
let selectedDeck = null;
let builtDeck = DeckBuilder.emptyDeck();
const storageKey = "conan-tcg-deck-builder";
const deckStatus = document.querySelector("#deck-status");
const deckText = document.querySelector("#deck-text");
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
  const names = Object.keys(decks).sort((a, b) => a.localeCompare(b, "es"));
  const placeholder = element("option", "", "Choose cards");
  placeholder.value = "";
  placeholder.disabled = true;
  placeholder.selected = true;
  filters.replaceChildren(placeholder);
  for (const [value, label] of [["all", "All cards"], ...names.map(deck => [`deck:${deck}`, deck])]) {
    const option = element("option", "", label);
    option.value = value;
    filters.append(option);
  }
  filters.disabled = false;
  for (const [container, values, selected] of [
    [document.querySelector("#color-filters"), cards.flatMap(CatalogFilters.colors), selectedColors],
    [document.querySelector("#type-filters"), cards.map(CatalogFilters.type), selectedTypes],
  ]) {
    container.replaceChildren();
    for (const value of [...new Set(values.filter(Boolean))].sort((a, b) => a.localeCompare(b, "en"))) {
      const button = element("button", "filter-button", value);
      button.type = "button";
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", () => {
        if (selected.has(value)) selected.delete(value);
        else selected.add(value);
        button.setAttribute("aria-pressed", String(selected.has(value)));
        renderCards();
      });
      container.append(button);
    }
  }
}

filters.addEventListener("change", () => {
  selectedDeck = filters.value === "all" ? "" : filters.value.slice(5);
  search.disabled = false;
  catalogFilters.hidden = selectedDeck !== "";
  renderCards();
});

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
  const tile = element("div", "card-tile-wrap");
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
  const deckCopies = deck => Object.prototype.hasOwnProperty.call(deck.cards, card.card_id)
    ? deck.cards[card.card_id] : 0;
  const copies = selectedDeck ? deckCopies(decks[selectedDeck]) : 0;
  if (copies) art.append(element("span", "card-copies", `x${copies}`));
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
  tile.append(button);
  const kind = DeckBuilder.cardKind(card);
  if (kind) {
    const controls = element("div", "card-controls");
    const decrease = element("button", "", "−");
    decrease.type = "button";
    decrease.setAttribute("aria-label", `Remove one ${card.card_id} from deck`);
    const quantity = element("span", "selected-count");
    const increase = element("button", "", "Add");
    increase.type = "button";
    increase.setAttribute("aria-label", `Add ${card.card_id} to deck`);
    const update = () => {
      const selected = kind === "card"
        ? (builtDeck.cards.find(entry => entry.id === card.card_id)?.quantity || 0)
        : Number(builtDeck[kind] === card.card_id);
      quantity.textContent = String(selected);
      decrease.disabled = selected === 0;
      increase.disabled = kind === "card" ? selected >= 3 : selected === 1;
    };
    decrease.addEventListener("click", () => {
      if (kind === "card") {
        const entry = builtDeck.cards.find(item => item.id === card.card_id);
        if (entry && --entry.quantity === 0) builtDeck.cards = builtDeck.cards.filter(item => item !== entry);
      } else {
        builtDeck[kind] = "";
      }
      updateDeck();
    });
    increase.addEventListener("click", () => {
      if (kind === "card") {
        const entry = builtDeck.cards.find(item => item.id === card.card_id);
        if (entry) {
          if (entry.quantity < 3) entry.quantity++;
        } else builtDeck.cards.push({ id: card.card_id, quantity: 1 });
      } else {
        builtDeck[kind] = card.card_id;
      }
      updateDeck();
    });
    controls.append(decrease, quantity, increase);
    tile.append(controls);
    tile.updateDeckControls = update;
    update();
  }
  return tile;
}

function renderDeck() {
  const findCard = id => cards.find(card => card.card_id === id);
  const cardName = id => {
    const card = findCard(id);
    return card ? card.name_en || card.name || card.card_id : id;
  };
  const specials = document.querySelector("#deck-specials");
  specials.replaceChildren();
  for (const [kind, label] of [["partner", "Partner"], ["case", "Case"]]) {
    const row = element("div", "deck-row");
    const id = builtDeck[kind];
    row.append(element("span", "", `${label}: ${id ? `${cardName(id)} (${id})` : "Not selected"}`));
    if (id) {
      const remove = element("button", "", "Remove");
      remove.type = "button";
      remove.setAttribute("aria-label", `Remove ${label.toLowerCase()} ${id}`);
      remove.addEventListener("click", () => {
        builtDeck[kind] = "";
        updateDeck();
      });
      row.append(remove);
    }
    specials.append(row);
  }
  const list = document.querySelector("#deck-list");
  list.replaceChildren();
  for (const entry of [...builtDeck.cards].sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0)) {
    const row = element("li", "deck-row");
    row.append(element("span", "", `${entry.quantity} × ${cardName(entry.id)} (${entry.id})`));
    const remove = element("button", "", "Remove");
    remove.type = "button";
    remove.setAttribute("aria-label", `Remove ${entry.id} from deck`);
    remove.addEventListener("click", () => {
      builtDeck.cards = builtDeck.cards.filter(item => item.id !== entry.id);
      updateDeck();
    });
    row.append(remove);
    list.append(row);
  }
  const total = builtDeck.cards.reduce((sum, entry) => sum + entry.quantity, 0);
  document.querySelector("#deck-total").textContent = `${total} / 40`;
  deckText.value = DeckBuilder.deckText(builtDeck);
  const validation = document.querySelector("#deck-validation");
  const warnings = DeckBuilder.validateDeck(builtDeck, cards);
  validation.replaceChildren();
  if (!warnings.length) validation.append(element("p", "deck-valid", "Deck is valid"));
  else {
    const list = element("ul", "deck-warnings");
    for (const warning of warnings) list.append(element("li", "", warning));
    validation.append(list);
  }
  for (const tile of grid.children) if (tile.updateDeckControls) tile.updateDeckControls();
}

function updateDeck() {
  renderDeck();
  try {
    localStorage.setItem(storageKey, JSON.stringify(builtDeck));
    deckStatus.textContent = "";
  } catch (error) {
    deckStatus.textContent = `Could not save deck in this browser: ${error.message}`;
  }
}

function loadSavedDeck() {
  try {
    const saved = localStorage.getItem(storageKey);
    if (saved !== null) builtDeck = DeckBuilder.parseDeck(saved);
  } catch (error) {
    deckStatus.textContent = `Could not load saved deck: ${error.message}`;
  }
  renderDeck();
}

document.querySelector("#copy-deck").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(deckText.value);
    deckStatus.textContent = "Deck copied.";
  } catch (error) {
    deckStatus.textContent = `Could not copy deck: ${error.message}. Select the text and copy it manually.`;
  }
});
document.querySelector("#download-deck").addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([deckText.value], { type: "text/plain;charset=utf-8" }));
  const link = element("a");
  link.href = url;
  link.download = "deck.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 0);
});
const clearConfirmation = document.querySelector("#clear-confirmation");
const toggleBuilder = document.querySelector("#toggle-builder");
const builder = document.querySelector("#builder");
toggleBuilder.addEventListener("click", () => {
  const open = builder.hidden;
  builder.hidden = !open;
  document.querySelector(".shell").classList.toggle("builder-open", open);
  toggleBuilder.setAttribute("aria-expanded", String(open));
  if (!open) clearConfirmation.hidden = true;
});
document.querySelector("#clear-deck").addEventListener("click", () => {
  clearConfirmation.hidden = false;
});
document.querySelector("#cancel-clear").addEventListener("click", () => {
  clearConfirmation.hidden = true;
});
document.querySelector("#confirm-clear").addEventListener("click", () => {
  builtDeck = DeckBuilder.emptyDeck();
  clearConfirmation.hidden = true;
  updateDeck();
});

function renderCards() {
  if (selectedDeck === null) {
    resultsTitle.textContent = "Select your cards";
    count.textContent = "";
    grid.replaceChildren();
    message.hidden = false;
    message.textContent = cards.length
      ? "Choose a deck or All cards to view the cards."
      : "There are no cards in the catalog yet.";
    return;
  }
  const query = search.value.trim().toLocaleLowerCase();
  const deck = selectedDeck ? decks[selectedDeck] : null;
  const visible = cards.filter(card => {
    if (deck && card.card_id !== deck.partner && card.card_id !== deck.case
        && !Object.prototype.hasOwnProperty.call(deck.cards, card.card_id)) return false;
    if (!deck && !CatalogFilters.matches(card, selectedColors, selectedTypes)) return false;
    return card.card_id.toLocaleLowerCase().includes(query);
  });
  resultsTitle.textContent = selectedDeck || "All cards";
  count.textContent = `${visible.length} ${visible.length === 1 ? "CARD" : "CARDS"}`;
  grid.replaceChildren(...visible.map(cardTile));
  message.hidden = visible.length > 0;
  if (!visible.length) message.textContent = cards.length
    ? "No cards found. Try another ID, deck or filters."
    : "There are no cards in the catalog yet.";
}

function validateCards(data) {
  const fields = ["card_id", "type", "type_en", "color", "color_en", "category",
    "category_en", "feature", "feature_en", "image_url", "source_url"];
  const optionalFields = ["name", "name_en", "local_image_url",
    ...abilityFields.slice(1).flatMap(field => [field, `${field}_en`])];
  if (!Array.isArray(data) || data.some(card => !card || typeof card !== "object"
      || fields.some(field => typeof card[field] !== "string")
      || optionalFields.some(field => field in card && typeof card[field] !== "string"))) {
    throw new Error("The cartas.json format is not valid.");
  }
  return data;
}

function validateDecks(data) {
  const id = value => typeof value === "string" && /^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(value);
  if (!data || typeof data !== "object" || Array.isArray(data)
      || Object.entries(data).some(([name, deck]) => !name || !deck || typeof deck !== "object"
        || !id(deck.partner) || !id(deck.case) || deck.partner === deck.case
        || !deck.cards || typeof deck.cards !== "object" || Array.isArray(deck.cards)
        || Object.entries(deck.cards).some(([cardId, copies]) => !id(cardId)
          || cardId === deck.partner || cardId === deck.case || !Number.isInteger(copies) || copies < 1 || copies > 3)
        || Object.values(deck.cards).reduce((sum, copies) => sum + copies, 0) !== 40)) {
    throw new Error("The decks.json format is not valid.");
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
    const responses = await Promise.all(["cartas.json", "decks.json"].map(async name => {
      const response = await fetch(name, { cache: "no-cache" });
      if (!response.ok) throw new Error(`${name}: HTTP ${response.status}`);
      return response.json();
    }));
    cards = validateCards(responses[0]);
    decks = validateDecks(responses[1]);
    loadSavedDeck();
    renderFilters();
    renderCards();
  } catch (error) {
    count.textContent = "ERROR";
    message.hidden = false;
    message.textContent = `Could not load catalog or decks (${error.message}). Make sure both JSON files are next to the page and open it from a web server.`;
  }
}

loadCards();
