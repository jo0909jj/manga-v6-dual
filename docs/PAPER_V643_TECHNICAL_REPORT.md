# Geometry-Guarded, VRAM-Isolated Multi-Stage Character Replacement for Full-Volume Color Manga on Consumer GPUs

**面向消費級顯卡之幾何守門與顯存隔離多階段整本彩漫角色替換系統（V6.4.3 技術報告）**

---

**Technical Report · Architecture Version V6.4.3**  
**Date**: December 2026  
**Codebase**: `manga-v6-dual` (Core: `run_v6_dual_pipeline.py`, `run_v6_dual_batch.py`)  
**Verification**: 11/11 CPU-only unit tests passing (`test_v6_dual_batch.py`), benchmarked on `Dataset A` (36 pages, 123 panels) and `Dataset B` (44 pages).

> **Academic Sanitization Notice**: All dataset identifiers (`Dataset A`, `Dataset B`), model checkpoint filenames, attire/interaction descriptions, hardware endpoints, filesystem paths, and case descriptions in this report have been anonymized and standardized to academic terminology for public technical disclosure. All equations, thresholds, control flows, and quantitative metrics are extracted directly from the production V6.4.3 source code and logged regression/patch reports. Entries lacking archived historical logs are explicitly marked `N/A`.

---

## Abstract

Automating identity-consistent character replacement across full-volume color manga under consumer-grade GPU memory budgets (8–16 GB VRAM) presents four coupled challenges: (1) non-photorealistic cross-angle geometric distortion, (2) mis-swapping during dense or occluded multi-character close-contact interactions, (3) pixel-exact preservation of speech bubbles, handwritten sound effects (SFX), and protected pixelated regions, and (4) severe VRAM thrashing when orchestrating vision-language routing, diffusion-based editing, and specialized detailer models. We present **V6.4.3**, a geometry-guarded, VRAM-isolated five-stage orchestration pipeline combining a resident vision-language router (`Qwen4-35B-A3B MoE Vision-Language Router (Q5_K_M)`, thinking disabled), a bust-shot identity reference generator (`Anima-2.0B`), a conditional head-editing diffusion model (`Qwen-Image 2.1` with `Head-Swap LoRA v1.1`), gender-routed refinement detailers, and pixel-exact restoration stages.

Our architecture enforces an **All-`HEAD_SWAP`** default policy backed by four algorithmic contributions: (i) **Stage 0 coverage and VLM bounding-box rescue** (`filter_nested_blank_panels`, `detect_uncovered_face_panels`, `ensure_qwen4_resident_online`, `rescue_female_face_box_qwen4`); (ii) **orientation arbitration and dual-face overlap defense** (`resolve_v633_orientation`, `rescue_male_boxes_fliph_v641`, midpoint truncation, and spatial target-lock directives); (iii) **aspect-safe conditioning and Voronoi/MKL compositing** (`make_scale_matched_ref`, `pad_for_safe_aspect_v64`, `soften_inner_face_v64`, Quintic Smoothstep feathering, 2D Euclidean Voronoi ownership splitting, Monge-Kantorovich Linear color matching, and deterministic sub-1/255 dithering); and (iv) **an anti-paradox verification selector** (`evaluate_head_geometry_guard`, `compute_face_swap_strength_v642`, `select_best_pass2_attempt_v643`) that eliminates the *Identity-Collapse Paradox* in which an unswapped copy achieves near-perfect geometry scores and defeats a genuinely swapped candidate. Combining `CFG=1.0` with two-stage `BlockCache`/`Spectrum` (T8) CPU-cached skipping accelerates Pass 2 by **`1.89×`** across an 11-case regression suite (`731.07s → 386.48s`; warm single-panel latency `18.60–22.77s`). A single-16GB-GPU serial five-phase execution contract processes a 44-page volume (`Dataset B`) end-to-end in `6456.88s` (44/44 pages succeeded, reported) with zero VRAM thrashing, while targeted V6.4.3 calibration resolves residual under-swapped cases (e.g., `p32.1`: `struct_diff 29.9 → 60.1`; `p36.0`: `20.2 → 41.5`; `p28.1`: `25.4 → 60.8 → Pass 3 62.5`).

**中文摘要**  
在消費級顯卡顯存（8–16 GB VRAM）限制下，對整本彩色漫畫進行高一致性自動化角色替換，面臨四大彼此耦合的難題：（1）非寫實跨角度與極端長寬比的幾何變形；（2）多人近距離重疊與高遮擋互動場景的誤換對象；（3）對話框、手寫音效字（SFX）與像素化特殊保護區（*protected pixelated regions*）的無損保留；（4）多套大型模型（視覺語言路由器、擴散編輯模型、局部精修器）並存所導致的顯存抖動與 OOM。本文提出 **V6.4.3** 五階段幾何守門與顯存隔離自動化管線，整合常駐視覺語言路由器（`Qwen4-35B-A3B MoE 視覺語言路由器（Q5_K_M）`，關閉思考模式）、胸像參考生成器（`Anima-2.0B`）、局部換頭編輯模型（`Qwen-Image 2.1` + `Head-Swap LoRA v1.1`）、性別分流細節精修器與原位像素級還原層。

系統確立預設 **100% `All-HEAD_SWAP`** 策略，並透過四項核心技術解決實戰崩壞：Stage 0 畫格覆蓋救援與藍框標註 VLM 漏臉定位；跨語意＋四角度 YOLO 方位仲裁與 Flip-H 側臉男角補框／重疊中線截斷；安全長寬比填充、內臉限定柔化、2D 歐氏 Voronoi 空間切割、五次平滑羽化與局部 MKL 色溫鎖定；以及結合幾何守門員與換臉強度指標之「反悖論（Anti-Paradox）」裁決器。推論面採用 `CFG=1.0` 結合兩段式 T8 `BlockCache`／`Spectrum` CPU 快取加速，於 11 格回歸測試將 Pass 2 總耗時由 `731.07s` 壓縮至 `386.48s`（**`1.89×` 提速**，熱機單格 `18.60–22.77s`）。單卡 16 GB 序列五階段模式可於零顯存抖動下穩定完成 44 頁整本漫畫（`Dataset B`，報告記錄 44/44 成功、總耗時 `6456.88s`），V6.4.3 反悖論補強亦有效修復重繪力道不足的極端畫格。

**Keywords**: *Color Manga Redrawing, Character Replacement, Consumer GPU Scheduling, VRAM Isolation, Voronoi Mask Splitting, Monge-Kantorovich Linear Color Matching, Diffusion Caching, Geometry Verification Guard, Identity-Collapse Paradox, Negative Results*

**關鍵詞**：彩色漫畫重繪、角色替換、消費級顯卡排程、顯存隔離、Voronoi 遮罩切割、MKL 色彩對齊、擴散模型快取、幾何守門員、幾何滿分悖論、負面實驗洞察

---

## 1. Introduction（緒論）

將整本彩色漫畫中的主角統一替換為另一指定角色，與單張人像換臉（Face Swap）或靜態插畫風格轉換具有本質上的差異。單張示範管線可以仰賴人工選框、手動調參與反覆抽卡；然而整本漫畫通常涵蓋 35–45 頁、超過 120 個分格，且充滿誇張透視、仰躺與側視視角、非標準分鏡長寬比、多人緊密接觸，以及需要原位無損保留的文字圖層與像素化特殊保護區。在實際工程部署中，多數開發者與研究者僅具備消費級 GPU（例如 16 GB 桌機顯卡與 8 GB 筆電顯卡），無法同時常駐多套大型多模態模型。

綜合 `Dataset A`（36 頁、123 格）與 `Dataset B`（44 頁）兩本整本實戰驗證，整本彩漫自動化角色替換系統必須同時克服以下四大核心挑戰：

1. **非寫實跨角度與極端長寬比的幾何變形（Non-Photorealistic Cross-Angle Geometric Distortion）**  
   動漫與漫畫風格擁有高度誇張的眼部比例、尖銳下巴線條以及大量側躺、俯臥、仰角與超寬／超窄分鏡（例如寬幅特寫 `1089×364` 或細長直格 `412×815`）。針對真人照片訓練的 3D 關鍵點或朝向校正模型在 2D 線稿與誇張表情上極易誤判；同時，若將高臉高佔比（`0.80–0.935`）的特寫直接壓入 1:1 畫布或以固定低比例參考頭進行編輯，擴散編輯模型會誘發明顯的頭身比例膨脹（*head-to-body scale inflation*）、長頸幻覺或臉部壓扁。
2. **多人近距離重疊與遮擋互動的誤換風險（Multi-Character Close-Contact & Occlusion Mis-Swapping）**  
   在 *occluded close-contact interactions*、*lower-face occluded scenes* 與 *dense multi-character overlap* 畫格中，男女雙方的頭部或身體可能高度重疊，甚至呈斜向並排。若單純依賴 0° 正立偵測器，側臉男角或被部分遮擋的女角極易漏檢；若裁切框不小心包入鄰近男性臉部，或貼回遮罩採單軸水平／垂直切分，編輯模型便會將未保護的男角誤換為女主，或在臉頰邊界產生明顯硬切痕跡。
3. **文字層與像素化敏感區的無損保留（Lossless Preservation of Text Layers & Protected Pixelated Regions）**  
   漫畫成品必須保留原始排版中的對話框、手寫擬聲詞與作者標記，並在受規範地區對 *protected pixelated region preservation* 維持絕對忠實。早期採用幾何矩形硬切遮罩容易切斷破壞無遮蔽畫格的下巴與臉頰；而若 Pass 2 整格重繪或 Pass 3 高降噪直接覆蓋像素化區域，則會破壞原始遮蔽與畫面連貫性。
