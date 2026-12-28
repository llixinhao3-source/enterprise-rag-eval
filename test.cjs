const assert = require("node:assert/strict");
const test = require("node:test");
const fs = require("node:fs");
const vm = require("node:vm");
const core = vm.createContext({});
vm.runInContext(fs.readFileSync(__dirname + "/core.js", "utf8"), core);
test("rank status codes", () =>
  assert.equal(core.answer("HTTP 404").id, "9110#15.5.5"));
test("abstain", () => assert.equal(core.answer("天气"), null));
test("fixture", () => assert.equal(core.benchmark().hits, 6));
