# -*- coding: utf-8 -*-
"""CPU-only unit tests for src/v643_core_algorithms.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import v643_core_algorithms as core


class TestV643CoreAlgorithms(unittest.TestCase):
    def test_crop_edge_symmetry_and_overlap_truncation(self):
        # Edge-hugging left face must not extend an excessive empty right tail
        crop_edge = core.compute_head_crop_box([1, 37, 191, 287], 1092, 519, [], expand_x=1.95, expand_top=1.45, expand_bot=1.30)
        self.assertEqual(crop_edge[0], 0)
        self.assertLessEqual(crop_edge[2], 290)

        # Overlapping secondary character triggers midpoint truncation
        crop_ov = core.compute_head_crop_box(
            [325.8, 160.6, 654.4, 542.3],
            1098,
            580,
            [[578.5, 122.2, 938.0, 529.1]],
            expand_x=2.90,
            expand_top=1.60,
            expand_bot=1.90,
        )
        self.assertGreaterEqual(crop_ov[2], 660)
        self.assertLessEqual(crop_ov[2], 700)

    def test_voronoi_quintic_and_protected_region_mask(self):
        # Diagonal secondary character exclusion + Quintic Smoothstep internal feather
        m_diag = core.build_head_paste_mask(
            400, 400,
            target_box_px=[110.0, 160.0, 190.0, 240.0],
            crop_box=(40, 40, 340, 340),
            secondary_boxes_px=[[210.0, 80.0, 290.0, 160.0]],
        )
        self.assertGreater(float(m_diag[200, 150]), 0.98)
        self.assertLess(float(m_diag[120, 250]), 0.05)
        self.assertEqual(float(m_diag[40, 150]), 0.0)

        # Flush panel border stays 1.0
        m_flush = core.build_head_paste_mask(300, 300, [10.0, 10.0, 100.0, 100.0], (0, 0, 220, 220), [])
        self.assertGreater(float(m_flush[0, 0]), 0.99)
        self.assertLess(float(m_flush[219, 100]), 0.05)

        # Pixel-level protected region mask subtracted while preserving upper/mid face
        p_mask = np.zeros((300, 300), dtype=np.uint8)
        p_mask[180:220, 110:190] = 255
        m_prot = core.build_head_paste_mask(
            300, 300, [80.0, 60.0, 220.0, 220.0], (0, 0, 300, 300), [], protected_mask_u8=p_mask
        )
        self.assertLess(float(m_prot[200, 150]), 0.05)
        self.assertGreater(float(m_prot[100, 150]), 0.95)

    def test_soften_inner_face_and_safe_aspect_pad(self):
        rng = np.random.default_rng(7)
        noise = rng.integers(0, 256, size=(200, 200, 3), dtype=np.uint8)
        im_in = Image.fromarray(noise, mode="RGB")
        im_soft = core.soften_inner_face_v64(im_in, [60.0, 60.0, 140.0, 140.0], strength=0.35)
        soft_arr = np.asarray(im_soft)
        self.assertEqual(int(np.abs(soft_arr[:20, :20].astype(int) - noise[:20, :20].astype(int)).max()), 0)
        self.assertGreater(float(np.abs(soft_arr[85:115, 85:115].astype(float) - noise[85:115, 85:115].astype(float)).mean()), 3.0)

        wide = Image.new("RGB", (1089, 364), (120, 160, 200))
        padded, pinfo = core.pad_for_safe_aspect_v64(wide, min_aspect=0.55, max_aspect=1.85)
        self.assertEqual(pinfo["padded"], 1)
        self.assertLessEqual(padded.width / padded.height, 1.86)
        restored = core.unpad_from_safe_aspect_v64(padded.resize((1024, 560), Image.Resampling.LANCZOS), pinfo)
        self.assertEqual(restored.size, (1089, 364))

    def test_mkl_color_match_composite_and_scale_ref(self):
        base_np = np.full((200, 200, 3), [180, 150, 130], dtype=np.float32)
        patch = Image.fromarray(np.full((120, 120, 3), [210, 190, 180], dtype=np.uint8), mode="RGB")
        mask = core.build_head_paste_mask(200, 200, [60.0, 60.0, 140.0, 140.0], (40, 40, 160, 160), [])
        comp = core.composite_head_patch_v64(base_np, patch, (40, 40, 160, 160), mask, local_color_match=0.35)
        self.assertEqual(comp.size, (200, 200))

        ref = Image.new("RGB", (768, 768), (245, 245, 245))
        matched, info = core.make_scale_matched_ref(
            ref, target_face_h_frac=0.82,
            face_boxes_src=[{"cx": 0.5, "cy": 0.5, "w": 0.6, "h": 0.7, "a": 0.42}],
            target_aspect=1.8,
        )
        self.assertGreater(matched.width, matched.height)
        self.assertGreaterEqual(info["desired_fh"], 0.80)

    def test_stage0_rescues_and_orientation_arbitration(self):
        pg = Image.new("RGB", (1280, 1811), (255, 255, 255))
        arr = np.asarray(pg).copy()
        arr[95:1811, 183:656] = 120
        arr[411:939, 305:563] = 255
        arr[10:1800, 670:1270] = 140
        pg = Image.fromarray(arr)
        self.assertEqual(core.filter_nested_blank_panels(pg, [(183, 95, 656, 1811), (305, 411, 563, 939)]), [0])
        rescued = core.detect_uncovered_face_panels(
            pg, [(183, 95, 656, 1811)],
            [{"cx": 874.0 / 1280.0, "cy": 354.0 / 1811.0, "w": 0.15, "h": 0.11, "conf": 0.89}],
        )
        self.assertEqual(len(rescued), 1)
        self.assertGreaterEqual(rescued[0][0], 656)

        sec_box = [[0.45, 0.21, 0.78, 0.38]]
        self.assertIsNone(core.validate_rescued_target_box([460, 220, 770, 375], 511, 1192, sec_box))
        self.assertIsNotNone(core.validate_rescued_target_box([120, 140, 410, 320], 511, 1192, sec_box))

        self.assertEqual(core.resolve_v633_orientation("UPRIGHT", "supine reclining pose", {0: 0.84, 90: 0.0, 180: 0.0, 270: 0.86}), (270, "HEAD_RIGHT"))
        self.assertEqual(core.resolve_v633_orientation("UPRIGHT", "", {0: 0.26, 90: 0.77, 180: 0.0, 270: 0.0}), (90, "HEAD_LEFT"))

    def test_geometry_guard_swap_strength_and_anti_paradox(self):
        # Flip-H inverse mapping excludes target overlap
        rescued_s = core.map_flipped_secondary_boxes(
            1098, [[325.8, 160.6, 654.4, 542.3]],
            [
                {"x1": 1098 - 654.0, "y1": 161.0, "x2": 1098 - 326.0, "y2": 542.0, "conf": 0.87},
                {"x1": 1098 - 938.0, "y1": 122.0, "x2": 1098 - 579.0, "y2": 529.0, "conf": 0.42},
            ],
        )
        self.assertEqual(len(rescued_s), 1)
        self.assertGreater(rescued_s[0][0], 550.0)

        # Swap strength detection
        rng = np.random.default_rng(42)
        base = rng.integers(30, 220, size=(200, 200, 3), dtype=np.uint8)
        im_c = Image.fromarray(base, mode="RGB")
        im_w = Image.fromarray(np.clip(base.astype(int) + 6, 0, 255).astype(np.uint8), mode="RGB")
        im_s = Image.fromarray(rng.integers(30, 220, size=(200, 200, 3), dtype=np.uint8), mode="RGB")
        self.assertTrue(core.compute_face_swap_strength_v642(im_c, im_w, [0.2, 0.2, 0.8, 0.8])["weak_swap"])
        self.assertFalse(core.compute_face_swap_strength_v642(im_c, im_s, [0.2, 0.2, 0.8, 0.8])["weak_swap"])

        # Anti-paradox selector: unswapped (sd=25.2, score=0.015) loses to swapped (sd=58.5, score=0.203)
        ev_sw = {"hr": 1.13, "drift": 0.04, "extra_faces": 0, "ok_strict": False, "hard_fail": False, "score": 0.203}
        sw_sw = {"struct_diff": 58.5, "edge_corr": 0.277, "weak_swap": False}
        ev_un = {"hr": 1.00, "drift": 0.01, "extra_faces": 0, "ok_strict": True, "hard_fail": False, "score": 0.015}
        sw_un = {"struct_diff": 25.2, "edge_corr": 0.346, "weak_swap": True}
        self.assertFalse(core.select_best_pass2_attempt_v643(ev_sw, sw_sw, ev_un, sw_un))
        self.assertTrue(core.select_best_pass2_attempt_v643(ev_un, sw_un, ev_sw, sw_sw))

        # Schedule parsing
        sched = core.parse_hair_schedule("1-30:style_a; 31-44:style_b")
        self.assertEqual(core.resolve_page_hair_prompt(15, "", sched), "style_a")
        self.assertEqual(core.resolve_page_hair_prompt(35, "", sched), "style_b")

        # Conservative overlapping close-up guard flags extra_faces=1
        ev_cu = core.evaluate_head_geometry_guard(
            {"w": 0.86, "h": 0.71, "a": 0.61, "cx": 0.546, "cy": 0.456, "conf": 0.65},
            [
                {"w": 0.85, "h": 0.72, "a": 0.61, "cx": 0.54, "cy": 0.45, "conf": 0.78},
                {"w": 0.82, "h": 0.44, "a": 0.36, "cx": 0.54, "cy": 0.34, "conf": 0.73},
            ],
            orig_norm_box=[0.12, 0.10, 0.98, 0.81],
            crop_norm_box=[0.0, 0.0, 1.0, 1.0],
            orig_crop_face_count=1,
        )
        self.assertEqual(ev_cu["extra_faces"], 1)
        self.assertTrue(ev_cu["hard_fail"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
