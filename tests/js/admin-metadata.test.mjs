import assert from "node:assert/strict";
import test from "node:test";
import { metadataNames, parseMetadata } from "../../src/who_sings_that/web/static/admin-metadata.js";

const codes = {
  sung_language: { eng: "English", deu: "German", zxx: "Instrumental", und: "Unknown", mul: "Multiple languages" },
  artist_country: { DE: "Germany", IE: "Ireland" },
};

test("metadata inputs accept names and codes, retaining the order of multiple languages", () => {
  const language = (text) => parseMetadata("sung_language", text, codes);
  const country = (text) => parseMetadata("artist_country", text, codes);
  assert.equal(language(" English, DEU "), "eng,deu");
  assert.equal(language("Unknown"), "und");
  assert.equal(language("instrumental"), "zxx");
  assert.equal(language("   "), null);
  assert.equal(country("ireland"), "IE");
  assert.equal(country("de"), "DE");
  assert.equal(country(""), null);
  for (const text of ["English, eng", "zxx,eng", "ger", "eng,", "und,eng"]) {
    assert.throws(() => language(text));
  }
  for (const text of ["ZZ", "USA", "DE,IE"]) assert.throws(() => country(text));
  assert.deepEqual(metadataNames({ sung_language: "deu,eng", artist_country: "IE" }, codes),
    { language_name: "German, English", country_name: "Ireland" });
});

test("release years are four-digit integers through the current year or blank", () => {
  const year = (text) => parseMetadata("release_year", text, codes);
  assert.equal(year(" 1981 "), 1981);
  assert.equal(year(""), null);
  for (const text of ["0", "19", "1999.5", "1e03", String(new Date().getFullYear() + 1)]) {
    assert.throws(() => year(text));
  }
});