4. **消費級顯存瓶頸與多模型排程（Consumer-Grade VRAM Bottlenecks）**  
   完整管線需依序調用四類大型元件：`Qwen4-35B-A3B MoE 視覺語言路由器（Q5_K_M）`、`Anima-2.0B` 動漫領域擴散主幹、`Qwen-Image 2.1`（FP8）條件式影像編輯模型，以及多組 YOLO／SAM 偵測與分割模型。16 GB 單卡無法同時常駐三套基礎大模型，而 8 GB 副卡若啟用 `--highvram` 或處理不當的 SSH 終端輸出，則會立即觸發 OOM 或 Windows I/O 例外中斷。

### Summary of Contributions（本文核心貢獻）

針對上述四大挑戰，本文提出並驗證 **V6.4.3** 系統架構，具體貢獻如下：

1. **雙模消費級顯卡調度與零抖動顯存隔離架構**：同時實作異質雙機（16 GB + 8 GB）SSH Loopback 生產者—消費者並行管線，以及單卡 16 GB `--single-desktop` 五階段序列隔離契約（每階段結束後強制呼叫 `POST /free` 釋放顯存，整本每套基礎大模型僅載入一次），並結合可攜式 `stage0_manifest.json` 斷點續跑與 `--hair-schedule` 分頁髮型排程。
2. **多層級畫格與雙重人臉救援機制**：結合 Stage 0 純白嵌套誤切框過濾、未覆蓋高置信人臉補切、快取命中時的常駐 VLM 自動喚醒（`ensure_qwen4_resident_online`）與藍框標註座標救援（`rescue_female_face_box_qwen4`）；於 Pass 2 前交叉執行四角度方位仲裁（`resolve_v633_orientation`）、水平翻轉側臉補框（`rescue_male_boxes_fliph_v641`）與重疊男臉中線截斷，杜絕誤換對象。
3. **數學嚴謹的局部編輯融合與加速配方**：整合安全長寬比填充、限定條件圖內臉柔化、尺度動態對齊（臉高上限 `0.85`）、2D 歐氏距離 Voronoi 空間切割、五次平滑羽化（Quintic Smoothstep）、局部 Monge-Kantorovich Linear（MKL）色溫對齊與確定性 $\pm 1/255$ 微抖動去色帶；並以 `CFG=1.0` 結合兩段式 T8 `BlockCache`／`Spectrum` 實現 **`1.89×`** 實測 Pass 2 加速。
4. **防崩守門員、「反悖論」裁決器與負面實驗總結**：建立三維頭型幾何守門員（`evaluate_head_geometry_guard`）與結構／邊緣換臉強度指標（`compute_face_swap_strength_v642`），系統性剖析並解決 **「幾何滿分悖論（Identity-Collapse Paradox）」**（`select_best_pass2_attempt_v643`）；同時完整記錄放棄 `BODY_SWAP`、廢除矩形硬切、拒絕真人 3D 校準以及主動撤回過寬門檻與特寫去重等四項關鍵負面實驗洞察。

---

## 2. System Architecture & Consumer-GPU Scheduling（系統架構與消費級顯卡排程）

### 2.1 五階段端到端管線總覽

V6.4.3 管線將整本漫畫處理拆解為五個語意清楚、資料契約獨立的階段，所有階段均透過標準化 JSON API 圖表模板與 `ComfyClient` 與後端推理服務通訊（`--export-templates` 固定匯出 7 份 API 範本）。核心唯一真相（Single Source of Truth）為 `run_v6_dual_pipeline.py`（單張與共用核心演算法）與 `run_v6_dual_batch.py`（整本排程與並行／串行調度器）。

```mermaid
flowchart TD
    IN["Input Manga Page (PNG / JPG / WEBP)"] --> S0A["Stage 0: MangaTextLayerClean + MangaPanelSplit"]
    S0A --> S0B["Fix 6a/6b: Nested Blank Filter & Uncovered Face Rescue"]
    S0B --> S0C["Qwen4-35B-A3B Router (enable_thinking=False)"]
    S0C --> S0D{"BOTH + FACE_VISIBLE\n& Missing Female Box?"}
    S0D -- "Yes" --> S0E["Fix 5: ensure_qwen4_resident_online\n+ Blue-Box VLM BBox Rescue"]
    S0D -- "No" --> P0FREE["Unload Qwen4 + POST /free"]
    S0E --> P0FREE

    P0FREE --> P1["Pass 1: Anima 2.0B (768x768 Bust Shot)\n+ --hair-schedule Per-Page Override"]
    P1 --> P1FREE["POST /free (Single-GPU Mode)"]

    P1FREE --> P2A["Pass 2 Pre-Check:\nresolve_v633_orientation\n+ rescue_male_boxes_fliph_v641"]
    P2A --> P2B["Framing & Conditioning:\nCrop / Safe-Aspect Pad / Scale-Match (<=0.85)\n+ Inner-Face Soften (0 if male_intruding)"]
    P2B --> P2C["Qwen-Image 2.1 + Head-Swap LoRA v1.1\nCFG=1.0 + T8 BlockCache/Spectrum"]
    P2C --> P2D["2D Voronoi + Quintic Feather\n+ Local MKL Color Match + IGN Dither"]
    P2D --> P2E["Geometry Guard & Swap-Strength Check\n+ select_best_pass2_attempt_v643\n(+ Independent boost3 if weak_swap)"]
    P2E --> P2FREE["POST /free (Single-GPU Mode)"]

    P2FREE --> P3A["Pass 3: Anima Detailer\nMangaSplitFaceSEGSByGender (IoU<0.15 Guard)"]
    P3A --> P3B["Unified Denoise Cap (0.28 / 0.20 / 0.16)\n+ Latent Censor Mask (noise_mask=0)"]
    P3B --> P3C["FaceDetailer (F/M) + HandDetailer\n+ stitch_page_cpu()"]
    P3C --> P3FREE["POST /free (Single-GPU Mode)"]

    P3FREE --> S5["Stage 5 Restore (Node 45 SaveImage):\n5e Pixel-Exact Pixel-Region + 4e Bubble/Text/SFX"]
    S5 --> OUT["Final Output Page (pages/) + Optional CBZ"]
```

各階段所使用的核心模型與版本規格彙整於表 1。

| 階段 | 基礎模型／權重檔名 | 關鍵外掛／LoRA／偵測器 | 預設核心參數 | 執行責任 |
| :--- | :--- | :--- | :--- | :--- |
| **Stage 0** | `Qwen4-35B-A3B MoE Vision-Language Router (Q5_K_M)` | `MangaTextLayerClean`, `MangaPanelSplit`, `YOLOv8m-Face Detector` | `resident_low_vram_fast` (~4 GB VRAM, ~9.5 s/img), `enable_thinking=False`, `image_min_tokens=768`, `max_image_size=1024` | 清除文字層、切格與覆蓋救援、性別與方位路由、漏臉座標救援 |
| **Pass 1** | `Anima-2.0B Diffusion Backbone` + `0.6B Text Encoder` + `Image VAE` | 9-layer Style & Target-Identity LoRA Stack（多層風格與目標角色身份 LoRA 堆疊，主角色權重 `1.0`） | `768×768` 胸像 (`bust shot, head and shoulders, margin above head`) | 生成留白充足的目標角色胸像參考圖 `<image2>`，支援分頁髮型排程 |
| **Pass 2** | `Qwen-Image 2.1 (FP8)` + `8B INT8 Vision-Text Encoder` + `BF16 VAE` | `Head-Swap LoRA v1.1`, `QwenImage21BlockCacheT8`, `QwenImage21SpectrumT8` | `resolution=1024`, `steps=25`, `CFG=1.0`, `LoRA=0.85`, `sampler=euler/simple`, `soften=0.25`, `color_match=0.35` | 執行條件式局部換頭、Voronoi/MKL 融合與雙重品質守門員裁決 |
| **Pass 3** | `Anima-2.0B 動漫領域擴散主幹`（同 Pass 1） | `MangaSplitFaceSEGSByGender`, `YOLOv11m-Seg Pixelated-Region Detector`, `YOLOv8s-Hand Detector`, `SAM ViT-B` | 降噪上限 `0.28 / 0.20 / 0.16`；censor `conf=0.35`, `noise_mask=0`；`FaceDetailer` / `DetailerForEach` | 畫風融合、細節精修、無男框防誤配與逐頁 CPU 拼圖 |
| **Stage 5** | 無大型擴散權重（純影像合成節點圖） | `Manga-Element Segmentation Model`, `YOLOv11m-Seg Pixelated-Region Detector` | `5e` 像素級保護區回貼 + `4e` 對話框／文字／SFX 回貼；SaveImage 節點 `45` | 確保原圖文字層與遮蔽像素 100% 原位無損還原 |

### 2.2 異質雙機並行模式 vs 單卡五階段序列隔離模式

針對不同硬體配置，V6.4.3 提供兩種嚴格分離的排程器實作：

1. **異質雙機生產者—消費者並行模式（Heterogeneous Dual-Machine Mode）**  
   桌機（16 GB VRAM，監聽本機 `:8188`）專職執行高顯存需求的 Stage 0（`Qwen4`）、Pass 2（`Qwen-Image 2.1`）與 Stage 5；筆電（8 GB VRAM，透過 `ssh -N -L 8189:127.0.0.1:8188` 建立本機 Loopback 轉發通道）則永久常駐輕量級 `Anima-2.0B`，專職消化 Pass 1 胸像與 Pass 3 精修。調度器內部建立三條執行緒安全佇列（`p1_queue`、`p2_queue`、`p3_queue`，使用 `queue.Queue`），並透過 `concurrent.futures.ThreadPoolExecutor(max_workers=2)` 讓雙機工作重疊：桌機在 Phase 1 完畢後僅卸載一次常駐 Qwen4 並預熱 `Qwen-Image 2.1`，筆電則在背景持續消化 Pass 1 與 Pass 3 任務，大幅隱藏跨階段 I/O 與等待時間。

