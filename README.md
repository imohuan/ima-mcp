# ima-mcp

将 [ima-skill](./SKILL.md)（IMA OpenAPI 技能：笔记 + 知识库）封装为 **MCP 服务器**（基于 [FastMCP](https://gofastmcp.com)）。

所有请求仅发往官方 API `https://ima.qq.com`，凭证只作为 HTTP Header 发送到 `ima.qq.com`，不落盘、不打日志。

## 凭证

在 <https://ima.qq.com/agent-interface> 获取 **Client ID** 和 **API Key**，以环境变量注入：

```bash
export IMA_OPENAPI_CLIENTID="your_client_id"
export IMA_OPENAPI_APIKEY="your_api_key"
```

## 本地运行

```bash
pip install -r requirements.txt

# 交互式调试
fastmcp dev main.py:mcp

# 标准 I/O 传输
fastmcp run main.py:mcp
```

## 部署到 Prefect Horizon

1. 将本仓库推送到 GitHub（public 或 private 均可）。
2. 打开 <https://horizon.prefect.io>，用 GitHub 账号登录并连接仓库。
3. 新建/选择服务器，**Entrypoint** 填 `main.py:mcp`。
4. 在环境变量中配置：
   - `IMA_OPENAPI_CLIENTID`
   - `IMA_OPENAPI_APIKEY`
5. 点击 **Deploy Server**，即可获得 `https://<name>.fastmcp.app/mcp` 的托管端点。

Horizon 会自动识别 `requirements.txt` 中的依赖。

## 提供的工具

**笔记（notes）**

| 工具 | 说明 |
| --- | --- |
| `search_notes` | 搜索笔记（按标题/正文） |
| `list_note_folders` | 列出笔记本 |
| `list_notes` | 列出某笔记本内的笔记 |
| `get_note_content` | 读取笔记正文 |
| `create_note` | 新建笔记（`import_doc`） |
| `append_note` | 追加内容到已有笔记（`append_doc`） |

**知识库（knowledge-base）**

| 工具 | 说明 |
| --- | --- |
| `search_knowledge_bases` | 搜索/列出知识库 |
| `get_addable_knowledge_bases` | 列出可添加内容的知识库 |
| `get_knowledge_base` | 获取知识库信息 |
| `list_knowledge` | 浏览知识库内容列表 |
| `search_knowledge` | 在知识库内搜索 |
| `import_urls` | 导入网页/微信公众号文章 |
| `add_note_to_knowledge_base` | 关联已有笔记到知识库 |
| `check_repeated_names` | 检查同名文件 |
| `upload_file_to_knowledge_base` | 上传文件（预检 → 重名检查 → create_media → COS → add_knowledge） |

`upload_file_to_knowledge_base` 支持 `content_base64`（文件二进制 base64）或 `url`（服务端下载）两种入参，适配远程部署场景。

## 目录结构

```
main.py             FastMCP 入口（entrypoint: main.py:mcp）
ima/
  client.py         IMA HTTP 客户端（认证 + POST）
  media.py          文件类型/大小预检
  cos.py            COS 签名上传
requirements.txt    Python 依赖
SKILL.md            原始 skill 文档（说明性参考）
notes/              笔记模块文档
knowledge-base/     知识库模块文档
```
