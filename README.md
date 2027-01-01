![Retrieval Lab](cover.svg)

# 有证据再回答 · Semantic RAG

## V18 · 同样答对 15 道开发题，换一组问题呢？

模型判断原文能否支持待核说法，输出支持、矛盾或无法推出。两种方案在 18 条开发题上同分，在另外 12 条手写留出题上表现不同。

| 方案 | 开发题 | 留出题 |
| --- | ---: | ---: |
| [冻结 BGE，384 条训练样本](nli-baseline.json) | 10/18 | 未运行 |
| [冻结 BGE，975 条训练样本](nli-results.json) | 15/18 | 4/12 |
| [mDeBERTa 多语种推理，量化 ONNX](multilingual-results.json) | 15/18 | 11/12 |

mDeBERTa 仍将「报销差旅费须提交车票」误判为能推出「报销餐费须提交发票」。开发题中还漏掉了主管和普通员工的权限差异。不能让分数代替授权、原文核对或审批。留出题由项目作者编写，训练前已[固定内容](holdout-nli.sha256)，没有使用外部业务数据。样本量不足以推断生产准确率。

[轻量训练](procedure_nli.py)将两句话共同编码，拼接首位向量、分段均值及差值，用合成样本训练两层分类头。扩展训练加入禁止、条件和时间变化，训练规则在[业务配置](business/nli.json)。softmax 分数未经校准。开发数据和留出数据均公开，后续调整需另备新验收集。

按下文准备 BGE 和 semantic-requirements.txt。多语种方案只读本地文件，按 SHA-256 检查量化权重和分词器。两种方案可独立运行，使用 Python 3.12。

```bash
BGE_DIR=/path/to/bge python procedure_nli.py --baseline
BGE_DIR=/path/to/bge python procedure_nli.py
python -m pip install -r requirements-nli.txt
hf download MoritzLaurer/mDeBERTa-v3-base-mnli-xnli --revision 8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c --include tokenizer.json onnx/model_quantized.onnx --local-dir /tmp/nli
python multilingual_nli.py /tmp/nli
python multilingual_nli.py /tmp/nli 交接前必须清洁器具 交接前不用清洁器具
```

普通 CI 复核留出题、分组与统计，不下载模型。原始输出来自本地 CPU 实验。

## V17 · 每一句文案都能查回原文吗？

[逐句核验](project_evidence.py)用服务端提供的有效资料重新核对项目、部门、来源、全文和摘要，再检查每句是否逐字来自指定段落。返回行号、资料 ID、段落下标和摘要。完整覆盖只能证明引用忠实，原始资料是否权威仍由业务负责人判断。

[操作规则](business/procedure.json)将同义动作、对象和否定词分开配置。调用 audit 时显式传入 policy 才启用冲突检查。对象省略时提示人工核对，不同已知对象分开处理。不能可靠理解条件、复杂否定或任意自然语言。12 组开发样例中识别 6 组矛盾，另外 6 组未报警。运行 `python -m unittest test_project_evidence` 复核[样例](business/claim_pairs.tsv)。

## V5 · 企业短片项目联调

[项目检索适配器](project_search.py) 从标准输入接收可信服务提供的 space、project、query、documents。先按空间、项目和 active 建库，再对有词项命中的候选做双路融合，返回最多五条原句、来源及 SHA-256。默认离线字词向量，传入 model 为 bge-zh 时需按下文配置。认证和最终证据检查由调用方执行。

