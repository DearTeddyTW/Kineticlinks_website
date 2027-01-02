# Cloudflare Workers 存檔

這裡放的是**副本，不是部署來源**。

改這裡的檔案不會部署任何東西。這兩個 Worker 都沒有接 Git，真正在跑的程式碼只存在
Cloudflare 後台；要改就得進後台改，改完記得回來同步這裡。

放這份副本的理由：帳號出事、誤刪、或想知道「半年前改了什麼」時，至少有個依據。
`.assetsignore` 裡有 `workers`，所以這個目錄不會被當成網站內容送出去。

（這是公開 repo，所以不寫帳號 ID。登入 Cloudflare 後台時網址列就有。）

## mta-sts

| | |
|---|---|
| 對外位址 | `mta-sts.kineticlinks.net`（自訂網域，不是 Workers 路由） |
| 後台路徑 | Workers 和 Pages → `mta-sts` → 編輯程式碼 |
| 部署方式 | 在後台手動編輯並部署（來源顯示「儀表板」） |
| 本檔對應版本 | `b1344609`，2027-01-02 |

送出 RFC 8461 的 MTA-STS 政策檔。`fetch()` 完全不看 request，任何路徑都回同一份
92 bytes 的內容——所以 `/`、`/abc`、`/.well-known/mta-sts.txt` 拿到的東西一樣。

改政策時**順序很重要**：先改這個 Worker 並部署，確認 `mta-sts.kineticlinks.net`
真的送出新內容之後，才去改 DNS 的 `_mta-sts` TXT 記錄裡的 `id`。反過來做會讓寄件方
重抓到舊政策，再快取 `max_age` 指定的 24 小時。

2027-01-02 從 `mode: testing` 改為 `mode: enforce`。enforce 的意思是 TLS 驗證
失敗就退信，不再降級用明文送達；改之前確認過五台 MX 憑證都通過驗證，而且 SAN 裡
都有各自主機名的精確項目。TLS-RPT 報告寄到 `admin@kineticlinks.net`。

## kineticlinks-speedtest-rate-limit

| | |
|---|---|
| 對外位址 | `speedtest.kineticlinks.net/api/probe*`（Workers 路由） |
| 後台路徑 | Workers 和 Pages → `kineticlinks-speedtest-rate-limit` → 編輯程式碼 |
| 部署方式 | 從某台機器用 wrangler CLI 推的（來源顯示「Wrangler」） |
| 本檔對應版本 | `82a3b87c`，2026-12-28 |
| 繫結 | 速率限制器 `SPEEDTEST_LIMIT` |

擋測速 API 的濫用。用訪客 IP（`CF-Connecting-IP`）當 key 去問速率限制器，超過就回
429 和 `Retry-After: 60`，沒超過就原樣轉發。IP 只拿來當 key，沒有存下來。

**這份是 wrangler 打包後的輸出**，不是原始碼——開頭的 `// worker.mjs`、
`var worker_default` 和結尾的 sourceMappingURL 都是打包痕跡，中文訊息也被轉成
`\u` 跳脫（`\u6E2C\u901F...` 是「測速太頻繁，請稍候再試。」）。真正的原始碼在當初
執行 `wrangler deploy` 的那台機器上，`~/Python` 底下找不到。找得到的話應該把原始碼
也收進來，這份打包輸出就可以換掉。

實際的速率上限（幾次、多長的時間窗）設在 Cloudflare 的速率限制器繫結裡，不在程式碼中。

## 還原方式

進後台對應的 Worker → 編輯程式碼 → 把這裡的檔案內容整份貼上去 → 部署。
這兩個檔案都是逐字副本，可以直接貼。
