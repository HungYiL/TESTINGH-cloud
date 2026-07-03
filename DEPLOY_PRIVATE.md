# TESTINGH 新雲端部署（Railway）

> **不要動舊專案** `english-learning-production`（HungYiL/English-Learning）。
> 這是全新的 Railway + GitHub 專案。

## 專案對照

| | 舊雲端（保留） | 新雲端 TESTINGH |
|--|----------------|-----------------|
| GitHub | `HungYiL/English-Learning` | **`HungYiL/TESTINGH-cloud`**（新建） |
| Railway | `english-learning-production` | **`testingh-private`**（新建） |
| 網址 | `english-learning-production.up.railway.app` | 部署後產生**新網址** |
| 本機路徑 | `C:\Users\hungyil\english-learning` | `D:\grok-workspace\TESTINGH-cloud` |

---

## 第一步：新建 GitHub Repo

1. 到 https://github.com/new
2. Repository name：`TESTINGH-cloud`
3. **Private**（建議）
4. 不要加 README（本地已有）
5. Create repository

## 第二步：推程式

```powershell
cd D:\grok-workspace\TESTINGH-cloud
git init
git add .
git commit -m "Initial TESTINGH private cloud deployment"
git branch -M main
git remote add origin https://github.com/HungYiL/TESTINGH-cloud.git
git push -u origin main
```

## 第三步：新建 Railway 專案（不要開舊的）

1. https://railway.app → **New Project**
2. **Deploy from GitHub repo** → 選 **`TESTINGH-cloud`**（不是 English-Learning）
3. 專案命名建議：`testingh-private`

## 第四步：Volume（資料持久化）

1. Railway 專案 → **+ New** → **Volume**
2. Mount path：`/data`
3. 掛到 web service

## 第五步：環境變數 Variables

在 **TESTINGH-cloud** 這個 service 設定：

```
APP_PASSWORD=（強密碼，20字元以上）
APP_SECRET_KEY=（隨機32字元以上）
GROK_AUTH=api_key
XAI_API_KEY=xai-...（IT 開通後；Coach 需要）
GROK_MODEL=grok-4.3
DATA_DIR=/data
FLASK_SECURE_COOKIE=1
COACH_RATE_LIMIT_PER_MIN=15
```

## 第六步：產生新網址

Settings → Networking → **Generate Domain**

會得到類似：`testingh-private-production.up.railway.app`

## 手機使用

1. Safari / Chrome 開新網址
2. 輸入 `APP_PASSWORD`
3. 加入主畫面

---

## 安全提醒

- 新舊網址、密碼都不要公開分享
- 不要把 `.env`、`notebook.db` 推上 GitHub
- 雲端不能用 OAuth；Coach 需 IT 的 API key

## 驗證

```powershell
curl https://你的新網址.up.railway.app/health
# 應回 {"ok":true}
```