![Retrieval Lab](cover.svg)

# 通用文档检索与评测 · Hybrid RAG

[引擎](rag.py) · [公开语料](docs.json) · [评测问题](cases.json) · [逐题结果](results.json)

Python 3.12，SQLite 需支持 FTS5 及加载扩展。用独立环境安装 sqlite-vec。命令行与下方网页演示独立。

```sh
python -m pip install -r requirements.txt
python rag.py build
python rag.py ask "HTTP 404"
python rag.py eval
python -m unittest
# 可选，本地 Ollama 已准备生成模型
python rag.py ask "HTTP 404" --generate qwen2.5:3b
```

### 换知识库

照 docs.json 准备 JSON 数组，每段包含唯一字符串 id、正文 text 和出处 url。运行 `python rag.py build my.json --db my.db` 重建指定库，后续 ask 和 eval 带同样的 --db。评测文件为 [问题, 相关段落 ID] 数组，拒答目标用 null，至少包含一条正例。用 `python rag.py eval questions.json --db my.db` 评测。

中文双字和英文词项走 FTS5 BM25，另一支默认把字词频次散列到 2048 维，存入 sqlite-vec 做余弦近邻。可用 build --embed 模型名切换本机 Ollama 向量服务，需要支持 /api/embed，换模型要重建。两路各取 20 条，用 RRF(k=60) 融合，再按词项覆盖、余弦和短语匹配重排。首条得分低于 0.32 拒答，分数未经概率校准。

### 六段语料能说明什么？

| 检索阶段 | Hit@1 | Recall@3 | MRR |
| --- | ---: | ---: | ---: |
| BM25 | 0.90 | 0.90 | 0.90 |
| 字词向量 | 1.00 | 1.00 | 1.00 |
| 融合 | 1.00 | 1.00 | 1.00 |
| 重排 | 1.00 | 1.00 | 1.00 |

本机离线回归，10 个单标签正例，排名指标在阈值前计算。阈值后正确返回 8/10，4/4 负例拒答。“找不到网页”和“数组可以混用不同类型吗”误拒。没有观察到重排额外收益。评测覆盖检索与拒答，未评估生成文本忠实度。默认向量只反映字词相似度。

---

## 原版网页演示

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
