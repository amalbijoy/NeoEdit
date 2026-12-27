import base64
import os
import runpy
import sys
import tempfile
import tkinter as tk
import unittest
import warnings
from pathlib import Path
from unittest.mock import Mock, patch

EDITOR_PATH = Path(__file__).resolve().parents[1] / "NeoEdit.pyw"
NeoEdit = runpy.run_path(str(EDITOR_PATH))["NeoEdit"]


def _is_alive(widget):
    try:
        return bool(widget.winfo_exists())
    except tk.TclError:
        return False


def _destroy_if_alive(root):
    if _is_alive(root):
        try:
            root.withdraw()
            root.destroy()
        except tk.TclError:
            pass


def _find_widgets(parent, widget_type):
    found = []
    for child in parent.winfo_children():
        if isinstance(child, widget_type):
            found.append(child)
        found.extend(_find_widgets(child, widget_type))
    return found


class SaveTests(unittest.TestCase):
    """Test real filesystem operations without needing a display."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "note.txt"
        self.path.write_bytes(b"original")
        self.editor = NeoEdit.__new__(NeoEdit)
        self.editor.root = Mock()
        self.editor.title = Mock()
        self.editor.status = Mock()
        self.editor.filename = "previous.txt"
        self.editor.txtarea = Mock()
        self.editor.txtarea.get.return_value = "replacement"

    def test_open_save_preserves_existing_line_endings_byte_for_byte(self):
        self.editor.txtarea.edit_modified.return_value = False
        for raw in (b"one\r\ntwo\r\n", b"one\r\ntwo", b"one\ntwo\n", b"one\rtwo\r",
                    b"\xef\xbb\xbfone\r\ntwo\nthree\rfour", b"", b"one"):
            with self.subTest(raw=raw), patch("tkinter.filedialog.askopenfilename",
                                             return_value=str(self.path)):
                self.path.write_bytes(raw)
                self.editor.openfile()
                text = self.editor.txtarea.insert.call_args.args[1]
                self.assertNotIn("\r", text)
                self.editor.txtarea.get.return_value = text
                self.editor.savefile()
                self.assertEqual(self.path.read_bytes(), raw)

    def test_edited_save_as_uses_document_endings_and_new_resets_them(self):
        self.editor.txtarea.edit_modified.return_value = False
        self.path.write_bytes(b"one\r\ntwo")
        with patch("tkinter.filedialog.askopenfilename", return_value=str(self.path)):
            self.editor.openfile()
        self.editor.txtarea.get.return_value = "one\ntwo\nthree"
        copy = self.path.with_name("copy.txt")
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(copy)):
            self.editor.saveasfile()
        self.assertEqual(copy.read_bytes(), b"one\r\ntwo\r\nthree")
        self.assertEqual(self.path.read_bytes(), b"one\r\ntwo")
        self.editor.newfile()
        self.editor.txtarea.get.return_value = "new\nfile"
        self.assertTrue(self.editor._write_file(copy))
        self.assertEqual(copy.read_bytes(), ("new" + os.linesep + "file").encode())

    def open_note(self, path=None):
        self.editor.txtarea.edit_modified.return_value = False
        with patch("tkinter.filedialog.askopenfilename", return_value=str(path or self.path)):
            self.editor.openfile()
        self.editor.txtarea.edit_modified.reset_mock()
        self.editor.txtarea.edit_modified.return_value = True

    def test_external_edit_with_same_size_and_timestamp_requires_a_separate_copy(self):
        self.open_note()
        before = self.path.stat()
        self.path.write_bytes(b"external")
        os.utime(self.path, ns=(before.st_atime_ns, before.st_mtime_ns))
        with patch("tkinter.messagebox.showwarning") as warning:
            self.assertFalse(self.editor._save_file())
            warning.assert_called_once()
        self.assertEqual(self.path.read_bytes(), b"external")
        self.editor.txtarea.edit_modified.assert_not_called()
        self.assertEqual(self.editor.filename, str(self.path))
        copy = self.path.with_name("copy.txt")
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(copy)):
            self.assertTrue(self.editor._save_as_file())
        self.assertEqual(copy.read_bytes(), b"replacement")
        self.editor.txtarea.get.return_value = "second edit"
        self.assertTrue(self.editor._save_file())
        self.assertEqual(copy.read_bytes(), b"second edit")
        copy.write_bytes(b"changed")
        with patch("tkinter.messagebox.showwarning"):
            self.assertFalse(self.editor._save_file())
        self.assertEqual(copy.read_bytes(), b"changed")

    def test_deletion_blocks_save_and_discard(self):
        self.open_note()
        self.path.unlink()
        with patch("tkinter.messagebox.askyesnocancel", return_value=True), \
                patch("tkinter.messagebox.showwarning") as warning:
            self.assertFalse(self.editor._confirm_discard_changes())
            warning.assert_called_once()
        self.assertFalse(self.path.exists())
        self.assertTrue(self.editor.is_modified())

    def test_conflict_during_write_cleans_up_and_keeps_newer_contents(self):
        self.open_note()
        with patch("os.fsync", side_effect=lambda _: self.path.write_bytes(b"late edit")), \
                patch("tkinter.messagebox.showwarning"):
            self.assertFalse(self.editor._save_file())
        self.assertEqual(self.path.read_bytes(), b"late edit")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_link_retargeted_between_open_and_save(self):
        link = self.path.with_name("alias")
        other = self.path.with_name("other")
        other.write_bytes(b"original")
        try:
            link.symlink_to(self.path)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        self.open_note(link)
        link.unlink()
        link.symlink_to(other)
        with patch("tkinter.messagebox.showwarning"):
            self.assertFalse(self.editor._save_file())
        self.assertEqual(other.read_bytes(), b"original")
        self.assertEqual(self.path.read_bytes(), b"original")

    def test_failed_save_keeps_original_and_buffer_state(self):
        for operation in ("os.fsync", "os.replace"):
            with self.subTest(operation=operation), \
                    patch(operation, side_effect=OSError("save failed")), \
                    patch("tkinter.messagebox.showerror") as error:
                self.assertFalse(self.editor._write_file(str(self.path)))
                error.assert_called_once()
                self.assertEqual(self.path.read_bytes(), b"original")
                self.assertEqual(list(self.path.parent.iterdir()), [self.path])
                self.assertEqual(self.editor.filename, "previous.txt")
                self.editor.txtarea.edit_modified.assert_not_called()

    def test_binary_export_is_also_atomic(self):
        save = NeoEdit.export_pdf.__globals__["_atomic_save"]
        with patch("os.replace", side_effect=OSError("replace failed")), self.assertRaises(OSError):
            save(self.path, bytearray(b"%PDF-1.4"))
        self.assertEqual(self.path.read_bytes(), b"original")
        save(self.path, bytearray(b"%PDF-1.4"))
        self.assertEqual(self.path.read_bytes(), b"%PDF-1.4")

    def test_save_preserves_permissions_and_symlink(self):
        link = self.path.with_name("link.txt")
        try:
            link.symlink_to(self.path)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        self.path.chmod(0o640)
        mode = self.path.stat().st_mode
        self.assertTrue(self.editor._write_file(str(link)))
        self.assertTrue(link.is_symlink())
        self.assertEqual(self.path.read_bytes(), b"replacement")
        self.assertEqual(self.path.stat().st_mode, mode)
        self.assertEqual(self.editor.filename, str(link))


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(_destroy_if_alive, self.root)
        self.editor = NeoEdit(self.root)
        self.editor.txtarea.insert("1.0", "Hello, ప్రపంచం!\nSecond line")
        self.root.update()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_text_round_trip(self):
        path = self.folder / "test.txt"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(path)):
            self.editor.saveasfile()
        self.assertEqual(path.read_text(encoding="utf-8"), "Hello, ప్రపంచం!\nSecond line")
        self.assertFalse(self.editor.is_modified())
        self.assertEqual(self.editor.title.get(), str(path))
        self.editor.newfile()
        self.assertEqual(self.editor.title.get(), "Untitled - NeoEdit")
        with patch("tkinter.filedialog.askopenfilename", return_value=str(path)):
            self.editor.openfile()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), path.read_text(encoding="utf-8"))
        self.assertFalse(self.editor.is_modified())
        self.editor.undo()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), path.read_text(encoding="utf-8"))

    def test_external_edit_leaves_unsaved_text_open_in_tk(self):
        path = self.folder / "shared.txt"
        path.write_bytes(b"first")
        self.editor.txtarea.edit_modified(False)
        with patch("tkinter.filedialog.askopenfilename", return_value=str(path)):
            self.editor.openfile()
        self.editor.txtarea.insert("end-1c", " local")
        path.write_bytes(b"external")
        with patch("tkinter.messagebox.showwarning") as warning:
            self.editor.savefile()
            warning.assert_called_once()
        self.assertTrue(self.editor.is_modified())
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), "first local")
        self.assertEqual(path.read_bytes(), b"external")

    def test_windows_file_keeps_newlines_after_editing_in_tk(self):
        path = self.folder / "windows.txt"
        path.write_bytes(b"first\r\nsecond")
        self.editor.txtarea.edit_modified(False)
        with patch("tkinter.filedialog.askopenfilename", return_value=str(path)):
            self.editor.openfile()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), "first\nsecond")
        self.editor.txtarea.insert("end-1c", "\nthird")
        self.assertTrue(self.editor._save_file())
        self.assertEqual(path.read_bytes(), b"first\r\nsecond\r\nthird")

    def test_base64_round_trip(self):
        original = "Hello, ప్రపంచం!\nSecond line"
        self.editor.encode_base64()
        encoded = self.editor.txtarea.get("1.0", "end-1c")
        self.assertNotEqual(encoded, original)
        self.editor.undo()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), original)
        self.editor.redo()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), encoded)
        self.editor.decode_base64()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), original)
        self.assertIs(self.editor.encrypt.__func__, NeoEdit.encode_base64)
        self.assertIs(self.editor.decrypt.__func__, NeoEdit.decode_base64)

    def test_base64_whitespace_and_validation(self):
        self.editor.txtarea.delete("1.0", tk.END)
        self.editor.txtarea.insert("1.0", "SGVs\nbG8=\r\n  ")
        with patch("tkinter.messagebox.showerror") as error:
            self.editor.decode_base64()
            error.assert_not_called()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), "Hello")

        invalid_utf8_b64 = base64.b64encode(b"\xff\xfe").decode("ascii")
        for bad in ("abc!def=", "ab", "SGVs\u00a0bG8=", invalid_utf8_b64):
            with self.subTest(bad=bad):
                self.editor.txtarea.delete("1.0", tk.END)
                self.editor.txtarea.insert("1.0", bad)
                with patch("tkinter.messagebox.showerror") as error:
                    self.editor.decode_base64()
                    error.assert_called_once()
                self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), bad)
                self.assertEqual(self.editor.status.get(), "Base64 Decode Failed")

    def test_multiline_pdf(self):
        path = self.folder / "sample.pdf"
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", DeprecationWarning)
            with patch("tkinter.filedialog.asksaveasfilename", return_value=str(path)), \
                    patch("tkinter.messagebox.showerror") as error:
                self.editor.export_pdf()
                error.assert_not_called()
        self.assertTrue(path.read_bytes().startswith(b"%PDF-"))
        self.assertEqual(
            [w for w in caught if issubclass(w.category, DeprecationWarning)],
            [],
        )

    def test_missing_fpdf_is_optional(self):
        with patch.dict(sys.modules, {"fpdf": None}):
            loaded = runpy.run_path(str(EDITOR_PATH))["NeoEdit"]
            temp_root = tk.Tk()
            temp_root.withdraw()
            try:
                temp_editor = loaded(temp_root)
                with patch("tkinter.filedialog.asksaveasfilename") as dialog, \
                        patch("tkinter.messagebox.showerror") as error:
                    temp_editor.export_pdf()
                    dialog.assert_not_called()
                    error.assert_called_once()
                self.assertEqual(
                    temp_editor.status.get(),
                    "PDF Export Unavailable (Missing fpdf2)",
                )
            finally:
                _destroy_if_alive(temp_root)

    def test_dirty_tracking_and_save_boolean(self):
        self.assertTrue(self.editor.is_modified())
        self.assertEqual(self.editor.title.get(), "*Untitled - NeoEdit")
        self.assertEqual(self.root.title(), "*Untitled - NeoEdit")

        with patch("tkinter.filedialog.asksaveasfilename", return_value=""):
            self.assertFalse(self.editor._save_file())
        self.assertTrue(self.editor.is_modified())

        target = self.folder / "saved.txt"
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(target)):
            self.assertTrue(self.editor._save_file())
        self.assertFalse(self.editor.is_modified())
        self.assertEqual(self.editor.title.get(), str(target))
        self.assertEqual(self.root.title(), f"{target} - NeoEdit")

        # Save As failure must keep original filename and dirty state
        self.editor.txtarea.insert(tk.END, "!")
        self.assertTrue(self.editor.is_modified())
        with patch("tkinter.filedialog.asksaveasfilename", return_value=str(self.folder)), \
                patch("tkinter.messagebox.showerror") as error:
            self.assertFalse(self.editor._save_as_file())
            error.assert_called_once()
        self.assertEqual(self.editor.filename, str(target))
        self.assertTrue(self.editor.is_modified())

    def test_unsaved_prompts_and_wm_delete_protocol(self):
        self.assertTrue(self.root.protocol("WM_DELETE_WINDOW"))
        original = self.editor.txtarea.get("1.0", "end-1c")

        # Cancel keeps buffer and window alive
        with patch("tkinter.messagebox.askyesnocancel", return_value=None) as prompt:
            self.editor.newfile()
            prompt.assert_called_once()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), original)

        with patch("tkinter.messagebox.askyesnocancel", return_value=None):
            self.editor.openfile()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), original)

        with patch("tkinter.messagebox.askyesnocancel", return_value=None):
            self.editor.exit()
        self.assertTrue(self.root.winfo_exists())

        # Yes + cancelled Save As aborts exit and keeps buffer
        with patch("tkinter.messagebox.askyesnocancel", return_value=True), \
                patch("tkinter.filedialog.asksaveasfilename", return_value=""):
            self.editor.exit()
        self.assertTrue(self.root.winfo_exists())
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), original)

        # Yes + valid save persists and exits cleanly
        target = self.folder / "exit_saved.txt"
        with patch("tkinter.messagebox.askyesnocancel", return_value=True), \
                patch("tkinter.filedialog.asksaveasfilename", return_value=str(target)):
            self.editor.exit()
        self.assertEqual(target.read_text(encoding="utf-8"), original)
        self.assertFalse(_is_alive(self.root))

    def test_clean_new_open_exit_do_not_prompt(self):
        path = self.folder / "clean.txt"
        path.write_text("clean content", encoding="utf-8")
        self.editor.txtarea.edit_modified(False)

        with patch("tkinter.messagebox.askyesnocancel") as prompt:
            self.editor.newfile()
            with patch("tkinter.filedialog.askopenfilename", return_value=str(path)):
                self.editor.openfile()
            self.editor.exit()
            prompt.assert_not_called()
        self.assertFalse(_is_alive(self.root))

    def test_open_non_utf8_preserves_buffer(self):
        target = self.folder / "existing.txt"
        target.write_text("existing text", encoding="utf-8")
        with patch("tkinter.filedialog.askopenfilename", return_value=str(target)):
            self.editor.txtarea.edit_modified(False)
            self.editor.openfile()
        self.editor.txtarea.insert(tk.END, " edited")
        expected = self.editor.txtarea.get("1.0", "end-1c")

        binary = self.folder / "invalid.bin"
        binary.write_bytes(b"\xff\xfe\x80\x81")
        with patch("tkinter.messagebox.askyesnocancel", return_value=False), \
                patch("tkinter.filedialog.askopenfilename", return_value=str(binary)), \
                patch("tkinter.messagebox.showerror") as error:
            self.editor.openfile()
            error.assert_called_once()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), expected)
        self.assertEqual(self.editor.filename, str(target))
        self.assertTrue(self.editor.is_modified())

    def test_find_replace_dialog_reuse_zero_match_and_undo(self):
        self.editor.txtarea.delete("1.0", tk.END)
        self.editor.txtarea.insert("1.0", "cat dog cat")
        self.editor.txtarea.edit_reset()
        self.editor.txtarea.edit_modified(False)

        self.editor.find_replace()
        first_win = self.editor._find_window
        self.assertIsNotNone(first_win)
        self.editor.find_replace()
        self.assertIs(self.editor._find_window, first_win)
        toplevels = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)]
        self.assertEqual(len(toplevels), 1)

        entries = _find_widgets(first_win, tk.Entry)
        buttons = {b.cget("text"): b for b in _find_widgets(first_win, tk.Button)}
        find_entry, replace_entry = entries

        # Empty query warns and keeps dialog open
        with patch("tkinter.messagebox.showwarning") as warn:
            buttons["Replace All"].invoke()
            warn.assert_called_once()
        self.assertTrue(_is_alive(first_win))

        # Zero matches must not dirty buffer or close dialog
        find_entry.insert(0, "bird")
        replace_entry.insert(0, "fox")
        with patch("tkinter.messagebox.showinfo") as info:
            buttons["Replace All"].invoke()
            info.assert_called_once()
        self.assertTrue(_is_alive(first_win))
        self.assertFalse(self.editor.is_modified())
        self.assertEqual(self.editor.status.get(), "No matches found")
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), "cat dog cat")

        # Matching replacement updates count, closes dialog, and undoes in one step
        find_entry.delete(0, tk.END)
        find_entry.insert(0, "cat")
        buttons["Replace All"].invoke()
        self.assertIsNone(self.editor._find_window)
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), "fox dog fox")
        self.assertEqual(self.editor.status.get(), "Replaced 2 matches")
        self.assertTrue(self.editor.is_modified())

        self.editor.undo()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), "cat dog cat")
        self.assertFalse(self.editor.is_modified())
        self.assertEqual(self.editor.title.get(), "Untitled - NeoEdit")

        # Singular match count grammar
        self.editor.find_replace()
        win2 = self.editor._find_window
        find_entry2, replace_entry2 = _find_widgets(win2, tk.Entry)
        buttons2 = {b.cget("text"): b for b in _find_widgets(win2, tk.Button)}
        find_entry2.insert(0, "dog")
        replace_entry2.insert(0, "wolf")
        buttons2["Replace All"].invoke()
        self.assertEqual(self.editor.txtarea.get("1.0", "end-1c"), "cat wolf cat")
        self.assertEqual(self.editor.status.get(), "Replaced 1 match")

    def test_find_replace_close_and_bindings(self):
        self.editor.find_replace()
        win = self.editor._find_window
        self.assertIsNotNone(win)
        entries = _find_widgets(win, tk.Entry)
        buttons = {b.cget("text"): b for b in _find_widgets(win, tk.Button)}
        self.assertTrue(win.bind("<Escape>"))
        self.assertTrue(win.protocol("WM_DELETE_WINDOW"))
        for entry in entries:
            self.assertTrue(entry.bind("<Return>"))
        buttons["Cancel"].invoke()
        self.assertIsNone(self.editor._find_window)
        self.assertFalse(_is_alive(win))

    def test_shortcuts_bound_on_root_and_text(self):
        expected = [
            "<Control-n>", "<Control-N>",
            "<Control-o>", "<Control-O>",
            "<Control-s>", "<Control-S>",
            "<Control-Shift-S>", "<Control-Shift-s>",
            "<Control-q>", "<Control-Q>",
            "<Control-x>", "<Control-X>",
            "<Control-c>", "<Control-C>",
            "<Control-v>", "<Control-V>",
            "<Control-z>", "<Control-Z>",
            "<Control-y>", "<Control-Y>",
            "<Control-Shift-Z>", "<Control-Shift-z>",
            "<Control-f>", "<Control-F>",
        ]
        for seq in expected:
            with self.subTest(seq=seq):
                self.assertTrue(self.root.bind(seq))
                self.assertTrue(self.editor.txtarea.bind(seq))
