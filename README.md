![Retrieval Lab](cover.svg)

# 文档问答与评测 · Retrieval Lab

检索公开规范的中文摘要，查看命中段落、原始出处和拒答结果。

**[下载演示包](https://github.com/llixinhao3-source/enterprise-rag-eval/archive/refs/heads/main.zip)**　·　[核心实现](core.js)　·　[测试用例](test.cjs)　·　[作品集](https://github.com/llixinhao3-source)

解压后用桌面 Chrome 打开 `index.html`。核心流程无需安装依赖或配置密钥。使用模拟或公开材料。

## 从结果追到原文

输入 `HTTP 404`，再试 `咖啡产地`。语料是 [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html) 和 [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) 的六段自写中文摘要，逐条链接到章节。

中文双字切分与英文词项 → BM25 → 分数和领先幅度过滤 → 抽取式回答。默认离线，可选本地生成见下文。六个已知问题和一个离题问题用于回归，不推断真实用户准确率。短查询可能误匹配。

## 复现与测试

```sh
git clone https://github.com/llixinhao3-source/enterprise-rag-eval.git
cd enterprise-rag-eval
node --test test.cjs
```

Node.js 22+ · Tests exercise the domain logic. Open `index.html` locally for the interactive demo. Browser APIs require separate device checks.

`core.js` 实现业务规则，`app.js` 负责页面交互。公开原型由 AI 辅助开发，功能范围以本仓库为准。

## 可选本地模型 · Ollama

本机已有 Ollama 和相应模型时运行 `MODEL=qwen2.5:3b node model.mjs "HTTP 404"`。输入仅发往本机默认端口。网页演示与命令行独立。模型输出需人工复核，自动测试不评估模型质量。

先检索，只有达到阈值才请求模型。答案后附原文地址。
