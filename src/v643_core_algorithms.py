# -*- coding: utf-8 -*-
"""V6.4.3 Pure Geometric, Compositing, and Verification Algorithms.

Self-contained CPU-only reference implementation (Python + NumPy + Pillow) of the
core mathematical formulations described in docs/PAPER_V643_TECHNICAL_REPORT.md.
Contains no model weights, network calls, prompt templates, or ComfyUI dependencies.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np
from PIL import Image, ImageFilter

ORIENT_TO_CW_DEG = {"UPRIGHT": 0, "HEAD_LEFT": 90, "HEAD_RIGHT": 270, "UPSIDE_DOWN": 180}
CW_DEG_TO_ORIENT = {0: "UPRIGHT", 90: "HEAD_LEFT", 180: "UPSIDE_DOWN", 270: "HEAD_RIGHT"}


def rot_norm_box_cw(norm_box: list[float], cw_deg: int) -> list[float]:
    """Rotates a normalized [x1, y1, x2, y2] bounding box clockwise by multiples of 90 deg."""
    x1, y1, x2, y2 = [float(v) for v in norm_box]
    deg = int(cw_deg) % 360
    if deg == 90:
        rx1, ry1, rx2, ry2 = 1.0 - y2, x1, 1.0 - y1, x2
    elif deg == 270:
        rx1, ry1, rx2, ry2 = y1, 1.0 - x2, y2, 1.0 - x1
    elif deg == 180:
        rx1, ry1, rx2, ry2 = 1.0 - x2, 1.0 - y2, 1.0 - x1, 1.0 - y1
    else:
        rx1, ry1, rx2, ry2 = x1, y1, x2, y2
    return [min(rx1, rx2), min(ry1, ry2), max(rx1, rx2), max(ry1, ry2)]


def box_iou(b1: list[float], b2: list[float]) -> float:
    """Computes Intersection-over-Union (IoU) of two [x1, y1, x2, y2] boxes."""
    ix1 = max(float(b1[0]), float(b2[0]))
    iy1 = max(float(b1[1]), float(b2[1]))
    ix2 = min(float(b1[2]), float(b2[2]))
    iy2 = min(float(b1[3]), float(b2[3]))
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    a1 = max(0.0, float(b1[2]) - float(b1[0])) * max(0.0, float(b1[3]) - float(b1[1]))
    a2 = max(0.0, float(b2[2]) - float(b2[0])) * max(0.0, float(b2[3]) - float(b2[1]))
    return inter / max(1e-6, a1 + a2 - inter)


def _norm_box_from_face_dict(b: dict[str, float]) -> list[float]:
    return [b["cx"] - b["w"] * 0.5, b["cy"] - b["h"] * 0.5, b["cx"] + b["w"] * 0.5, b["cy"] + b["h"] * 0.5]


def pick_matching_face(
    orig_norm_box: list[float] | None,
    boxes: list[dict[str, float]],
) -> dict[str, float] | None:
    """Selects the candidate face box closest to orig_norm_box (or largest if None)."""
    if not boxes:
        return None
    if orig_norm_box is None:
        return max(boxes, key=lambda b: b["a"])
    ocx = (orig_norm_box[0] + orig_norm_box[2]) * 0.5
    ocy = (orig_norm_box[1] + orig_norm_box[3]) * 0.5
    return min(boxes, key=lambda b: (b["cx"] - ocx) ** 2 + (b["cy"] - ocy) ** 2)


def compute_head_crop_box(
    face_box_px: list[float],
    img_w: int,
    img_h: int,
    secondary_boxes_px: list[list[float]],
    expand_x: float = 2.6,
    expand_top: float = 1.65,
    expand_bot: float = 1.35,
) -> tuple[int, int, int, int]:
    """Computes balanced head crop box with edge-symmetry, vertical relief, and overlap truncation."""
    x1, y1, x2, y2 = face_box_px
    fw = max(16.0, x2 - x1)
    fh = max(16.0, y2 - y1)
    cx = (x1 + x2) * 0.5
    cy = (y1 + y2) * 0.5
    side = max(fw, fh)
    half_w = max(fw * expand_x * 0.5, side * (expand_x * 0.44))
    top_ext = max(fh * expand_top * 0.5, side * (expand_top * 0.56))
    bot_ext = max(fh * expand_bot * 0.5, side * (expand_bot * 0.56))
    raw_cx1 = cx - half_w
    raw_cx2 = cx + half_w
    cx1 = max(0, int(round(raw_cx1)))
    cy1 = max(0, int(round(cy - top_ext)))
    cx2 = min(img_w, int(round(raw_cx2)))
    cy2 = min(img_h, int(round(cy + bot_ext)))

    # Edge-hugging symmetry guard
    if raw_cx1 < 0 and raw_cx2 <= img_w:
        left_span = cx
        cx2 = min(cx2, int(round(x2 + max(fw * 0.48, left_span * 0.70))))
    elif raw_cx2 > img_w and raw_cx1 >= 0:
        right_span = img_w - cx
        cx1 = max(cx1, int(round(x1 - max(fw * 0.48, right_span * 0.70))))

    # Vertical border relief (prevents choking face height > 0.68 of crop height)
    cur_ch = max(1, cy2 - cy1)
    if (fh / cur_ch) > 0.68:
        desired_ch = int(round(fh / 0.62))
        if cy1 == 0 and cy2 < img_h:
            cy2 = min(img_h, max(cy2, desired_ch))
        elif cy2 == img_h and cy1 > 0:
            cy1 = max(0, min(cy1, img_h - desired_ch))

    # Secondary-character overlap truncation (V6.4.1)
    for sx1, sy1, sx2, sy2 in secondary_boxes_px:
        sw = max(16.0, sx2 - sx1)
        sh = max(16.0, sy2 - sy1)
        scx = (sx1 + sx2) * 0.5
        scy = (sy1 + sy2) * 0.5
        margin = max(8.0, fw * 0.25)
        tight_pad_x = max(8.0, fw * 0.08)
        tight_pad_y = max(8.0, fh * 0.08)
        if sx1 > x2 + margin and cx2 > sx1:
            cx2 = max(int(round(x2 + margin)), int(round(sx1 - 4)))
        elif sx2 < x1 - margin and cx1 < sx2:
            cx1 = min(int(round(x1 - margin)), int(round(sx2 + 4)))
        elif abs(scx - cx) >= abs(scy - cy) and abs(scy - cy) < (fh * 0.85 + sh * 0.5):
            if scx > cx:
                cut_r = max(x2 + tight_pad_x, sx1 - 4.0) if sx1 >= x2 else max(x2 + tight_pad_x, scx - sw * 0.22)
                cx2 = min(cx2, int(round(cut_r)))
            else:
                cut_l = min(x1 - tight_pad_x, sx2 + 4.0) if sx2 <= x1 else min(x1 - tight_pad_x, scx + sw * 0.22)
                cx1 = max(cx1, int(round(cut_l)))

        if sy1 > y2 + margin and cy2 > sy1 and abs(scx - cx) < (half_w + sw * 0.5):
            cy2 = max(int(round(y2 + margin)), int(round(sy1 - 4)))
        elif sy2 < y1 - margin and cy1 < sy2 and abs(scx - cx) < (half_w + sw * 0.5):
            cy1 = min(int(round(y1 - margin)), int(round(sy2 + 4)))
        elif abs(scy - cy) > abs(scx - cx) and abs(scx - cx) < (fw * 0.85 + sw * 0.5):
            if scy > cy:
                cut_b = max(y2 + tight_pad_y, sy1 - 4.0) if sy1 >= y2 else max(y2 + tight_pad_y, scy - sh * 0.22)
                cy2 = min(cy2, int(round(cut_b)))
            else:
                cut_t = min(y1 - tight_pad_y, sy2 + 4.0) if sy2 <= y1 else min(y1 - tight_pad_y, scy + sh * 0.22)
                cy1 = max(cy1, int(round(cut_t)))

    cx1 = max(0, min(cx1, img_w - 32))
    cy1 = max(0, min(cy1, img_h - 32))
    cx2 = min(img_w, max(cx2, cx1 + 32))
    cy2 = min(img_h, max(cy2, cy1 + 32))
    return cx1, cy1, cx2, cy2


def soften_inner_face_v64(
    crop_im: Image.Image,
    local_face_box: list[float] | None,
    strength: float = 0.25,
) -> Image.Image:
    """Applies Gaussian softening strictly inside the inner-face ellipse of the conditioning image."""
    s = max(0.0, min(0.85, float(strength)))
    if s <= 1e-4 or local_face_box is None or len(local_face_box) < 4:
        return crop_im
    rgb = crop_im.convert("RGB")
    w, h = rgb.size
    x1, y1, x2, y2 = [float(v) for v in local_face_box]
    fw = max(16.0, x2 - x1)
    fh = max(16.0, y2 - y1)
    cx = (x1 + x2) * 0.5
    cy = y1 + fh * 0.52

    blur_r = max(1.5, min(14.0, fw * 0.045))
    blurred = rgb.filter(ImageFilter.GaussianBlur(radius=blur_r))

    yy, xx = np.ogrid[:h, :w]
    dx = (xx - cx) / max(8.0, 0.42 * fw)
    dy = (yy - cy) / max(8.0, 0.42 * fh)
    weight = np.clip((1.0 - dx * dx - dy * dy) * 2.5, 0.0, 1.0).astype(np.float32) * s

    arr = np.asarray(rgb, dtype=np.float32)
    b_arr = np.asarray(blurred, dtype=np.float32)
    out = arr + weight[..., None] * (b_arr - arr)
    return Image.fromarray(out.clip(0.0, 255.0).round().astype(np.uint8), mode="RGB")


def pad_for_safe_aspect_v64(
    im: Image.Image,
    min_aspect: float = 0.55,
    max_aspect: float = 1.85,
) -> tuple[Image.Image, dict[str, int]]:
    """Contain-pads extreme aspect ratios into [min_aspect, max_aspect] to avoid spatial squishing."""
    rgb = im.convert("RGB")
    w, h = rgb.size
    aspect = float(w) / max(1.0, float(h))
    if min_aspect <= aspect <= max_aspect:
        return rgb, {
            "padded": 0, "left": 0, "top": 0,
            "orig_w": w, "orig_h": h, "pad_w": w, "pad_h": h,
        }
    if aspect > max_aspect:
        pad_w = w
        pad_h = max(h, int(round(w / max_aspect)))
        left = 0
        top = (pad_h - h) // 2
    else:
        pad_h = h
        pad_w = max(w, int(round(h * min_aspect)))
        left = (pad_w - w) // 2
        top = 0
    canvas = Image.new("RGB", (pad_w, pad_h), (0, 0, 0))
    canvas.paste(rgb, (left, top))
    return canvas, {
        "padded": 1, "left": int(left), "top": int(top),
        "orig_w": int(w), "orig_h": int(h), "pad_w": int(pad_w), "pad_h": int(pad_h),
    }


def unpad_from_safe_aspect_v64(out_im: Image.Image, pad_info: dict[str, int]) -> Image.Image:
    """Restores the exact original content region from a safe-aspect-padded output."""
    rgb = out_im.convert("RGB")
    orig_w = max(1, int(pad_info["orig_w"]))
    orig_h = max(1, int(pad_info["orig_h"]))
    if not pad_info.get("padded", 0):
        return rgb.resize((orig_w, orig_h), Image.Resampling.LANCZOS)
    ow, oh = rgb.size
    pad_w = max(1, int(pad_info["pad_w"]))
    pad_h = max(1, int(pad_info["pad_h"]))
    left = max(0, int(round(pad_info["left"] * ow / pad_w)))
    top = max(0, int(round(pad_info["top"] * oh / pad_h)))
    right = min(ow, max(left + 1, int(round((pad_info["left"] + orig_w) * ow / pad_w))))
    bottom = min(oh, max(top + 1, int(round((pad_info["top"] + orig_h) * oh / pad_h))))
    return rgb.crop((left, top, right, bottom)).resize((orig_w, orig_h), Image.Resampling.LANCZOS)


def mkl_color_match(target_rgb: np.ndarray, ref_rgb: np.ndarray, strength: float) -> np.ndarray:
    """Applies Monge-Kantorovich Linear (MKL) covariance-aligned color transfer."""
    if strength <= 0.0:
        return target_rgb
    t = target_rgb.astype(np.float64) / 255.0
    r = ref_rgb.astype(np.float64) / 255.0
    if t.shape[:2] != r.shape[:2]:
        r_pil = Image.fromarray(ref_rgb).resize((t.shape[1], t.shape[0]), Image.Resampling.BILINEAR)
        r = np.asarray(r_pil, dtype=np.float64) / 255.0
    x0 = t.reshape(-1, 3)
    x1 = r.reshape(-1, 3)
    mu0, mu1 = x0.mean(axis=0), x1.mean(axis=0)
    a = np.cov(x0, rowvar=False) + 1e-6 * np.eye(3)
    b = np.cov(x1, rowvar=False) + 1e-6 * np.eye(3)
    eigvals, eigvecs = np.linalg.eigh(a)
    eigvals = np.maximum(eigvals, 1e-8)
    a_half = eigvecs @ np.diag(np.sqrt(eigvals)) @ eigvecs.T
    a_inv_half = eigvecs @ np.diag(1.0 / np.sqrt(eigvals)) @ eigvecs.T
    m = a_half @ b @ a_half
    m_vals, m_vecs = np.linalg.eigh(m)
    m_vals = np.maximum(m_vals, 1e-8)
    m_half = m_vecs @ np.diag(np.sqrt(m_vals)) @ m_vecs.T
    t_mat = a_inv_half @ m_half @ a_inv_half
    matched = (x0 - mu0) @ t_mat + mu1
    blended = x0 * (1.0 - strength) + matched * strength
    return np.clip(blended.reshape(t.shape) * 255.0, 0.0, 255.0).round().astype(np.uint8)


def composite_head_patch_v64(
    orig_up_np: np.ndarray,
    crop_patch_im: Image.Image,
    crop_box: tuple[int, int, int, int],
    mask: np.ndarray,
    local_color_match: float = 0.35,
) -> Image.Image:
    """Composites an edited head patch with local MKL color matching and deterministic IGN dithering."""
    cx1, cy1, cx2, cy2 = crop_box
    full_patch_np = orig_up_np.copy()
    patch_u8 = np.asarray(crop_patch_im.convert("RGB"), dtype=np.uint8)
    orig_crop_u8 = orig_up_np[cy1:cy2, cx1:cx2].clip(0.0, 255.0).astype(np.uint8)

    cm_str = max(0.0, min(0.85, float(local_color_match)))
    if cm_str > 1e-4 and patch_u8.size > 0 and orig_crop_u8.size > 0:
        try:
            patch_u8 = mkl_color_match(patch_u8, orig_crop_u8, cm_str)
        except Exception:
            pass

    full_patch_np[cy1:cy2, cx1:cx2] = patch_u8.astype(np.float32)
    m3 = mask[..., None]
    blended = orig_up_np * (1.0 - m3) + full_patch_np * m3

    trans = (mask > 0.0) & (mask < 1.0)
    if np.any(trans):
        h, w = mask.shape
        xs = np.arange(w, dtype=np.float64)[None, :]
        ys = np.arange(h, dtype=np.float64)[:, None]
        dither = np.mod(52.9829189 * np.mod(xs * 0.06711056 + ys * 0.00583715, 1.0), 1.0).astype(np.float32)
        upper = np.maximum(orig_up_np, full_patch_np)
        blended = np.where(trans[..., None], np.minimum(blended + dither[..., None], upper), blended)

    return Image.fromarray(blended.clip(0.0, 255.0).astype(np.uint8), mode="RGB")


def build_head_paste_mask(
    img_w: int,
    img_h: int,
    target_box_px: list[float],
    crop_box: tuple[int, int, int, int],
    secondary_boxes_px: list[list[float]],
    protected_boxes_px: list[list[float]] | None = None,
    protected_mask_u8: np.ndarray | None = None,
) -> np.ndarray:
    """Builds paste mask with Quintic Smoothstep feathering, 2D Voronoi splitting, and protected-region exclusion."""
    cx1, cy1, cx2, cy2 = crop_box
    x1, y1, x2, y2 = target_box_px
    fw = max(16.0, x2 - x1)
    fh = max(16.0, y2 - y1)
    cw = max(1, cx2 - cx1)
    ch = max(1, cy2 - cy1)

    mask = np.zeros((img_h, img_w), dtype=np.float32)

    pad_x = min(44, max(12, int(cw * 0.10)))
    pad_y = min(44, max(12, int(ch * 0.10)))
    pad_x_l = max(4, min(pad_x, max(4, int(x1 - cx1)))) if cx1 > 0 else 0
    pad_x_r = max(4, min(pad_x, max(4, int(cx2 - x2)))) if cx2 < img_w else 0
    pad_y_t = max(4, min(pad_y, max(4, int(y1 - cy1)))) if cy1 > 0 else 0
    pad_y_b = max(4, min(pad_y, max(4, int(cy2 - y2)))) if cy2 < img_h else 0

    def _quintic(v: np.ndarray) -> np.ndarray:
        c = np.clip(v, 0.0, 1.0)
        return c * c * c * (c * (c * 6.0 - 15.0) + 10.0)

    wx = np.ones(cw, dtype=np.float32)
    pos_x = np.arange(cw, dtype=np.float32)
    if pad_x_l > 0:
        wx = np.minimum(wx, pos_x / float(pad_x_l))
    if pad_x_r > 0:
        wx = np.minimum(wx, (cw - 1.0 - pos_x) / float(pad_x_r))
    wx = _quintic(wx)

    wy = np.ones(ch, dtype=np.float32)
    pos_y = np.arange(ch, dtype=np.float32)
    if pad_y_t > 0:
        wy = np.minimum(wy, pos_y / float(pad_y_t))
    if pad_y_b > 0:
        wy = np.minimum(wy, (ch - 1.0 - pos_y) / float(pad_y_b))
    wy = _quintic(wy)

    mask[cy1:cy2, cx1:cx2] = wy[:, None] * wx[None, :]

    # 2D Euclidean Voronoi multi-character ownership splitting
    if secondary_boxes_px:
        tcx = (x1 + x2) * 0.5
        tcy = (y1 + y2) * 0.5
        s_excl = np.zeros((img_h, img_w), dtype=np.uint8)
        tight_contact = False
        yy_full, xx_full = np.ogrid[:img_h, :img_w]
        t_core = (((xx_full - tcx) / max(8.0, fw * 0.34)) ** 2 + ((yy_full - tcy) / max(8.0, fh * 0.34)) ** 2) <= 1.0
        for sx1, sy1, sx2, sy2 in secondary_boxes_px:
            sw, sh = max(16.0, sx2 - sx1), max(16.0, sy2 - sy1)
            scx = (sx1 + sx2) * 0.5
            scy = (sy1 + sy2) * 0.5
            ex1 = max(0, int(round(sx1 - sw * 0.22)))
            ey1 = max(0, int(round(sy1 - sh * 0.28)))
            ex2 = min(img_w, int(round(sx2 + sw * 0.22)))
            ey2 = min(img_h, int(round(sy2 + sh * 0.20)))
            if ex2 <= ex1 or ey2 <= ey1:
                continue
            sub_y, sub_x = np.ogrid[ey1:ey2, ex1:ex2]
            d_sec_sq = (sub_x - scx) ** 2 + (sub_y - scy) ** 2
            d_tgt_sq = (sub_x - tcx) ** 2 + (sub_y - tcy) ** 2
            voronoi_sec = d_sec_sq < d_tgt_sq
            if not np.all(voronoi_sec):
                tight_contact = True
            keep_sec = voronoi_sec & (~t_core[ey1:ey2, ex1:ex2])
            s_excl[ey1:ey2, ex1:ex2] = np.maximum(s_excl[ey1:ey2, ex1:ex2], keep_sec.astype(np.uint8) * 255)
        if s_excl.max() > 0:
            blur_r = 3.5 if tight_contact else 6.0
            s_excl_f = np.asarray(
                Image.fromarray(s_excl).filter(ImageFilter.GaussianBlur(radius=blur_r)),
                dtype=np.float32,
            ) / 255.0
            mask *= (1.0 - s_excl_f)

    # Pixel-level protected region subtraction (never horizontally slices lower face)
    has_prot_mask = (
        protected_mask_u8 is not None
        and protected_mask_u8.shape == (img_h, img_w)
        and int(protected_mask_u8.max()) > 0
    )
    if (protected_boxes_px and len(protected_boxes_px) > 0) or has_prot_mask:
        pm_u8 = np.zeros((img_h, img_w), dtype=np.uint8)
        if has_prot_mask and protected_mask_u8 is not None:
            pm_u8 = np.maximum(pm_u8, protected_mask_u8.astype(np.uint8))
        for bx1, by1, bx2, by2 in (protected_boxes_px or []):
            pm_u8[max(0, int(by1)):min(img_h, int(by2)), max(0, int(bx1)):min(img_w, int(bx2))] = 255
        if pm_u8.max() > 0:
            pm_u8 = np.asarray(Image.fromarray(pm_u8).filter(ImageFilter.MaxFilter(size=17))).copy()
            pm_f = np.asarray(
                Image.fromarray(pm_u8).filter(ImageFilter.GaussianBlur(radius=7.0)),
                dtype=np.float32,
            ) / 255.0
            mask *= (1.0 - pm_f)

    return np.clip(mask, 0.0, 1.0)


def make_scale_matched_ref(
    ref_im: Image.Image,
    target_face_h_frac: float,
    face_boxes_src: list[dict[str, float]],
    extra_scale_mult: float = 1.0,
    canvas_size: int = 768,
    target_aspect: float = 1.0,
) -> tuple[Image.Image, dict[str, float]]:
    """Builds an aspect-matched, scale-aligned reference canvas (face-height ceiling 0.85)."""
    ref_rgb = ref_im.convert("RGB")
    rw, rh = ref_rgb.size

    aspect = max(0.45, min(2.60, float(target_aspect or 1.0)))
    area = float(canvas_size * canvas_size)
    cw = max(384, int(round(((area * aspect) ** 0.5) / 16.0)) * 16)
    ch = max(384, int(round(((area / aspect) ** 0.5) / 16.0)) * 16)

    if not face_boxes_src:
        return ref_rgb.resize((cw, ch), Image.Resampling.LANCZOS), {
            "src_fh": 0.0, "scale": 1.0, "desired_fh": round(target_face_h_frac, 3),
            "canvas_w": float(cw), "canvas_h": float(ch),
        }

    fb = max(face_boxes_src, key=lambda b: b["a"])
    src_fh_px = max(16.0, fb["h"] * rh)
    desired_fh = max(0.20, min(0.85, target_face_h_frac * extra_scale_mult))
    scale = max(0.25, min(1.50, (desired_fh * ch) / src_fh_px))

    arr = np.asarray(ref_rgb)
    corners = np.concatenate([arr[:8, :8].reshape(-1, 3), arr[:8, -8:].reshape(-1, 3)], axis=0)
    bg_color = tuple(int(round(v)) for v in np.median(corners, axis=0))

    canvas = Image.new("RGB", (cw, ch), bg_color)
    new_w = max(64, int(round(rw * scale)))
    new_h = max(64, int(round(rh * scale)))
    scaled = ref_rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)

    paste_x = int(round(cw * 0.5 - fb["cx"] * new_w))
    target_cy_ratio = 0.48 if desired_fh >= 0.72 else 0.42
    paste_y = int(round(ch * target_cy_ratio - fb["cy"] * new_h))
    if new_h <= ch and desired_fh < 0.72:
        paste_y = max(0, min(ch - new_h, paste_y))
    canvas.paste(scaled, (paste_x, paste_y))
    return canvas, {
        "src_fh": round(fb["h"], 3), "scale": round(scale, 3),
        "desired_fh": round(desired_fh, 3), "canvas_w": float(cw), "canvas_h": float(ch),
    }


def resolve_v633_orientation(
    current_orient: str,
    pose_caption: str,
    angle_scores: dict[int, float],
) -> tuple[int, str]:
    """Cross-checks semantic pose cues with 4-angle face detector confidences."""
    cur_deg = ORIENT_TO_CW_DEG.get(current_orient, 0)
    if cur_deg != 0:
        return cur_deg, current_orient

    txt = (pose_caption or "").lower()
    cue_deg: int | None = None
    if re.search(r"\b(head pointing left|reclining[^.]*left)\b", txt):
        cue_deg = 90
    elif re.search(r"\b(head pointing right|reclining[^.]*right)\b", txt):
        cue_deg = 270
    elif re.search(r"\b(upside[- ]down|head pointing down)\b", txt):
        cue_deg = 180

    scores = {int(k): float(v) for k, v in angle_scores.items()}
    s0 = scores.get(0, 0.0)
    chosen_deg = 0
    reclining_cue = bool(re.search(r"\b(supine|reclining|lying on her back|lying on her side|lying down)\b", txt))
    if cue_deg is not None and scores.get(cue_deg, 0.0) >= 0.70 and scores.get(cue_deg, 0.0) >= (s0 - 0.08):
        chosen_deg = cue_deg
    elif reclining_cue:
        best_side = max((90, 270), key=lambda d: scores.get(d, 0.0))
        if scores.get(best_side, 0.0) >= 0.70 and scores.get(best_side, 0.0) >= (s0 - 0.06):
            chosen_deg = best_side
    elif s0 < 0.45:
        best_alt = max((90, 180, 270), key=lambda d: scores.get(d, 0.0))
        if scores.get(best_alt, 0.0) >= 0.65 and scores.get(best_alt, 0.0) >= (s0 + 0.25):
            chosen_deg = best_alt

    return chosen_deg, CW_DEG_TO_ORIENT[chosen_deg]


def filter_nested_blank_panels(
    clean_page_im: Image.Image,
    bboxes: list[tuple[int, int, int, int]],
) -> list[int]:
    """Filters pure-white cutout boxes nested inside a larger panel (Stage 0 Fix 6a)."""
    arr = np.asarray(clean_page_im.convert("RGB"), dtype=np.float32)
    h, w = arr.shape[:2]
    kept: list[int] = []
    for i, (x1, y1, x2, y2) in enumerate(bboxes):
        area_i = max(1, (x2 - x1) * (y2 - y1))
        nested_in_larger = False
        for j, (ox1, oy1, ox2, oy2) in enumerate(bboxes):
            if i == j:
                continue
            area_j = max(1, (ox2 - ox1) * (oy2 - oy1))
            if area_j <= area_i * 1.15:
                continue
            ix1, iy1 = max(x1, ox1), max(y1, oy1)
            ix2, iy2 = min(x2, ox2), min(y2, oy2)
            inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
            if (inter / float(area_i)) >= 0.85:
                nested_in_larger = True
                break
        if nested_in_larger:
            sub = arr[max(0, y1):min(h, y2), max(0, x1):min(w, x2)]
            if sub.size > 0 and float(sub.mean()) > 246.0:
                continue
        kept.append(i)
    return kept


def detect_uncovered_face_panels(
    clean_page_im: Image.Image,
    existing_bboxes: list[tuple[int, int, int, int]],
    face_boxes: list[dict[str, float]],
    conf: float = 0.50,
) -> list[tuple[int, int, int, int]]:
    """Recovers panel regions containing high-confidence faces omitted by splitting (Stage 0 Fix 6b)."""
    rgb = clean_page_im.convert("RGB")
    w, h = rgb.size
    arr = np.asarray(rgb)
    if not face_boxes:
        return []

    def _covered(fcx_px: float, fcy_px: float, boxes: list[tuple[int, int, int, int]]) -> bool:
        return any((bx1 - 12) <= fcx_px <= (bx2 + 12) and (by1 - 12) <= fcy_px <= (by2 + 12) for bx1, by1, bx2, by2 in boxes)

    rescued: list[tuple[int, int, int, int]] = []
    all_boxes = list(existing_bboxes)
    for fb in sorted(face_boxes, key=lambda b: b.get("conf", 1.0), reverse=True):
        if fb.get("conf", 1.0) < conf:
            continue
        fcx_px, fcy_px = fb["cx"] * w, fb["cy"] * h
        if _covered(fcx_px, fcy_px, all_boxes):
            continue
        rx1, ry1, rx2, ry2 = 0, 0, w, h
        for bx1, by1, bx2, by2 in all_boxes:
            if bx2 <= rx1 or bx1 >= rx2 or by2 <= ry1 or by1 >= ry2:
                continue
            cands = []
            if bx2 <= fcx_px:
                cands.append((bx2, ry1, rx2, ry2))
            if bx1 >= fcx_px:
                cands.append((rx1, ry1, bx1, ry2))
            if by2 <= fcy_px:
                cands.append((rx1, by2, rx2, ry2))
            if by1 >= fcy_px:
                cands.append((rx1, ry1, rx2, by1))
            if cands:
                rx1, ry1, rx2, ry2 = max(cands, key=lambda c: max(0, c[2] - c[0]) * max(0, c[3] - c[1]))
        if (rx2 - rx1) < max(96, int(w * 0.12)) or (ry2 - ry1) < max(96, int(h * 0.12)):
            continue
        sub = arr[ry1:ry2, rx1:rx2]
        ys, xs = np.where(sub.min(axis=2) < 245)
        if len(xs) > 0:
            ix1, iy1 = max(rx1, rx1 + int(xs.min())), max(ry1, ry1 + int(ys.min()))
            ix2, iy2 = min(rx2, rx1 + int(xs.max()) + 1), min(ry2, ry1 + int(ys.max()) + 1)
            if (ix2 - ix1) >= 96 and (iy2 - iy1) >= 96:
                rx1, ry1, rx2, ry2 = ix1, iy1, ix2, iy2
        rescued_box = (int(rx1), int(ry1), int(rx2), int(ry2))
        rescued.append(rescued_box)
        all_boxes.append(rescued_box)
    return rescued


def validate_rescued_target_box(
    bbox_1000: list[float] | None,
    img_w: int,
    img_h: int,
    secondary_norm_boxes: list[list[float]],
) -> list[float] | None:
    """Validates a VLM-localized [x1, y1, x2, y2] (0..1000) target face box against size, aspect, and overlap."""
    if not bbox_1000 or len(bbox_1000) < 4:
        return None
    vals = [float(v) for v in bbox_1000[:4]]
    x1, y1, x2, y2 = vals if max(vals) <= 1.05 else [v / 1000.0 for v in vals]
    x1, x2 = max(0.0, min(x1, x2)), min(1.0, max(x1, x2))
    y1, y2 = max(0.0, min(y1, y2)), min(1.0, max(y1, y2))
    nw, nh = x2 - x1, y2 - y1
    if nw < 0.04 or nh < 0.04 or nw > 0.88 or nh > 0.88:
        return None
    aspect = (nw * max(1, img_w)) / max(1.0, nh * max(1, img_h))
    if aspect < 0.35 or aspect > 2.80:
        return None
    cand = [x1, y1, x2, y2]
    cx, cy = (x1 + x2) * 0.5, (y1 + y2) * 0.5
    for sb in secondary_norm_boxes:
        if box_iou(cand, sb) >= 0.25 or (sb[0] <= cx <= sb[2] and sb[1] <= cy <= sb[3]):
            return None
    return [round(v, 5) for v in cand]


def map_flipped_secondary_boxes(
    img_w: int,
    target_boxes_px: list[list[float]],
    flipped_detections_px: list[dict[str, float]],
    conf: float = 0.30,
) -> list[list[float]]:
    """Maps horizontally flipped face detections back to original coordinates, excluding target overlaps."""
    rescued: list[list[float]] = []
    for b in flipped_detections_px:
        if b.get("conf", 1.0) < conf:
            continue
        bx = [float(img_w) - float(b["x2"]), float(b["y1"]), float(img_w) - float(b["x1"]), float(b["y2"])]
        if all(box_iou(tb, bx) < 0.25 for tb in target_boxes_px):
            rescued.append(bx)
    return rescued


def evaluate_head_geometry_guard(
    clean_fc: dict[str, float] | None,
    cand_boxes: list[dict[str, float]],
    orig_norm_box: list[float] | None,
    crop_norm_box: list[float] | None = None,
    orig_crop_face_count: int = 1,
    allow_unboxed_secondary_face: bool = False,
    known_secondary_norm_boxes: list[list[float]] | None = None,
) -> dict[str, Any]:
    """Evaluates scale ratio, normalized center drift, and extra face count."""
    if clean_fc is None or clean_fc.get("h", 0.0) <= 1e-4:
        return {"hr": None, "drift": 0.0, "extra_faces": 0, "ok_strict": True, "hard_fail": False, "score": 0.0}

    def _is_known_secondary(b: dict[str, float]) -> bool:
        if not known_secondary_norm_boxes:
            return False
        nb = _norm_box_from_face_dict(b)
        return any(box_iou(nb, sb) >= 0.25 for sb in known_secondary_norm_boxes)

    filtered = [b for b in cand_boxes if not _is_known_secondary(b)]
    matched = pick_matching_face(orig_norm_box, filtered if filtered else cand_boxes)
    if matched is None:
        return {"hr": None, "drift": 1.0, "extra_faces": 0, "ok_strict": False, "hard_fail": True, "score": 9.9}

    hr = matched["h"] / max(1e-4, clean_fc["h"])
    ref_dim = max(1e-4, clean_fc["w"], clean_fc["h"])
    drift = (((matched["cx"] - clean_fc["cx"]) ** 2 + (matched["cy"] - clean_fc["cy"]) ** 2) ** 0.5) / ref_dim

    extra_faces = 0
    if crop_norm_box is not None:
        cx1, cy1, cx2, cy2 = crop_norm_box
        in_crop = [
            b for b in cand_boxes
            if b.get("conf", 1.0) >= 0.30
            and (cx1 <= b["cx"] <= cx2)
            and (cy1 <= b["cy"] <= cy2)
            and (not _is_known_secondary(b))
        ]
        raw_extra = max(0, len(in_crop) - max(1, int(orig_crop_face_count)))
        if raw_extra == 1 and allow_unboxed_secondary_face and len(in_crop) == 2 and (0.88 <= hr <= 1.12) and (drift <= 0.14):
            m_box = _norm_box_from_face_dict(matched)
            others = [b for b in in_crop if b is not matched]
            if others and box_iou(m_box, _norm_box_from_face_dict(others[0])) < 0.25:
                raw_extra = 0
        extra_faces = raw_extra

    ok_strict = (0.92 <= hr <= 1.08) and (drift <= 0.16) and (extra_faces == 0)
    hard_fail = (extra_faces > 0) or (drift > 0.24) or (hr < 0.78) or (hr > 1.25)
    score = abs(hr - 1.0) + 1.5 * drift + 2.0 * extra_faces
    return {
        "hr": round(hr, 3),
        "drift": round(drift, 3),
        "extra_faces": int(extra_faces),
        "ok_strict": bool(ok_strict),
        "hard_fail": bool(hard_fail),
        "score": round(score, 4),
    }


def compute_face_swap_strength_v642(
    clean_im: Image.Image,
    cand_im: Image.Image,
    target_norm_orig: list[float] | None,
) -> dict[str, Any]:
    """Computes mean-centered RGB structural difference and luminance gradient edge correlation."""
    w, h = clean_im.size
    cand_rs = cand_im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    if target_norm_orig is not None and len(target_norm_orig) >= 4:
        fw = max(0.05, float(target_norm_orig[2]) - float(target_norm_orig[0]))
        fh = max(0.05, float(target_norm_orig[3]) - float(target_norm_orig[1]))
        x1 = max(0, int(round((float(target_norm_orig[0]) - fw * 0.08) * w)))
        y1 = max(0, int(round((float(target_norm_orig[1]) - fh * 0.08) * h)))
        x2 = min(w, int(round((float(target_norm_orig[2]) + fw * 0.08) * w)))
        y2 = min(h, int(round((float(target_norm_orig[3]) + fh * 0.08) * h)))
    else:
        x1, y1, x2, y2 = 0, 0, w, h
    if (x2 - x1) < 16 or (y2 - y1) < 16:
        return {"struct_diff": 99.0, "edge_corr": 0.0, "weak_swap": False}

    c_crop = clean_im.convert("RGB").crop((x1, y1, x2, y2))
    p_crop = cand_rs.crop((x1, y1, x2, y2))
    ca = np.asarray(c_crop, dtype=np.float32)
    pa = np.asarray(p_crop, dtype=np.float32)
    struct_diff = float(np.abs((pa - pa.mean(axis=(0, 1))) - (ca - ca.mean(axis=(0, 1)))).mean())

    a_l = np.asarray(c_crop.convert("L"), dtype=np.float32)
    b_l = np.asarray(p_crop.convert("L"), dtype=np.float32)
    ga = np.hypot(np.diff(a_l, axis=1)[:-1, :], np.diff(a_l, axis=0)[:, :-1])
    gb = np.hypot(np.diff(b_l, axis=1)[:-1, :], np.diff(b_l, axis=0)[:, :-1])
    ga = ga - ga.mean()
    gb = gb - gb.mean()
    denom = float(np.linalg.norm(ga) * np.linalg.norm(gb))
    edge_corr = float((ga * gb).sum() / max(1e-6, denom)) if denom > 1e-6 else 0.0

    return {
        "struct_diff": round(struct_diff, 1),
        "edge_corr": round(edge_corr, 3),
        "weak_swap": bool(struct_diff < 35.0),
    }


def select_best_pass2_attempt_v643(
    ev1: dict[str, Any],
    sw1: dict[str, Any] | None,
    ev2: dict[str, Any],
    sw2: dict[str, Any] | None,
) -> bool:
    """V6.4.3 anti-paradox selector: penalizes unswapped copies (struct_diff < 35.0) by +0.80."""
    if ev1["hard_fail"] != ev2["hard_fail"]:
        return bool(ev1["hard_fail"] and not ev2["hard_fail"])

    def _eff_score(ev: dict[str, Any], sw: dict[str, Any] | None) -> float:
        sc = float(ev["score"])
        if sw is not None and (sw.get("weak_swap") or float(sw.get("struct_diff", 99.0)) < 35.0):
            sc += 0.80
        return sc

    return _eff_score(ev2, sw2) < _eff_score(ev1, sw1)


def parse_hair_schedule(schedule_str: str) -> list[tuple[int, int, str]]:
    """Parses '1-30:style_a; 31-44:style_b' into [(start_page, end_page, style_tag), ...]."""
    out: list[tuple[int, int, str]] = []
    raw = (schedule_str or "").strip()
    if not raw:
        return out
    for part in raw.split(";"):
        chunk = part.strip()
        if not chunk or ":" not in chunk:
            continue
        rng_s, style_s = chunk.split(":", 1)
        rng_s, style_s = rng_s.strip(), style_s.strip()
        if not rng_s:
            continue
        try:
            if "-" in rng_s:
                a_s, b_s = rng_s.split("-", 1)
                start_p = int(a_s.strip())
                end_p = int(b_s.strip()) if b_s.strip() else 999999
            else:
                start_p = end_p = int(rng_s)
            if start_p <= end_p:
                out.append((start_p, end_p, style_s))
        except ValueError:
            continue
    return out


def resolve_page_hair_prompt(
    page_num: int,
    default_style: str = "",
    schedule: list[tuple[int, int, str]] | None = None,
) -> str:
    """Resolves the active style descriptor for a 1-based page number."""
    for start_p, end_p, style_s in (schedule or []):
        if start_p <= int(page_num) <= end_p:
            return style_s
    return default_style or ""
