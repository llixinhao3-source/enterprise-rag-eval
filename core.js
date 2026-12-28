const docs = [
  ["8259", "3", "JSON 值可以是对象、数组、数字、字符串、true、false 或 null。"],
  ["8259", "4", "JSON 对象的成员名称应当唯一。"],
  ["8259", "5", "JSON 数组的元素不必属于相同类型。"],
  ["9110", "9.3.1", "HTTP GET 请求传输目标资源当前选定的表示。"],
  [
    "9110",
    "15.5.5",
    "HTTP 404 表示未找到目标资源的当前表示，或服务器不愿透露它是否存在。",
  ],
  ["9110", "15.3.5", "HTTP 204 表示请求已成功处理，没有附加响应内容。"],
].map(([r, s, text]) => ({
  id: r + "#" + s,
  url: "https://www.rfc-editor.org/rfc/rfc" + r + ".html#section-" + s,
  text,
}));
function tokens(s) {
  return (s.toLowerCase().match(/[a-z0-9]+|[\u4e00-\u9fff]+/g) || []).flatMap(
    (w) =>
      /^[a-z0-9]/.test(w)
        ? [w]
        : Array.from(w.slice(1), (_, i) => w.slice(i, i + 2)),
  );
}
function search(q, corpus = docs) {
  const query = [...new Set(tokens(q))],
    rows = corpus.map((d) => tokens(d.text)),
    n = rows.length;
  const avg = rows.reduce((s, r) => s + r.length, 0) / n || 1;
  return corpus
    .map((d, i) => {
      let score = 0;
      for (const t of query) {
        const df = rows.filter((row) => row.includes(t)).length,
          tf = rows[i].filter((x) => x === t).length;
        score +=
          (Math.log(1 + (n - df + 0.5) / (df + 0.5)) * tf * 2.2) /
          (tf + 1.2 * (0.25 + (0.75 * rows[i].length) / avg));
      }
      return { ...d, score };
    })
    .filter((d) => d.score > 0)
    .sort((a, b) => b.score - a.score);
}
function answer(q) {
  const [top, next] = search(q);
  return top && top.score >= 1 && (!next || top.score - next.score > 0.2)
    ? top
    : null;
}
function benchmark() {
  const cases = [
    ["json 对象名称", "8259#4"],
    ["数组元素", "8259#5"],
    ["GET", "9110#9.3.1"],
    ["404", "9110#15.5.5"],
    ["204", "9110#15.3.5"],
    ["json 字符串", "8259#3"],
  ];
  return {
    hits: cases.filter(([q, id]) => answer(q)?.id === id).length,
    total: cases.length,
    abstain: !answer("咖啡产地"),
  };
}
