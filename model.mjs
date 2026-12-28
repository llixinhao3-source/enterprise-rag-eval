import fs from "node:fs";
import vm from "node:vm";
const core = vm.createContext({});
vm.runInContext(
  fs.readFileSync(new URL("./core.js", import.meta.url), "utf8"),
  core,
);
const q = process.argv[2];
if (!q) throw Error("Missing input");
const doc = core.answer(q);
if (!doc) throw Error("证据不足");
const response = await fetch("http://127.0.0.1:11434/api/generate", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    model: process.env.MODEL || "qwen2.5:3b",
    stream: false,
    prompt:
      "仅根据这段资料用中文简短回答问题。证据不足就说不知道。" + doc.text + q,
  }),
});
if (!response.ok) throw Error("Local inference failed " + response.status);
const reply = (await response.json()).response;
console.log(reply, doc.url);
