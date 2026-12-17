"""M6.2 contract checks. No external network, account or project data."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from app.services import vision as v

KEY = "local-placeholder-only"
ENV = dict(TRACELAB_AI_PROVIDER="deepseek", TRACELAB_AI_MODEL_NAME="deepseek-flash",
           TRACELAB_AI_API_KEY=KEY, TRACELAB_VISION_MODE="ocr")


def page(text, finish="stop"):
    return {"page_count": 1, "pages": [{"index": 0, "text": text, "finish_reason": finish}]}


def mark(value, coords="[[20,60,880,190]]"):
    return f"<｜ref｜>公式<｜/ref｜><｜box｜>{coords}<｜/box｜>{value}"


class BoardTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, ENV, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_disabled_without_key_or_opt_in(self):
        self.assertFalse(v.settings().auto)
        for name, value in [("AI_API_KEY", ""), ("VISION_MODE", ""), ("VISION_MODE", "unknown"),
                            ("VISION_LIMIT", "0"), ("AI_BASE_URL", "https://example.org/v1"),
                            ("AI_PROVIDER", "openai")]:
            with patch.dict(os.environ, {"TRACELAB_" + name: value, "TRACELAB_VISION_AUTO": "1"}):
                self.assertEqual(v.settings().mode, "off")
                self.assertFalse(v.settings().auto)

    def test_formula_and_question(self):
        result = v.parse_ocr(page(mark("Y = XW + b\nX: 32 × 128\nW: 128 × 64") + mark("是否一致？")))
        self.assertIn("W: 128 × 64", result.text)
        self.assertEqual(result.regions[0]["w"], .86)
        self.assertEqual(result.uncertain, [])

    def test_only_valid_boxes(self):
        result = v.parse_ocr(page(mark("W[?]", "[[0,0,10,20],[5,5,5,8],[-1,0,100,500],"
                                                 "[false,0,10,10],[2,2,4,1001],[2,0,4,7]]")))
        self.assertEqual(len(result.uncertain), 2)
        self.assertIn("省略", result.note)
        self.assertNotIn("conf", result.uncertain[0])

    def test_plain_text_no_fake_location(self):
        for raw in ["Y = XW + b", mark("Y = XW + b", "bad-coords")]:
            result = v.parse_ocr(page(raw))
            self.assertEqual(result.text, "Y = XW + b")
            self.assertEqual(result.regions, [])
            self.assertTrue(result.note)

    def test_oversized_layout_keeps_text_without_untrusted_boxes(self):
        for raw in (mark("Y").replace("公式", "标" * 101),
                    mark("Y", " " * 4097 + "[[10,10,50,50]]")):
            with self.subTest(size=len(raw)):
                result = v.parse_ocr(page("开头\n" + raw + mark("W").replace("｜", "|")))
                self.assertEqual(result.text, "开头\nY\nW")
                self.assertEqual([r["text"] for r in result.regions], ["W"])
                self.assertIn("省略", result.note)

    def test_malformed_layout_cannot_become_body_text(self):
        for tag in ("<｜ref｜>公式", "<|box|>[[0,0,1,1]]", "<｜/box｜>", "<|/ref|>"):
            with self.subTest(tag=tag), self.assertRaises(v.RecognitionError):
                v.parse_ocr(page(mark("Y") + tag + mark("W")))
        self.assertEqual(v.parse_ocr(page("x < y > 0")).text, "x < y > 0")

    def test_empty_regions_never_use_category_as_text(self):
        result = v.parse_ocr(page(mark("") + mark("X") + mark("  ")))
        self.assertEqual(result.text, "X")
        self.assertEqual([r["text"] for r in result.regions], ["X"])
        empty = v.parse_ocr(page(mark("")))
        self.assertEqual((empty.text, empty.regions), ("", []))
        self.assertTrue(empty.note)

    @patch.object(v, "prepare_image", return_value=b"JPEG")
    def test_label_only_ocr_stops_before_flash(self, prepare):
        os.environ["TRACELAB_VISION_MODE"] = "ocr_flash"
        with patch.object(v, "_post", return_value=page(mark(""))) as post:
            with self.assertRaisesRegex(v.RecognitionError, "未提取到板书正文"):
                v.recognize(Path("x"), "ocr_flash")
        post.assert_called_once()
        self.assertEqual(post.call_args.args[0], "/v1/tools/ocr")

    def test_reject_truncated_and_empty(self):
        for data in [page("text", "length"), page("  "), page("x"*50001), {}, {"pages": []},
                     dict(page("ignored"), error={"message": KEY})]:
            with self.assertRaises(v.RecognitionError):
                v.parse_ocr(data)

    def test_secret_and_malformed_responses(self):
        for raw in [json.dumps({"test": KEY}), '{"x":0,"x":1}', '{"a":NaN}', '{"a":1e500}',
                    '{"a":"\\ud800"}', '[]']:
            with self.assertRaises(v.RecognitionError) as err:
                v._decode(raw, KEY)
            self.assertNotIn(KEY, str(err.exception))

    def test_image_orientation_privacy_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "private.png"
            image = Image.new("RGB", (50, 20), "white")
            exif = image.getexif()
            exif[274], exif[315] = 6, "private-name"
            image.save(path, exif=exif)
            payload = v.prepare_image(path)
            with Image.open(io.BytesIO(payload)) as cleaned:
                self.assertEqual(cleaned.size, (20, 50))
                self.assertEqual(len(cleaned.getexif()), 0)
            self.assertNotIn(b"private-name", payload)
            path.write_bytes(b"not an image")
            with patch.object(v, "_post") as post, self.assertRaises(v.RecognitionError):
                v.recognize(path, "ocr")
            post.assert_not_called()

    @patch.object(v.http.client, "HTTPSConnection")
    def test_multipart_single_ocr(self, connection):
        conn = connection.return_value
        response = conn.getresponse.return_value
        response.status = 200
        response.read.return_value = b"\n\n" + json.dumps(page(mark("Y = XW"))).encode()
        with patch.object(v, "prepare_image", return_value=b"JPEG"):
            result = v.recognize(Path("private.png"), "ocr")
        self.assertEqual(result.text, "Y = XW")
        connection.assert_called_once_with("api.deepseek.com", timeout=185)
        method, path, payload, headers = conn.request.call_args.args
        self.assertEqual((method, path), ("POST", "/v1/tools/ocr"))
        self.assertEqual(payload.count(b"Content-Disposition:"), 2)
        self.assertIn(b"rich_layout_recognition\r\n", payload)
        self.assertIn(b'filename="board.jpg"', payload)
        self.assertNotIn(b"private", payload)
        self.assertEqual(headers["Authorization"], "Bearer " + KEY)
        conn.close.assert_called_once()

    @patch.object(v.http.client, "HTTPSConnection")
    def test_timeout_no_retry_or_error_leak(self, connection):
        conn = connection.return_value
        conn.request.side_effect = TimeoutError(KEY)
        with self.assertRaises(v.RecognitionError) as err:
            v._ocr(b"JPEG", KEY)
        self.assertNotIn(KEY, str(err.exception))
        conn.request.assert_called_once()
        conn.close.assert_called_once()

    @patch.object(v.http.client, "HTTPSConnection")
    def test_http_fail_closed(self, connection):
        conn = connection.return_value
        response = conn.getresponse.return_value
        for status in [302, 401, 402, 403, 429, 500]:
            response.status = status
            with self.assertRaises(v.RecognitionError):
                v._ocr(b"JPEG", KEY)
        response.read.assert_not_called()

    def test_flash_failure_falls_back_to_ocr(self):
        os.environ["TRACELAB_VISION_MODE"] = "ocr_flash"
        for ids in [[-1], [1], ["0"], [False]]:
            content = json.dumps({"transcription": "incorrect", "note": "", "uncertain": ids})
            flash = {"choices": [{"message": {"content": content}, "finish_reason": "stop"}]}
            with patch.object(v, "prepare_image", return_value=b"JPEG"), \
                    patch.object(v, "_post", side_effect=[page(mark("W")), flash]) as post:
                result = v.recognize(Path("x"), "ocr_flash")
            self.assertEqual(result.text, "W")
            self.assertIn("保留 OCR", result.note)
            self.assertEqual(post.call_count, 2)

    def test_mode_change_prevents_submission(self):
        with patch.object(v, "_post") as post, self.assertRaises(v.RecognitionError):
            v.recognize(Path("x"), "ocr_flash")
        post.assert_not_called()

    def test_configuration_changes_during_image_preparation_stop_ocr(self):
        for field, value in (("VISION_MODE", "off"), ("AI_API_KEY", ""), ("AI_API_KEY", "rotated")):
            with self.subTest(field=field, value=value), patch.dict(os.environ, ENV):
                def prepare(path):
                    os.environ["TRACELAB_" + field] = value
                    return b"JPEG"

                with patch.object(v, "prepare_image", side_effect=prepare), patch.object(v, "_post") as post:
                    with self.assertRaisesRegex(v.RecognitionError, "配置已更改"):
                        v.recognize(Path("x"), "ocr")
                post.assert_not_called()

    @patch.object(v, "prepare_image", return_value=b"JPEG")
    def test_configuration_changes_after_ocr_keep_text_and_skip_flash(self, prepare):
        cases = [("VISION_MODE", "off"), ("VISION_MODE", "ocr"), ("AI_API_KEY", ""),
                 ("AI_API_KEY", "rotated"), ("AI_MODEL_NAME", "other"), ("AI_BASE_URL", "https://example.org")]
        for field, value in cases:
            with self.subTest(field=field, value=value), patch.dict(os.environ, TRACELAB_VISION_MODE="ocr_flash"):
                def reply(*args):
                    os.environ["TRACELAB_" + field] = value
                    return page(mark("Y[?]"))

                with patch.object(v, "_post", side_effect=reply) as post:
                    result = v.recognize(Path("x"), "ocr_flash")
                post.assert_called_once()
                self.assertEqual(post.call_args.args[0], "/v1/tools/ocr")
                self.assertEqual((result.text, result.review_text, result.tokens), ("Y[?]", "", None))
                self.assertEqual(len(result.uncertain), 1)
                self.assertIn("未发送 Flash", result.note)
                self.assertNotIn(KEY, result.note)
                self.assertNotIn("rotated", result.note)

    @patch.object(v, "prepare_image", return_value=b"JPEG")
    def test_cancellation_before_upload(self, prepare):
        with patch.object(v, "_post") as post, self.assertRaises(v.RecognitionError):
            v.recognize(Path("x"), "ocr", lambda: False)
        post.assert_not_called()

    @patch.object(v, "prepare_image", return_value=b"JPEG")
    def test_cancellation_before_review(self, prepare):
        os.environ["TRACELAB_VISION_MODE"] = "ocr_flash"
        active = iter([True, False])
        with patch.object(v, "_post", return_value=page(mark("Y"))) as post, self.assertRaises(v.RecognitionError):
            v.recognize(Path("x"), "ocr_flash", lambda: next(active))
        post.assert_called_once()
        self.assertEqual(post.call_args.args[0], "/v1/tools/ocr")