2. **單卡五階段序列隔離模式（`--single-desktop` Serial 5-Phase Isolation）**  
   當僅有單張 16 GB 桌機顯卡時，調度器**嚴禁**把筆電端點 URL 替換成桌機 URL 後強行並行，而是將整本書嚴格拆為五個批次序列階段：
   - **Phase 0**：逐頁完成 Stage 0B、Fix 6a/6b 畫格救援與 Fix 5 VLM 漏臉定位；全書完成後送出 `MangaUnloadQwen4Server`，再執行 `free_vram("after Phase 0")`。
   - **Phase 1**：集中處理全書中缺少 `panel_XX_pass1_headshot.png` 且 `needs_swap=True` 的畫格；完成後執行 `free_vram("after Phase 1")`。若指定 `--pass01-only`，在此輸出 `book_report_pass01.json` 並安全中止。
   - **Phase 2**：集中處理全書缺少 Pass 2 的畫格，讓 `Qwen-Image 2.1` 處於單一熱機狀態連續推論（免除重複載入權重）；完成後執行 `free_vram("after Phase 2")`。
   - **Phase 3**：集中處理全書 Pass 3 性別分流精修，每頁所有格齊備後立即呼叫 `stitch_page_cpu()` 拼出 `assembled` 頁圖；完成後執行 `free_vram("after Phase 3")`。
   - **Phase 4**：集中執行 Stage 5 像素級還原、輸出 `pages\`（及選用 CBZ），最後執行 `free_vram("finished")`。

`ComfyClient.free_vram()` 的標準協定為向 `POST /free` 發送 JSON 酬載：

```json
{"unload_models": true, "free_memory": true}
```

隨後固定等待 `1.5` 秒確保驅動層釋放張量快取；若釋放請求失敗，僅輸出 `[WARN]` 而不會中止已落盤完成的快取工作。表 2 對比兩種排程模式之工程權衡。

| 比較維度 | 異質雙機並行模式（16 GB + 8 GB） | 單卡五階段序列隔離（`--single-desktop`） |
| :--- | :--- | :--- |
| **硬體配置** | 桌機 16 GB（`:8188`）+ 筆電 8 GB（`:8189` Loopback 轉發） | 單張桌機 16 GB（`:8188`） |
| **模型常駐策略** | 筆電常駐 Anima；桌機僅切換一次 Qwen4 → Qwen-Image 2.1 | 每套基礎大模型全書僅載入 **1 次**，跨階段強制 `POST /free` |
| **管線重疊度** | 高（`p1_queue`/`p2_queue`/`p3_queue` + 雙執行緒並行重疊） | 零重疊（嚴格全書 Phase 0 → 1 → 2 → 3 → 4 串行） |
| **網路與節點同步要求** | 需 SSH 隧道，且雙邊自訂節點版本必須完全一致 | 無網路與遠端節點漂移風險，Preflight 自動略過副卡檢查 |
| **容錯與顯存風險** | 副卡 8 GB 受限，嚴禁 `--highvram` | 顯存零抖動，適合作為無人值守整本基準執行模式 |

### 2.3 實務硬體限制、工程防呆與可攜式斷點續跑

專案在長期整本運作中沉澱出五項不可逾越的工程防呆契約：

1. **16 GB 主卡獨佔互鎖**：執行期間嚴禁另外啟動外部 `:8080` LLM 服務（例如獨立的 `llama-server`），避免常駐佔用 VRAM 導致 `Qwen-Image 2.1` 或 `Anima` 載入 OOM 或掉速。
2. **8 GB 副卡環境保護與防 `OSError [Errno 22]`**：筆電屬 `sm_120`／PyTorch `cu130` 環境，僅有 8 GB VRAM，因此嚴禁附加 `--highvram`。同時在 Windows 下透過 SSH 啟動遠端 ComfyUI 時，必須將標準輸出與標準錯誤全部重定向至日誌檔（`> comfyui_run.log 2>&1`），否則 `tqdm` 進度條寫入無效的遠端 `stderr` 控制碼會直接觸發 `OSError: [Errno 22] Invalid argument` 中斷任務。
3. **VLM 關閉 Thinking 降低延遲**：所有送往 `/v1/chat/completions` 的酬載皆強制攜帶 `"chat_template_kwargs": {"enable_thinking": False}`。未關閉時，大型 VLM 會輸出大量推理標記（`<think>...</think>`），實務上會使延遲增加 3–5 倍並增加 JSON 結構被截斷的風險；解析層同時保留正則剝除殘餘 `<think>` 區塊的防禦處理。
4. **Windows 啟動器編碼規範**：所有批次啟動器（`.bat`）皆要求純 ASCII、CRLF 換行、無 UTF-8 BOM（驗收條件：`HighByte=0`、`HasLFOnly=False`、`CRLFOnly=True`），避免預設字碼頁下 `cmd.exe` 解析錯行或遺漏參數。
5. **可攜式斷點續跑與分頁髮型排程**：預設 `resume = not --force`，當 `pages\` 成品存在且檔案大於 `1024 bytes` 時直接跳過整頁；各階段分別沿用 `stage0_manifest.json`（載入時自動解析搬移後的相對 `crop_path`）、`panel_XX_pass1_headshot.png`、`panel_XX_pass2.png`、`panel_XX_pass3.png` 與 `assembled` 中間檔。針對長篇漫畫中途換髮型需求，V6.4.2 支援 `--hair-schedule`（語法如 `"1-30:<hair_A>; 31-44:<hair_B>"`），由 `parse_hair_schedule()` 與 `resolve_page_hair_prompt()` 依 1-based 頁碼動態注入 Pass 1 與 Pass 2 目標髮型。

---

## 3. Core Algorithms & Mathematical Formulations（核心演算法與數學公式）

本節逐一給出 `run_v6_dual_pipeline.py` 中核心函式的精確演算法與數學公式，所有常數均與現行 V6.4.3 原始碼完全一致。

### 3.1 Stage 0 畫格覆蓋救援與漏臉定位

#### 純白嵌套誤切框過濾（`filter_nested_blank_panels`）

`MangaPanelSplit` 在全出血頁面或大型留白對話框上偶爾會將內部純白區域誤切為獨立子框。令頁面分割產生之候選框集合為 $\{B_i = (x_{1,i}, y_{1,i}, x_{2,i}, y_{2,i})\}_{i=1}^N$，面積 $A_i = \max(1, (x_{2,i}-x_{1,i})(y_{2,i}-y_{1,i}))$。候選框 $i$ 滿足下列條件時判定為誤切並予以濾除：

$$\exists\, j \neq i \text{ s.t. } A_j > 1.15\,A_i \;\land\; \frac{\operatorname{Area}(B_i \cap B_j)}{A_i} \ge 0.85 \;\land\; \mu_{\text{RGB}}(I[B_i]) > 246.0$$

其中 $\mu_{\text{RGB}}(I[B_i])$ 為框內所有 RGB 像素通道的平均亮度值。

#### 未覆蓋高置信人臉補切（`detect_uncovered_face_panels`）

針對分割器完全漏拆的半頁或全出血畫格（例如 `Dataset A` 第 36 頁漏拆含 `conf=0.89` 主角大臉的右半頁），系統於整頁去文字圖執行 `YOLOv8m-Face Detector`（門檻 `conf=0.50`）。對於每一偵測人臉中心 $(c_x, c_y)$，若對所有既有畫格 $B_k$ 皆不滿足：

$$(x_{1,k} - 12) \le c_x \le (x_{2,k} + 12) \;\land\; (y_{1,k} - 12) \le c_y \le (y_{2,k} + 12)$$

則以整頁 $[0, 0, W, H]$ 為初始區域 $R$，逐一與所有相交既有框進行最大無重疊矩形裁割（自左、右、上、下四候選半平面中選取剩餘面積最大者）。若裁割區域滿足 $w_R \ge \max(96, 0.12W)$ 且 $h_R \ge \max(96, 0.12H)$，最後以非白墨跡掩碼 $\min(R,G,B) < 245$ 收緊至最小外接框（收緊後需保持寬高均 $\ge 96$ 像素），送交 `build_desktop_single_panel_router_graph()` 執行單格補路由。

#### 常駐 VLM 自動喚醒與藍框標註救援（`ensure_qwen4_resident_online` & `rescue_female_face_box_qwen4`）

當 Stage 0 整頁路由命中磁碟快取時，後端常駐 Qwen4 服務（`http://127.0.0.1:18188`）並未被拉起，導致 Fix 5 漏臉救援過去會全數遭遇連線拒絕（`WinError 10061`）。`ensure_qwen4_resident_online()` 先探測 `/health` 與 `/v1/models`；若離線，則送出一筆 `use_cache=False`、`unload_qwen4=False` 的單格路由圖喚醒常駐服務（超時上限 `240s`）。

對於分類為 `BOTH + F=FACE_VISIBLE + TRACK4_NO_FBOX_SAFE_SKIP` 的漏檢女臉格，`rescue_female_face_box_qwen4()` 在原圖上將已知男臉框繪製為藍色矩形與白字 `[MALE]` 標籤（線寬 $\max(2, \lfloor \min(W, H) / 160 \rfloor)$），縮圖至長邊 `896px`（JPEG quality `88`），以 `temperature=0.05`、`max_tokens=128`、`enable_thinking=False` 要求 VLM 回傳正規化至 `[0, 1000]` 的女臉緊密框 JSON。回傳座標必須通過 `validate_rescued_female_box()` 四重校驗：

1. 歸一化邊長 $n_w, n_h \in [0.04, 0.88]$；
2. 像素長寬比 $a = \frac{n_w W}{\max(1, n_h H)} \in [0.35, 2.80]$；
3. 與每一已知男框 $B_m$ 的交併比 $\operatorname{IoU}(B_f, B_m) < 0.25$；
4. 候選女臉中心點 $(c_x, c_y)$ 不得落入任一男框內部。

