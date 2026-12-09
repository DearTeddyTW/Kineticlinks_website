# Kineticlinks SSL 檢測與網域報告

這個模組沿用官網的 Python 靜態建置及 GitHub Pages 部署。`/tools/ssl-check/` 是繁中工具入口，說明如何查憑證到期日與憑證鏈，也可開啟 Kineticlinks 現有的即時 SSL 檢查器。`/tools/ssl-check/<hostname>/` 是用已審核快照產生的公開摘要。官網的「產品與工具」SSL 分頁連到工具入口。

## 1. 私有資料庫

使用 Python 3.10 以上和 SQLite 3.38 以上。SQLite 檔案放在部署目錄與 Git 儲存庫之外。資料時間用 UTC Unix 秒，TTFB 用整數毫秒。專案不需要額外套件。

```sh
python3 pseo_ssl.py init /private/path/ssl-reports.sqlite3
```

| 資料表 | 用途 |
| --- | --- |
| `domains` | 標準 hostname、檢測授權時間、對外公開批准時間 |
| `ssl_checks` | 個別快照、TLS 狀態與發證資訊、DNS／WHOIS、IP／ASN、TTFB、風險分數、快取到期與本次資料公開審核 |

把授權範圍內、由既有檢測服務或營運資料提供的結果寫入 `ssl_checks`，每次檢測各有一筆。Hostname 用小寫 ASCII DNS 名稱，國際化網域用 Punycode A-label，例 `www.example.com`；範例 `example.com` 保留給內建示意頁。具有註冊局證據的狀態使用 `registration_source='registry'`。`cdn_review` 填網域擁有者確認的配置分類；單一 DNS 或 ASN 結果不足以確認代管配置。分數與評分版本由既有資料提供，沒有分數可留空。

以下 SQL 展示匯入與審核。在接入作業裡用參數綁定，提供實際授權時間、核准時間與真實測量值。示例會回滾。

```sql
BEGIN;
INSERT INTO domains (hostname, authorized_at)
VALUES (:hostname, :authorized_at)
ON CONFLICT (hostname) DO NOTHING;

INSERT INTO ssl_checks (
    domain_id, checked_at, expires_at, status, tls_status, tls_not_after,
    dns_status, registration_status, registration_source, ttfb_ms, ttfb_region,
    public_summary
)
SELECT id, :checked_at, :expires_at, :status, :tls_status, :tls_not_after,
       :dns_status, :registration_status, :registration_source, :ttfb_ms, :ttfb_region,
       :public_summary
FROM domains WHERE hostname = :hostname;

-- 在確認網域允許公開，且審閱此快照的公開欄位後填入核准時間與識別碼。
UPDATE domains SET publish_approved_at = :publish_approved_at WHERE hostname = :hostname;
UPDATE ssl_checks SET approved_at = :report_approved_at
WHERE id = :reviewed_check_id AND domain_id = (SELECT id FROM domains WHERE hostname = :hostname);
ROLLBACK;
```

## 2. 匯出與建置

```sh
python3 pseo_ssl.py export /private/path/ssl-reports.sqlite3
PYTHONDONTWRITEBYTECODE=1 python3 build_i18n.py
python3 -m http.server 8817 --bind 127.0.0.1
```

預設匯出目標是 `src/ssl-report-catalog.json`，也可先指定 `--output` 審閱。匯出器只輸出雙重批准的最新快照和公開摘要所需欄位。原始 DNS／WHOIS、IP、ASN、憑證發證明細、TTFB、風險分數和站主確認的配置分類留在私有資料庫。CTA 只接收是否適合提供 CDN 規劃入口。`public_summary` 會直接顯示，審閱時應移除個資和敏感的營運細節。撤銷公開同意時，把 `publish_approved_at` 設回 `NULL` 後重新匯出和建置，從生成結果移除該報告。

首份公開摘要是 `www.kineticlinks.net`。資料來自官網公開 HTTPS 入口的實際憑證與 DNS 觀測，檢測時間顯示在頁面上。後續快照遵循相同的匯出流程。

公開報告使用自指 canonical。完整、尚未過期、有專屬公開摘要，且具備 SSL 與 DNS 量測的快照才可索引。建置時資料過期、部分缺漏、檢測失敗、只顯示未登記或屬於範例的頁面會使用 `noindex,follow`，並排除於 sitemap。沒有公開資料的網域網址由站台回傳一般 404。GitHub Pages 發布的是建置時的 HTML，快照到期或撤銷後，必須重新匯出／建置與部署，線上頁面和 sitemap 才會更新。

模板輸出動態 title、description、robots、Open Graph，並以可見 FAQ 的相同文字生成 `SoftwareApplication` 和 `FAQPage` JSON-LD。Google 已停止顯示 FAQ 複合式搜尋結果。應用程式標記目前只有可證實的免費價格等資料。應用程式評分或評論有實際資料時，才可按規範加上。 [Google 搜尋更新](https://developers.google.com/search/updates#removing-faq-rich-result) · [SoftwareApplication 規範](https://developers.google.com/search/docs/appearance/structured-data/software-app)

## 3. CTA 判斷

| 狀態 | CTA |
| --- | --- |
| 憑證已過期或 30 天內到期 | Kineticlinks SSL 自動化 |
| 有註冊局佐證顯示未登記的完整快照 | Namecheap 查詢，標記 `rel="sponsored"` 並揭露佣金 |
| 擁有者確認由自己的站點直接提供服務 | Kineticlinks CDN 架構評估，不顯示基礎設施位置 |
| 過期或檢測失敗 | 即時免費 SSL 檢查器 |
| 其餘 | Kineticlinks 憑證管理與部署說明 |

註冊購買前仍須查詢即時可用性。範例頁不放聯盟連結。使用已在官網使用的 Namecheap 連結。

## 4. Sitemap

`build_i18n.py` 將工具入口和符合索引條件的報告加到現有 `sitemap.xml`，保留官網其他頁的語系對照。超過單檔 50,000 筆或未壓縮 50 MiB 時，改寫同一個 `/sitemap.xml` 為索引，分檔用 `/sitemap-00001.xml` 等名稱。縮回單檔時會清理生成器舊分檔。Search Console 使用原本的根 sitemap URL；範例報告與未獲公開批准的資料不在其中。
