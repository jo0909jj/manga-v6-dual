# V6.4.3 Architecture & Engineering Guide（去敏架構與工程指南）

> 本文為 V6.4.3 系統之去敏工程與維運指南，搭配完整數學推導與實驗分析之技術論文：[`PAPER_V643_TECHNICAL_REPORT.md`](PAPER_V643_TECHNICAL_REPORT.md) 閱讀。所有本機路徑、權重檔名、原始提示詞與資料集名稱均已標準化為學術與工程佔位符。

---

## 1. 五階段管線職責與模組邊界

V6.4.3 將整本彩色漫畫角色替換工作流拆分為五個具獨立輸入／輸出契約的階段，並透過 `7` 份標準化 API 圖表範本驅動後端推理引擎：

| 階段 | 執行元件（標準化命名） | 主要輸入／輸出 | 關鍵防護與設計重點 |
| :--- | :--- | :--- | :--- |
| **Stage 0** | `Qwen4-35B-A3B MoE Vision-Language Router (Q5_K_M)` + `YOLOv8m-Face Detector` | 原頁影像 → `clean` 去文字圖、分格清單、`stage0_manifest.json` | 文字層清除、純白嵌套誤切過濾（Fix 6a）、未覆蓋高置信人臉補切（Fix 6b）、快取命中時自動喚醒常駐 VLM 與藍框標註女臉救援（Fix 5） |
| **Pass 1** | `Anima-2.0B Diffusion Backbone` + 9-layer Style & Target-Identity LoRA Stack | 目標角色設定／`--hair-schedule` → `768×768` 留白胸像參考圖 `<image2>` | 充足頭肩留白避免頭身比例膨脹（*head-to-body scale inflation*）；支援依頁碼區間切換髮型 |
| **Pass 2** | `Qwen-Image 2.1 (FP8)` + `Head-Swap LoRA v1.1` + T8 `BlockCache`/`Spectrum` | 裁切圖 `<image1>` + 尺度對齊 `<image2>` → 局部換頭候選圖 | 四角度方位仲裁、Flip-H 側臉男角補框、重疊男臉中線截斷、安全長寬比填充、限定條件圖內臉柔化、2D Voronoi / Quintic Smoothstep / MKL / IGN 微抖動融合與反悖論裁決 |
| **Pass 3** | `Anima-2.0B Diffusion Backbone` + `MangaSplitFaceSEGSByGender` + `YOLOv11m-Seg Pixelated-Region Detector` + `YOLOv8s-Hand Detector` + `SAM ViT-B` | Pass 2 結果 → 性別分流精修圖與逐頁 CPU 拼裝圖 `assembled` | 無男框時 `IoU < 0.15` 強制防誤配；統一降噪上限（`0.28 / 0.20 / 0.16`）；像素化特殊保護區 `noise_mask=0` |
| **Stage 5** | 純影像合成節點圖 + `Manga-Element Segmentation Model` + `YOLOv11m-Seg Pixelated-Region Detector` | `assembled` + 原頁圖 → 最終成品頁 `pages\`（及選用 CBZ） | `5e` 像素化特殊保護區無損回貼 + `4e` 對話框、文字與音效字原位無損還原（`SaveImage` 節點 `45`） |

### 7 份標準 API 圖表範本清單

1. `desktop_stage0_router_api.json` — Stage 0 整頁去文字、切格與 VLM 路由
2. `laptop_pass1_anima_api.json` — 舊版相容立繪範本
3. `laptop_pass1_headshot_api.json` — V6.3+ 預設 `768×768` 胸像參考生成
4. `desktop_pass2_qwen21_api.json` — 舊版相容條件編輯範本
5. `desktop_pass2_direct_headswap_api.json` — V6.4+ 預設局部換頭（`CFG=1.0` + T8 CPU 快取）
6. `laptop_pass3_detailers_api.json` — 性別分流局部細節精修與潛空間保護遮罩
7. `desktop_stage5_restore_api.json` — Stage 5 像素級保護區與文字層還原

---

## 2. 兩種消費級 GPU 排程模式

### 2.1 單卡五階段序列隔離模式（`--single-desktop`）

單張 16 GB 顯卡無法同時常駐三套大型基礎模型，因此**禁止**在單卡上模擬雙機並行，必須依整本批次嚴格串行五個階段，每套基礎模型全書僅載入 **1 次**：

1. **Phase 0**：逐頁完成 Stage 0 + Fix 6a/6b + Fix 5；結束後卸載 Qwen4 並呼叫 `POST /free`。
2. **Phase 1**：集中生成全書缺少參考胸像之畫格（`needs_swap=True`）；結束後呼叫 `POST /free`（若啟用 `--pass01-only`，在此輸出報告並結束）。
3. **Phase 2**：集中熱機執行全書 Pass 2 局部換頭與反悖論裁決；結束後呼叫 `POST /free`。
4. **Phase 3**：集中執行全書 Pass 3 精修，每頁完成立即 `stitch_page_cpu()`；結束後呼叫 `POST /free`。
5. **Phase 4**：集中執行 Stage 5 原位還原、輸出 `pages\` 與選用 CBZ；結束後呼叫 `POST /free`。

標準顯存釋放介面：

```http
POST /free
Content-Type: application/json

