# TESTINGH Cloud — 私人英文教練（手機/Pad）

**全新雲端專案**，與舊版分開：

| 專案 | 用途 | 位置 |
|------|------|------|
| **舊雲端** | 保留不動 | `english-learning-production.up.railway.app` |
| **本機** | 開發 + OAuth | `D:\grok-workspace\english-learning` |
| **新雲端 TESTINGH** | 手機/Pad 私人網站 | 本資料夾 → 新 Railway 專案 |

## 功能

- 密碼保護私人網站
- SQLite 存在 Railway Volume（`/data`）
- Grok API（雲端用 `XAI_API_KEY`）

## 狀態（2026-07-03）

- GitHub：https://github.com/HungYiL/TESTINGH-cloud
- Railway：待你建立 `testingh-private`
- Grok Coach 雲端：**等 IT 開 `XAI_API_KEY`**；本機先用 OAuth

## 快速部署

見 [DEPLOY_PRIVATE.md](DEPLOY_PRIVATE.md)

## 本機測試

```powershell
cd D:\grok-workspace\TESTINGH-cloud
$env:APP_PASSWORD = "你的測試密碼"
python app.py
```