import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw, ImageFont, ImageOps

from app import printer


class LandscapePrintTests(unittest.TestCase):
    def test_large_multiline_label_fits_paper_without_clipping(self):
        text = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ\n123 Example Road\nExample Town\nCOUNTRY'
        image = printer._render_landscape_text(text)
        self.assertEqual(image.width, 384)
        bounds = ImageDraw.Draw(Image.new('1', (1, 1))).multiline_textbbox(
            (0, 0), text, font=ImageFont.load_default(size=40), spacing=8,
        )
        self.assertEqual(image.height, bounds[2] - bounds[0] + 32 + 200)
        ink = ImageOps.invert(image.convert('L')).getbbox()
        self.assertGreater(ink[0], 0)
        self.assertLess(ink[2], image.width)
        self.assertGreaterEqual(ink[1], 116)
        self.assertGreaterEqual(image.height - ink[3], 116)
        upright = ImageOps.invert(image.rotate(90, expand=True).convert('L'))
        occupied_rows = [
            y for y in range(upright.height)
            if upright.crop((0, y, upright.width, y + 1)).getbbox()
        ]
        groups = []
        for y in occupied_rows:
            if not groups or y > groups[-1][-1] + 1:
                groups.append([])
            groups[-1].append(y)
        self.assertEqual(len(groups), 4)
        self.assertTrue(all(len(group) >= 28 for group in groups))

    def test_oversize_labels_fail_before_sending_to_printer(self):
        for text in ('Line\n' * 20, 'W' * 2000):
            with self.subTest(text=text[:20]), mock.patch.object(printer, '_send_raw') as send:
                with self.assertRaises(ValueError):
                    printer.print_landscape_text(text)
                send.assert_not_called()

    def test_sends_rotated_label_as_printer_width_raster(self):
        text = 'Example Recipient\n123 Example Road'
        image = printer._render_landscape_text(text)
        with mock.patch.object(printer, '_send_raw') as send:
            printer.print_landscape_text(text)
            data, device = send.call_args.args
            self.assertEqual(data[:4], b'\x1d\x76\x30\x00')
            self.assertEqual(struct.unpack('<HH', data[4:8]), (48, image.height))
            self.assertEqual(len(data), 8 + 48 * image.height + 4)
            self.assertEqual(data[8:8 + 48 * 100], bytes(48 * 100))
            self.assertEqual(data[-4 - 48 * 100:-4], bytes(48 * 100))
            self.assertTrue(any(data[8:-4]))

    def test_existing_image_print_keeps_raster_text_and_feed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'card.bmp'
            image = Image.new('1', (384, 2), 1)
            image.putpixel((0, 0), 0)
            image.save(path)
            with mock.patch.object(printer, '_send_raw') as send:
                printer.print_image(path, card_text='Rules')
                expected = (
                    b'\x1d\x76\x30\x00' + struct.pack('<HH', 48, 2)
                    + b'\x80' + bytes(95) + b'\nRules\n\n\n\n'
                )
                send.assert_called_once_with(expected, printer.PRINTER_DEVICE)
