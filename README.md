# NeoEdit

A desktop text editor built with Python and Tkinter. Open and save UTF-8 files, find and replace text, undo edits, convert text to or from Base64 and export documents as PDFs.

## Run

Use Python 3.12+ with Tkinter. On Linux Mint and Ubuntu, install Tkinter with `sudo apt install python3-tk` if needed.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python NeoEdit.pyw
```

`fpdf2` (in `requirements.txt`) is optional; NeoEdit starts without it and only requires it for PDF export.

## Shortcuts

| Action | Shortcut |
| --- | --- |
| New or open | Ctrl+N or Ctrl+O |
| Save or save as | Ctrl+S or Ctrl+Shift+S |
| Undo or redo | Ctrl+Z or Ctrl+Y / Ctrl+Shift+Z |
| Find and replace | Ctrl+F |
| Exit | Ctrl+Q |

On macOS, `Command` equivalents are also bound. Unsaved changes show a `*` prefix in the title and trigger a Save/Discard/Cancel prompt before creating a new file, opening another file, or closing. The PDF exporter uses the built-in Latin-1 Helvetica font and replaces unsupported characters with a question mark. Text files retain UTF-8 characters.

## Tests

Run `python -m unittest discover -s tests -v` in a desktop session. The CI workflow uses a virtual display.

## License

[GNU General Public License v3.0](LICENSE)
