const $ = (id) => document.getElementById(id);

$("ask").onclick = () => {
  const q = $("q").value,
    a = answer(q);
  $("answer").textContent = a?.text || "证据不足，请补充关键词";
  $("link").hidden = !a;
  if (a) $("link").href = a.url;
  $("rank").textContent = search(q)
    .slice(0, 3)
    .map((d) => "RFC " + d.id + " · " + d.score.toFixed(2))
    .join("\n");
};
$("eval").onclick = () => {
  const b = benchmark();
  $("score").textContent =
    "首选命中 " +
    b.hits +
    "/" +
    b.total +
    " · 离题拒答 " +
    Number(b.abstain) +
    "/1";
};
$("ask").click();
