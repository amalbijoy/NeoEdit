# Importing Required libraries & Modules
import base64
import binascii
import hashlib
import os
from pathlib import Path
import re
import stat
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox


class DocumentChangedError(OSError):
    """The saved document no longer matches the version being edited."""


def _verify_version(path, target, expected):
    saved_target, digest = expected
    if target != saved_target or Path(path).resolve() != saved_target:
        raise DocumentChangedError("The file now points to a different location.")
    try:
        current = hashlib.sha256()
        with target.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                current.update(block)
    except FileNotFoundError as exc:
        raise DocumentChangedError("The file was removed or renamed.") from exc
    if current.digest() != digest:
        raise DocumentChangedError("The file has changed on disk.")


def _atomic_save(path, data, expected=None):
    """Replace a document only after its full contents are on disk."""
    target = Path(path).resolve()
    try:
        mode = target.stat().st_mode
    except FileNotFoundError:
        mode = None
    else:
        if not stat.S_ISREG(mode):
            raise OSError(f"Not a regular file: {target}")
        if not os.access(target, os.W_OK):
            raise PermissionError(f"Cannot write to {target}")

    # Use the destination filesystem so the final rename is atomic. Close
    # the temporary file first because Windows cannot replace an open file.
    if isinstance(data, str):
        data = data.encode("utf-8")
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=target.parent, delete=False) as out:
            temp = Path(out.name)
            out.write(data)
            out.flush()
            if mode is not None:
                temp.chmod(mode & 0o777)
            os.fsync(out.fileno())
        # Recheck after flushing the temporary file so a change during the
        # write also leaves the external version alone.
        if expected is not None:
            _verify_version(path, target, expected)
        os.replace(temp, target)
        temp = None
        return target
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