### 3.2 方位自檢與雙重人臉防護

#### 跨語意＋四角度 YOLO 方位仲裁（`resolve_v633_orientation`）

對路由標記為 `UPRIGHT`（`0°`）的畫格，Pass 2 前會在 $\Theta = \{0^\circ, 90^\circ, 180^\circ, 270^\circ\}$ 四個角度旋轉影像（`orig_im.rotate(-θ, expand=True)`），以 `YOLOv8m-Face Detector`（`conf=0.15`）計算各角度置信度 $s(\theta)$。若存在原始女臉框 $B_{f,0}$，將其順時針旋轉至對應角度 $\tilde{B}_{f,\theta}$，僅採計與 $\tilde{B}_{f,\theta}$ 滿足 $\operatorname{IoU} \ge 0.15$ 或歸一化中心歐氏距離 $\le 0.28$ 的候選框最高分。接著執行三層優先仲裁規則：

$$\theta^* = \begin{cases} \theta_{\text{cue}}, & \text{if } \theta_{\text{cue}} \neq \varnothing \land s(\theta_{\text{cue}}) \ge 0.70 \land s(\theta_{\text{cue}}) \ge s(0) - 0.08 \\ \arg\max_{\theta \in \{90, 270\}} s(\theta), & \text{else if } \text{lying\_cue} \land s(\theta_{\text{side}}) \ge 0.70 \land s(\theta_{\text{side}}) \ge s(0) - 0.06 \\ \arg\max_{\theta \in \{90, 180, 270\}} s(\theta), & \text{else if } s(0) < 0.45 \land s(\theta_{\text{alt}}) \ge 0.65 \land s(\theta_{\text{alt}}) \ge s(0) + 0.25 \\ 0, & \text{otherwise} \end{cases}$$

其中 `cue_deg` 匹配明確頭頂朝向正則（如 `head pointing left/right`、`upside-down`），而 `lying_cue` 涵蓋 V6.4.2 新增之仰躺、側躺與俯臥語意（如 `supine / reclining`、`lying on her side`、`lying face-down`、`reclining on`）。一旦修正角度，系統會同步寫回 `panel.female_orient` 與 `debug_info` 中的 `O=` 欄位供 Pass 3 沿用。

#### Flip-H 側臉男角補框（`rescue_male_boxes_fliph_v641`）

在緊密接觸場景中，部分特定朝向的男性側臉於 0° 偵測會完全漏抓，但將影像水平翻轉後 YOLO 即能高置信度檢出。凡遇 `BOTH` 且具備男性頭部風險（`M=HEAD_VISIBLE`）但 `m_boxes == []` 時，系統將轉正圖水平翻轉並以 `conf=0.30` 執行補檢，將檢出框座標反向映射回原座標系：

$$B_m = \left[W - x_2^{\text{flip}},\; y_1^{\text{flip}},\; W - x_1^{\text{flip}},\; y_2^{\text{flip}}\right]$$

僅保留與所有女臉框滿足 $\operatorname{IoU}(B_f, B_m) < 0.25$ 的結果，並同步寫回 `panel.face_gender_map`（設 `skip_male=False`、`source="fliph_rescue"`）傳遞至 Pass 3。

#### 雙人空間鐵律、擴邊與重疊男臉中線截斷（`plan_v63_headswap_framing` & `compute_head_crop_box`）

V6.4.2 強化後的兩大雙人鐵律如下：

- **鐵律 1+**：凡屬 `panel_type == "BOTH"`（包含 `M=BODY_ONLY` 之 *lower-face occluded scenes*）或非特寫格的畫格長寬比落出安全區間 $[0.58, 1.85]$，一律禁止無裁切整格 `FULL_HEADSWAP`，強制執行 `CROP_HEADSWAP`。
- **鐵律 2**：凡 `BOTH` 格或存在男臉框但女臉框為空時，一律退回 `TRACK4_NO_FBOX_SAFE_SKIP`，絕不盲跑整格換頭。

裁切擴邊倍率 $(e_x, e_t, e_b)$ 依風險狀態分三檔配置：有男頭風險但無男框 `(2.35, 1.55, 1.75)`、無男頭風險 `(2.90, 1.60, 2.15)`（V6.4.2 加深底部擴邊至 `2.15` 以完整包覆肩胸長髮）、有男頭風險且有明確男框 `(2.90, 1.60, 1.90)`。令臉框寬高 $f_w, f_h$、邊長 $s = \max(f_w, f_h)$，基礎裁切半徑為：

$$\text{half}_w = \max(0.5 e_x f_w,\, 0.44 e_x s), \quad \text{ext}_t = \max(0.5 e_t f_h,\, 0.56 e_t s), \quad \text{ext}_b = \max(0.5 e_b f_h,\, 0.56 e_b s)$$

並疊加三道空間防禦：
1. **貼邊對稱收窄**：若原始左邊界超出 0（右邊界未超出 $W$），將右邊界限縮為 $x_2 + \max(0.48 f_w, 0.70 c_x)$，防止左側貼邊臉在右側留出大片空白誘發雙臉重影；右側貼邊同理對稱處理。
2. **垂直邊界紓解**：若觸頂／觸底導致臉高佔比 $f_h / c_h > 0.68$，自動向對側補擴至目標高度 $c_h^* = f_h / 0.62$。
3. **重疊男臉強制截斷與雙人空間鎖定**：對於每個男框（中心 $(m_{cx}, m_{cy})$、寬高 $(m_w, m_h)$），除傳統非重疊內縮外，當水平主軸重疊（$|m_{cx}-c_x| \ge |m_{cy}-c_y|$ 且 $|m_{cy}-c_y| < 0.85 f_h + 0.5 m_h$）時，若 $m_{cx} > c_x$ 則強制於男臉中心前截斷右邊界（設緊密留白 $p_x = \max(8, 0.08 f_w)$）：
   $$c_{x2} \leftarrow \min\!\Big(c_{x2},\; \operatorname{round}\big(\max(x_2 + p_x,\; m_{cx} - 0.22 m_w)\big)\Big)$$
   左、上、下方向對稱處理。若截斷後任一男框仍佔入裁切框達該男臉面積的 **$\ge 8\%$**，系統立即將 `male_intruding=True`、關閉單側內臉柔化（`eff_soften = 0.0`），並在 prompt 附加空間鎖定指令（*Replace ONLY the woman's head on the LEFT/RIGHT side; keep the man untouched*）。

### 3.3 尺度對齊、安全長寬比填充與內臉柔化

#### 動態長寬比與臉高尺度對齊（`make_scale_matched_ref`）

為解決特寫頭身比例膨脹（*head-to-body scale inflation*）與寬幅壓扁，參考胸像 `<image2>` 在送入編輯模型前會依輸入畫布長寬比 $a = \operatorname{clip}(a_{\text{in}}, 0.45, 2.60)$ 動態生成等面積（以 $768^2$ 為基準、16 像素對齊、最小邊長 `384px`）畫布尺寸：

$$c_w = \max\!\left(384,\; 16 \cdot \operatorname{round}\!\left(\frac{\sqrt{768^2 \cdot a}}{16}\right)\right), \quad c_h = \max\!\left(384,\; 16 \cdot \operatorname{round}\!\left(\frac{\sqrt{768^2 / a}}{16}\right)\right)$$

依據目標臉高比例 $h_{\text{target}}$ 與修正倍率 $m$（預設 `1.0`），計算目標參考臉高與縮放倍率（上限放寬至 **`0.85`**）：

$$h_{\text{desired}} = \operatorname{clip}(h_{\text{target}} \cdot m,\; 0.20,\; 0.85), \quad \text{scale} = \operatorname{clip}\!\left(\frac{h_{\text{desired}} \cdot c_h}{f_{h,\text{src}}},\; 0.25,\; 1.50\right)$$

底色取原參考圖左上與右上各 $8\times 8$ 角落區塊的中位數 RGB；臉部垂直錨點在 $h_{\text{desired}} \ge 0.72$ 時置於 `0.48 c_h`，否則置於 `0.42 c_h`。

#### 極端長寬比安全填充（`pad_for_safe_aspect_v64` / `unpad_from_safe_aspect_v64`）

若輸入裁切圖長寬比 $r = W / H$ 落出安全區間 $[0.55, 1.85]$，系統先以黑色像素置中填充至邊界比例：
- 若 $r > 1.85$：$H_{\text{pad}} = \max(H, \operatorname{round}(W / 1.85))$，$W_{\text{pad}} = W$；
- 若 $r < 0.55$：$W_{\text{pad}} = \max(W, \operatorname{round}(H \cdot 0.55))$，$H_{\text{pad}} = H$。

同時按實際內容高度比例換算有效參考臉高，避免填充黑邊誤導尺度對齊：

$$h_{\text{eff}} = h_{\text{target}} \cdot \frac{H_{\text{orig}}}{\max(1, H_{\text{pad}})}$$

模型出圖後，依比例還原裁切座標並以 `LANCZOS` 精確還原回 $(W_{\text{orig}}, H_{\text{orig}})$。

#### 條件圖限定內臉柔化（`soften_inner_face_v64`）

僅作用於送入 `Qwen-Image 2.1` 作為 `<image1>` 的條件圖內臉區域，藉以削弱原漫角色的五官身份鎖定、提升目標相似度，同時確保外部髮際線、光影、姿態與最終貼回底圖保持 100% 銳利。令局部臉框 $(x_1, y_1, x_2, y_2)$、中心 $(c_x, c_y) = \big(\frac{x_1+x_2}{2},\, y_1 + 0.52 f_h\big)$，高斯模糊半徑 $r = \operatorname{clip}(0.045 f_w, 1.5, 14.0)$，橢圓權重場為：

$$w(x, y) = s \cdot \operatorname{clip}\!\left(2.5 \cdot \left(1 - \left(\frac{x - c_x}{0.42 f_w}\right)^2 - \left(\frac{y - c_y}{0.42 f_h}\right)^2\right),\; 0,\; 1\right)$$