{"unload_models": true, "free_memory": true}
```

每次請求後固定冷卻等待 `1.5s`；若釋放失敗僅記錄 `[WARN]`，不中止已完成落盤的快取流程。

### 2.2 異質雙機生產者—消費者並行模式（16 GB + 8 GB）

- **主節點（16 GB, `:8188`）**：負責 Stage 0（Qwen4）、Pass 2（Qwen-Image 2.1）與 Stage 5；Phase 1→2 期間僅卸載一次 Qwen4。
- **副節點（8 GB, `:8189` 經 `ssh -N -L` Loopback 轉發）**：永久常駐 `Anima-2.0B`，消化 `p1_queue`（Pass 1）與 `p3_queue`（Pass 3）。
- **管線重疊**：透過 `queue.Queue` 與 `ThreadPoolExecutor(max_workers=2)` 讓雙機非同步重疊執行；部署前雙邊必須同步自訂節點（如 `MangaSplitFaceSEGSByGender`、`MangaAutoRotatePanel`、`MangaRouteModelClip`、`DetailerForEach`、`FaceDetailer` 與 T8 外掛）。

---

## 3. 硬體與工程紅線（Do NOT Undo）

1. **16 GB 主卡獨佔互鎖**：執行期間嚴禁同時開啟外部 `:8080` LLM 服務或其他占用 VRAM 之工作，避免 OOM 或嚴重降速。
2. **8 GB 副卡保護（`sm_120` / PyTorch `cu130`）**：
   - 嚴禁加入 `--highvram` 旗標。
   - 透過 SSH 啟動遠端服務時，必須將 `stdout`／`stderr` 完整重定向至日誌檔，防止 `tqdm` 輸出觸發 Windows `OSError [Errno 22] Invalid argument`。
3. **VLM 關閉 Thinking**：所有 `/v1/chat/completions` 請求必須攜帶 `"chat_template_kwargs": {"enable_thinking": False}`，避免推理標記拖慢 3–5 倍並截斷 JSON。
4. **像素化特殊保護區唯讀原則**：`YOLOv11m-Seg Pixelated-Region Detector` 僅用於扣除貼回遮罩、設定 Pass 3 `noise_mask=0` 與 Stage 5 原圖像素覆蓋回貼，不得對保護區進行生成式重繪。
5. **Windows 批次啟動器編碼規範**：所有 `.bat` 檔必須為純 ASCII、CRLF 換行、無 UTF-8 BOM（`HighByte=0`、`HasLFOnly=False`、`CRLFOnly=True`）。
6. **核心不變量不可倒退**：任何後續重構必須保留 V6.3.3–V6.4.3 全部防崩護欄（T8 加速與回退、2D Voronoi、Quintic Smoothstep、幾何守門員、Flip-H 補框與中線截斷、以及 `select_best_pass2_attempt_v643` 反悖論裁決）。

---

## 4. 斷點續跑與分頁髮型排程

- **Full 完成跳過**：`pages\` 輸出檔存在且檔案大小 `> 1024 bytes`。
- **可攜式快取**：依序沿用 `stage0_manifest.json`（載入時自動解析搬移後的相對裁切路徑）、`panel_XX_pass1_headshot.png`、`panel_XX_pass2.png`、`panel_XX_pass3.png` 與 `assembled`。
- **分頁髮型排程（`--hair-schedule`）**：支援語法 `"1-30:<style_A>; 31-44:<style_B>"`，由 `parse_hair_schedule()` 與 `resolve_page_hair_prompt()` 依 1-based 頁碼動態注入 Pass 1 與 Pass 2 目標髮型；若需保留原圖髮型，需顯式傳入 `--keep-orig-hair`。

---

## 5. 關鍵設計決策與避免重蹈覆轍清單

1. **預設維持 `All-HEAD_SWAP`**：不重啟早期 Stage 0A 全書服裝聚類＋`BODY_SWAP` 作為預設，以確保複雜動態服裝形變、手持物件與多角色動作交錯的連續性。
2. **禁止恢復矩形 `protect_mouth_zone` 硬切**：僅允許使用實時實例分割遮罩扣除真實像素化特殊保護區。
3. **拒絕寫實真人 3D 校準與第二套大型 VLM**：不引入真人照片導向的 3D 68 點朝向校正（`1k3d68.onnx`）或真人衣物分割（`segformer_b2_clothes`），亦不在 16 GB 單卡上疊加第二套大型提示詞 VLM。
4. **維持 V6.4.3 嚴格反悖論門檻**：`weak_swap` 維持 `struct_diff < 35.0`（不可退回過寬的 `< 48` 或 `edge_corr > 0.25`），反悖論重罰 `+0.80`；高難度超大特寫出現重疊雙偵測時，維持保守 `SAFE_SKIP` 交由 Pass 3 角色 LoRA 精修。
5. **Pass 2 補強獨立觸發**：幾何守門員重抽與弱重繪補強（`boost3`：`CFG=2.5, LoRA=1.0, soften=0.50 (雙人邊緣侵入則 0), T8=False`）維持獨立執行而非 `if/elif` 互斥，且弱換臉時幾何重抽 LoRA 保底 `0.88`。