# Defining NeoEdit Class
class NeoEdit:
    # Tk edits LF text. Translate at the file boundary only, including Save As.
    _newline = os.linesep
    _mixed_endings = ()
    _file_version = None

    # Defining Constructor
    def __init__(self, root):
        # Assigning root
        self.root = root
        self._is_aqua = self.root.tk.call("tk", "windowingsystem") == "aqua"
        accel_mod = "Cmd" if self._is_aqua else "Ctrl"
        # Window Geometry
        self.root.geometry("1200x700+200+150")
        self.root.protocol("WM_DELETE_WINDOW", self.exit)
        # Initializing state
        self.filename = None
        self._find_window = None
        self._find_entry = None
        # Declaring Title variable
        self.title = tk.StringVar()
        # Declaring Status variable
        self.status = tk.StringVar()
        # Creating Titlebar
        self.titlebar = tk.Label(self.root, textvariable=self.title, font=("times new roman", 15, "bold"), bd=2, relief=tk.GROOVE)
        self.titlebar.pack(side=tk.TOP, fill=tk.BOTH)
        # Creating Statusbar
        self.statusbar = tk.Label(self.root, textvariable=self.status, font=("times new roman", 15, "bold"), bd=2, relief=tk.GROOVE)
        self.statusbar.pack(side=tk.BOTTOM, fill=tk.BOTH)
        self.status.set("Welcome To NeoEdit")
        # Creating Menubar
        self.menubar = tk.Menu(self.root, font=("times new roman", 15, "bold"), activebackground="skyblue")
        self.root.config(menu=self.menubar)
        # Creating File Menu
        self.filemenu = tk.Menu(self.menubar, font=("times new roman", 12, "bold"), activebackground="skyblue", tearoff=0)
        self.filemenu.add_command(label="New", accelerator=f"{accel_mod}+N", command=self.newfile)
        self.filemenu.add_command(label="Open", accelerator=f"{accel_mod}+O", command=self.openfile)
        self.filemenu.add_command(label="Save", accelerator=f"{accel_mod}+S", command=self.savefile)
        self.filemenu.add_command(label="Save As", accelerator=f"{accel_mod}+Shift+S", command=self.saveasfile)
        self.filemenu.add_separator()
        self.filemenu.add_command(label="Export as PDF", command=self.export_pdf)
        self.filemenu.add_separator()
        self.filemenu.add_command(label="Exit", accelerator=f"{accel_mod}+Q", command=self.exit)
        self.menubar.add_cascade(label="File", menu=self.filemenu)
        # Creating Edit Menu
        self.editmenu = tk.Menu(self.menubar, font=("times new roman", 12, "bold"), activebackground="skyblue", tearoff=0)
        self.editmenu.add_command(label="Cut", accelerator=f"{accel_mod}+X", command=self.cut)
        self.editmenu.add_command(label="Copy", accelerator=f"{accel_mod}+C", command=self.copy)
        self.editmenu.add_command(label="Paste", accelerator=f"{accel_mod}+V", command=self.paste)
        self.editmenu.add_separator()
        self.editmenu.add_command(label="Undo", accelerator=f"{accel_mod}+Z", command=self.undo)
        self.editmenu.add_command(label="Redo", accelerator=f"{accel_mod}+Y", command=self.redo)
        self.editmenu.add_separator()
        self.editmenu.add_command(label="Find/Replace", accelerator=f"{accel_mod}+F", command=self.find_replace)
        self.menubar.add_cascade(label="Edit", menu=self.editmenu)
        # Creating Tools Menu
        self.toolsmenu = tk.Menu(self.menubar, font=("times new roman", 12, "bold"), activebackground="skyblue", tearoff=0)
        self.toolsmenu.add_command(label="Base64 Encode", command=self.encode_base64)
        self.toolsmenu.add_command(label="Base64 Decode", command=self.decode_base64)
        self.menubar.add_cascade(label="Tools", menu=self.toolsmenu)
        # Creating Help Menu
        self.helpmenu = tk.Menu(self.menubar, font=("times new roman", 12, "bold"), activebackground="skyblue", tearoff=0)
        self.helpmenu.add_command(label="About", command=self.infoabout)
        self.menubar.add_cascade(label="Help", menu=self.helpmenu)
        # Creating Scrollbar
        scrol_y = tk.Scrollbar(self.root, orient=tk.VERTICAL)
        self.txtarea = tk.Text(self.root, yscrollcommand=scrol_y.set, font=("times new roman", 15, "bold"), state="normal", relief=tk.GROOVE, undo=True)
        scrol_y.pack(side=tk.RIGHT, fill=tk.Y)
        scrol_y.config(command=self.txtarea.yview)
        self.txtarea.pack(fill=tk.BOTH, expand=1)
        self.txtarea.bind("<<Modified>>", self._on_modified)
        self.settitle()
        self.shortcuts()
        self.txtarea.focus_set()

    # Dirty-state & title helpers
    def is_modified(self):
        return bool(self.txtarea.edit_modified())

    def _on_modified(self, *args):
        self.settitle()

    def settitle(self):
        marker = "*" if self.is_modified() else ""
        if self.filename:
            display = f"{marker}{self.filename}"
            window_title = f"{marker}{self.filename} - NeoEdit"
        else:
            display = f"{marker}Untitled - NeoEdit"
            window_title = display
        self.title.set(display)
        self.root.title(window_title)

    def _replace_buffer(self, new_text):
        prev_autoseparators = self.txtarea.cget("autoseparators")
        self.txtarea.configure(autoseparators=False)
        try:
            self.txtarea.edit_separator()
            self.txtarea.delete("1.0", tk.END)
            if new_text:
                self.txtarea.insert("1.0", new_text)
            self.txtarea.edit_separator()
        finally:
            self.txtarea.configure(autoseparators=prev_autoseparators)
        self.settitle()

    def _confirm_discard_changes(self):
        if not self.is_modified():
            return True
        choice = messagebox.askyesnocancel(
            "Unsaved Changes",
            "Do you want to save changes before continuing?",
            parent=self.root,
        )
        if choice is None:
            return False
        if choice:
            return self._save_file()
        return True

    def _write_file(self, path):
        try:
            data = self.txtarea.get("1.0", "end-1c")
            data = data.replace("\r\n", "\n").replace("\r", "\n")
            if self._mixed_endings:
                endings = iter(self._mixed_endings)
                data = re.sub("\n", lambda _: next(endings, self._newline), data)
            else:
                data = data.replace("\n", self._newline)
            expected = self._file_version
            if expected and Path(path).absolute() != Path(self.filename).absolute() \
                    and Path(path).resolve() != expected[0]:
                expected = None  # Save As to a separate document
            encoded = data.encode("utf-8")
            digest = hashlib.sha256(encoded).digest()
            target = _atomic_save(path, encoded, expected)
        except DocumentChangedError as exc:
            self.status.set("Save stopped — file changed on disk")
            messagebox.showwarning(
                "File changed on disk",
                f"{exc}\nYour edits are still open. Use Save As to save a separate copy.",
                parent=self.root,
            )
            return False
        except Exception as e:
            self.status.set("Failed to Save File")
            messagebox.showerror("Exception", e, parent=self.root)
            return False
        self.filename = path
        self._file_version = (target, digest)
        self.txtarea.edit_modified(False)
        self.settitle()
        self.status.set("Saved Successfully")
        return True

    def _save_file(self):
        if self.filename:
            return self._write_file(self.filename)
        return self._save_as_file()

    def _save_as_file(self):
        try:
            target = filedialog.asksaveasfilename(
                parent=self.root,
                title="Save file As",
                defaultextension=".txt",
                initialfile="Untitled.txt",
                filetypes=(("All Files", "*.*"), ("Text Files", "*.txt"), ("Python Files", "*.py")),
            )
        except Exception as e:
            self.status.set("Failed to Save File")
            messagebox.showerror("Exception", e, parent=self.root)
            return False
        if not target:
            return False
        return self._write_file(target)

    # File Ops
    def newfile(self, *args):
        if not self._confirm_discard_changes():
            return "break"
        self.txtarea.delete("1.0", tk.END)
        self.txtarea.edit_reset()
        self.txtarea.edit_modified(False)
        self.filename = None
        self._newline = os.linesep
        self._mixed_endings = ()
        self._file_version = None
        self.settitle()
        self.status.set("New File Created")
        return "break"

    def openfile(self, *args):
        if not self._confirm_discard_changes():
            return "break"
        try:
            selected_file = filedialog.askopenfilename(
                parent=self.root,
                title="Select file",
                filetypes=(("All Files", "*.*"), ("Text Files", "*.txt"), ("Python Files", "*.py")),
            )
            if not selected_file:
                return "break"
            target = Path(selected_file).resolve()
            with open(target, "r", encoding="utf-8", newline="") as infile:
                content = infile.read()
                newline = infile.newlines or os.linesep
            digest = hashlib.sha256(content.encode("utf-8")).digest()
            mixed = ()
            if isinstance(newline, tuple):
                # Preserve each existing separator by position in mixed files.
                mixed = tuple(re.findall(r"\r\n?|\n", content))
                newline = mixed[0]
            content = content.replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError as e:
            self.status.set("Failed to Open File (Not UTF-8)")
            messagebox.showerror(
                "Open File Error",
                f"Could not decode file as UTF-8:\n{e}",
                parent=self.root,
            )
            return "break"
        except Exception as e:
            self.status.set("Failed to Open File")
            messagebox.showerror("Exception", e, parent=self.root)
            return "break"
        self.txtarea.delete("1.0", tk.END)
        self.txtarea.insert("1.0", content)
        self.txtarea.mark_set(tk.INSERT, "1.0")
        self.txtarea.see("1.0")
        self.txtarea.edit_reset()
        self.txtarea.edit_modified(False)
        self.filename = selected_file
        self._file_version = (target, digest)
        self._newline = newline
        self._mixed_endings = mixed
        self.settitle()
        self.status.set("Opened Successfully")
        return "break"

    def savefile(self, *args):
        self._save_file()
        return "break"

    def saveasfile(self, *args):
        self._save_as_file()
        return "break"

    def export_pdf(self):
        try:
            from fpdf import FPDF
        except ImportError:
            self.status.set("PDF Export Unavailable (Missing fpdf2)")
            messagebox.showerror(
                "Missing Dependency",
                "PDF export requires fpdf2. Install it with: python -m pip install fpdf2",
                parent=self.root,
            )
            return
        try:
            text = self.txtarea.get("1.0", "end-1c")
            pdf_filename = filedialog.asksaveasfilename(
                parent=self.root,
                title="Export as PDF",
                defaultextension=".pdf",
                initialfile="Document.pdf",
                filetypes=[("PDF Files", "*.pdf")],
            )
            if pdf_filename:
                pdf = FPDF()
                pdf.add_page()
                pdf.set_font("Helvetica", size=12)
                for line in text.split("\n"):
                    safe_line = line.encode("latin-1", "replace").decode("latin-1")
                    if safe_line:
                        pdf.set_x(pdf.l_margin)
                        pdf.multi_cell(0, 10, safe_line)
                    else:
                        pdf.ln(10)
                _atomic_save(pdf_filename, pdf.output())
                self.status.set("Exported to PDF Successfully")
        except Exception as e:
            self.status.set("PDF Export Failed")
            messagebox.showerror("Exception", e, parent=self.root)

    def exit(self, *args):
        if not self._confirm_discard_changes():
            return "break"
        self.root.destroy()
        return "break"

    # Edit Ops
    def cut(self, *args):
        self.txtarea.event_generate("<<Cut>>")
        return "break"

    def copy(self, *args):
        self.txtarea.event_generate("<<Copy>>")
        return "break"

    def paste(self, *args):
        self.txtarea.event_generate("<<Paste>>")
        return "break"

    def undo(self, *args):
        try:
            self.txtarea.edit_undo()
            self.settitle()
            self.status.set("Undo Successful")
        except tk.TclError:
            self.status.set("Nothing to Undo")
        return "break"

    def redo(self, *args):
        try:
            self.txtarea.edit_redo()
            self.settitle()
            self.status.set("Redo Successful")
        except tk.TclError:
            self.status.set("Nothing to Redo")
        return "break"

    def find_replace(self, *args):
        if self._find_window is not None and self._find_window.winfo_exists():
            self._find_window.deiconify()
            self._find_window.lift()
            if self._find_entry is not None and self._find_entry.winfo_exists():
                self._find_entry.focus_set()
            return "break"

        findwin = tk.Toplevel(self.root)
        findwin.title("Find/Replace")
        findwin.transient(self.root)
        findwin.resizable(False, False)

        def close_find(*_args):
            if self._find_window is findwin:
                self._find_window = None
                self._find_entry = None
            if findwin.winfo_exists():
                findwin.destroy()
            if self.txtarea.winfo_exists():
                self.txtarea.focus_set()
            return "break"

        def do_find_replace(*_args):
            find_txt = find_entry.get()
            if not find_txt:
                messagebox.showwarning("Find/Replace", "Please enter text to find.", parent=findwin)
                find_entry.focus_set()
                return "break"
            replace_txt = replace_entry.get()
            full_text = self.txtarea.get("1.0", "end-1c")
            count = full_text.count(find_txt)
            if count == 0:
                self.status.set("No matches found")
                messagebox.showinfo("Find/Replace", f"No matches found for {find_txt!r}.", parent=findwin)
                find_entry.focus_set()
                return "break"
            new_text = full_text.replace(find_txt, replace_txt)
            if new_text != full_text:
                self._replace_buffer(new_text)
            close_find()
            noun = "match" if count == 1 else "matches"
            self.status.set(f"Replaced {count} {noun}")
            return "break"

        container = tk.Frame(findwin, padx=16, pady=12)
        container.pack(fill=tk.BOTH, expand=True)
        tk.Label(container, text="Find:").grid(row=0, column=0, sticky=tk.W, pady=4)
        find_entry = tk.Entry(container, width=28)
        find_entry.grid(row=0, column=1, padx=(8, 0), pady=4)
        tk.Label(container, text="Replace:").grid(row=1, column=0, sticky=tk.W, pady=4)
        replace_entry = tk.Entry(container, width=28)
        replace_entry.grid(row=1, column=1, padx=(8, 0), pady=4)
        buttons = tk.Frame(container)
        buttons.grid(row=2, column=0, columnspan=2, pady=(12, 0))
        tk.Button(buttons, text="Replace All", command=do_find_replace).pack(side=tk.LEFT, padx=4)
        tk.Button(buttons, text="Cancel", command=close_find).pack(side=tk.LEFT, padx=4)
        find_entry.bind("<Return>", do_find_replace)
        replace_entry.bind("<Return>", do_find_replace)
        findwin.bind("<Escape>", close_find)
        findwin.protocol("WM_DELETE_WINDOW", close_find)
        self._find_window = findwin
        self._find_entry = find_entry
        find_entry.focus_set()
        return "break"

    def encode_base64(self):
        try:
            text = self.txtarea.get("1.0", "end-1c")
            encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
        except Exception as e:
            self.status.set("Base64 Encode Failed")
            messagebox.showerror("Base64 Error", e, parent=self.root)
            return
        if encoded != text:
            self._replace_buffer(encoded)
        self.status.set("Text Encoded (Base64)")

    def decode_base64(self):
        try:
            text = self.txtarea.get("1.0", "end-1c")
            compact = b"".join(text.encode("ascii").split())
            decoded = base64.b64decode(compact, validate=True).decode("utf-8")
        except (binascii.Error, UnicodeError) as e:
            self.status.set("Base64 Decode Failed")
            messagebox.showerror("Base64 Error", f"Invalid Base64 UTF-8 input:\n{e}", parent=self.root)
            return
        except Exception as e:
            self.status.set("Base64 Decode Failed")
            messagebox.showerror("Exception", e, parent=self.root)
            return
        if decoded != text:
            self._replace_buffer(decoded)
        self.status.set("Text Decoded (Base64)")

    # Backwards-compatible aliases
    encrypt = encode_base64
    decrypt = decode_base64

    def infoabout(self):
        messagebox.showinfo(
            "About NeoEdit",
            "NeoEdit is an enhanced text editor for all your editing needs!",
            parent=self.root,
        )

    def _bind_shortcut(self, key, handler, shift=False):
        lower = key.lower()
        upper = key.upper()
        modifiers = ("Control", "Command") if self._is_aqua else ("Control",)
        for mod in modifiers:
            if shift:
                sequences = (f"<{mod}-Shift-{upper}>", f"<{mod}-Shift-{lower}>")
            else:
                sequences = (f"<{mod}-{lower}>", f"<{mod}-{upper}>")
            for seq in sequences:
                self.root.bind(seq, handler)
                self.txtarea.bind(seq, handler)

    def shortcuts(self):
        self._bind_shortcut("n", self.newfile)
        self._bind_shortcut("o", self.openfile)
        self._bind_shortcut("s", self.savefile)
        self._bind_shortcut("s", self.saveasfile, shift=True)
        self._bind_shortcut("q", self.exit)
        self._bind_shortcut("x", self.cut)
        self._bind_shortcut("c", self.copy)
        self._bind_shortcut("v", self.paste)
        self._bind_shortcut("z", self.undo)
        self._bind_shortcut("y", self.redo)
        self._bind_shortcut("z", self.redo, shift=True)
        self._bind_shortcut("f", self.find_replace)


if __name__ == "__main__":
    root = tk.Tk()
    NeoEdit(root)
    root.mainloop()
