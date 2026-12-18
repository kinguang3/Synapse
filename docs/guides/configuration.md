# 配置

配置使用 Pydantic Settings，来源优先级从高到低为：

1. 显式传入的 `Settings(...)`
2. 环境变量
3. TOML 配置文件
4. 默认值

## 默认位置

```text
Windows: %LOCALAPPDATA%\Synapse\Synapse\config.toml
Windows: %LOCALAPPDATA%\Synapse\Synapse\synapse.db
Linux:   ~/.local/share/Synapse/config.toml
macOS:   ~/Library/Application Support/Synapse/config.toml
```

实际路径以 `synapse config show --json` 为准。

## 环境变量

```powershell
$env:SYNAPSE_HOME = "C:\path\to\synapse-data"
$env:SYNAPSE_CONFIG = "C:\path\to\synapse-data\custom.toml"
$env:SYNAPSE_INDEXING__WORKERS = "8"
$env:SYNAPSE_STORAGE__BUSY_TIMEOUT_MS = "10000"
```

规则：

- `SYNAPSE_HOME` 决定默认 home。
- `SYNAPSE_CONFIG` 指定配置文件；优先于 `SYNAPSE_HOME/config.toml`。
- 嵌套字段使用双下划线，例如 `SYNAPSE_INDEXING__LOCK_TIMEOUT_SECONDS`。
- 环境变量前缀为 `SYNAPSE_`。

## 完整示例

```toml
home = "C:\\path\\to\\synapse-data"

[storage]
path = "C:\\path\\to\\synapse-data\\synapse.db"
busy_timeout_ms = 5000
wal = true

[indexing]
max_file_bytes = 2000000
workers = 4
lock_timeout_seconds = 30.0
follow_symlinks = false
verify_content_hashes = false

[retrieval]
default_limit = 10
graph_expand = true
graph_depth = 1
max_graph_nodes = 200
max_neighbors_per_node = 8
weight_lexical = 0.60
weight_graph = 0.20
weight_recency = 0.08
weight_importance = 0.07
weight_confidence = 0.05
weight_semantic = 0.20
semantic_min_similarity = 0.0

[embedding]
enabled = false
base_url = "https://api.openai.com/v1"
model = "text-embedding-3-small"
api_key_env = "OPENAI_API_KEY"
batch_size = 32
timeout_seconds = 30.0
max_retries = 1
max_chars = 4000
index_on_ingest = true

[logging]
level = "INFO"
format = "json"
```

## storage

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `path` | 未设置 | 数据库路径；未设置时使用 `<home>/synapse.db` |
| `busy_timeout_ms` | `5000` | SQLite busy timeout |
| `wal` | `true` | 启用 WAL 与 `synchronous=NORMAL` |

顶层 `database_path` 也可以直接指定数据库，优先级高于 `storage.path`。

## indexing

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `max_file_bytes` | `2000000` | 单文件大小上限 |
| `workers` | `4` | 解析线程数，1-32 |
| `lock_timeout_seconds` | `30.0` | 获取项目索引锁的等待时间 |
| `follow_symlinks` | `false` | 是否跟随符号链接 |
| `verify_content_hashes` | `false` | 元数据未变时仍校验内容哈希 |

`verify_content_hashes=true` 会增加每次扫描的读取量，但能发现 mtime 和 size 都未变、内容却变化的情况。

## retrieval

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `default_limit` | `10` | 默认结果数 |
| `graph_expand` | `true` | 是否启用图扩展 |
| `graph_depth` | `1` | 图扩展深度 |
| `max_graph_nodes` | `200` | 图扩展节点上限 |
| `max_neighbors_per_node` | `8` | 每节点邻居上限 |
| `weight_*` | 见示例 | 检索评分权重；启用语义候选时按总权重归一化 |
| `weight_semantic` | `0.20` | 语义相似度权重；仅 `semantic`/`hybrid` 且存在语义候选时生效 |
| `semantic_min_similarity` | `0.0` | 语义候选的最小余弦相似度，`0` 表示只保留正相似度 |

## embedding

`embedding` 接任意 OpenAI 兼容的 `/embeddings` 服务；不引入额外 Python 依赖。默认关闭，开启后索引与 `remember` 会增量生成向量，`node_embeddings` 表保存向量 BLOB。

| 字段 | 默认 | 说明 |
| --- | --- | --- |
| `enabled` | `false` | 是否启用向量检索与自动向量索引 |
| `base_url` | `https://api.openai.com/v1` | 服务根地址；也接受完整的 `/embeddings` URL |
| `model` | `text-embedding-3-small` | embedding 模型名 |
| `api_key_env` | `OPENAI_API_KEY` | 保存 API Key 的环境变量名；未设置时请求不携带 `Authorization`，便于本地服务 |
| `dimensions` | 未设置 | 可选输出维度，设置后随请求发送 |
| `batch_size` | `32` | 每次请求的最大文本数，1-256 |
| `timeout_seconds` | `30.0` | 单次 HTTP 请求超时 |
| `max_retries` | `1` | 429/5xx/网络错误的重试次数，0-5 |
| `max_chars` | `4000` | 单节点送入 embedding 的文本上限 |
| `index_on_ingest` | `true` | 索引文件或写入记忆后自动增量更新向量 |

示例（本地 Ollama 或其他 OpenAI 兼容服务）：

```toml
[embedding]
enabled = true
base_url = "http://127.0.0.1:11434/v1"
model = "nomic-embed-text"
api_key_env = "OLLAMA_API_KEY"
```

启用后先运行一次全量或增量构建：

```powershell
synapse embeddings build --json
synapse embeddings build --force --json
```

## logging

当前仅保留配置结构；CLI 输出由 Rich/JSON 输出层控制。

## 验证

```powershell
synapse config show --json
synapse doctor --json
```

`config init` 不会覆盖已有配置文件。