其中預設柔化強度 $s = 0.25$（裁切上限 `0.85`，偵測到男臉侵入 $\ge 8\%$ 時強制歸零）。條件輸出像素為 $I_{\text{cond}} = I + w \cdot (G_r(I) - I)$。

### 3.4 2D Voronoi 空間切割、五次平滑羽化與局部色彩鎖定

#### 五次平滑羽化與貼齊邊界特例（`build_head_paste_mask`）

為消除傳統線性羽化在邊緣一、二階導數不連續所產生的「隱形方框感」，內部裁切邊採用 **Quintic Smoothstep** 五次平滑多項式：

$$S(w) = 6w^5 - 15w^4 + 10w^3, \quad w \in [0, 1]$$

各方向羽化帶寬度基準為 $\text{pad}_{x/y} = \operatorname{clip}(\lfloor 0.10 c_{w/h} \rfloor, 12, 44)$，並受限於裁切邊與女臉核心框之間的間距（確保羽化不侵入女臉核心）；**若該裁切邊貼齊真實畫格邊界（例如 $c_{x1} = 0$ 或 $c_{x2} = W$），羽化帶寬度強制設為 `0`**，保持遮罩值為 `1.0`，防止畫格邊緣無故變灰。整體基礎權重為 $M_{\text{base}}(x,y) = S(w_y(y)) \cdot S(w_x(x))$。

#### 2D 歐氏距離 Voronoi 男女空間切割

取代單軸垂直／水平中線切割，對於每個已知男框 $B_m$（中心 $(m_{cx}, m_{cy})$、寬高 $(m_w, m_h)$），僅在適度擴張之男性 ROI 內（左／右擴 $0.22 m_w$、上擴 $0.28 m_h$、下擴 $0.20 m_h$）計算 2D 歐氏距離平方判別式，並強制扣除受鎖護之女臉核心橢圓：

$$d_{\text{male}}^2(x, y) = (x - m_{cx})^2 + (y - m_{cy})^2, \qquad d_{\text{fem}}^2(x, y) = (x - f_{cx})^2 + (y - f_{cy})^2$$

$$\mathcal{C}_{\text{fem}} = \left\{(x,y) \;\middle|\; \left(\frac{x - f_{cx}}{0.34 f_w}\right)^2 + \left(\frac{y - f_{cy}}{0.34 f_h}\right)^2 \le 1\right\}$$

$$\mathcal{E}_{\text{male}}(x, y) = \big(d_{\text{male}}^2(x, y) < d_{\text{fem}}^2(x, y)\big) \;\land\; \big((x, y) \notin \mathcal{C}_{\text{fem}}\big)$$

此幾何切割可天然適應水平、垂直與**斜向近距離重疊**的多角構圖。若該 ROI 內並非所有像素皆歸屬男性（代表發生緊密貼合 `tight_contact=True`），男性排除遮罩採較窄高斯羽化半徑 `3.5`，否則採 `6.0`，再以 $M \leftarrow M \cdot (1 - \tilde{\mathcal{E}}_{\text{male}})$ 更新貼回遮罩。最後僅針對 `YOLOv11m-Seg Pixelated-Region Detector`（`conf=0.35`）偵測到的真實像素化／遮蔽遮罩執行 `MaxFilter(size=17)` 膨脹與 `GaussianBlur(radius=7.0)` 羽化後扣除。

#### 局部 MKL 色溫對齊與確定性微抖動（`composite_head_patch_v64` & `mkl_color_match`）

貼回前，對換頭裁切塊 $X_0$ 與原圖對應區域 $X_1$（均值 $\mu_0, \mu_1$，正則化協方差 $A = \Sigma_0 + 10^{-6}I$、$B = \Sigma_1 + 10^{-6}I$）求解 **Monge-Kantorovich Linear（MKL）** 最優線性傳輸矩陣（對稱特徵分解最小特徵值截斷於 $10^{-8}$）：

$$T = A^{-1/2}\left(A^{1/2} B A^{1/2}\right)^{1/2} A^{-1/2}, \qquad X_{\text{matched}} = (X_0 - \mu_0)\, T + \mu_1$$

並按預設權重 $\alpha_{\text{cm}} = 0.35$ 混色：$X' = (1 - \alpha_{\text{cm}}) X_0 + \alpha_{\text{cm}} X_{\text{matched}}$。在 $0 < M(x,y) < 1$ 的過渡羽化帶內，疊加確定性 Interleaved Gradient Noise（IGN）亞 $1/255$ 階微抖動並以像素上界截斷，徹底消除 8-bit 量化色帶：

$$\delta(x, y) = \operatorname{frac}\!\Big(52.9829189 \cdot \operatorname{frac}\big(0.06711056\,x + 0.00583715\,y\big)\Big)$$

$$I_{\text{comp}}(x,y) = \min\!\Big(I_{\text{blend}}(x,y) + \delta(x,y),\; \max(I_{\text{orig}}(x,y), I_{\text{patch}}(x,y))\Big)$$

### 3.5 加速推論權衡（`CFG=1.0` + BlockCache / Spectrum T8）

`Qwen-Image 2.1` 編輯流在 `CFG=1.0` 條件下不需計算無條件導引分支（省去每一步的第二次 UNet 前向傳播，理論 NFEs 直接減半）。系統同時透過 `ComfyClient.has_nodes(["QwenImage21BlockCacheT8", "QwenImage21SpectrumT8"])` 自動偵測並串接兩段式 CPU 快取加速器（無外掛時無痛回退）：

- **`QwenImage21BlockCacheT8`**：`start_percent=0.10`, `end_percent=0.90`, `max_consecutive_hits=2`, `metric_stride=8`, `threshold_mode="two_stage"`, `split_ratio=0.35`, `residual_diff_threshold=0.03`, `late_threshold=0.15`, `cache_device="cpu"`, `max_cache_mb=1024`。
- **`QwenImage21SpectrumT8`**：`history=4`, `degree=2`, `ridge=0.01`, `start_percent=0.10`, `end_percent=0.90`, `max_consecutive_hits=1`, `threshold_mode="two_stage"`, `split_ratio=0.35`, `guard_threshold=0.08`, `late_threshold=0.25`, `cache_device="cpu"`, `max_cache_mb=1024`。

**加速與保真之權衡**：`CFG=1.0` 與 T8 跳層預測於一般畫格可在不犧牲視覺品質下將熱機單格耗時壓至 `18.60–22.77s`；然而在少數深色長髮或高抗拒原圖的畫格上，低 CFG 加上快取近似會抑制五官重繪強度。因此，V6.4.3 僅於觸發高強度補強重抽（`attempt 3` / `boost3`）時**條件式單次關閉 T8（`t8_override=False`）並拉升 `CFG=2.5`、`LoRA=1.0`**，以最小額外算力代價精準突破頑固畫格。系統亦保留選用之 8-step Turbo LoRA 插槽（`steps > 12` 時自動改為 `8` 步、`CFG=1.0` 並旁路 T8）。

### 3.6 Pass 3 性別分流與無損還原契約

- **無男框防誤配（`MangaSplitFaceSEGSByGender`）**：在 `BOTH` 格且 `face_gender_map` 缺失任何 `MALE` 框時，若偵測到之人臉與所有 `FEMALE` 框之交併比滿足 $\operatorname{IoU} < 0.15$，強制將該臉改歸 `MALE`，防止女性 `FaceDetailer` 對男性臉部執行二次女性化精修。
- **統一降噪上限（`apply_v63_denoise_policy`）**：V6.4.2 移除舊版僅限制 `BODY_SWAP` 的漏洞，對所有 `all_head_swap=True` 畫格實施嚴格上限（修正過去 `FEMALE_ONLY HEAD_SWAP` 吃到 `dn=0.40` 導致臉頸變形之問題）：
  $$d_{\max} = \begin{cases} 0.16, & \text{if } \text{female\_orient} \neq \text{UPRIGHT} \\ 0.20, & \text{else if } \text{panel\_type} = \text{BOTH} \\ 0.28, & \text{else if } \text{panel\_type} = \text{FEMALE\_ONLY} \end{cases}$$
- **原位還原契約**：Pass 3 內部透過 `YOLOv11m-Seg Pixelated-Region Detector`（`conf=0.35`）產生潛空間遮罩並鎖死 `noise_mask=0`；全頁格數齊備後由 CPU 拼裝（`stitch_page_cpu()`），最終交由 Stage 5 依序執行 `5e`（原圖保護區像素級覆蓋回貼）與 `4e`（原圖對話框、文字與 SFX 回貼），自 `SaveImage` 節點 `45` 輸出成品。

---

## 4. Fail-Safe Verification & The Anti-Paradox Selector（防崩守門員與「反悖論」裁決機制）

### 4.1 三維頭型幾何守門員（`evaluate_head_geometry_guard`）

每次 Pass 2 候選圖貼回並轉正後，均以 `YOLOv8m-Face Detector` 與原圖基準臉框 `clean_fc`（寬 $w_0$、高 $h_0$、中心 $(c_{x0}, c_{y0})$）執行幾何評分。計算前先以 $\operatorname{IoU}(b, b_m) \ge 0.25$ 排除所有已知男框 `known_male_norm_boxes`，再配對最接近原女臉位置的候選框 $(c_x, c_y, h)$。三項幾何指標定義為：

