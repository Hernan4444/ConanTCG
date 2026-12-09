"use strict";

const CatalogFilters = (() => {
  const colorsByJapanese = new Map([
    ["赤", "Red"], ["青", "Blue"], ["白", "White"], ["緑", "Green"], ["黄", "Yellow"],
    ["黒", "Black"], ["紫", "Purple"], ["橙", "Orange"],
  ]);
  const typesByJapanese = new Map([
    ["パートナー", "Partner"], ["事件", "Case"], ["キャラ", "Character"], ["イベント", "Event"],
  ]);

  function colors(card) {
    const japanese = [...colorsByJapanese].filter(([key]) => card.color.includes(key)).map(([, name]) => name);
    if (japanese.length) return japanese;
    return (card.color_en || card.color).split(/\s*(?:[,、，/／・&＋+]|\s+and\s+|\s+)\s*/i)
      .map(value => value.trim()).filter(Boolean)
      .map(value => value.charAt(0).toUpperCase() + value.slice(1).toLowerCase());
  }

  function type(card) {
    if (typesByJapanese.has(card.type)) return typesByJapanese.get(card.type);
    const value = (card.type_en || card.type).trim();
    const aliases = new Map([
      ["partner", "Partner"], ["incident", "Case"], ["case", "Case"], ["incident/case", "Case"],
      ["character", "Character"], ["event", "Event"], ["events", "Event"],
    ]);
    return aliases.get(value.toLowerCase()) || value;
  }

  function matches(card, selectedColors, selectedTypes) {
    return (!selectedColors.size || colors(card).some(color => selectedColors.has(color)))
      && (!selectedTypes.size || selectedTypes.has(type(card)));
  }

  return { colors, type, matches };
})();

if (typeof module !== "undefined" && module.exports) module.exports = CatalogFilters;
