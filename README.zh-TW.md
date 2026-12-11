# grok-ctx（繁體中文說明）

英文主檔在 [README.md](README.md)。

## 這是什麼

`grok-ctx` 是一個只綁 `127.0.0.1` 的本機小服務。它把本機的筆記和文件片段湊成
一段有來源的 context，長度有上限，再交給聊天模型回答。答案只能用這段 context
裡的內容，資料裡沒有的，它會直接說找不到。

- `/ctx`：合併記憶與文件，總字數不超過 budget（預設 600）。文件先排，記憶最多
  用掉剩下預算的 45%。
- `/expand`：用 `rag:文件編號#段落` 或 `mem:編號` 取回全文。
- `/search`：單純檢索，每筆都有 text、title、url、score。
- `/ask`：先組好 context 再問模型，回傳答案和來源。

專案裡附的是虛構示範資料，裝好就能離線跑。

## 怎麼裝

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

執行期只用到 Python 標準庫，`requirements.txt` 裡的 pytest 和 ruff 是跑測試和
lint 才需要。

## 怎麼用

```bash
python -m grok_ctx.server --port 8080
python -m grok_ctx.cli "HL-01 濾網多久要換"
python -m grok_ctx.cli --ask "配送要多久"
```

API key 只從環境變數 `XAI_API_KEY` 讀，模型用 `XAI_MODEL`（預設 `grok-4`），
端點用 `XAI_BASE_URL`（預設 `https://api.x.ai/v1`）。沒有 key 的時候，`/ctx`、
`/search`、`/expand` 照常運作，只有 `/ask` 會回報沒有設定 key，不會自己連出去。
