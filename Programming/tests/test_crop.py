import argparse
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

PROGRAMMING_DIR = Path(__file__).resolve().parent.parent
CROP_PY = PROGRAMMING_DIR / "crop.py"

if str(PROGRAMMING_DIR) not in sys.path:
    sys.path.insert(0, str(PROGRAMMING_DIR))

import crop  # noqa: E402


def make_jpeg(
    path: Path,
    color: tuple[int, int, int] = (240, 240, 240),
    size: tuple[int, int] = (160, 90),
) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="JPEG", quality=95)
    return path.read_bytes()


def make_png(
    path: Path,
    color: tuple[int, int, int] = (240, 240, 240),
    size: tuple[int, int] = (160, 90),
) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")
    return path.read_bytes()


def run_crop(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CROP_PY), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


class CropRedoTests(unittest.TestCase):
    def test_normal_run_archives_and_skips_processed_outputs_on_second_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "a.jpg"
            src_bytes = make_jpeg(src)

            first = run_crop(root, "-b", "red:40", "-w", "1")
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            self.assertFalse(src.exists())
            archived = root / "originals" / "a.jpg"
            self.assertTrue(archived.exists())
            self.assertEqual(archived.read_bytes(), src_bytes)
            out_a = root / "a_processed.jpg"
            self.assertTrue(out_a.exists())
            out_a_bytes = out_a.read_bytes()

            # Without removing a_processed.jpg, a second bare run skips processed outputs & originals/.
            second = run_crop(root, "-b", "blue:40", "-w", "1")
            self.assertEqual(second.returncode, 1)
            self.assertIn("No images found", second.stdout)
            self.assertEqual(out_a.read_bytes(), out_a_bytes)
            self.assertEqual(archived.read_bytes(), src_bytes)
            self.assertFalse((root / "a_processed_processed.jpg").exists())
            self.assertFalse((root / "originals" / "originals").exists())

            # Adding a new file alongside a_processed.jpg processes only the new file.
            b_bytes = make_jpeg(root / "b.jpg")
            third = run_crop(root, "-b", "blue:40", "-w", "1")
            self.assertEqual(third.returncode, 0, third.stdout + third.stderr)
            self.assertIn("1/1 successful", third.stdout)
            self.assertEqual(out_a.read_bytes(), out_a_bytes)
            self.assertEqual((root / "originals" / "b.jpg").read_bytes(), b_bytes)
            out_b = root / "b_processed.jpg"
            self.assertTrue(out_b.exists())
            with Image.open(out_b) as im_b:
                rb, _, bb = im_b.getpixel((0, 0))
            self.assertLess(rb, 50)
            self.assertGreater(bb, 200)
            self.assertFalse((root / "originals" / "originals").exists())

    def test_new_files_with_normal_run_and_redo_combined(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            existing_bytes = make_png(root / "originals" / "existing.png")
            out_existing = root / "existing_processed.jpg"
            make_jpeg(out_existing, color=(255, 0, 0))
            out_existing_bytes = out_existing.read_bytes()

            new1_bytes = make_png(root / "new_1.png")
            new2_bytes = make_jpeg(root / "new_2.jpg")

            # Normal run processes only new_1 and new_2, leaving existing_processed.jpg untouched.
            res1 = run_crop(root, "-b", "green:40", "-w", "1")
            self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)
            self.assertIn("2/2 successful", res1.stdout)
            self.assertEqual(out_existing.read_bytes(), out_existing_bytes)
            self.assertEqual((root / "originals" / "new_1.png").read_bytes(), new1_bytes)
            self.assertEqual((root / "originals" / "new_2.jpg").read_bytes(), new2_bytes)
            for name in ("new_1_processed.jpg", "new_2_processed.jpg"):
                with Image.open(root / name) as im:
                    r, g, b = im.getpixel((0, 0))
                self.assertLess(r, 50)
                self.assertGreater(g, 90)
                self.assertLess(b, 50)

            # Add new_3.png and run --redo: redoes existing/new_1/new_2 AND processes new_3.
            new3_bytes = make_png(root / "new_3.png")
            res2 = run_crop(root, "-b", "blue:40", "--redo", "-w", "1")
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            self.assertIn("4/4 successful", res2.stdout)
            self.assertFalse((root / "new_3.png").exists())
            self.assertEqual((root / "originals" / "existing.png").read_bytes(), existing_bytes)
            self.assertEqual((root / "originals" / "new_3.png").read_bytes(), new3_bytes)
            self.assertFalse((root / "originals" / "originals").exists())
            for name in (
                "existing_processed.jpg",
                "new_1_processed.jpg",
                "new_2_processed.jpg",
                "new_3_processed.jpg",
            ):
                with Image.open(root / name) as im:
                    r, g, b = im.getpixel((0, 0))
                self.assertLess(r, 50)
                self.assertLess(g, 50)
                self.assertGreater(b, 200)
                self.assertFalse((root / f"{Path(name).stem}_processed.jpg").exists())

    def test_wildcard_skips_processed_outputs_but_explicit_file_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_jpeg(root / "originals" / "a.jpg")
            out_a = root / "a_processed.jpg"
            make_jpeg(out_a, color=(255, 0, 0))
            out_a_bytes = out_a.read_bytes()
            make_jpeg(root / "fresh.jpg")

            res1 = run_crop(root, "-b", "green:40", "*.jpg", "-w", "1")
            self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)
            self.assertIn("1/1 successful", res1.stdout)
            self.assertEqual(out_a.read_bytes(), out_a_bytes)
            self.assertTrue((root / "fresh_processed.jpg").exists())

            # Passing the processed output filename explicitly (no wildcard) still runs it.
            res2 = run_crop(root, "-b", "blue:40", "a_processed.jpg", "-w", "1")
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            self.assertTrue((root / "a_processed_processed.jpg").exists())
            self.assertTrue((root / "originals" / "a_processed.jpg").exists())

    def test_redo_with_pattern_matches_both_originals_and_new_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "originals" / "shot_01.png")
            out1 = root / "shot_01_processed.jpg"
            make_jpeg(out1, color=(255, 0, 0))

            make_png(root / "originals" / "other.png")
            out_other = root / "other_processed.jpg"
            make_jpeg(out_other, color=(255, 0, 0))
            out_other_bytes = out_other.read_bytes()

            shot2_bytes = make_png(root / "shot_02.png")
            unrelated_bytes = make_png(root / "unrelated.png")

            res = run_crop(root, "--redo", "-b", "blue:40", "shot_*.png", "-w", "1")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("2/2 successful", res.stdout)

            for name in ("shot_01_processed.jpg", "shot_02_processed.jpg"):
                with Image.open(root / name) as im:
                    r, _, b = im.getpixel((0, 0))
                self.assertLess(r, 50)
                self.assertGreater(b, 200)

            self.assertFalse((root / "shot_02.png").exists())
            self.assertEqual((root / "originals" / "shot_02.png").read_bytes(), shot2_bytes)
            self.assertEqual(out_other.read_bytes(), out_other_bytes)
            self.assertEqual((root / "unrelated.png").read_bytes(), unrelated_bytes)

    def test_redo_from_parent_overwrites_output_and_preserves_originals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_bytes = make_jpeg(root / "a.jpg", color=(250, 250, 250))

            res1 = run_crop(root, "-b", "red:40", "-w", "1")
            self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)

            out_path = root / "a_processed.jpg"
            with Image.open(out_path) as im1:
                r1, g1, b1 = im1.getpixel((0, 0))
            self.assertGreater(r1, 200)
            self.assertLess(b1, 50)

            res2 = run_crop(root, "--redo", "-b", "blue:40", "-w", "1")
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)

            archived = root / "originals" / "a.jpg"
            self.assertTrue(archived.exists())
            self.assertEqual(archived.read_bytes(), orig_bytes)
            self.assertFalse((root / "originals" / "originals").exists())

            with Image.open(out_path) as im2:
                r2, g2, b2 = im2.getpixel((0, 0))
            self.assertLess(r2, 50)
            self.assertLess(g2, 50)
            self.assertGreater(b2, 200)

    def test_redo_with_filename_and_archive_globs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_jpeg(root / "originals" / "shot_01.jpg")
            make_jpeg(root / "originals" / "shot_02.jpg")

            out1 = root / "shot_01_processed.jpg"
            out2 = root / "shot_02_processed.jpg"
            out1_initial = make_jpeg(out1, color=(10, 10, 10))
            out2_initial = make_jpeg(out2, color=(10, 10, 10))

            res1 = run_crop(root, "--redo", "-b", "red:40", "*01*.jpg", "-w", "1")
            self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)
            self.assertNotEqual(out1.read_bytes(), out1_initial)
            self.assertEqual(out2.read_bytes(), out2_initial)

            res2 = run_crop(root, "--redo", "-b", "blue:40", "originals/*.jpg", "-w", "1")
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            with Image.open(out2) as im2:
                r2, _, b2 = im2.getpixel((0, 0))
            self.assertLess(r2, 50)
            self.assertGreater(b2, 200)

    def test_running_directly_inside_originals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            originals = root / "originals"
            orig1_bytes = make_jpeg(originals / "a.jpg")
            orig2_bytes = make_jpeg(originals / "b.jpg")
            make_jpeg(root / "a_processed.jpg", color=(20, 20, 20))

            res1 = run_crop(originals, "-b", "green:40", "-w", "1")
            self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)
            self.assertIn("..\\", res1.stdout.replace("/", "\\"))
            self.assertFalse((originals / "originals").exists())
            self.assertEqual((originals / "a.jpg").read_bytes(), orig1_bytes)
            self.assertEqual((originals / "b.jpg").read_bytes(), orig2_bytes)

            with Image.open(root / "a_processed.jpg") as im_a:
                ra, ga, ba = im_a.getpixel((0, 0))
            self.assertLess(ra, 50)
            self.assertGreater(ga, 90)
            self.assertLess(ba, 50)
            self.assertTrue((root / "b_processed.jpg").exists())

            res2 = run_crop(originals, "-b", "red:40", "*.jpg", "-w", "1")
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            with Image.open(root / "b_processed.jpg") as im_b:
                rb, _, bb = im_b.getpixel((0, 0))
            self.assertGreater(rb, 200)
            self.assertLess(bb, 50)

    def test_explicit_originals_glob_from_parent_without_redo_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_bytes = make_jpeg(root / "originals" / "clip.jpg")

            res = run_crop(root, "-b", "blue:40", "originals/*.jpg", "-w", "1")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual((root / "originals" / "clip.jpg").read_bytes(), orig_bytes)
            self.assertFalse((root / "originals" / "originals").exists())
            out = root / "clip_processed.jpg"
            self.assertTrue(out.exists())
            with Image.open(out) as im:
                r, _, b = im.getpixel((0, 0))
            self.assertLess(r, 50)
            self.assertGreater(b, 200)

    def test_nested_originals_and_skips_nested_archive_within_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_jpeg(root / "sub" / "originals" / "b.jpg")
            make_jpeg(root / "originals" / "originals" / "deep.jpg")

            res = run_crop(root, "--redo", "-b", "red:40", "-w", "1")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertTrue((root / "sub" / "b_processed.jpg").exists())
            self.assertFalse((root / "originals" / "deep_processed.jpg").exists())
            self.assertFalse((root / "deep_processed.jpg").exists())

    def test_unrelated_ancestor_named_originals_processes_normally(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "originals" / "project"
            src = project / "a.jpg"
            src_bytes = make_jpeg(src)

            res = run_crop(project, "-b", "red:40", "-w", "1")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertFalse(src.exists())
            self.assertEqual((project / "originals" / "a.jpg").read_bytes(), src_bytes)
            self.assertTrue((project / "a_processed.jpg").exists())

    def test_custom_output_dir_variants(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            originals = root / "originals"
            src_bytes = make_jpeg(originals / "a.jpg")
            res1 = run_crop(originals, "-d", "backup", "-b", "red:40", "-w", "1")
            self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)
            self.assertFalse((originals / "a.jpg").exists())
            self.assertEqual((originals / "backup" / "a.jpg").read_bytes(), src_bytes)
            self.assertTrue((originals / "a_processed.jpg").exists())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archived = root / "archive" / "originals" / "multi.jpg"
            archived_bytes = make_jpeg(archived)
            res2 = run_crop(root, "--redo", "-d", "archive/originals", "-b", "blue:40", "-w", "1")
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            self.assertEqual(archived.read_bytes(), archived_bytes)
            self.assertTrue((root / "multi_processed.jpg").exists())

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            work = base / "work"
            work.mkdir()
            abs_archive = base / "abs_originals"
            abs_bytes = make_jpeg(abs_archive / "abs_img.jpg")
            res3 = run_crop(work, "--redo", "-d", str(abs_archive), "-b", "green:40", "-w", "1")
            self.assertEqual(res3.returncode, 0, res3.stdout + res3.stderr)
            self.assertEqual((abs_archive / "abs_img.jpg").read_bytes(), abs_bytes)
            self.assertTrue((work / "abs_img_processed.jpg").exists())

    def test_guardrails_watch_conflict_same_path_and_unrelated_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_jpeg(root / "originals" / "a.jpg")
            unrelated = root / "a_1920x1080.jpg"
            unrelated_bytes = make_jpeg(unrelated, color=(99, 88, 77))

            watch_err = run_crop(root, "--redo", "--watch")
            self.assertNotEqual(watch_err.returncode, 0)
            self.assertIn("--redo cannot be combined with --watch", watch_err.stdout)

            ok = run_crop(root, "--redo", "-b", "blue:40", "-w", "1")
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertTrue((root / "a_processed.jpg").exists())
            self.assertEqual(unrelated.read_bytes(), unrelated_bytes)

            src = root / "originals" / "a.jpg"
            args = argparse.Namespace(
                remove_borders=False,
                crop_tolerance=15,
                fixed=None,
                square=False,
                portrait=False,
                landscape=False,
                ratio=None,
                box=None,
                fit=False,
                crop_percent=None,
                zoom_percent=None,
                scale_percent=None,
                output_format="jpg",
                quality=85,
                suffix="",
            )
            result, msg = crop.process_image(
                str(src),
                root / "originals",
                args,
                None,
                crop.DEFAULT_BORDER_WIDTH,
                redo_output_dir=src.parent,
            )
            self.assertIsNone(result)
            self.assertIn("refusing to overwrite original", msg)

    def test_default_workers_multiprocessing_redo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            orig_bytes = make_jpeg(root / "originals" / "mp.jpg")

            res = run_crop(root, "--redo", "-b", "blue:40")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual((root / "originals" / "mp.jpg").read_bytes(), orig_bytes)
            self.assertTrue((root / "mp_processed.jpg").exists())

    def test_border_auto_removal_with_b_and_keep_borders_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "bordered.jpg"
            img = Image.new("RGB", (200, 200), (255, 255, 0))
            img.paste(Image.new("RGB", (120, 120), (0, 255, 255)), (40, 40))
            img.save(src, format="JPEG", quality=95)

            res1 = run_crop(root, "-D", "200", "200", "-b", "blue:20", "-w", "1")
            self.assertEqual(res1.returncode, 0, res1.stdout + res1.stderr)
            out = root / "bordered_200x200.jpg"
            with Image.open(out) as im1:
                r0, g0, b0 = im1.getpixel((0, 0))
                r1, g1, b1 = im1.getpixel((30, 30))
            self.assertLess(r0, 50)
            self.assertLess(g0, 50)
            self.assertGreater(b0, 200)
            self.assertLess(r1, 50)
            self.assertGreater(g1, 200)
            self.assertGreater(b1, 200)

            res2 = run_crop(root, "--redo", "-D", "200", "200", "-b", "blue:20", "-K", "-w", "1")
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            with Image.open(out) as im2:
                r0, g0, b0 = im2.getpixel((0, 0))
                r2, g2, b2 = im2.getpixel((25, 100))
            self.assertLess(r0, 50)
            self.assertLess(g0, 50)
            self.assertGreater(b0, 200)
            self.assertGreater(r2, 200)
            self.assertGreater(g2, 200)
            self.assertLess(b2, 50)

            res3 = run_crop(root, "--redo", "-D", "200", "200", "-R", "-w", "1")
            self.assertEqual(res3.returncode, 0, res3.stdout + res3.stderr)
            with Image.open(out) as im3:
                r3, g3, b3 = im3.getpixel((20, 20))
            self.assertLess(r3, 50)
            self.assertGreater(g3, 200)
            self.assertGreater(b3, 200)

    def test_remove_existing_borders_ignores_asymmetric_vignettes_and_strips_real_borders(
        self,
    ):
        # 1. Single-side dark margin: unchanged + end-to-end preserves dark left strip
        single = Image.new("RGB", (200, 120), (5, 5, 5))
        single.paste(Image.new("RGB", (150, 120), (0, 255, 255)), (50, 0))
        self.assertEqual(crop.remove_existing_borders(single).size, (200, 120))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "vignette.png"
            single.save(src, format="PNG")
            res = run_crop(root, "-D", "200", "120", "-b", "red:10", "-w", "1")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            with Image.open(root / "vignette_200x120.jpg") as out_im:
                r_border, g_border, b_border = out_im.getpixel((0, 0))
                r_dark, g_dark, b_dark = out_im.getpixel((30, 60))
                r_cyan, g_cyan, b_cyan = out_im.getpixel((100, 60))
            self.assertGreater(r_border, 200)
            self.assertLess(g_border, 50)
            self.assertLess(b_border, 50)
            self.assertLess(r_dark, 30)
            self.assertLess(g_dark, 30)
            self.assertLess(b_dark, 30)
            self.assertLess(r_cyan, 50)
            self.assertGreater(g_cyan, 200)
            self.assertGreater(b_cyan, 200)

        # 2. Asymmetric dark edges (50px left, 2px right): unchanged
        asym = Image.new("RGB", (200, 120), (5, 5, 5))
        asym.paste(Image.new("RGB", (148, 120), (0, 255, 255)), (50, 0))
        self.assertEqual(crop.remove_existing_borders(asym).size, (200, 120))

        # 3. Full 4-sided frame (30px L/R, 16px T/B): crops to (140, 88)
        framed = Image.new("RGB", (200, 120), (255, 0, 0))
        framed.paste(Image.new("RGB", (140, 88), (0, 255, 255)), (30, 16))
        self.assertEqual(crop.remove_existing_borders(framed).size, (140, 88))

        # 4. Letterbox (24px T/B) with 40px dark left vignette: strips T/B only -> (200, 112)
        letterbox = Image.new("RGB", (200, 160), (0, 0, 0))
        letterbox.paste(Image.new("RGB", (160, 112), (0, 255, 255)), (40, 24))
        self.assertEqual(crop.remove_existing_borders(letterbox).size, (200, 112))

        # 5. Pillarbox (32px L/R): strips L/R only -> (136, 120)
        pillarbox = Image.new("RGB", (200, 120), (0, 0, 0))
        pillarbox.paste(Image.new("RGB", (136, 120), (0, 255, 255)), (32, 0))
        self.assertEqual(crop.remove_existing_borders(pillarbox).size, (136, 120))


if __name__ == "__main__":
    unittest.main()
