# Manga V6.4.3 — Geometry-Guarded, VRAM-Isolated Multi-Stage Character Replacement

**面向消費級顯卡之幾何守門與顯存隔離多階段整本彩漫角色替換系統（V6.4.3 技術論文與架構展示）**

[![Architecture](https://img.shields.io/badge/Architecture-V6.4.3-blue)](#engineering-architecture)
[![VRAM](https://img.shields.io/badge/Consumer%20GPU-8GB%20%2F%2016GB-green)](#key-highlights)
[![Unit Tests](https://img.shields.io/badge/CPU%20Unit%20Tests-11%2F11%20Passing-brightgreen)](#documentation)

---

## 這個專案能幹嘛？（Plain-Language Overview）

簡單說，這是一套**「用家用顯卡就能全自動幫一整本彩色漫畫換主角」**的工程管線：

- **輸入**：一整本彩色漫畫（例如 35–45 頁、100+ 個分格）＋你要換上去的新角色設定
  1. **清文字、切畫格、找主角**：自動先把對話框／音效字遮起來，切出每個分格，並用視覺語言模型（VLM）辨識哪一格有目標角色、朝向哪裡、有沒有漏掉的臉。
  2. **只換臉和髮型，不動原圖靈魂**：保留原本的動作、服裝細節、構圖、對話框、音效字與其他配角，不亂改背景、也不會把旁邊的人誤換掉。
  3. **自己檢查有沒有換崩**：每一格換完都會跑「幾何比例＋換臉強度」雙重檢查——頭變太大、位置跑掉、長出重複臉，或是「偷懶沒換成功」，都會自動調整參數重抽或安全退回精修。
  4. **單張 16GB 顯卡也能穩跑整本**：不需要伺服器級顯卡；它會自動把大模型分段載入／卸載，也支援「桌機 16GB ＋ 筆電 8GB」雙機分工加速，中途斷掉也能斷點續跑。
- **輸出**：整本換完主角、且文字框／音效字／像素保護區原位無損還原的成品漫畫頁。

> *In short:* **V6.4.3** is an automated, consumer-GPU-friendly pipeline that replaces a target protagonist's face and hairstyle across an entire volume of color manga (35–45 pages, 100+ panels) while preserving poses, apparel continuity, speech bubbles, sound effects, protected pixelated regions, and secondary characters—backed by automated geometry/swap-strength verification and VRAM-isolated scheduling.

---

## 工程架構圖（Engineering Architecture）

```mermaid
flowchart TD
    IN["整本彩漫輸入 (35-45 頁 / 100+ 分格)"] --> S0

    subgraph S0["Stage 0 · 智慧切格與路由 (VLM + YOLO)"]
        direction LR
        S0A["清除文字層 + 分格切割"] --> S0B["純白誤切過濾 & 漏臉補格"]
        S0B --> S0C["Qwen4-35B-A3B MoE 路由器\n(性別 / 方位 / 漏臉座標救援)"]
    end

    S0 --> P1

    subgraph P1["Pass 1 · 目標角色參考生成 (Anima-2.0B)"]
        P1A["生成 768×768 留白胸像\n(支援 --hair-schedule 分頁換髮型)"]
    end

    P1 --> P2

    subgraph P2["Pass 2 · 局部換頭與雙重守門 (Qwen-Image 2.1 FP8)"]
        direction LR
        P2A["方位仲裁 / 側臉補框\n重疊中線截斷 / 安全比例填充"] --> P2B["CFG=1.0 + T8 快取加速\n(1.89× 提速 · 熱機 18-23s/格)"]
        P2B --> P2C["2D Voronoi 切割 + 五次平滑羽化\n+ MKL 色溫對齊 + 去色帶微抖動"]
        P2C --> P2D{"幾何守門 + 換臉強度檢查\n(Anti-Paradox 裁決)"}
        P2D -- "比例偏離 / 沒換成功" --> P2E["自動修正倍率或\nboost3 (CFG=2.5, 關 T8) 重抽"]
        P2E --> P2C
    end

    P2D -- "通過" --> P3

    subgraph P3["Pass 3 · 性別分流細節精修 (Anima-2.0B)"]
        P3A["無男框防誤配 (IoU < 0.15) · 統一降噪上限 (0.28/0.20/0.16)\n像素保護區零降噪 (noise_mask=0) · 逐頁 CPU 拼裝"]
    end

    P3 --> S5

    subgraph S5["Stage 5 · 原位無損還原"]
        S5A["5e 像素保護區回貼 + 4e 對話框 / 文字 / SFX 回貼"]
    end

    S5 --> OUT["最終成品頁 (pages/) · 支援斷點續跑"]

    subgraph GPU["底層顯卡排程模式 (擇一)"]
        direction LR
        G1["單卡 16GB 序列模式\nPhase 0→4 間強制 POST /free\n每套大模型全書只載入 1 次"]
        G2["雙機 16GB + 8GB 並行模式\n桌機跑 VLM / 編輯 · 筆電常駐 Anima\nSSH Loopback + 佇列重疊"]
    end

    S0 -.受排程管理.-> GPU
    P1 -.受排程管理.-> GPU
    P2 -.受排程管理.-> GPU
    P3 -.受排程管理.-> GPU
```

---

## Key Highlights

- **`1.89×` Pass 2 Acceleration**: Pairing `CFG=1.0` with two-stage CPU-cached `BlockCache` / `Spectrum` (T8) skipping reduces 11-case Pass 2 latency from `731.07s` to **`386.48s`** (warm single-panel latency: `18.60–22.77s`).
- **Consumer-GPU VRAM Isolation**: Supports both **Heterogeneous Dual-Machine Producer-Consumer** execution (16 GB + 8 GB via SSH loopback tunnel) and **Single-16GB 5-Phase Serial Isolation** (`POST /free` between phases, loading each foundation model once per volume). Completed a 44-page volume (`Dataset B`) in `6456.88s` (44/44 pages succeeded, reported) with zero VRAM thrashing.
- **Mathematically Grounded Compositing**: Aspect-safe padding (`[0.55, 1.85]`), dynamic reference scaling (face-height ceiling `0.85`), conditioning-only inner-face softening, 2D Euclidean **Voronoi** spatial ownership splitting, **Quintic Smoothstep** ($6w^5 - 15w^4 + 10w^3$) feathering, local **Monge-Kantorovich Linear (MKL)** color matching, and deterministic sub-1/255 IGN micro-dithering.
- **Anti-Paradox Verification Selector**: Combines a 3D head-geometry guard (`hr`, `drift`, `extra_faces`) with a structural swap-strength metric (`struct_diff`) to eliminate the *Identity-Collapse Paradox*, penalizing unswapped candidates (`struct_diff < 35.0`) by `+0.80` and invoking an independent high-strength retry (`CFG=2.5, LoRA=1.0, T8=False`) when needed.
- **Failure-Driven Design & Negative Results**: Documents the evolution from V6.0 to V6.4.3 alongside four key negative results (abandoning `BODY_SWAP`, abolishing rectangular lower-face slicing, rejecting photorealistic 3D 68-point alignment, and reverting over-broad thresholds / close-up deduplication).

---

## Documentation & Repository Contents

| Path | Description |
| :--- | :--- |
| **[`docs/PAPER_V643_TECHNICAL_REPORT.md`](docs/PAPER_V643_TECHNICAL_REPORT.md)** | Full technical report (~8,600 Traditional Chinese chars + English Title / Abstract / Keywords): mathematical formulations, Mermaid architecture & decision diagrams, failure-driven evolution table, quantitative benchmarks, case studies, and limitations. |
| **[`docs/ARCHITECTURE_GUIDE.md`](docs/ARCHITECTURE_GUIDE.md)** | Sanitized engineering & operations guide: five-stage contracts, dual-machine vs. single-GPU scheduling, hardware guardrails, checkpoint/resume specifications, and regression design checklist. |
| **[`src/v643_core_algorithms.py`](src/v643_core_algorithms.py)** | Self-contained CPU-only reference implementation (NumPy + Pillow) of the core V6.4.3 mathematical algorithms: Voronoi/Quintic mask splitting, MKL color matching + IGN dithering, safe-aspect padding, scale matching, orientation arbitration, Flip-H inverse mapping, geometry guard, swap strength, and anti-paradox selector. |
| **[`tests/test_v643_core_algorithms.py`](tests/test_v643_core_algorithms.py)** | CPU-only `unittest` suite verifying every core algorithm with synthetic inputs. |
| **[`workflows/`](workflows/)** | 7 sanitized ComfyUI API workflow JSON templates preserving complete node topology with standardized placeholders (`<MODEL>`, `<LORA>`, `<PROMPT>`). |

---

## Academic & Public Disclosure Notice

This public repository is an **academic documentation, sanitized workflow topology, and core-algorithm showcase**. Production orchestration scripts containing environment-specific settings, raw prompt strings, local filesystem paths, and dataset imagery are intentionally omitted. All dataset identifiers (`Dataset A` — 36 pages / 123 panels; `Dataset B` — 44 pages), model checkpoint names, and case descriptions have been anonymized and standardized to neutral computer-vision terminology.
