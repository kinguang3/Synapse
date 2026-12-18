# 限制与边界

## 检索

- `keyword` 是 FTS5 词法检索 + 可选图扩展；`hybrid` 在此基础上叠加向量召回；`semantic` 仅使用向量召回，不做图扩展。
- 向量检索依赖 OpenAI 兼容 embedding 服务，默认关闭；使用外部服务时会把节点文本与查询发送给该服务。
- 向量保存在 SQLite `node_embeddings` 表，查询时在 Python 中计算余弦相似度，不依赖向量数据库；大项目全量语义检索会线性扫描该项目的向量。
- embedding 服务不可用或项目尚未构建向量时，`semantic` 会降级为词法检索并返回 `degraded=["semantic_unavailable"]`；`hybrid` 仍返回词法 + 图结果并附带该降级标记。
- 中文使用 unigram/bigram FTS，不等同于语言级分词。

## 解析

- Python 使用 tree-sitter AST；Markdown 使用结构化解析。
- 其他文本后缀（`json`、`jsonc`、`toml`、`yaml`、`yml`、`txt`、`cfg`、`ini`、`conf`、`csv`、`xml`）生成文件级节点，不解析内部符号。
- 二进制、超大文件和被忽略文件不会纳入。
- 符号引用解析是本地启发式，不保证跨动态语言结构完全正确。

## 增量索引

- 默认快速路径依赖 `mtime_ns + size_bytes + parser_version`。
- 如果内容变化但 mtime 和 size 都恰好不变，默认不会重新解析。
- 需要严格内容校验时设置 `indexing.verify_content_hashes = true`，代价是每次扫描读取全部文件。
- `--full` 可以强制重新解析所有文件。

## 并发

- 同一项目同一时间只允许一个索引进程。
- 不同项目可以并发索引，但共享 SQLite 写锁。
- 没有后台守护进程、文件监听或自动重建。
- 锁是进程级文件锁；不适用于网络文件系统上的强一致协调。

## 崩溃恢复

- 恢复只处理同一项目的遗留 `running` 状态。
- 恢复策略是标记中断、取消未完成任务，然后由下一次扫描重建，而不是断点续传。
- 如果进程在解析线程中被强制终止，已提交的事务保留，未提交事务由 SQLite 回滚。
- 崩溃恢复不能修复数据库文件损坏；使用 `synapse doctor` 检查完整性。

## 上下文

- `max_tokens` 使用字符数近似估算，不是目标模型的精确 tokenizer。
- 为保证项目与统计信息，预算极小时仍可能超过限制。
- `truncated=true` 表示可选列表曾被裁剪。
- `query` 使用现有词法/图检索选择模块；纯中文且不含代码标识符的问题可能退回项目概览。
- query 模式在 700/300 等较小预算下会优先裁剪 `recent_changes`、`tech_stack`、`decisions`；需要这些字段时应提高 `max_tokens`。
- 上下文模块按路径去重，每个路径只保留一个代表节点，因此不会列出同一文件内的所有类。

## 路径

- 项目根路径注册后会被解析为绝对路径。
- Windows 上仅大小写不同的路径在应用层视为同一项目。
- SQLite 的唯一索引本身仍是大小写敏感；并发注册极端情况下仍可能依赖应用层检查。

## MCP

- 仅提供本地 stdio 传输，不监听 HTTP 端口，也没有内置鉴权；能启动该进程的本地用户即可调用其工具。
- 所有项目级工具必须传已注册项目；不支持跨项目或全局搜索。
- 节点工具会校验节点属于指定项目；`path_prefix` 只接受项目内相对路径。
- 暴露 `keyword` / `hybrid` / `semantic`；`semantic` 依赖已配置且已构建向量的 embedding 后端，失败时按检索服务的降级规则返回结果。
- `synapse_remember` 会写入本地 SQLite；调用方需要自行决定何时写入记忆。
- `synapse_recall` 只返回 `summary`、`snippet` 等检索字段；完整正文和 tags 需要通过 `synapse_memory_get` 按 `node_id` 读取。`summary` 在写入时截取前 300 字符。
- `synapse_memory_get` 只读取 `memory`/`note` 节点，并强制校验节点属于指定项目。
- `synapse_context` 在较小 `max_tokens` 下可能优先返回 Repository 层，`decisions`、`recent_changes` 可能为空。
- 图模型主要覆盖 `CALLS`、`IMPORTS`、`CONTAINS` 等关系；构造函数参数注入不会自动成为图边，需要结合源码核对。
- Core 调用在单个 worker 线程上串行执行；一个 MCP 进程内的并发请求不会并行访问数据库。
- 进程退出时关闭 `Application`；外部 Client 负责重启崩溃或退出的 Server。
- 已在真实 VS Code 兼容编辑器中通过对话界面验证 9 个 MCP 工具的发现和 A-F 调用；Phase 2.2.1 的 `synapse_memory_get` 和 Phase 2.2.2 的 query-aware context 已纳入验证。

## GUI

- 仅监听 `127.0.0.1`；请求需要本地 Bearer Token，并校验 Host/Origin。
- Graph 页面的目录与项目根是视图层分组（`synthetic:true`，虚线边），Core 没有 directory/project 节点；不会写入数据库，也不具备跨视图共享的目录关系。
- Graph 初始只加载一层（`LIMIT` 40-200），其余按节点展开；不提供全图加载。`graph/structure` 在 SQL 中按前缀聚合目录与文件，并返回完整计数与截断标志；每次展开仍会扫描该前缀下的节点行，尚无游标分页。
- Symbols 视图从目录/文件层级进入，展开文件时才加载 class/function/method，不再在首屏加载 salience Top-N 文件。
- Memory 视图通常没有关系边：写入记忆时不会建立节点关系，详情会显示“该节点暂未解析出关系”。
- 文件节点在 Core 中没有正文，详情只能显示路径、行号与关系。
- 当前是以查看为主的工作台：可触发一次索引，但不能编辑或删除记忆。
- 记忆列表 API 支持 `memory_type`、`q`、`limit` / `offset`，`total` 为过滤后的准确数量；GUI Memory 页默认每页 20 条并提供上一页/下一页。其他接口没有完整分页。
- 不支持全图加载、实时推送或后台索引队列；索引请求在 Core worker 中同步执行，重复请求会因项目锁返回 `423`。
- 前端是无构建静态 SPA，由 FastAPI 托管，不依赖 Node 构建链。
- 界面文案的翻译以"渲染后文本精确匹配"为主；Graph 页的占位符、详情文案和动态提示已改为稳定 key。节点类型、关系类型、记忆类型、ID、路径等数据值保持原样。英文模式下仍有个别中文说明文案（如命令示例与部分提示），它们属于产品文案而非结构标签。

## 平台

- 当前主要开发和验证环境是 Windows + Python 3.12。
- 声明支持 Python 3.11+，但其他平台需要单独运行测试。
- 未提供 IDE 插件；Web UI 为可选的本地 GUI（`gui` extra）。