1. **臉高縮放比**：$h_r = \dfrac{h}{\max(10^{-4},\, h_0)}$
2. **歸一化中心漂移**：$d = \dfrac{\sqrt{(c_x - c_{x0})^2 + (c_y - c_{y0})^2}}{\max(10^{-4},\, w_0,\, h_0)}$
3. **額外異常臉數**：於 `crop_norm_box`（**V6.4.2 起 `FULL_HEADSWAP` 亦一律傳入 `[0, 0, 1, 1]`**）內統計置信度 $\ge 0.30$ 且非已知男框的偵測數 $N_{\text{in}}$，扣除原圖裁切內臉數後得 $N_{\text{extra}} = \max(0, N_{\text{in}} - \max(1, N_{\text{orig}}))$。若 `allow_unboxed_male_face=True` 且 $N_{\text{raw\_extra}} = 1, N_{\text{in}} = 2, h_r \in [0.88, 1.12], d \le 0.14$ 且另一張臉與女臉 $\operatorname{IoU} < 0.25$，豁免計為 0。

綜合損失分數與合格判定條件為：

$$\text{score}(e) = |h_r - 1.0| + 1.5\, d + 2.0\, N_{\text{extra}}$$

$$\text{ok\_strict} \iff (0.92 \le h_r \le 1.08) \;\land\; (d \le 0.16) \;\land\; (N_{\text{extra}} = 0)$$

$$\text{hard\_fail} \iff (N_{\text{extra}} > 0) \;\lor\; (d > 0.24) \;\lor\; (h_r < 0.78) \;\lor\; (h_r > 1.25)$$

### 4.2 換臉強度指標（`compute_face_swap_strength_v642`）

僅依賴幾何守門員無法偵測「模型幾乎照抄原圖、未真正執行換臉」之靜默失敗。因此，系統將女臉框向外擴張 $\pm 8\%$ 作為評估區 ROI（若寬或高 $< 16\text{px}$ 則視為豁免），分別計算去均值 RGB 結構差異與灰階梯度邊緣相關係數：

$$\text{struct\_diff} = \frac{1}{3HW} \sum_{x,y,c} \Big|\big(P_{x,y,c} - \bar{P}_c\big) - \big(C_{x,y,c} - \bar{C}_c\big)\Big|$$

其中 $C, P \in [0, 255]^{H\times W\times 3}$ 分別為原圖與候選圖之臉部 ROI。對灰階影像 $C_L, P_L$ 計算一階差分梯度幅值 $G_A, G_B$ 並去均值 $\tilde{G}_A = G_A - \bar{G}_A$、$\tilde{G}_B = G_B - \bar{G}_B$：

$$\text{edge\_corr} = \frac{\langle \tilde{G}_A, \tilde{G}_B \rangle}{\max(10^{-6},\, \|\tilde{G}_A\|_2 \|\tilde{G}_B\|_2)}$$

V6.4.3 將弱換臉判定嚴格收緊為：

$$\text{weak\_swap} \iff \text{struct\_diff} < 35.0$$

（移除初版 `edge_corr > 0.25` 與 `struct_diff < 48.0` 過寬條件，避免誤傷已完成換臉但保留原漫誇張嘴型／線條結構的畫格。）

### 4.3 幾何滿分悖論（Identity-Collapse Paradox）與反悖論裁決器

在 `Dataset B` 實戰中，我們觀察到一個極具代表性的自動化驗證悖論，稱為 **「幾何滿分悖論（Identity-Collapse Paradox）」**：

1. **悖論成因**：當第 1 次生圖（`attempt 1`）已完成角色替換但臉高微幅偏離 `[0.92, 1.08]`（例如 `hr=1.13, sd=58.5, score=0.203`），V6.4.2 進入幾何重抽分支並跳過 `elif` 弱重繪補強分支。幾何重抽為了「求穩」，將 頭部替換適配器 `Head-Swap LoRA v1.1` LoRA 強度由 `0.85` 降至 `0.72`（同時維持 `CFG=1.0`）。在抗拒度高的畫格上，低 LoRA + 低 CFG 會導致模型幾乎照抄原圖（`sd=25.2`）。
2. **指標反殺**：由於該候選幾乎沒有改動原圖臉部，其在幾何守門員上**天然取得趨近完美的幾何分數**（`hr=1.00, d=0.01, score=0.015`），以壓倒性優勢擊敗真正換臉的候選（`score=0.203`），造成系統主動選中「失敗的未換臉原圖」。

V6.4.3 透過三項聯合修改徹底化解此悖論：

1. **反悖論有效分數裁決（`select_best_pass2_attempt_v643`）**：若兩候選的 `hard_fail` 狀態不同，強制選擇未 `hard_fail` 者；否則定義附帶重罰項的有效分數：
   $$J(e, s) = \text{score}(e) + 0.80 \cdot \mathbb{I}\!\big[\text{weak\_swap}(s) \;\lor\; \text{struct\_diff}(s) < 35.0\big]$$
   候選 2 僅在 $J(e_2, s_2) < J(e_1, s_1)$ 時勝出。上述實例中，未換臉候選的 $J$ 由 `0.015` 暴增至 `0.815`，確定敗給真正換臉候選的 `0.203`。
2. **幾何重抽動態保底 LoRA**：當 `attempt 1` 同時具備弱換臉跡象（`weak_swap` 或 `struct_diff < 40.0`）時，幾何重抽將 LoRA 強度維持於 **`0.88`**，而非盲目降至 `0.72`。
3. **解除 `if / elif` 互斥與獨立高強度補抽（`boost3`）**：幾何守門員執行完畢後，只要當前勝出者仍為 `weak_swap=True`（且未 `hard_fail`、未啟用 Turbo LoRA），獨立觸發 `attempt 3`：使用 **`CFG=2.5`、`LoRA=1.0`、`soften=0.50`（若 `male_intruding` 維持 `0.0`）、單次關閉 T8（`t8_override=False`）與 `seed+13`**，並依 `stronger` 條件（`sd` 增加 $> 4.0$ 或 `edge_corr` 下降 $> 0.05$）與 `geom_ok`（未 `hard_fail` 且滿足 `ok_strict`、通過 `select_best_pass2_attempt_v643()` 或分數差 `<= 0.14`）納入裁決。若最終仍發生 `extra_faces > 0` 或 `drift > 0.24`，則觸發 `V63_GEOM_GUARD_SAFE_SKIP` 退回乾淨原圖交由 Pass 3 角色 LoRA 精修。

```mermaid
flowchart TD
    A1["Attempt 1: CFG=1.0, LoRA=0.85, T8=Auto, seed"] --> EV1["Evaluate Geometry (ev1) + Swap Strength (sw1)"]
    EV1 --> G1{"ev1.ok_strict?"}
    G1 -- "No" --> G2["Attempt 2 (Geometry Retry):\ncorr_mult = clip(1/hr1, 0.60, 1.25)\nretry_lora = 0.88 if sd<40 else 0.72"]
    G2 --> SEL12["select_best_pass2_attempt_v643(ev1, sw1, ev2, sw2)\n(+0.80 penalty if sd < 35.0)"]
    G1 -- "Yes" --> BEST["best = Attempt 1"]
    SEL12 --> BEST

    BEST --> W1{"Independent Check:\nbest.weak_swap (sd < 35.0)\nAND not hard_fail?"}
    W1 -- "Yes" --> B3["Attempt 3 (boost3):\nCFG=2.5, LoRA=1.0, soften=0.50 (0 if male_intruding)\nT8=False, seed+13"]
    B3 --> SEL3["Accept if stronger (sd+4 or ec-0.05)\nAND geom_ok (ok_strict / anti-paradox / <=+0.14)"]
    SEL3 --> FINAL{"extra_faces > 0\nOR drift > 0.24?"}
    W1 -- "No" --> FINAL
    FINAL -- "Yes" --> SKIP["V63_GEOM_GUARD_SAFE_SKIP\n(Fallback to Clean Original for Pass 3)"]
    FINAL -- "No" --> SAVE["Save Best Pass 2 Patch"]
```

---

## 5. Failure-Driven Evolution & Negative Results（失敗驅動迭代 V6.0–V6.4.3 與負面實驗洞察）

### 5.1 版本演進總表（V6.0–V6.4.3）

系統的每一道護欄皆源自真實整本漫畫跑圖所揭露的可複現工程事故，如表 3 所示。

