import test from "node:test";
import assert from "node:assert/strict";
import { STRINGS, language, text, validWindow } from "./dashboard-model.mjs";

test("both UI languages contain every non-empty key", () => {
  assert.deepEqual(Object.keys(STRINGS.de).sort(), Object.keys(STRINGS.en).sort());
  for (const strings of Object.values(STRINGS)) assert.ok(Object.values(strings).every(value => typeof value === "string" && value.length));
  assert.equal(language("de-DE"), "de");
  assert.equal(language("en-GB"), "en");
  assert.equal(text("en", "measurements"), "Measurements");
  assert.equal(text("de", "measurements"), "Messwerte");
  assert.equal(text("en", "start"), "Start time");
  assert.equal(text("de", "start"), "Startzeit");
});

test("window validation accepts overnight and rejects ambiguous or invalid inputs", () => {
  assert.ok(validWindow("18:00", "06:00", "60"));
  assert.ok(validWindow("08:00:00", "20:00:00", "1"));
  for (const args of [["08:00", "08:00:00", "50"], ["25:00", "12:00", "50"], ["08:00", "20:00", ""], ["08:00", "20:00", "0"], ["08:00", "20:00", "101"], ["08:00", "20:00", "5.5"]]) assert.equal(validWindow(...args), false);
});
