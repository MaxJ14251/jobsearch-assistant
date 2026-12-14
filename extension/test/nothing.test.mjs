// "Nothing filled" in the panel (plan competitor-gaps D5, 2026-12-13): on a
// page where no field is recognized, the panel says so with the count,
// instead of "Filled 0 fields". Fixture: test/forms/unrecognized.html.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const fill = require("../fill.js");

// The fixture's fields, as content.js's questions() reads them: each
// <label for> and the input, select or textarea it names.
function fixtureFields(file) {
  const html = readFileSync(new URL("./forms/" + file, import.meta.url), "utf8");
  const labels = new Map();
  for (const m of html.matchAll(/<label for="([^"]+)">([^<]*)<\/label>/g)) labels.set(m[1], m[2]);
  const out = [];
  for (const m of html.matchAll(/<(input|select|textarea)\b([^>]*)>/g)) {
    const attr = (k) => (m[2].match(new RegExp(`\\b${k}="([^"]*)"`)) || [])[1] || "";
    out.push({ id: attr("id"), name: attr("name"), label: labels.get(attr("id")) || "",
               type: m[1] === "input" ? attr("type") : m[1] });
  }
  return out;
}

test("the fixture form has fields and none is recognized", () => {
  const fields = fixtureFields("unrecognized.html");
  assert.equal(fields.length, 4);
  for (const f of fields) {
    assert.equal(fill.keyFor({ board: "greenhouse", ...f }), null, f.label);
  }
});

test("nothing recognized: the panel says nothing was filled, and how many it saw", () => {
  const fields = fixtureFields("unrecognized.html");
  const said = fill.fillSummary({ seen: fields.length, recognized: 0, filled: 0 });
  assert.equal(said.kind, "warn");
  assert.match(said.text, /^Nothing filled\b/);
  assert.match(said.text, /\b4 fields\b/);
  assert.match(said.text, /by hand/);
  assert.doesNotMatch(said.text, /Filled 0/);
});

test("no fields at all", () => {
  const said = fill.fillSummary({ seen: 0, recognized: 0, filled: 0 });
  assert.equal(said.kind, "warn");
  assert.match(said.text, /^Nothing filled\b/);
});

test("recognized but nothing to put in them", () => {
  const said = fill.fillSummary({ seen: 5, recognized: 2, filled: 0 });
  assert.equal(said.kind, "warn");
  assert.match(said.text, /^Nothing filled\b/);
  assert.match(said.text, /\b2 of the 5 fields\b/);
});

test("something filled reads as before", () => {
  assert.deepEqual(fill.fillSummary({ seen: 9, recognized: 6, filled: 1 }),
                   { kind: "good", text: "Filled 1 field. Check them, then press the page's Submit yourself." });
  assert.equal(fill.fillSummary({ seen: 9, recognized: 6, filled: 4 }).text,
               "Filled 4 fields. Check them, then press the page's Submit yourself.");
});

test("the words never say it submits or will submit", () => {
  for (const c of [{ seen: 0, recognized: 0, filled: 0 }, { seen: 4, recognized: 0, filled: 0 },
                   { seen: 5, recognized: 2, filled: 0 }]) {
    assert.doesNotMatch(fill.fillSummary(c).text, /submitted|will submit|submitting/i);
  }
});

test("one recognized field reads in the singular", () => {
  const said = fill.fillSummary({ seen: 3, recognized: 1, filled: 0 });
  assert.match(said.text, /\b1 of the 3 fields asks\b/);
  assert.doesNotMatch(said.text, /\bthem\b/);
});