| 版本 | 觀察到的真實事故／現象 | 根本原因（Root Cause） | 導入機制與定案設計 |
| :--- | :--- | :--- | :--- |
| **V6.0 / V6.2** | 動態服裝形變（*dynamic garment deformation*）與非標準動作姿態（*non-canonical action poses*）遭過度正規化；特寫參考誘發頭身比例膨脹（*head-to-body scale inflation*） | Stage 0A 全書服裝聚類 + `BODY_SWAP` 過度干預服裝狀態；Pass 1 臉佔比高達 85% | → 於 V6.3 全面改預設 **100% `All-HEAD_SWAP`**，Pass 1 改 `768×768` 胸像留白 |
| **V6.3 / V6.3.1–3.2** | 邊界裁切誘發重複人臉偽影（*duplicate-face hallucination*）；`protect_mouth_zone` 矩形扣除破壞無遮蔽畫格之下顎輪廓；雙人漏女臉誤換配角 | 偏心裁切留白過大；矩形硬切遮罩過度粗暴；無女臉框時仍盲跑整格換頭 | 貼邊對稱收窄 + 三維幾何守門員；永久廢除矩形硬切改用實時 `YOLOv11m-Seg` 像素化遮蔽區實例分割模型；建立雙人鐵律 |
| **V6.3.3**（`Dataset A` 36 頁） | 臉太小／橫條壓扁（`p10.2`, `p34.2`）；側躺頭角誤判（`p25.2`, `p34.2`）；重疊男性排除遮罩過度侵蝕目標女臉核心（`p13.0`）；好成品誤殺（`p29.0`）；漏女臉（`p29.1`, `p30.2`）；整頁漏拆（`p36`） | 臉高上限寫死 `0.65` 且強用 1:1 畫布；0°/90° 分數相近誤判正立；男框外擴 25% 侵入女臉；長髮邊界硬切；未建檔男臉觸發 `extra_faces=1`；`MangaPanelSplit` 漏拆全出血右半頁 | 動態長寬比 + 上限 **`0.85`**；`resolve_v633_orientation`；擴邊升級；`allow_unboxed_male_face`；`rescue_female_face_box_qwen4`；Fix 6a/6b 補格 |
| **V6.4** | Pass 2 單格耗時偏高（均約 66s）；斜向近距離雙人重疊（*diagonal close-contact overlap*）之空間切分與邊界色帶明顯；救援格守門員誤綁男臉（`p30.2`） | `CFG=3.0` 每步雙倍前向；無快取跳層；單軸切割不適應斜向接觸；線性羽化邊緣感明顯 | `CFG=1.0` + T8 `BlockCache`/`Spectrum`（**`1.89×`** 提速）；2D Voronoi + Quintic Smoothstep + MKL + IGN 微抖動；`soften_inner_face_v64`；`pad_for_safe_aspect_v64`；已知男臉過濾 |
| **V6.4.1** | `p29.0` 近距離重疊特寫將右側配角誤判並替換為目標角色（男側重繪 `69%`）；Pass 3 誤配男臉；單卡切換易抖動 | 0° YOLO 漏抓右側男臉；重疊時舊裁切未截斷男臉且單側柔化女臉；Pass 3 無男框時全配女 Detailer | `rescue_male_boxes_fliph_v641`；重疊男臉中線截斷 + `>=8%` 關柔化 + 空間鎖定詞；`MangaSplitFaceSEGSByGender` `IoU<0.15` 防護；`--single-desktop` 五階段隔離 |
| **V6.4.2**（`Dataset B` 44 頁） | 快取命中致 Fix 5 `WinError 10061`（7 格）；`M=BODY_ONLY` 之 *lower-face occluded* 格與細長格（`p16.1`）誤走整格重繪；9 格 `CFG=1.0` 力道不足；`p27.2` 雙臉漏檢；`FEMALE_ONLY HEAD_SWAP` 吃 `dn=0.40`；仰躺漏判（`p42.2`）；`--hair-prompt` 誤切保留原髮型 | 磁碟快取未喚醒 `:18188`；`FULL_HEADSWAP` 條件未擋 `BOTH` 與極端長寬比；降噪政策只擋 `BODY_SWAP`；正則缺仰躺語意 | `ensure_qwen4_resident_online`；封鎖所有 `BOTH` 與極端長寬比整格換頭；`compute_face_swap_strength_v642`；`FULL_HEADSWAP` 納管多臉守門員；統一 `0.28/0.20/0.16` 降噪上限；新增 `--keep-orig-hair` 與 `--hair-schedule` |
| **V6.4.3** | `p28.1`、`p08.2`、`p32.1`、`p36.0` 卡在低換臉強度；初版 `sd<48`/`ec>0.25` 誤罰 `p41.1`；初版特寫去重洗掉 `p27.2` 誇張表情 | 幾何重抽與補強 `if/elif` 互斥且降 `LoRA=0.72` 造成**幾何滿分悖論**；過寬門檻誤殺已完成換臉但線條相近的畫格 | `weak_swap` 嚴格收緊為 **`struct_diff < 35.0`**；`select_best_pass2_attempt_v643` 重罰 `+0.80`；解除互斥觸發獨立 `boost3`（`CFG=2.5, LoRA=1.0, T8=False`）；撤回特寫去重保留 `SAFE_SKIP` |

### 5.2 Negative Results / What Did Not Work（負面實驗洞察與已放棄方案）

記錄失敗與主動撤回的設計，與記錄成功設計同樣重要，可防止後續迭代重複踩坑：

1. **為何全面放棄 `BODY_SWAP` 並改採預設 `All-HEAD_SWAP`**  
   早期 V6.2 嘗試在 Stage 0A 對全書進行服裝聚類、建立母版立繪庫並以 `BODY_SWAP` 統一服裝。然而在包含大量動態服裝形變（*dynamic garment deformation*）、複雜局部服飾變化（*complex local apparel variation*）、手持物件與多角色動作交錯（*multi-character action overlap*）的彩漫中，`BODY_SWAP` 傾向將原圖服飾狀態強行覆寫正規化（*over-regularization of apparel state*），且經常導致手部與身體透視崩壞。放棄 Stage 0A/母版/0b-2 並全面轉向 `All-HEAD_SWAP` 後，不僅保留原圖 100% 肢體動作與原始服飾細節連續性（*original apparel continuity*），亦顯著縮短整本前置處理時間。
2. **為何廢除矩形 `protect_mouth_zone` 硬切遮罩**  
   早期為避免編輯模型破壞下臉部保護區域，曾直接對臉部下半範圍套用水平矩形扣除。實測證明此粗暴啟發式會在大量無像素保護區之一般特寫／互動格中將女主下巴與臉頰水平切斷貼回原圖，形成明顯斷層。改由本機 `YOLOv11m-Seg Pixelated-Region Detector`（`conf=0.35`）即時偵測並只扣除真實像素化遮罩後，下臉完整性徹底恢復。
3. **為何明確拒絕寫實真人導向之 3D 校準與第二套大型 VLM**  
   在評估外部開源工作流組件時，我們明確排斥了三項不適用於消費級動漫管線的方案：
   - **3D 68 點朝向校正（`1k3d68.onnx`）**：針對真人照片訓練，在 2D 動漫大眼、極端仰角與誇張線稿下極易定位失準並拉歪臉型；
   - **真人衣物分割（`segformer_b2_clothes`）**：對漫畫黑白網點、色塊與局部繪製缺乏泛化能力，容易切破角色長髮邊緣；
   - **疊加第二套大型提示詞 VLM（例如 27B 級別模型）**：與現有常駐 `Qwen4-35B-A3B` 路由器功能重疊，在 16 GB 顯卡上只會引入額外模型抽換開銷與不穩定因素。
4. **為何主動撤回初版過寬的 `weak_swap` 門檻與大特寫嵌套框去重（V6.4.3）**  
   - 初版 V6.4.3 將 `weak_swap` 設為 `struct_diff < 48.0` 或 `edge_corr > 0.25`，導致 `p41.1` 中一張已自然換臉且比例精準（`hr=1.04x, sd=44.3`）的優秀候選 `guard_a2` 因保留原漫線條結構（`ec=0.424`）而遭誤罰，反被頭型略大（`hr=1.12x`）的 `guard_a1` 取代。收緊至 **`struct_diff < 35.0`** 後徹底避免誤傷穩圖。
   - 初版曾嘗試在幾何守門員中加入大特寫重疊嵌套框去重以放行 `p27.2` 進入 `FULL_HEADSWAP`（`p2=19.13s, sd: 0.0 → 52.1`）。但人工檢視對照圖條後證實，強行換頭反而洗掉了原漫超大特寫極具張力的誇張表情；因此我們**主動撤回該去重規則**，回歸保守的 `SAFE_SKIP`，將該格交由 Pass 3 `FEMALE_ONLY`（`LoRA_F=True, dn=0.28` + 女性 `FaceDetailer`）進行保留神韻的微幅精修。

---

## 6. Quantitative Evaluation & Case Studies（量化評估與代表案例分析）

### 6.1 11 格回歸加速基準測試（V6.3.3 vs V6.4）

表 4 摘錄自 `outputs/v64_regression/v64_vs_v633_summary.md`，評估開啟 `CFG=1.0` + `steps=25` + T8 `BlockCache`/`Spectrum`（`soften=0.25, local_color_match=0.35, pad_extreme_aspect=True`）於 `Dataset A` 11 處代表難例格之端到端耗時與模式變化。

| 測試案例 | V6.3.3 Pass 2 結果 | V6.4 Pass 2 結果 | V6.3.3 (s) | V6.4 (s) | 加速比 |
| :--- | :--- | :--- | ---: | ---: | ---: |
| `p10_2_small_face` | `CROP(0.81x,d=0.02,guard_a1)` | `CROP(0.95x,d=0.03,guard_a2)` | 125.65 | 94.31 | **1.33×** |
| `p13_0_male_overlap` | `CROP(1.08x,d=0.04)` | `CROP(1.05x,d=0.03,guard_a2)` | 41.36 | 43.16 | **0.96×** |
| `p14_2_hair_remnant` | `CROP(1.01x,d=0.05)` | `CROP(1.01x,d=0.05)` | 43.07 | 22.77 | **1.89×** |
| `p25_2_tilted_head` | `CROP(1.06x,d=0.11)` | `CROP(1.06x,d=0.09)` | 60.71 | 34.14 | **1.78×** |
| `p29_0_close_overlap` | `CROP(0.95x,d=0.04)` | `CROP(0.96x,d=0.03)` | 44.48 | 18.60 | **2.39×** |
| `p29_1_nofbox_rescue` | `CROP(no_yolo)` | `CROP(0.91x,d=0.12,guard_a1)` | 44.94 | 36.96 | **1.22×** |
| `p29_3_overlap_small_face` | `CROP(0.91x,d=0.03,guard_a1)` | `CROP(1.00x,d=0.04)` | 130.29 | 21.10 | **6.17×** |
| `p30_2_nofbox_rescue` | `SAFE_SKIP(drift=0.61,extra=1)` | `CROP(1.21x,d=0.24,guard_a1)` | 103.20 | 36.33 | **2.84×** |
| `p32_0_hair_seam` | `CROP(1.01x,d=0.07)` | `CROP(0.94x,d=0.15)` | 42.50 | 21.44 | **1.98×** |
| `p34_2_wide_closeup` | `FULL(1.06x,d=0.03)` | `FULL(0.98x,d=0.02,guard_a2)` | 52.57 | 38.40 | **1.37×** |
| `p36_right_rescued` | `CROP(1.02x,d=0.05)` | `CROP(1.01x,d=0.04)` | 42.30 | 19.27 | **2.20×** |
| **Pass 2 總計（11 格）** | — | — | **731.07** | **386.48** | **1.89×** |
| **Pass 3 總計（11 格）** | — | — | 350.43 | 360.71 | 0.97× |