在[企业 Agent](https://github.com/llixinhao3-source/enterprise-ai-agent) 中按联调指南运行完整流程。接口为本地 JSON 进程协议，没有开放网络端口。

## V4 · 业务人员查到条款后，能回到原文吗？

例题「外包设计没签合同版权属于谁」。[业务词表与角色配置](business/access.json)把口语补充为法律术语。检索返回最多五条原文、条号、官方链接和文本 SHA-256，方便复核。仅提供候选证据，不给法律意见。需在上层完成身份认证，以可信角色创建 Library。限定资料集后才建立独立内存索引。公开法律用来模拟分组权限，两份原文均可公开读取。这里没有接入企业账号系统。

[个人信息保护法](https://www.cac.gov.cn/2021-08/20/c_1631050028355286.htm)和[著作权法](https://www.gov.cn/guoqing/2021-10/29/content_5647633.htm)共 141 条。按网页快照收录，未做法规时效跟踪。使用相同的 [24 道开发题](business/law-cases.json)，每题指定一个目标条款。

| 检索 | 第一条命中 | 前五条命中 |
|---|---:|---:|
| BM25 | 17 | 22 |
| BGE 中文向量 | 16 | 23 |
| 双路 RRF 融合 | 20 | 23 |
| 词表扩展后双路融合 | 22 | 24 |

[真实 BGE 逐题排名](articles-bge-zh.json) · [离线字词对照](articles-offline.json)。词表针对这组业务用语编写，未验证陌生问法、拒答率或真实部门授权。下方英文基准与本轮不共用题目。

```sh
pip install -r requirements.txt
python citations.py --query '外包设计没签合同版权属于谁'
python -m unittest test_citations
pip install -r semantic-requirements.txt
hf download BAAI/bge-small-zh-v1.5 --include '*.json' vocab.txt model.safetensors --local-dir /tmp/bge
BGE_DIR=/tmp/bge python citations.py --bge
```

更新快照时把两份官方 HTML 按 URL 原文件名保存在同一目录，再执行 `python law_snapshot.py 目录`。发布前核对条号与版本并重跑两种评测。

## V3 · 加上重排，第一条证据更准了吗？

从 [BEIR SciFact](https://github.com/beir-cellar/beir) 的 5,183 篇英文文献中检索。按数字 ID 升序取测试集前 100 条有正标注的查询。SQLite FTS5 Porter BM25 召回前五条，再用 [MS MARCO MiniLM](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2) 联合编码查询和候选，按单个 logit 排序，最长 256 tokens。

| 排序 | 首条命中 | 前五命中 | MRR@5 |
|---|---:|---:|---:|
| BM25 | 61/100 | 83/100 | 0.70417 |
| Cross-Encoder | 61/100 | 83/100 | 0.69950 |

[逐题排名与模型摘要](benchmark-results.json)显示，重排救回 8 题，同时让 8 题掉出首位。另有 17 题的前五条都缺少标注证据，同集合重排无法补回。保留原有中文制度默认策略，优先排查召回遗漏。这个子集只评检索，无法推断中文拒答表现或生成答案正确率。

复现需 Python 3.12 和支持 FTS5 的 SQLite。模型、文献与问题原文留在本地。常规 CI 只复算排名指标。

```sh
pip install -r semantic-requirements.txt
curl -fL https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip -o /tmp/scifact.zip
hf download cross-encoder/ms-marco-MiniLM-L-6-v2 --revision 233902d25c440f23af6f7d6e94d2946bac0bee0a --include '*.json' vocab.txt model.safetensors --local-dir /tmp/minilm
python benchmark.py /tmp/scifact.zip /tmp/minilm
```

## V2 · 找到相关制度，还能回答这个问题吗？

员工问「培训申请费用上限多少」，检索返回「培训申请提交给技术教练」。原 BGE 排序通过相似度阈值，但该段没有金额。新的[证据核验入口](evidence_gate.py)在部门和生效日过滤、BM25 与向量融合、重排后，要求主题与目标字段出现在同一句中，检查数值、单位和冲突。通过时只返回原句与出处，拒答时给出原因码。

| 合成开发集 | 模型 | 正例命中，前 → 后 | 负例拒答，前 → 后 |
| --- | --- | ---: | ---: |
| 原 8 题 | 离线字词 | 5/5 → 5/5 | 3/3 → 3/3 |
| 原 8 题 | BGE | 5/5 → 5/5 | 2/3 → 3/3 |
| 新增 16 题 | 离线字词 | 6/6 → 6/6 | 4/10 → 10/10 |
| 新增 16 题 | BGE | 6/6 → 6/6 | 6/10 → 10/10 |

[核验规则](business/evidence.json) · [新增案例](business/evidence-cases.json) · [逐题结果与证据](evidence-results.json)

```sh
python -m pip install -r requirements.txt
python evidence_gate.py --ask sales 2026-04-01 '培训费报销上限是多少'
python evidence_gate.py --ask it 2026-01-01 '培训申请费用上限多少'
python -m unittest
# 按下方说明安装语义依赖并设置 BGE_DIR 后复现两组模型
python evidence_gate.py --bge
```

前后使用同一批候选与原有阈值。新规则先剔除无证据候选，然后在合格候选中检查分差。规则仅覆盖配置中的金额、时限、接收人和渠道，未识别的主题或字段保守拒答。冲突检查限召回候选，不保证识别所有否定、例外或复合请求。正例评测核对出处 ID，另有单元测试检查摘录范围。题集与规则同时开发，不能推断未见业务准确率。

这是独立的 Python 入口，保留原网页基线。演示通过参数模拟部门，部署时应从可信身份解析部门。每次查询重建小型内存索引，未做生产规模性能验证。


## 同一个问题，部门和日期会改变正确答案吗？

「培训申请提交给谁」在人事部由部门主管改为学习中心，技术部仍由技术教练接收。[模拟制度和问题](business/policies.json) 与 [评测代码](scoped.py) 分开维护。对比全量索引和先按部门、生效日筛选再建索引，保持原拒答策略不变。生效日含当天，失效日不含当天。

| 8 个模拟问题，含 3 个应拒答问题 | 全量检索答对 | 限定范围后答对 |
| --- | ---: | ---: |
| 离线字词 | 4/8 | 8/8 |
| BGE | 3/8 | 7/8 |

限定范围后，BGE 对「培训申请费用上限多少」仍然返回了只有流程信息的资料。相似度不能保证证据完整。这里统计选对出处或正确拒答的次数，题集很小，不能据此比较模型的普遍优劣。部门由测试程序提供，生产环境还需独立鉴权。

按下方说明准备好 BGE 后运行 `python scoped.py`，查看[逐题对照](scoped-results.json)。这组独立实验不改变默认问答接口。

## 公开技术文档回归测试

用户问 HTTP 500，库中只有 404 和 204。即使语义接近，也不应引用错误编号。检索和 [业务验收策略](business/acceptance.json) 分开维护。每组结果均保留错误样例。

| 方案 | 正例正确返回 | 负例正确拒答 |
|---|---:|---:|
| [字词向量基线](results.json) | 8/10 | 4/4 |
| [真实 BGE，旧阈值](semantic-raw.json) | 9/10 | 2/4 |
| [BGE 加编号与分差检查](semantic-results.json) | 9/10 | 4/4 |
| [新题复测](holdout-results.json) | 5/6 | 4/4 |

第一组题用于调试。新题与原题共享六段语料，仅作回归。“找不到网页”和“数组的每项必须一样吗”仍被误拒。评测对象是证据选择和拒答，不代表生成答案准确率。

### 复现本地语义检索

准备 [BAAI/bge-small-zh-v1.5](https://modelscope.cn/models/BAAI/bge-small-zh-v1.5) 的本地 safetensors、配置和分词文件。仅加载本地文件。Python 3.12 需支持 SQLite 扩展。

```sh
python -m pip install -r semantic-requirements.txt
export BGE_DIR=/path/to/bge-small-zh-v1.5
python rag.py build --embed bge-zh --db semantic.db
python rag.py ask "HTTP 500" --db semantic.db
python rag.py eval --db semantic.db
python rag.py eval business/holdout.json --db semantic.db
```

[编码器](semantic.py) 给查询加中文检索指令，使用归一化 CLS 向量，最长 512 tokens。候选按原混合流程重排，BGE 额外要求首两名分差至少 0.05，问题里的数字必须出现在证据中。更换业务时用独立数据校准并复测，避免把价格或年份误当编号。下方为原始基线。

## 通用文档检索与评测 · Hybrid RAG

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
