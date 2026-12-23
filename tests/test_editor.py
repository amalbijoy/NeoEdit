import runpy
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

NeoEdit = runpy.run_path(str(Path(__file__).resolve().parents[1] / "NeoEdit.pyw"))["NeoEdit"]


class EditorTests(unittest.TestCase):
    def setUp(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.editor = NeoEdit(root)
        self.editor.txtarea.insert("1.0", "Hello, ప్రపంచం!\nSecond line")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_text_round_trip(self):
        path = self.folder / "test.txt"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(path)):
            self.editor.saveasfile()
        self.assertEqual(path.read_text(encoding="utf-8"), "Hello, ప్రపంచం!\nSecond line")
        self.editor.newfile()
        with patch("tkinter.filedialog.askopenfilename", return_value=str(path)):
            self.editor.openfile()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), path.read_text(encoding="utf-8"))

    def test_base64_round_trip(self):
        self.editor.encode_base64()
        self.editor.decode_base64()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), "Hello, ప్రపంచం!\nSecond line")

    def test_multiline_pdf(self):
        path = self.folder / "sample.pdf"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(path)), \
                patch("tkinter.messagebox.showerror") as error:
            self.editor.export_pdf()
            error.assert_not_called()
        self.assertTrue(path.read_bytes().startswith(b"%PDF-"))
