# 維護手冊

給商店維護者看的：GitHub 端要做的設定、日常審核，以及要改什麼的時候怎麼改。
設計的來龍去脈在 NexFlow repo 的 [`docs/flow-store/DESIGN.md`](https://github.com/ADSFAaron/NexFlow/blob/master/docs/flow-store/DESIGN.md)。

## 網站入口與語言

網站版型、樣式和翻譯放在 `web/`。發布時，`.github/scripts/render_portal.py` 讀取產生好的 `site/index.json` 和流程資料包，為每種語言產出首頁、`catalog.html`、`features.html`、`guide.html` 和流程詳情頁。繁中保留原始路徑，其他語言以語言代碼分目錄。首頁取 `featured.json` 前三個仍上架的精選流程。

流程詳情頁的白話步驟、需要的權限和連線網站由 `.github/scripts/flow_steps.py` 從流程內容產生，句子放在 `web/steps/`，檔案開頭說明鍵的寫法。NexFlow 新增步驟類型時，在四個語言各補一句；沒補的步驟會顯示類型名稱，不會擋住發布。權限對照表照 App 的 `FlowPermissionChecker`，App 改了要跟著改。

要增加語言，在 `web/locales/` 與 `web/steps/` 各新增以 BCP 47 語言代碼命名的 JSON，提供與 `zh-TW.json` 相同的鍵。建置會檢查翻譯鍵，並自動產生語言選單與對應路徑。流程名稱、描述與安裝欄位各自讀取流程資料包。缺少所選語言時，依序採用英文、繁中及資料包內第一個可用語言，並標註實際內容的語言。

### Google 搜尋

向 Google Search Console 證明網站是我們的有兩處：`web/google62106b62c88a3532.html`（發布時複製到網站根目錄）和 `web/base.html` 的 `google-site-verification` 標記。Google 會定期重查，刪掉或改內容可能會失去驗證。要提交的 Sitemap 是 `sitemap.xml`。

### Android 網頁連結

安裝 App 使用 Google Play 的 HTTPS 商店連結。流程詳情目前連到安裝與入門說明。App 內商店支援指定流程後，可加入 Android App Links，使用獨立的 HTTPS 路徑傳遞流程 slug，讓同一網址在瀏覽器回退至對應流程詳情。網域驗證檔 `/.well-known/assetlinks.json` 需由可管理網域根目錄的一方設定。App 端應經商店既有的簽章驗證、設定及確認流程完成安裝。

## 一次性設定

依序做。前面的沒做，後面的 workflow 會失敗。

### 1. Ed25519 簽章金鑰（current 與 next 兩把）

在**自己的電腦**上產生，私鑰不要放進任何 repo 或雲端同步資料夾：

```bash
mkdir -p ~/nexflow-store-keys && cd ~/nexflow-store-keys && umask 077
openssl genpkey -algorithm ed25519 -out current.pem
openssl genpkey -algorithm ed25519 -out next.pem
openssl pkey -in current.pem -pubout -out current.pub
openssl pkey -in next.pem    -pubout -out next.pub
```

- `current.pub`、`next.pub` 複製到本 repo 的 `keys/`，走 PR commit。
- `current.pem`、`next.pem` 做**離線備份**（例如 USB 隨身碟與密碼管理器各一份），之後從電腦刪掉。
- 兩把公鑰之後要內建進 App（P3）。

### 2. `production` Environment（簽章要人工核准）

Settings → Environments → New environment，名稱 `production`：
- **Required reviewers**：自己。不要勾 *Prevent self-review*（只有一位維護者）。
- **Deployment branches and tags**：Selected branches → `master`。
- **Environment secrets**：`FLOW_STORE_SIGNING_KEY` ＝ `current.pem` 的完整內容（含 `-----BEGIN PRIVATE KEY-----` 那兩行）。

### 3. GitHub Pages

Settings → Pages → Source 選 **GitHub Actions**。第一次 publish 後網址是 `https://adsfaaron.github.io/nexflow-flow-store/`。

### 4. 投稿用的私人 GitHub App

GITHUB_TOKEN 開的 PR 不會觸發 validate，所以 issue 投稿要用 App 開 PR。

1. <https://github.com/settings/apps/new>
   - 名稱：例如 `nexflow-flow-store-bot`；Homepage：本 repo 網址
   - **Webhook：取消勾選 Active**
   - Repository permissions：**Contents: Read and write**、**Pull requests: Read and write**，其他全部 No access。
     **絕對不要給 Workflows 或 Administration**：token 外洩時，最多只能開垃圾 PR。
   - Where can this GitHub App be installed：**Only on this account**
2. 建立後：記下 **Client ID**；Generate a private key（會下載 `.pem`）。
3. Install App → Only select repositories → `nexflow-flow-store`。
4. 本 repo 的 Settings → Secrets and variables → Actions：
   - Variables：`FLOW_STORE_APP_CLIENT_ID` ＝ Client ID
   - Secrets：`FLOW_STORE_APP_PRIVATE_KEY` ＝ 剛下載的 `.pem` 內容（存好後把檔案刪掉；要換就重新產生一把）

### 5. 流程工具版本

投稿、PR 驗證和發布都用固定的 NexFlow 版本：1.x 格式用 `.github/nexflow-tools.ref`，2.0 格式用 `.github/nexflow-tools-v2.ref`。PR 還會建置網站，讓版型或翻譯錯誤在合併前被發現。每週排程另外檢查 NexFlow `master` 的相容性。需要暫時比對另一個分支時，設定 repo 變數 `NEXFLOW_REF` 只會影響每週檢查。

### 6. master 的 Ruleset

套用下面的 Ruleset（bypass 只有 Repository admin，也就是你本人；Actions 與 App 都不在名單上）。
`validate` 這個 status check 要等 validate 至少在 PR 上跑過一次才選得到，所以**先開第一個 PR、跑完 CI，再設 Ruleset**。

```bash
gh api -X POST repos/ADSFAaron/nexflow-flow-store/rulesets --input - <<'JSON'
{
  "name": "master",
  "target": "branch",
  "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "bypass_actors": [ { "actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always" } ],
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    { "type": "pull_request", "parameters": {
        "required_approving_review_count": 1,
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": true,
        "require_last_push_approval": true,
        "required_review_thread_resolution": false
    } },
    { "type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": false,
        "required_status_checks": [ { "context": "validate", "integration_id": 15368 } ]
    } }
  ]
}
JSON
```

（`actor_id: 5` 是 Repository admin 角色；`integration_id: 15368` 是 GitHub Actions。）

### 7. Project 自動加入

[NexFlow Flow Store](https://github.com/users/ADSFAaron/projects/5) → Workflows → Auto-add to project：
filter 改成 `is:issue label:report,submission,ci-broken`。`ci-broken` 是每週檢查失敗時 workflow 自己開的 issue。

### 8. 帳號

ADSFAaron 帳號開 passkey 或 2FA。**repo 與帳號都永遠不改名**（見 README）。

## 日常

### 審 PR

CI 過了不代表可以合併。每個 PR 要看：
- **標題與描述講的，是不是流程真正做的事。** validate 的留言有 dry run，照著讀一遍。
- **高風險動作（SMS、撥號、HTTP、點擊）有沒有道理。** 網址連去哪裡？傳了什麼？
- **`.github/` 有沒有被改。** fork 來的 PR 會跑它自己版本的 validate.yml，改了它等於改了「CI 通過」的意思。
- 改別人的流程時，留言會 @ 原作者；不必等他回覆。
- 合併方式不限；作者的判定不受影響（見 `.github/scripts/authors.py`）。

合併後 publish 會停在 `production` 等核准，按下去才會簽章上線。最多等 30 天。

- **逾期要重發**：到 Actions → publish → **Run workflow**，選 `master`。**不要對舊的執行按 Re-run**：它會用當時的 commit 重建，可能讓之後才下架的流程又上架。
- **一次只跑一個 publish**：前一個還在等核准時，新的不會開始。要趕著上線（例如下架惡意流程），先到舊的執行按 Reject。

### 審核投稿

`validate` 通過只代表符合規則，流程做的事是否合理仍要人看。打開 PR 的 `validate` 執行結果，**Summary** 頁的「What these flows do」會列出有改動的流程的所有觸發條件、步驟設定和變數。留意網址、傳送出去的內容，以及說明有沒有如實寫出來。

### 檢舉與下架

照 [MODERATION.md](MODERATION.md)。下架＝一個 PR 同時把 slug 加進 `revoked.json`、刪掉 `flows/<slug>/` 與 `v2/flows/<slug>/`。

### 更新商店用的 NexFlow 版本

`.github/nexflow-tools-v2.ref` 放一個完整的 commit SHA。NexFlow 的 catalog 或規則改了、要讓商店跟上時，開 PR 改這個檔。`.github/nexflow-tools.ref` 是 1.x 的，不用再動。

### 精選與 official

- `featured.json`：列在最前面的 slug，依序。
- `maintainers.json`：這些帳號的流程會標 official。

### 金鑰外洩或輪替

照 [SECURITY.md](SECURITY.md)。

## 兩個版本的商店

已發布的 App 網址改不了，所以兩種格式同時發布：

| 路徑 | 來源 | 讀它的版本 | 驗證工具的 commit |
|------|------|-----------|------------------|
| `/` | `flows/` | NexFlow 1.x | `.github/nexflow-tools.ref` |
| `/v2/` | `v2/flows/` | NexFlow 2.0 | `.github/nexflow-tools-v2.ref` |

- `featured.json`、`revoked.json`、`maintainers.json`、`web/` 兩邊共用。撤下流程時，兩邊的資料夾都要刪。
- 投稿只收 `schema_version` 2，進 `v2/flows/`。**1.x 已停收**（2026-12-25）：它的驗證工具不再更新，沒有之後收緊的規則。`flows/` 只能刪除，`validate` 會擋下新增與修改；已上架的照常發布。
- **NexFlow 2.0 發布當天**，同一個 PR 裡：
  1. `nexflow-tools-v2.ref` 指到改版號的 commit。
  2. `v2/flows/` 每個流程的 `requirements.min_app_version` 改成 `2.0.0`（工具換了之後，驗證會要求這個值）。
  3. 拿掉「2.0 尚未發布」的說明：`CONTRIBUTING.md`、`README.md`、`README.zh-TW.md`、`submit-flow.yml`、`submission.py` 的回覆。
  4. `publish.yml` 和 `validate.yml` 建 v2 網站的 `--unlisted` 移到 1.x 那一行，讓搜尋引擎改列 2.0 的網站。
  5. `CONTRIBUTING.md` 寫上從 App 投稿的步驟（#16）。
