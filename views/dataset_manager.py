import os
import socket
import tkinter as tk
from tkinter import filedialog
import webbrowser
from termcolor import cprint


def _find_free_port(host="127.0.0.1"):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return sock.getsockname()[1]


class DatasetManager:

    def __init__(self, on_file_change=None, domain="http://127.0.0.1") -> None:
        self.on_file_change = on_file_change
        self.used_ports = []
        self.domain = domain
        self.app = tk.Tk()
        self.app.config(bg="#f4f6f9")
        self.app.title("Wordalyzer")
        self.app.minsize(640, 440)

        header = tk.Frame(self.app, bg="#f4f6f9")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=20, pady=(18, 10))
        tk.Label(
            header,
            text="Wordalyzer",
            font=("Segoe UI", 20, "bold"),
            fg="#111827",
            bg="#f4f6f9",
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            header,
            text="Select a SQLite database to open its dashboard",
            font=("Segoe UI", 10),
            fg="#4b5563",
            bg="#f4f6f9",
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        list_frame = tk.Frame(self.app, bg="#f4f6f9")
        list_frame.grid(row=1, column=0, sticky="nsew", padx=(20, 12), pady=10)
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)

        self.lst_datasets = tk.Listbox(
            list_frame,
            width=48,
            height=18,
            font=("Segoe UI", 11),
            bg="#ffffff",
            fg="#111827",
            selectbackground="#2563eb",
            selectforeground="#ffffff",
            highlightthickness=1,
            highlightbackground="#d0d7de",
            relief=tk.FLAT,
            activestyle="none",
        )
        self.lst_datasets.grid(row=0, column=0, sticky="nsew")
        self.lst_datasets.bind("<<ListboxSelect>>", self.open_dashboard)

        self.list_scrollbar = tk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.lst_datasets.yview)
        self.list_scrollbar.grid(row=0, column=1, sticky="ns")
        self.lst_datasets.config(yscrollcommand=self.list_scrollbar.set)

        actions = tk.Frame(self.app, bg="#f4f6f9")
        actions.grid(row=1, column=1, sticky="ns", padx=(0, 20), pady=10)

        tk.Button(
            actions,
            text="Open Database",
            command=self.open_database,
            font=("Segoe UI", 11, "bold"),
            bg="#2563eb",
            fg="#ffffff",
            activebackground="#1d4ed8",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            width=16,
            pady=10,
            cursor="hand2",
        ).pack(anchor="n", pady=(0, 10))

        tk.Button(
            actions,
            text="Exit",
            command=self.app.destroy,
            font=("Segoe UI", 11),
            bg="#e5e7eb",
            fg="#111827",
            activebackground="#d1d5db",
            relief=tk.FLAT,
            width=16,
            pady=10,
            cursor="hand2",
        ).pack(anchor="n")

        self.status_var = tk.StringVar(value="Ready")
        tk.Label(
            self.app,
            textvariable=self.status_var,
            font=("Segoe UI", 9),
            fg="#4b5563",
            bg="#f4f6f9",
            anchor="w",
        ).grid(row=2, column=0, columnspan=2, sticky="ew", padx=20, pady=(0, 14))

        self.app.grid_rowconfigure(1, weight=1)
        self.app.grid_columnconfigure(0, weight=1)

    def show(self):
        self.app.mainloop()

    def open_database(self):
        database_path = ""
        try:
            database_path = filedialog.askopenfilename(
                title="Select SQLite Database",
                filetypes=[("SQLite databases", "*.db *.sqlite *.sqlite3"), ("All files", "*.*")],
            )
            if not database_path:
                return None
            short_filename = os.path.basename(database_path)
            if self.on_file_change:
                port = _find_free_port()
                while port in self.used_ports:
                    port = _find_free_port()
                self.lst_datasets.insert(tk.END, f"{short_filename} @ {self.domain}:{port}")
                self.on_file_change(database_path, port, self.domain, short_filename)
                self.used_ports.append(port)
                self.status_var.set(f"Running {len(self.used_ports)} dashboard(s)")
            else:
                self.lst_datasets.insert(tk.END, f"{short_filename} @ ???")
                self.status_var.set(f"Loaded {short_filename}")
        except Exception as ex:
            self.status_var.set(f"Failed to open database: {ex}")
            cprint(f"Failed to open database: {ex}")
        return database_path

    def open_dashboard(self, event):
        selection = event.widget.curselection()
        if selection:
            index = selection[0]
            if 0 <= index < len(self.used_ports):
                port = self.used_ports[index]
                webbrowser.open(f"{self.domain}:{port}")


if __name__ == '__main__':
    DatasetManager().show()
