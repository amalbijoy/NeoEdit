# Importing Required libraries & Modules
from tkinter import *
from tkinter import messagebox
from tkinter import filedialog
import base64
from fpdf import FPDF
import re

# Defining NeoEdit Class
class NeoEdit:
    # Defining Constructor
    def __init__(self,root):
        # Assigning root
        self.root = root
        # Title of the window
        self.root.title("NeoEdit")
        # Window Geometry
        self.root.geometry("1200x700+200+150")
        # Initializing filename
        self.filename = None
        # Declaring Title variable
        self.title = StringVar()
        # Declaring Status variable
        self.status = StringVar()
        # Creating Titlebar
        self.titlebar = Label(self.root,textvariable=self.title,font=("times new roman",15,"bold"),bd=2,relief=GROOVE)
        self.titlebar.pack(side=TOP,fill=BOTH)
        self.settitle()
        # Creating Statusbar
        self.statusbar = Label(self.root,textvariable=self.status,font=("times new roman",15,"bold"),bd=2,relief=GROOVE)
        self.statusbar.pack(side=BOTTOM,fill=BOTH)
        self.status.set("Welcome To NeoEdit")
        # Creating Menubar
        self.menubar = Menu(self.root,font=("times new roman",15,"bold"),activebackground="skyblue")
        self.root.config(menu=self.menubar)
        # Creating File Menu
        self.filemenu = Menu(self.menubar,font=("times new roman",12,"bold"),activebackground="skyblue",tearoff=0)
        self.filemenu.add_command(label="New",accelerator="Ctrl+N",command=self.newfile)
        self.filemenu.add_command(label="Open",accelerator="Ctrl+O",command=self.openfile)
        self.filemenu.add_command(label="Save",accelerator="Ctrl+S",command=self.savefile)
        self.filemenu.add_command(label="Save As",accelerator="Ctrl+Shift+S",command=self.saveasfile)
        self.filemenu.add_separator()
        self.filemenu.add_command(label="Export as PDF",command=self.export_pdf)
        self.filemenu.add_separator()
        self.filemenu.add_command(label="Exit",accelerator="Ctrl+Q",command=self.exit)
        self.menubar.add_cascade(label="File", menu=self.filemenu)
        # Creating Edit Menu
        self.editmenu = Menu(self.menubar,font=("times new roman",12,"bold"),activebackground="skyblue",tearoff=0)
        self.editmenu.add_command(label="Cut",accelerator="Ctrl+X",command=self.cut)
        self.editmenu.add_command(label="Copy",accelerator="Ctrl+C",command=self.copy)
        self.editmenu.add_command(label="Paste",accelerator="Ctrl+V",command=self.paste)
        self.editmenu.add_separator()
        self.editmenu.add_command(label="Undo",accelerator="Ctrl+Z",command=self.undo)
        self.editmenu.add_command(label="Redo",accelerator="Ctrl+Y",command=self.redo)
        self.editmenu.add_separator()
        self.editmenu.add_command(label="Find/Replace",accelerator="Ctrl+F",command=self.find_replace)
        self.menubar.add_cascade(label="Edit", menu=self.editmenu)
        # Creating Tools Menu
        self.toolsmenu = Menu(self.menubar,font=("times new roman",12,"bold"),activebackground="skyblue",tearoff=0)
        self.toolsmenu.add_command(label="Base64 Encode",command=self.encode_base64)
        self.toolsmenu.add_command(label="Base64 Decode",command=self.decode_base64)
        self.menubar.add_cascade(label="Tools", menu=self.toolsmenu)
        # Creating Help Menu
        self.helpmenu = Menu(self.menubar,font=("times new roman",12,"bold"),activebackground="skyblue",tearoff=0)
        self.helpmenu.add_command(label="About",command=self.infoabout)
        self.menubar.add_cascade(label="Help", menu=self.helpmenu)
        # Creating Scrollbar
        scrol_y = Scrollbar(self.root,orient=VERTICAL)
        self.txtarea = Text(self.root,yscrollcommand=scrol_y.set,font=("times new roman",15,"bold"),state="normal",relief=GROOVE,undo=True)
        scrol_y.pack(side=RIGHT,fill=Y)
        scrol_y.config(command=self.txtarea.yview)
        self.txtarea.pack(fill=BOTH,expand=1)
        self.shortcuts()
    # Title setting method
    def settitle(self):
        if self.filename:
            self.title.set(self.filename)
        else:
            self.title.set("Untitled - NeoEdit")
    # File Ops
    def newfile(self,*args):
        self.txtarea.delete("1.0",END)
        self.filename = None
        self.settitle()
        self.status.set("New File Created")
        return "break"
    def openfile(self,*args):
        try:
            selected_file = filedialog.askopenfilename(title = "Select file",filetypes = (("All Files","*.*"),("Text Files","*.txt"),("Python Files","*.py")))
            if selected_file:
                with open(selected_file,"r",encoding="utf-8") as infile:
                    content = infile.read()
                self.txtarea.delete("1.0",END)
                self.txtarea.insert(END,content)
                self.filename = selected_file
                self.settitle()
                self.status.set("Opened Successfully")
        except Exception as e:
            messagebox.showerror("Exception",e)
        return "break"
    def savefile(self,*args):
        try:
            if self.filename:
                data = self.txtarea.get("1.0","end-1c")
                with open(self.filename,"w",encoding="utf-8") as outfile:
                    outfile.write(data)
                self.settitle()
                self.status.set("Saved Successfully")
            else:
                self.saveasfile()
        except Exception as e:
            messagebox.showerror("Exception",e)
        return "break"
    def saveasfile(self,*args):
        try:
            untitledfile = filedialog.asksaveasfilename(title = "Save file As",defaultextension=".txt",initialfile = "Untitled.txt",filetypes = (("All Files","*.*"),("Text Files","*.txt"),("Python Files","*.py")))
            if untitledfile:
                data = self.txtarea.get("1.0","end-1c")
                with open(untitledfile,"w",encoding="utf-8") as outfile:
                    outfile.write(data)
                self.filename = untitledfile
                self.settitle()
                self.status.set("Saved Successfully")
        except Exception as e:
            messagebox.showerror("Exception",e)
        return "break"
    def export_pdf(self):
        try:
            text = self.txtarea.get("1.0","end-1c")
            pdf_filename = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile="Document.pdf", filetypes=[("PDF Files", "*.pdf")])
            if pdf_filename:
                pdf = FPDF()
                pdf.add_page()
                pdf.set_font("Arial", size=12)
                for line in text.split('\n'):
                    safe_line = line.encode("latin-1", "replace").decode("latin-1")
                    if safe_line:
                        pdf.set_x(pdf.l_margin)
                        pdf.multi_cell(0, 10, safe_line)
                    else:
                        pdf.ln(10)
                pdf.output(pdf_filename)
                self.status.set("Exported to PDF Successfully")
        except Exception as e:
            messagebox.showerror("Exception",e)
    def exit(self,*args):
        op = messagebox.askyesno("WARNING","Your Unsaved Data May be Lost!!")
        if op>0:
            self.root.destroy()
        return "break"
    # Edit Ops
    def cut(self,*args):
        self.txtarea.event_generate("<<Cut>>")
        return "break"
    def copy(self,*args):
        self.txtarea.event_generate("<<Copy>>")
        return "break"
    def paste(self,*args):
        self.txtarea.event_generate("<<Paste>>")
        return "break"
    def undo(self,*args):
        try:
            self.txtarea.edit_undo()
            self.status.set("Undo Successful")
        except Exception:
            self.status.set("Nothing to Undo")
        return "break"
    def redo(self,*args):
        try:
            self.txtarea.edit_redo()
            self.status.set("Redo Successful")
        except Exception:
            self.status.set("Nothing to Redo")
        return "break"
    def find_replace(self,*args):
        def do_find_replace():
            find_txt = find_entry.get()
            if not find_txt:
                messagebox.showwarning("Find/Replace", "Please enter text to find.", parent=findwin)
                return
            replace_txt = replace_entry.get()
            full_text = self.txtarea.get("1.0","end-1c")
            new_text = full_text.replace(find_txt, replace_txt)
            self.txtarea.delete("1.0",END)
            self.txtarea.insert("1.0", new_text)
            findwin.destroy()
            self.status.set("Find and Replace Done")
        findwin = Toplevel(self.root)
        findwin.title("Find/Replace")
        findwin.geometry("300x150")
        Label(findwin,text="Find:").pack(pady=5)
        find_entry = Entry(findwin)
        find_entry.pack(pady=5)
        Label(findwin,text="Replace:").pack(pady=5)
        replace_entry = Entry(findwin)
        replace_entry.pack(pady=5)
        Button(findwin,text="Replace",command=do_find_replace).pack(pady=20)
        return "break"
    def encode_base64(self):
        try:
            text = self.txtarea.get("1.0", "end-1c")
            encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
            self.txtarea.delete("1.0", END)
            self.txtarea.insert(END, encoded)
            self.status.set("Text Encoded (Base64)")
        except Exception as e:
            messagebox.showerror("Exception",e)
    def decode_base64(self):
        try:
            text = self.txtarea.get("1.0", "end-1c")
            decoded = base64.b64decode(text.encode("ascii")).decode("utf-8")
            self.txtarea.delete("1.0", END)
            self.txtarea.insert(END, decoded)
            self.status.set("Text Decoded (Base64)")
        except Exception as e:
            messagebox.showerror("Exception",e)
    # Backwards-compatible aliases
    encrypt = encode_base64
    decrypt = decode_base64
    def infoabout(self):
        messagebox.showinfo("About NeoEdit","NeoEdit is an enhanced text editor for all your editing needs!")
    def shortcuts(self):
        self.txtarea.bind("<Control-n>",self.newfile)
        self.txtarea.bind("<Control-o>",self.openfile)
        self.txtarea.bind("<Control-s>",self.savefile)
        self.txtarea.bind("<Control-Shift-S>",self.saveasfile)
        self.txtarea.bind("<Control-q>",self.exit)
        self.txtarea.bind("<Control-x>",self.cut)
        self.txtarea.bind("<Control-c>",self.copy)
        self.txtarea.bind("<Control-v>",self.paste)
        self.txtarea.bind("<Control-z>",self.undo)
        self.txtarea.bind("<Control-y>",self.redo)
        self.txtarea.bind("<Control-f>",self.find_replace)

if __name__ == "__main__":
    root = Tk()
    NeoEdit(root)
    root.mainloop()
