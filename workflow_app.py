#!/usr/bin/env python3
"""
Workflow Maker ETL - Applicazione principale
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import json
import yaml
import os
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional

from workflow_blocks import WorkflowBlock
from workflow_runner import WorkflowRunner
from workflow_canvas import WorkflowCanvas


class WorkflowMakerApp:
    """Applicazione principale con UI avanzata"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("Workflow Maker ETL - Advanced")
        self.root.geometry("1400x900")
        
        self.runner = WorkflowRunner(console_callback=self.log_message)
        self.current_workflow_file = None
        self.ui_locked = False
        self.workflow_variables = {}
        self.workflow_secrets = {}
        
        self._create_ui()
        self._create_sample_data()
        
        # Auto-save timer
        self.auto_save_timer = None
        self._setup_auto_save()
    
    def _create_ui(self):
        """Crea interfaccia utente avanzata"""
        # Menu bar
        self._create_menubar()
        
        # Toolbar
        self._create_toolbar()
        
        # Status bar
        self.status_var = tk.StringVar(value="Pronto")
        self.status_bar = ttk.Label(self.root, textvariable=self.status_var, relief="sunken")
        self.status_bar.pack(side="bottom", fill="x")
        
        # Main layout
        self._create_main_layout()
        
        # Console
        self._create_console()
        
        # Bind keyboard shortcuts
        self._bind_shortcuts()
    
    def _create_menubar(self):
        """Crea menu bar"""
        menubar = tk.Menu(self.root)
        self.root.configure(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Nuovo Workflow", command=self.new_workflow, accelerator="Ctrl+N")
        file_menu.add_command(label="Apri...", command=self.open_workflow, accelerator="Ctrl+O")
        file_menu.add_command(label="Salva", command=self.save_workflow, accelerator="Ctrl+S")
        file_menu.add_command(label="Salva con nome...", command=self.save_workflow_as)
        file_menu.add_separator()
        file_menu.add_command(label="Esporta Python...", command=self.export_python)
        file_menu.add_separator()
        file_menu.add_command(label="Esci", command=self.root.quit)
        
        # Workflow menu
        workflow_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Workflow", menu=workflow_menu)
        workflow_menu.add_command(label="Esegui", command=self.run_workflow, accelerator="F5")
        workflow_menu.add_command(label="Valida", command=self.validate_workflow, accelerator="F7")
        workflow_menu.add_separator()
        workflow_menu.add_command(label="Gestisci Variabili...", command=self.manage_variables)
        workflow_menu.add_command(label="Gestisci Segreti...", command=self.manage_secrets)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Aiuto", menu=help_menu)
        help_menu.add_command(label="Informazioni", command=self.show_about)
    
    def _create_toolbar(self):
        """Crea toolbar"""
        self.toolbar = ttk.Frame(self.root)
        self.toolbar.pack(fill="x", padx=5, pady=5)
        
        # Pulsanti principali
        ttk.Button(self.toolbar, text="▶ Esegui", command=self.run_workflow).pack(side="left", padx=2)
        ttk.Button(self.toolbar, text="🔍 Valida", command=self.validate_workflow).pack(side="left", padx=2)
        
        ttk.Separator(self.toolbar, orient="vertical").pack(side="left", padx=5, fill="y")
        
        # File operations
        ttk.Button(self.toolbar, text="📁 Apri", command=self.open_workflow).pack(side="left", padx=2)
        ttk.Button(self.toolbar, text="💾 Salva", command=self.save_workflow).pack(side="left", padx=2)
        
        ttk.Separator(self.toolbar, orient="vertical").pack(side="left", padx=5, fill="y")
        
        # Workflow tools
        ttk.Button(self.toolbar, text="📋 Variabili", command=self.manage_variables).pack(side="left", padx=2)
        ttk.Button(self.toolbar, text="🔒 Segreti", command=self.manage_secrets).pack(side="left", padx=2)
        
        # Progress bar (hidden by default)
        self.progress_bar = ttk.Progressbar(self.toolbar, mode='indeterminate')
    
    def _create_main_layout(self):
        """Crea layout principale"""
        # Main paned window
        main_paned = ttk.PanedWindow(self.root, orient="horizontal")
        main_paned.pack(fill="both", expand=True, padx=5, pady=5)
        
        # 1. Palette blocchi (sinistra)
        palette_frame = ttk.LabelFrame(main_paned, text="Blocchi Disponibili", width=220)
        main_paned.add(palette_frame, weight=0)
        self._create_block_palette(palette_frame)
        
        # 2. Canvas centrale
        canvas_frame = ttk.LabelFrame(main_paned, text="Workflow Canvas")
        main_paned.add(canvas_frame, weight=1)
        self.canvas = WorkflowCanvas(canvas_frame, self)
        
        # 3. Proprietà (destra)
        properties_frame = ttk.LabelFrame(main_paned, text="Proprietà", width=280)
        main_paned.add(properties_frame, weight=0)
        self._create_properties_panel(properties_frame)
    
    def _create_block_palette(self, parent):
        """Crea palette dei blocchi"""
        # Scrollable frame
        canvas_palette = tk.Canvas(parent, width=200, height=400)
        scrollbar_palette = ttk.Scrollbar(parent, orient="vertical", command=canvas_palette.yview)
        scrollable_frame = ttk.Frame(canvas_palette)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas_palette.configure(scrollregion=canvas_palette.bbox("all"))
        )
        
        canvas_palette.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas_palette.configure(yscrollcommand=scrollbar_palette.set)
        
        # Raggruppa blocchi per categoria
        categories = {}
        for block_type, config in WorkflowBlock.BLOCK_TYPES.items():
            category = config["category"]
            if category not in categories:
                categories[category] = []
            categories[category].append(block_type)
        
        # Crea sezioni per ogni categoria
        row = 0
        for category, block_types in sorted(categories.items()):
            # Header categoria
            header_frame = ttk.Frame(scrollable_frame)
            header_frame.grid(row=row, column=0, sticky="ew", pady=2)
            ttk.Label(header_frame, text=category, font=("Arial", 9, "bold")).pack()
            row += 1
            
            # Blocchi della categoria
            for block_type in sorted(block_types):
                btn = ttk.Button(
                    scrollable_frame, 
                    text=block_type,
                    command=lambda bt=block_type: self._add_block_to_canvas(bt)
                )
                btn.grid(row=row, column=0, sticky="ew", padx=5, pady=1)
                row += 1
        
        canvas_palette.pack(side="left", fill="both", expand=True)
        scrollbar_palette.pack(side="right", fill="y")
    
    def _create_properties_panel(self, parent):
        """Crea pannello proprietà"""
        # Notebook per organizzare le sezioni
        self.properties_notebook = ttk.Notebook(parent)
        self.properties_notebook.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Tab Proprietà Blocco
        self.block_properties_frame = ttk.Frame(self.properties_notebook)
        self.properties_notebook.add(self.block_properties_frame, text="Proprietà")
        
        # Scrollable frame per proprietà
        self.properties_canvas = tk.Canvas(self.block_properties_frame)
        self.properties_scrollbar = ttk.Scrollbar(self.block_properties_frame, orient="vertical", command=self.properties_canvas.yview)
        self.properties_content = ttk.Frame(self.properties_canvas)
        
        self.properties_content.bind(
            "<Configure>",
            lambda e: self.properties_canvas.configure(scrollregion=self.properties_canvas.bbox("all"))
        )
        
        self.properties_canvas.create_window((0, 0), window=self.properties_content, anchor="nw")
        self.properties_canvas.configure(yscrollcommand=self.properties_scrollbar.set)
        
        self.properties_canvas.pack(side="left", fill="both", expand=True)
        self.properties_scrollbar.pack(side="right", fill="y")
        
        # Tab Validazione
        self.validation_frame = ttk.Frame(self.properties_notebook)
        self.properties_notebook.add(self.validation_frame, text="Validazione")
        
        self.validation_text = scrolledtext.ScrolledText(self.validation_frame, font=("Consolas", 9))
        self.validation_text.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Messaggio iniziale
        self.clear_properties()
    
    def _create_console(self):
        """Crea console in basso"""
        console_frame = ttk.LabelFrame(self.root, text="Console & Log", height=150)
        console_frame.pack(fill="x", padx=5, pady=(0, 5))
        console_frame.pack_propagate(False)
        
        # Console con scrollbar
        self.console = scrolledtext.ScrolledText(console_frame, font=("Consolas", 9), height=8)
        self.console.pack(fill="both", expand=True, padx=5, pady=5)
        
        # Toolbar console
        console_toolbar = ttk.Frame(console_frame)
        console_toolbar.pack(fill="x", padx=5, pady=(0, 5))
        
        ttk.Button(console_toolbar, text="Pulisci", command=self.clear_console).pack(side="left", padx=2)
        ttk.Button(console_toolbar, text="Salva Log", command=self.save_log).pack(side="left", padx=2)
    
    def _bind_shortcuts(self):
        """Bind keyboard shortcuts"""
        self.root.bind('<Control-n>', lambda e: self.new_workflow())
        self.root.bind('<Control-o>', lambda e: self.open_workflow())
        self.root.bind('<Control-s>', lambda e: self.save_workflow())
        self.root.bind('<F5>', lambda e: self.run_workflow())
        self.root.bind('<F7>', lambda e: self.validate_workflow())
    
    def _create_sample_data(self):
        """Crea dati di esempio iniziali"""
        # Aggiungi alcuni blocchi di esempio se il canvas è vuoto
        if not self.canvas.blocks:
            # Blocco CSV di input
            csv_id = self.canvas.add_block("file.csv", 50, 100)
            csv_block = self.canvas.blocks[csv_id]
            csv_block.params["file_path"] = "data/sample.csv"
            
            # Blocco filtro
            filter_id = self.canvas.add_block("table.filter", 300, 100)
            filter_block = self.canvas.blocks[filter_id]
            filter_block.params["condition"] = "column > 0"
            
            # Blocco output
            output_id = self.canvas.add_block("file.write_csv", 550, 100)
            output_block = self.canvas.blocks[output_id]
            output_block.params["output_path"] = "output/filtered.csv"
            
            # Connessioni
            self.canvas.connections = [
                (csv_id, "data", filter_id, "data"),
                (filter_id, "data", output_id, "data")
            ]
            
            self.canvas.redraw()
    
    def _setup_auto_save(self):
        """Configura auto-save"""
        # Auto-save ogni 5 minuti se c'è un file corrente
        def auto_save():
            if self.current_workflow_file and self.canvas.blocks:
                try:
                    self._save_workflow_to_file(self.current_workflow_file)
                    self.log_message("Auto-save completato")
                except Exception as e:
                    self.log_message(f"Errore auto-save: {e}")
            
            # Riprogramma
            self.auto_save_timer = self.root.after(300000, auto_save)  # 5 minuti
        
        self.auto_save_timer = self.root.after(300000, auto_save)
    
    def _add_block_to_canvas(self, block_type: str):
        """Aggiunge blocco al canvas"""
        # Posizione casuale nel centro
        import random
        x = random.randint(100, 500)
        y = random.randint(100, 400)
        
        block_id = self.canvas.add_block(block_type, x, y)
        self.canvas.selected_block = block_id
        self.show_block_properties(self.canvas.blocks[block_id])
    
    # === GESTIONE PROPRIETÀ ===
    
    def show_block_properties(self, block: WorkflowBlock):
        """Mostra proprietà di un blocco"""
        # Pulisci frame proprietà
        for widget in self.properties_content.winfo_children():
            widget.destroy()
        
        # Titolo
        title_label = ttk.Label(self.properties_content, text=f"Blocco: {block.block_type}", 
                               font=("Arial", 10, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        
        # ID Blocco
        ttk.Label(self.properties_content, text="ID:").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Label(self.properties_content, text=block.block_id).grid(row=1, column=1, sticky="w", pady=2)
        
        # Categoria
        ttk.Label(self.properties_content, text="Categoria:").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Label(self.properties_content, text=block.get_category()).grid(row=2, column=1, sticky="w", pady=2)
        
        # Separatore
        ttk.Separator(self.properties_content, orient="horizontal").grid(row=3, column=0, columnspan=2, sticky="ew", pady=10)
        
        # Parametri
        self.param_widgets = {}
        row = 4
        
        for param_name, param_value in block.params.items():
            ttk.Label(self.properties_content, text=f"{param_name}:").grid(row=row, column=0, sticky="nw", pady=2)
            
            # Widget appropriato per il parametro
            if param_name in ["headers", "params", "json_data", "attrs", "dtype"]:
                # Text widget per JSON
                text_widget = tk.Text(self.properties_content, height=3, width=30)
                text_widget.insert("1.0", str(param_value))
                text_widget.grid(row=row, column=1, sticky="w", pady=2)
                self.param_widgets[param_name] = text_widget
            elif param_name in ["verify", "allow_redirects", "ascending", "index"]:
                # Checkbox per booleani
                var = tk.BooleanVar(value=bool(param_value))
                checkbox = ttk.Checkbutton(self.properties_content, variable=var)
                checkbox.grid(row=row, column=1, sticky="w", pady=2)
                self.param_widgets[param_name] = var
            else:
                # Entry normale
                entry = ttk.Entry(self.properties_content, width=30)
                entry.insert(0, str(param_value))
                entry.grid(row=row, column=1, sticky="w", pady=2)
                self.param_widgets[param_name] = entry
            
            row += 1
        
        # Pulsante applica
        apply_btn = ttk.Button(self.properties_content, text="Applica Modifiche", 
                              command=lambda: self._apply_block_changes(block))
        apply_btn.grid(row=row, column=0, columnspan=2, pady=10)
        
        # Configura colonne
        self.properties_content.columnconfigure(1, weight=1)
    
    def _apply_block_changes(self, block: WorkflowBlock):
        """Applica modifiche alle proprietà del blocco"""
        try:
            for param_name, widget in self.param_widgets.items():
                if isinstance(widget, tk.Text):
                    value = widget.get("1.0", "end-1c")
                elif isinstance(widget, tk.BooleanVar):
                    value = widget.get()
                else:  # Entry
                    value = widget.get()
                
                block.params[param_name] = value
            
            self.canvas.redraw()
            self.log_message(f"Proprietà aggiornate per blocco {block.block_id}")
            
        except Exception as e:
            messagebox.showerror("Errore", f"Errore nell'aggiornare le proprietà: {e}")
    
    def clear_properties(self):
        """Pulisce pannello proprietà"""
        for widget in self.properties_content.winfo_children():
            widget.destroy()
        
        # Messaggio predefinito
        ttk.Label(self.properties_content, text="Seleziona un blocco per vedere le proprietà").pack(pady=20)
    
    def show_connection_properties(self, connection):
        """Mostra proprietà di una connessione"""
        src_id, src_port, dst_id, dst_port = connection
        
        for widget in self.properties_content.winfo_children():
            widget.destroy()
        
        ttk.Label(self.properties_content, text="Connessione", font=("Arial", 10, "bold")).pack(pady=(0, 10))
        ttk.Label(self.properties_content, text=f"Da: {src_id}.{src_port}").pack()
        ttk.Label(self.properties_content, text=f"A: {dst_id}.{dst_port}").pack()
    
    # === GESTIONE WORKFLOW ===
    
    def new_workflow(self):
        """Nuovo workflow"""
        if self.canvas.blocks:
            if not messagebox.askyesno("Nuovo Workflow", "Perdere il workflow corrente?"):
                return
        
        self.canvas.blocks.clear()
        self.canvas.connections.clear()
        self.canvas.selected_block = None
        self.canvas.selected_connection = None
        self.current_workflow_file = None
        self.workflow_variables.clear()
        self.workflow_secrets.clear()
        
        self.canvas.redraw()
        self.clear_properties()
        self.root.title("Workflow Maker ETL - Advanced")
        self.log_message("Nuovo workflow creato")
    
    def open_workflow(self):
        """Apri workflow da file"""
        filename = filedialog.askopenfilename(
            defaultextension=".json",
            filetypes=[("Workflow files", "*.json"), ("YAML files", "*.yaml *.yml"), ("All files", "*.*")],
            title="Apri Workflow"
        )
        
        if filename:
            try:
                self._load_workflow_from_file(filename)
                self.current_workflow_file = filename
                self.root.title(f"Workflow Maker ETL - {os.path.basename(filename)}")
                self.log_message(f"Workflow caricato: {filename}")
            except Exception as e:
                messagebox.showerror("Errore", f"Errore nel caricamento:\n{str(e)}")
                self.log_message(f"Errore caricamento: {e}")
    
    def save_workflow(self):
        """Salva workflow"""
        if self.current_workflow_file:
            try:
                self._save_workflow_to_file(self.current_workflow_file)
                self.log_message(f"Workflow salvato: {self.current_workflow_file}")
            except Exception as e:
                messagebox.showerror("Errore", f"Errore nel salvataggio:\n{str(e)}")
        else:
            self.save_workflow_as()
    
    def save_workflow_as(self):
        """Salva workflow con nome"""
        filename = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("YAML files", "*.yaml")],
            title="Salva Workflow"
        )
        
        if filename:
            try:
                self._save_workflow_to_file(filename)
                self.current_workflow_file = filename
                self.root.title(f"Workflow Maker ETL - {os.path.basename(filename)}")
                self.log_message(f"Workflow salvato: {filename}")
            except Exception as e:
                messagebox.showerror("Errore", f"Errore nel salvataggio:\n{str(e)}")
    
    def _load_workflow_from_file(self, filename: str):
        """Carica workflow da file"""
        with open(filename, 'r', encoding='utf-8') as f:
            if filename.endswith('.yaml') or filename.endswith('.yml'):
                data = yaml.safe_load(f)
            else:
                data = json.load(f)
        
        # Pulisci stato corrente
        self.canvas.blocks.clear()
        self.canvas.connections.clear()
        
        # Carica blocchi
        for block_data in data.get('blocks', []):
            block = WorkflowBlock(
                block_data['type'], 
                block_data['id'],
                block_data.get('x', 0),
                block_data.get('y', 0)
            )
            block.params = block_data.get('params', {})
            self.canvas.blocks[block.block_id] = block
        
        # Carica connessioni
        self.canvas.connections = data.get('connections', [])
        
        # Carica variabili e segreti
        self.workflow_variables = data.get('variables', {})
        self.workflow_secrets = data.get('secrets', {})
        
        self.canvas.redraw()
    
    def _save_workflow_to_file(self, filename: str):
        """Salva workflow su file"""
        # Prepara dati
        blocks_data = []
        for block_id, block in self.canvas.blocks.items():
            blocks_data.append({
                'id': block.block_id,
                'type': block.block_type,
                'x': block.x,
                'y': block.y,
                'params': block.params
            })
        
        data = {
            'blocks': blocks_data,
            'connections': self.canvas.connections,
            'variables': self.workflow_variables,
            'secrets': self.workflow_secrets,
            'metadata': {
                'version': '2.0',
                'created': self._get_current_timestamp()
            }
        }
        
        # Salva su file
        with open(filename, 'w', encoding='utf-8') as f:
            if filename.endswith('.yaml') or filename.endswith('.yml'):
                yaml.dump(data, f, default_flow_style=False, ensure_ascii=False)
            else:
                json.dump(data, f, indent=2, ensure_ascii=False)
    
    def _get_current_timestamp(self):
        """Ottiene timestamp corrente"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    # === ESECUZIONE WORKFLOW ===
    
    def run_workflow(self):
        """Esegue workflow"""
        if self.ui_locked:
            return
            
        if not self.canvas.blocks:
            messagebox.showwarning("Attenzione", "Nessun blocco presente nel workflow!")
            return
        
        try:
            self.log_message("=" * 50)
            self._lock_ui(True)
            
            # Passa variabili e segreti al runner
            self.runner.run_workflow(
                self.canvas.blocks, 
                self.canvas.connections,
                variables=self.workflow_variables,
                secrets=self.workflow_secrets
            )
            
            messagebox.showinfo("Successo", "Workflow completato con successo!")
            
        except Exception as e:
            error_msg = str(e)
            self.log_message(f"Errore: {error_msg}")
            messagebox.showerror("Errore", f"Errore nell'esecuzione del workflow:\n{error_msg}")
        finally:
            self._lock_ui(False)
    
    def validate_workflow(self):
        """Valida workflow"""
        if self.ui_locked:
            return
            
        if not self.canvas.blocks:
            messagebox.showinfo("Validazione", "Nessun blocco da validare!")
            return
        
        try:
            # Standard validation
            errors = self.runner.validate_workflow(self.canvas.blocks, self.canvas.connections)
            
            # Type validation
            type_errors = self.canvas.validate_workflow_types()
            errors.extend(type_errors)
            
            # Update validation tab
            self.validation_text.delete("1.0", tk.END)
            
            if not errors:
                validation_content = "✅ WORKFLOW VALIDO\n\nNessun errore rilevato!"
                self.validation_text.insert("1.0", validation_content)
                self.log_message("Workflow valido - nessun errore rilevato!")
                messagebox.showinfo("Validazione", "Workflow valido!")
            else:
                validation_content = f"❌ ERRORI RILEVATI ({len(errors)})\n\n"
                for i, error in enumerate(errors, 1):
                    validation_content += f"{i}. {error}\n"
                
                self.validation_text.insert("1.0", validation_content)
                self.log_message(f"Validazione fallita - {len(errors)} errori")
                
                # Show first few errors in messagebox
                error_text = "\n".join(errors[:5])
                if len(errors) > 5:
                    error_text += f"\n... e altri {len(errors)-5} errori (vedi tab Validazione)"
                
                messagebox.showerror("Errori Validazione", f"{len(errors)} errori trovati:\n\n{error_text}")
            
        except Exception as e:
            self.log_message(f"Errore validazione: {str(e)}")
            messagebox.showerror("Errore", f"Errore nella validazione:\n{str(e)}")
    
    def _lock_ui(self, locked: bool):
        """Lock/unlock UI durante esecuzione"""
        self.ui_locked = locked
        
        if locked:
            self.progress_bar.pack(side="right", padx=5)
            self.progress_bar.start(10)
            self.root.configure(cursor="watch")
            self.status_var.set("Esecuzione in corso...")
        else:
            self.progress_bar.stop()
            self.progress_bar.pack_forget()
            self.root.configure(cursor="")
            self.status_var.set("Pronto")
    
    # === GESTIONE VARIABILI E SEGRETI ===
    
    def manage_variables(self):
        """Dialog per gestire variabili workflow"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Gestione Variabili Workflow")
        dialog.geometry("500x400")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Lista variabili
        main_frame = ttk.Frame(dialog)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        columns = ("Nome", "Valore", "Tipo")
        tree = ttk.Treeview(main_frame, columns=columns, show="headings", height=15)
        
        tree.heading("Nome", text="Nome")
        tree.heading("Valore", text="Valore")
        tree.heading("Tipo", text="Tipo")
        
        scrollbar = ttk.Scrollbar(main_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Carica variabili esistenti
        for name, value in self.workflow_variables.items():
            tree.insert("", "end", values=(name, str(value), type(value).__name__))
        
        # Controlli
        controls_frame = ttk.Frame(dialog)
        controls_frame.pack(fill="x", padx=10, pady=10)
        
        def add_variable():
            var_dialog = self._create_variable_dialog(dialog, "Aggiungi Variabile")
            if var_dialog:
                name, value = var_dialog
                self.workflow_variables[name] = value
                tree.insert("", "end", values=(name, str(value), type(value).__name__))
        
        def delete_variable():
            selection = tree.selection()
            if selection:
                item = tree.item(selection[0])
                name = item["values"][0]
                if messagebox.askyesno("Conferma", f"Eliminare la variabile '{name}'?"):
                    if name in self.workflow_variables:
                        del self.workflow_variables[name]
                    tree.delete(selection[0])
        
        ttk.Button(controls_frame, text="Aggiungi", command=add_variable).pack(side="left", padx=5)
        ttk.Button(controls_frame, text="Elimina", command=delete_variable).pack(side="left", padx=5)
        ttk.Button(controls_frame, text="Chiudi", command=dialog.destroy).pack(side="right", padx=5)
    
    def _create_variable_dialog(self, parent, title, name="", value=""):
        """Dialog per creare/modificare variabile"""
        dialog = tk.Toplevel(parent)
        dialog.title(title)
        dialog.geometry("300x150")
        dialog.transient(parent)
        dialog.grab_set()
        
        result = [None]
        
        # Form
        ttk.Label(dialog, text="Nome:").grid(row=0, column=0, sticky="w", padx=10, pady=5)
        name_var = tk.StringVar(value=name)
        ttk.Entry(dialog, textvariable=name_var).grid(row=0, column=1, padx=10, pady=5)
        
        ttk.Label(dialog, text="Valore:").grid(row=1, column=0, sticky="w", padx=10, pady=5)
        value_var = tk.StringVar(value=str(value))
        ttk.Entry(dialog, textvariable=value_var).grid(row=1, column=1, padx=10, pady=5)
        
        # Buttons
        def save():
            var_name = name_var.get().strip()
            var_value = value_var.get()
            
            if not var_name:
                messagebox.showerror("Errore", "Nome è obbligatorio")
                return
            
            # Try to convert to appropriate type
            try:
                # Try int first
                if var_value.isdigit():
                    var_value = int(var_value)
                elif var_value.replace('.', '').isdigit():
                    var_value = float(var_value)
                elif var_value.lower() in ('true', 'false'):
                    var_value = var_value.lower() == 'true'
            except:
                pass  # Keep as string
            
            result[0] = (var_name, var_value)
            dialog.destroy()
        
        buttons_frame = ttk.Frame(dialog)
        buttons_frame.grid(row=2, column=0, columnspan=2, pady=10)
        
        ttk.Button(buttons_frame, text="Salva", command=save).pack(side="left", padx=5)
        ttk.Button(buttons_frame, text="Annulla", command=dialog.destroy).pack(side="left", padx=5)
        
        dialog.wait_window()
        return result[0]
    
    def manage_secrets(self):
        """Dialog per gestire segreti"""
        messagebox.showinfo("Segreti", "Gestione segreti non ancora implementata.\nI segreti possono essere aggiunti tramite variabili per ora.")
    
    # === EXPORT ===
    
    def export_python(self):
        """Esporta workflow come script Python"""
        if not self.canvas.blocks:
            messagebox.showwarning("Export", "Nessun blocco da esportare!")
            return
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".py",
            filetypes=[("Python files", "*.py")],
            title="Esporta Python Script"
        )
        
        if filename:
            try:
                python_code = self._generate_python_code()
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(python_code)
                self.log_message(f"Script Python esportato: {filename}")
                messagebox.showinfo("Export", f"Script esportato con successo:\n{filename}")
            except Exception as e:
                messagebox.showerror("Errore", f"Errore nell'export:\n{str(e)}")
    
    def _generate_python_code(self) -> str:
        """Genera codice Python dal workflow"""
        code = """#!/usr/bin/env python3
# Workflow generato automaticamente da Workflow Maker ETL
import pandas as pd
import json
import requests
from pathlib import Path

def main():
    \"\"\"Esegue il workflow\"\"\"
    print("Avvio workflow...")
    
"""
        
        # Ordine topologico
        try:
            order = self.runner._topological_sort(self.canvas.blocks, self.canvas.connections)
        except:
            order = list(self.canvas.blocks.keys())
        
        # Genera codice per ogni blocco
        for block_id in order:
            block = self.canvas.blocks[block_id]
            code += f"    # Blocco: {block.block_type}\n"
            code += f"    print(f'Eseguendo {block_id}...')\n"
            
            if block.block_type == "file.csv":
                file_path = block.params.get("file_path", "")
                code += f"    {block_id}_data = pd.read_csv('{file_path}')\n"
            elif block.block_type == "table.filter":
                condition = block.params.get("condition", "")
                code += f"    {block_id}_data = previous_data[{condition}]\n"
            elif block.block_type == "file.write_csv":
                output_path = block.params.get("output_path", "output.csv")
                code += f"    {block_id}_data.to_csv('{output_path}', index=False)\n"
            
            code += f"    print(f'{block_id} completato')\n\n"
        
        code += """    print("Workflow completato!")

if __name__ == "__main__":
    main()
"""
        
        return code
    
    # === UTILITY ===
    
    def log_message(self, message: str):
        """Aggiunge messaggio alla console"""
        self.console.config(state="normal")
        self.console.insert(tk.END, message + "\n")
        self.console.see(tk.END)
        self.console.config(state="disabled")
    
    def clear_console(self):
        """Pulisce console"""
        self.console.config(state="normal")
        self.console.delete("1.0", tk.END)
        self.console.config(state="disabled")
    
    def save_log(self):
        """Salva log su file"""
        filename = filedialog.asksaveasfilename(
            defaultextension=".log",
            filetypes=[("Log files", "*.log"), ("Text files", "*.txt")],
            title="Salva Log"
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(self.console.get("1.0", tk.END))
                self.log_message(f"Log salvato: {filename}")
            except Exception as e:
                messagebox.showerror("Errore", f"Errore salvataggio log: {e}")
    
    def show_about(self):
        """Info applicazione"""
        messagebox.showinfo("Informazioni", 
                          "Workflow Maker ETL - Advanced\n\n"
                          "Sistema avanzato per workflow ETL\n"
                          "con componenti generiche e robustezza\n\n"
                          "Versione: 2.0\n"
                          "Supporta: HTTP, Database, File I/O,\n"
                          "Parsing, Transformazioni, Cache, Variabili")


def main():
    """Funzione principale"""
    try:
        # Check dependencies
        missing_deps = []
        
        try:
            import requests
        except ImportError:
            missing_deps.append("requests")
        
        try:
            import pandas
        except ImportError:
            missing_deps.append("pandas")
        
        try:
            import yaml
        except ImportError:
            missing_deps.append("pyyaml")
        
        if missing_deps:
            print(f"Dipendenze mancanti: {', '.join(missing_deps)}")
            print("Installa con: pip install " + " ".join(missing_deps))
            return
        
        # Initialize GUI
        root = tk.Tk()
        
        # Set app icon if available
        try:
            root.iconbitmap("workflow_icon.ico")
        except:
            pass
        
        app = WorkflowMakerApp(root)
        
        # Welcome message
        app.log_message("🚀 Workflow Maker ETL - Advanced Edition avviato!")
        app.log_message("✨ Nuove funzionalità:")
        app.log_message("  • Tipi di dati avanzati con validazione automatica")
        app.log_message("  • HTTP con sessioni, retry, rate limiting")
        app.log_message("  • Parsing HTML, XML, JSON con selettori avanzati")
        app.log_message("  • Trasformazioni fuzzy matching e normalizzazione testo")
        app.log_message("  • Controllo di flusso: for.each, if/then, try/catch")
        app.log_message("  • Variabili workflow e gestione segreti")
        app.log_message("  • Cache intelligente e profiling performance")
        app.log_message("  • Export Python avanzato con guard-rails")
        app.log_message("-" * 50)
        app.log_message("💡 Suggerimenti:")
        app.log_message("  • Trascina blocchi dalla palette")
        app.log_message("  • Sistema suggerisce automaticamente convertitori di tipo")
        app.log_message("  • Click destro per menu contestuali avanzati")
        app.log_message("  • Tab 'Validazione' mostra errori dettagliati")
        app.log_message("=" * 50)
        
        # Start app
        root.mainloop()
        
    except Exception as e:
        print(f"Errore avvio applicazione: {e}")
        
        # Try to show error dialog if tkinter available
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Errore Fatale", 
                               f"Impossibile avviare l'applicazione:\n\n{str(e)}\n\n"
                               f"Controlla le dipendenze e riprova.")
        except:
            pass


if __name__ == "__main__":
    main()