實驗結果顯示，Pass 2 熱機一次過關單格耗時落於 **`18.60–22.77s`**（`p29_0`, `p29_3`, `p32_0`, `p36_right_rescued`, `p14_2`）。`p29_3` 更因不再需要觸發二次幾何重抽而達成 **`6.17×`** 加速；同時 `p30_2` 由原先因男臉污染誤判的 `SAFE_SKIP` 成功轉為有效換頭。

### 6.2 整本批次與定點修補耗時統計

表 5 彙整兩本真實漫畫資料集之執行規模與耗時紀錄。

| 資料集／任務 | 規模 | 執行模式／版本 | 成功率 | 總耗時 (s) | 備註 |
| :--- | :--- | :--- | :--- | ---: | :--- |
| **`Dataset A`**（36 頁漫畫） | 36 頁 / 123 格 | V6.3.3 歷史全本基準 | N/A | N/A | 早期單格耗時未歸檔於本機報表；收斂 11 處異常對應 6 大根因 |
| **`Dataset B`**（44 頁漫畫） | 44 頁 | 單卡 16 GB `--single-desktop` | 44 / 44（報告） | `6456.88` | 註：使用者提供之整本總耗時紀錄；單頁明細未保留於專案 `outputs/` |
| **`Dataset B` V6.4.2 定點修補** | 28 頁 / 43 目標格 | 單卡 16 GB（含後 14 頁切換低馬尾） | 43 / 43 目標格 | `6390.90` | 摘自 `book2_v642_patch_summary.md`（106.5 min）；含 2 格 Pass 2 快取沿用 |

### 6.3 代表案例定量對照（V6.4.1 / V6.4.2 / V6.4.3）

表 6 彙整具代表性之多角重疊、反悖論弱換臉修復與負面實驗驗證案例（數據來源：`v643_surgical_report.json` 與 `AI_GUIDE_DUAL_V6.md`）。

| 案例 ID | 資料集 | 問題類型／介入機制 | 修補前指標 | 修補後／最終指標 | P2 (s) | P3 (s) | 結論與觀察 |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| **`p29.0`** | `Dataset A` | 雙人近距離並排重疊（*dense dual-character overlap*）次要角色側臉漏檢（Flip-H + 中線截斷 + `soften=0` + 鎖定詞） | 男側誤換 `69%` | 女臉變動 `60.5 / 49%`；男側變動 **`0.0 / 0%`** | `18.60` | N/A | 根治雙人近距離重疊認錯對象問題 |
| **`p28.1`** | `Dataset B` | 幾何滿分悖論（初版 `boost_keep` 暴露 `+0.14` 卡死） | `sd=25.2`, `ec=0.346` | 校正前條帶 `25.4` (`ec=0.343`) → 定案最終修復 **`60.8 → Pass 3 62.5`** | `109.71` | `52.03` | 驗證解除 `if/elif` 與反悖論裁決必要性 |
| **`p32.1`** | `Dataset B` | 低馬尾換髮弱換臉（獨立 `boost3`） | `sd=29.9`, `ec=0.317` | **`sd=60.1`**, **`ec=0.183`** (`1.01x, d=0.07`) | `61.73` | `25.98` | 高強度重抽（關閉 T8）顯著拉升結構重繪 |
| **`p36.0`** | `Dataset B` | 低馬尾換髮弱換臉（獨立 `boost3`） | `sd=20.2`, `ec=0.603` | **`sd=41.5`**, **`ec=0.445`** (`1.04x, d=0.07`) | `64.46` | `29.09` | 突破高邊緣相關原圖鎖定，比例維持良好 |
| **`p08.2`** | `Dataset B` | 幾何悖論與 *lower-face occluded* 防護 | `sd=29.5`, `ec=0.435` | **`sd=47.4`**, **`ec=0.345`** (`0.71x, d=0.04`) | `37.60` | `23.57` | 避免原圖以 `1.00x` 假滿分勝出 |
| **`p34.1`** | `Dataset B` | 幾何悖論（`guard_a1 + boost3`） | `sd=33.3`, `ec=0.405` | `sd=37.8`, `ec=0.436` (`0.92x, d=0.01`) | `86.25` | `49.59` | 穩定跨越 `35.0` 門檻並維持極低位移 |
| **`p41.1`** | `Dataset B` | 門檻校正對照（初版誤罰 vs 收緊 `sd<35`） | `sd=44.3`, `ec=0.424` (`1.04x`) | `guard_a1`: `sd=56.9`, `ec=0.127` (`1.12x`) | `45.64` | `22.01` | 確認不應以 `ec>0.25` 誤罰比例精準的換臉圖 |
| **`p27.2`** | `Dataset B` | **負面實驗**：特寫嵌套框去重放行測試 | `SAFE_SKIP` (`sd=0.0, ec=1.0`) | `FULL`: `sd=52.1`, `ec=0.107` (`1.06x`) | `19.13` | `34.31` | 視覺檢驗洗掉誇張表情張力，已主動撤回並回歸 Pass 3 LoRA |

### 6.4 無 GPU 單元測試覆蓋摘要（`test_v6_dual_batch.py`）

全系統邏輯與回歸防護皆可於無 GPU、無網路環境下快速驗證。實測執行 **`test_v6_dual_batch.py`**，共 **11 組測試於 `0.196s` 內全數通過（`OK`）**：

| # | 測試函式名稱 | 驗證核心範圍 |
| :---: | :--- | :--- |
| 1 | `test_single_desktop_cli_flags` | 單張與整本 CLI `--single-desktop` 旗標預設與解析 |
| 2 | `test_comfy_free_vram_request_shape` | `POST /free` JSON 酬載格式與 `1.5s` 冷卻等待 |
| 3 | `test_single_desktop_preflight_skips_laptop` | 單卡 Preflight 檢查 27 節點／14 模型且完全不觸碰 `:8189` |
| 4 | `test_extract_json_object_variants` | Markdown 區塊與巢狀括號 VLM JSON 提取容錯 |
| 5 | `test_chunked_clustering_and_gap_smoothing` | 舊版 `BODY_SWAP` 分塊聚類與缺頁平滑相容性 |
| 6 | `test_assemble_master_reuse_vs_apparel_guard (legacy)` | `--allow-body-swap` 相容模式下之複雜服飾形變保留護欄（*apparel-state continuity guard*） |
| 7 | `test_v63_all_headswap_iron_rules_and_geometry_guard` | `All-HEAD_SWAP` 鐵律、貼邊對稱、雙臉硬失敗與遮罩無硬切 |
| 8 | `test_manifest_roundtrip_portable_and_cli_args` | `stage0_manifest.json` 搬移路徑可攜載入與舊模式遷移 |
| 9 | `test_v633_six_fixes_regression` | V6.3.3 六大修補（動態長寬比 `0.85`、方位自檢、男臉截斷、免誤殺、VLM 校驗、第 36 頁補格） |
| 10 | `test_v64_optimizations_and_rescue_guard` | `CFG=1.0` + T8 圖表、Turbo 旁路、Voronoi/Quintic、內臉柔化、安全填充、MKL、`p30.2` 與 `p29.0` Flip-H |
| 11 | `test_v642_book2_six_fixes_and_hair_schedule` | 封鎖 `BOTH`/細長格整格換頭、統一降噪上限、換臉強度、仰躺方位、`--hair-schedule`、反悖論裁決與 `p27.2` 保守防護 |

---

## 7. Limitations & Future Work（現有限制與未來方向）

儘管 V6.4.3 已在兩本完整彩漫上驗證高度穩定性，系統仍存在以下客觀限制與值得投入的研究方向：

1. **極小遠景臉與極重度遮擋臉**：當畫格中角色臉部小於 `16–24px` 或超過一半面積被前景色塊、手臂或 *lower-face occluded* 物件遮擋時，單階段 2D YOLO 與局部裁切容易遺失上下文線索，甚至在 `compute_face_swap_strength_v642` 中觸發豁免或退回 `SAFE_SKIP`。未來可探索結合低解析度整頁語意注意力或輕量漫畫專用關鍵點偵測器作為輔助錨點。
2. **跨頁動態連續髮型與配飾一致性**：現有 `--hair-schedule` 已能依頁碼區間精準切換離散髮型（如第 1–30 頁及肩直髮、第 31–44 頁低馬尾），但在髮量微幅增減、動作飄逸方向與跨格髮飾連貫性上仍仰賴單格條件編輯模型自行推斷。未來可在 Pass 1 與 Pass 2 之間導入跨頁參考影像快取（例如相鄰同場景頁之首張合格成圖作為次要條件）以提升連貫性。
3. **擴散步數壓縮與 Turbo LoRA 品質平衡**：目前 `QwenImage21BlockCacheT8` + `SpectrumT8` 已在 25 步設定下取得 `1.89×` 加速（熱機 `18.6–22.8s/格`）；程式碼亦已預留 8-step Turbo LoRA 自動切換邏輯。然而低步數蒸餾權重在雙人重疊邊界與強光影表情上的身份相似度仍有待系統性 A/B 量化評估（例如建立跨頁 ArcFace / 動漫特徵相似度基準），方能確認是否可在不損失守門員通過率的前提下將整本 44 頁處理時間自 `~1.8 小時` 進一步壓縮至 40 分鐘內。
4. **雙邊自動化節點與指標歸檔**：未來若進一步完善全自動批次實驗框架，建議將每一輪整本執行的 `stage0`、`pass1`、`pass2`、`pass3`、`stage5` 單頁耗時與最終 `struct_diff` 分佈統一結構化匯出至去敏化 JSON 指標報表，以便直接支持跨版本消融實驗（Ablation Study）分析。

---

*End of Technical Report — `manga-v6-dual` V6.4.3*
