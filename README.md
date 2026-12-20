# Manga V6.4.3 — Geometry-Guarded, VRAM-Isolated Multi-Stage Character Replacement

**面向消費級顯卡之幾何守門與顯存隔離多階段整本彩漫角色替換系統（V6.4.3 技術論文與架構展示）**

[![Architecture](https://img.shields.io/badge/Architecture-V6.4.3-blue)](#overview)
[![VRAM](https://img.shields.io/badge/Consumer%20GPU-8GB%20%2F%2016GB-green)](#key-highlights)
[![Unit Tests](https://img.shields.io/badge/CPU%20Unit%20Tests-11%2F11%20Passing-brightgreen)](#documentation)

---

## Overview

**V6.4.3** is a five-stage, geometry-guarded, VRAM-isolated orchestration architecture for identity-consistent character replacement across full-volume color manga on consumer-grade GPUs (8–16 GB VRAM). It combines a resident vision-language router (`Qwen4-35B-A3B MoE Vision-Language Router (Q5_K_M)`), a bust-shot identity reference generator (`Anima-2.0B Diffusion Backbone`), a conditional head-editing diffusion model (`Qwen-Image 2.1 (FP8)` with `Head-Swap LoRA v1.1`), gender-routed refinement detailers, and pixel-exact restoration stages.

本倉庫收錄 **V6.4.3** 系統架構之完整技術報告（arXiv Technical Report 規格）與去敏化工程架構指南，系統性地記錄如何於消費級顯存限制下克服非寫實跨角度幾何變形、多角色近距離重疊誤換、文字層與像素化特殊保護區無損還原，以及多模型顯存抖動瓶頸。

---

## Key Highlights

- **`1.89×` Pass 2 Acceleration**: Pairing `CFG=1.0` with two-stage CPU-cached `BlockCache` / `Spectrum` (T8) skipping reduces 11-case Pass 2 latency from `731.07s` to **`386.48s`** (warm single-panel latency: `18.60–22.77s`).
- **Consumer-GPU VRAM Isolation**: Supports both **Heterogeneous Dual-Machine Producer-Consumer** execution (16 GB + 8 GB via SSH loopback tunnel) and **Single-16GB 5-Phase Serial Isolation** (`POST /free` between phases, loading each foundation model once per volume). Completed a 44-page volume (`Dataset B`) in `6456.88s` (44/44 pages succeeded, reported) with zero VRAM thrashing.
- **Mathematically Grounded Compositing**: Aspect-safe padding (`[0.55, 1.85]`), dynamic reference scaling (face-height ceiling `0.85`), conditioning-only inner-face softening, 2D Euclidean **Voronoi** spatial ownership splitting, **Quintic Smoothstep** ($6w^5 - 15w^4 + 10w^3$) feathering, local **Monge-Kantorovich Linear (MKL)** color matching, and deterministic sub-1/255 IGN micro-dithering.
- **Anti-Paradox Verification Selector**: Combines a 3D head-geometry guard (`hr`, `drift`, `extra_faces`) with a structural swap-strength metric (`struct_diff`) to eliminate the *Identity-Collapse Paradox*, penalizing unswapped candidates (`struct_diff < 35.0`) by `+0.80` and invoking an independent high-strength retry (`CFG=2.5, LoRA=1.0, T8=False`) when needed.
- **Failure-Driven Design & Negative Results**: Documents the evolution from V6.0 to V6.4.3 alongside four key negative results (abandoning `BODY_SWAP`, abolishing rectangular lower-face slicing, rejecting photorealistic 3D 68-point alignment, and reverting over-broad thresholds / close-up deduplication).

---

## Documentation

| Document | Description |
| :--- | :--- |
| **[`docs/PAPER_V643_TECHNICAL_REPORT.md`](docs/PAPER_V643_TECHNICAL_REPORT.md)** | Full technical report (~8,600 Traditional Chinese chars + English Title / Abstract / Keywords): mathematical formulations, Mermaid architecture & decision diagrams, failure-driven evolution table, quantitative benchmarks, case studies, and limitations. |
| **[`docs/ARCHITECTURE_GUIDE.md`](docs/ARCHITECTURE_GUIDE.md)** | Sanitized engineering & operations guide: five-stage contracts, dual-machine vs. single-GPU scheduling, hardware guardrails, checkpoint/resume specifications, and regression design checklist. |

---

## Academic & Public Disclosure Notice

This public repository is an **academic documentation and architecture showcase**. Proprietary/production orchestration scripts, raw prompt templates, local filesystem paths, and dataset imagery are intentionally omitted. All dataset identifiers (`Dataset A` — 36 pages / 123 panels; `Dataset B` — 44 pages), model checkpoint names, and case descriptions have been anonymized and standardized to neutral computer-vision terminology.
