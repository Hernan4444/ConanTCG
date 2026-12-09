"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { colors, type, matches } = require("../docs/catalog-filters.js");

const card = (color, color_en, type, type_en) => ({ color, color_en, type, type_en });
const whiteCharacter = card("白", "White", "キャラ", "Character");
const redEvent = card("赤", "Red", "イベント", "Events");
const multiEvent = card("赤・白", "", "イベント", "");
const whitePartner = card("白", "White", "パートナー", "Partner");

test("extracts individual colors from multicolor cards, including untranslated ones", () => {
  assert.deepEqual(colors(multiEvent), ["Red", "White"]);
  assert.deepEqual(colors(card("赤白", "", "", "")), ["Red", "White"]);
  assert.deepEqual(colors(card("", "Blue and White", "", "")), ["Blue", "White"]);
  assert.deepEqual(colors(card("", "Red / Blue", "", "")), ["Red", "Blue"]);
  assert.deepEqual(colors(card("", "Red Blue", "", "")), ["Red", "Blue"]);
  assert.deepEqual(colors(card("", "", "", "")), []);
});

test("groups type aliases and works without translations", () => {
  assert.equal(type(card("", "", "事件", "")), "Case");
  assert.equal(type(card("", "", "", "Incident")), "Case");
  assert.equal(type(redEvent), "Event");
  assert.equal(type(card("", "", "", "Character")), "Character");
});

test("ORs selections within each group and ANDs colors with types", () => {
  const selectedColors = new Set(["White", "Blue"]);
  const selectedTypes = new Set(["Character", "Event"]);
  assert.equal(matches(whiteCharacter, selectedColors, selectedTypes), true);
  assert.equal(matches(multiEvent, selectedColors, selectedTypes), true);
  assert.equal(matches(redEvent, selectedColors, selectedTypes), false);
  assert.equal(matches(whitePartner, selectedColors, selectedTypes), false);
  assert.equal(matches(redEvent, new Set(["Red", "White"]), selectedTypes), true);
  assert.equal(matches(whitePartner, new Set(), new Set()), true);
  assert.equal(matches(whitePartner, new Set(["White"]), new Set()), true);
  assert.equal(matches(redEvent, new Set(), new Set(["Event"])), true);
});
