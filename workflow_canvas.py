#!/usr/bin/env python3
"""
Workflow Maker ETL - Canvas per visualizzazione workflow
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Dict, List, Any, Optional, Tuple
from collections import defaultdict

from workflow_blocks import WorkflowBlock
from workflow_types import DataType, TypeConverter


class WorkflowCanvas(tk.Canvas):
    """Canvas per visualizzare e editare il workflow con UI avanzata"""
    
    def __init__(self, parent, app):
        super().__init__(parent, bg="white", scrollregion=(0, 0, 3000, 3000))
        self.app = app
        self.blocks = {}  # block_id -> WorkflowBlock
        self.connections = []  # List of (src_id, src_port, dst_id, dst_port)
        self.selected_block = None
        self.selected_connection = None
        self.dragging = None
        self.connecting_from = None  # (block_id, port, port_type)
        self.block_counter = 0
        self.connection_points = []  # Per evidenziare connessioni
        self.pending_connection = None  # (block_id, port_name, port_type)


        
        # Setup scrolling
        self._setup_scrolling(parent)
        
        # Bind eventi
        self._bind_events()
        
        # Clipboard per copy/paste
        self.clipboard = None
    
    def _setup_scrolling(self, parent):
        """Configura scrollbars"""
        h_scroll = ttk.Scrollbar(parent, orient="horizontal", command=self.xview)
        v_scroll = ttk.Scrollbar(parent, orient="vertical", command=self.yview)
        self.configure(xscrollcommand=h_scroll.set, yscrollcommand=v_scroll.set)
        
        h_scroll.pack(side="bottom", fill="x")
        v_scroll.pack(side="right", fill="y")
        self.pack(side="left", fill="both", expand=True)
    
    def _bind_events(self):
        """Bind eventi mouse e tastiera"""
        self.bind("<Button-1>", self.on_click)
        self.bind("<B1-Motion>", self.on_drag)
        self.bind("<ButtonRelease-1>", self.on_release)
        self.bind("<Double-Button-1>", self.on_double_click)
        self.bind("<Button-3>", self.on_right_click)
        self.bind("<Motion>", self.on_hover)
        
        # Keyboard events
        self.focus_set()
        self.bind("<KeyPress-Delete>", self.on_delete_key)
        self.bind("<KeyPress-BackSpace>", self.on_delete_key)
        self.bind("<Control-c>", self.on_copy)
        self.bind("<Control-v>", self.on_paste)
        self.bind("<Control-d>", self.on_duplicate)
    
    def add_block(self, block_type: str, x: int, y: int) -> str:
        """Aggiunge un nuovo blocco al canvas"""
        self.block_counter += 1
        block_id = f"{block_type}_{self.block_counter}"
        block = WorkflowBlock(block_type, block_id, x, y)
        self.blocks[block_id] = block
        self.redraw()
        return block_id
    
    def delete_block(self, block_id: str):
        """Elimina blocco e relative connessioni"""
        if block_id not in self.blocks:
            return
        
        # Rimuovi connessioni correlate
        self.connections = [
            conn for conn in self.connections 
            if conn[0] != block_id and conn[2] != block_id
        ]
        
        # Rimuovi blocco
        del self.blocks[block_id]
        
        if self.selected_block == block_id:
            self.selected_block = None
            if hasattr(self.app, 'clear_properties'):
                self.app.clear_properties()
        
        self.redraw()
    
    def on_hover(self, event):
        """Gestisce hover per tooltips e highlight"""
        x, y = self.canvasx(event.x), self.canvasy(event.y)
        hovered_block = self._find_block_at(x, y)
        self._highlight_related_connections(hovered_block)
    
    def _highlight_related_connections(self, block_id: Optional[str]):
        """Evidenzia connessioni correlate a un blocco"""
        if not block_id:
            self.connection_points.clear()
            return
            
        related_connections = []
        for conn in self.connections:
            src_id, src_port, dst_id, dst_port = conn
            if src_id == block_id or dst_id == block_id:
                related_connections.append(conn)
        
        self.connection_points = related_connections
        self.redraw()
    
    def on_copy(self, event):
        """Copia blocco selezionato"""
        if self.selected_block and self.selected_block in self.blocks:
            block = self.blocks[self.selected_block]
            self.clipboard = {
                'type': block.block_type,
                'params': block.params.copy(),
                'x_offset': 30,
                'y_offset': 30
            }
    
    def on_paste(self, event):
        """Incolla blocco dalla clipboard"""
        if self.clipboard:
            x = 150 + self.clipboard['x_offset']
            y = 150 + self.clipboard['y_offset']
            
            new_id = self.add_block(self.clipboard['type'], x, y)
            new_block = self.blocks[new_id]
            new_block.params = self.clipboard['params'].copy()
            
            self.selected_block = new_id
            if hasattr(self.app, 'show_block_properties'):
                self.app.show_block_properties(new_block)
            self.redraw()
    
    def on_duplicate(self, event):
        """Duplica blocco selezionato"""
        if self.selected_block:
            self._duplicate_block(self.selected_block)
    
    def _duplicate_block(self, block_id: str):
        """Duplica un blocco"""
        if block_id not in self.blocks:
            return
        
        original = self.blocks[block_id]
        new_x = original.x + 40
        new_y = original.y + 40
        
        new_id = self.add_block(original.block_type, new_x, new_y)
        new_block = self.blocks[new_id]
        new_block.params = original.params.copy()
        
        self.selected_block = new_id
        self.redraw()
    
    def on_delete_key(self, event):
        """Elimina elemento selezionato"""
        if self.selected_block:
            self.delete_block(self.selected_block)
        elif self.selected_connection is not None:
            self._delete_connection(self.selected_connection)
    
    def _delete_connection(self, connection_index: int):
        """Elimina connessione"""
        if 0 <= connection_index < len(self.connections):
            del self.connections[connection_index]
            self.selected_connection = None
            self.redraw()
    
    def validate_workflow_types(self) -> List[str]:
        """Valida tipi di tutto il workflow"""
        errors = []
        
        for src_id, src_port, dst_id, dst_port in self.connections:
            if src_id not in self.blocks or dst_id not in self.blocks:
                continue
                
            src_block = self.blocks[src_id]
            dst_block = self.blocks[dst_id]
            
            # Trova tipi porte
            src_type = self._get_port_type(src_block, src_port, "output")
            dst_type = self._get_port_type(dst_block, dst_port, "input")
            
            if src_type and dst_type and not DataType.is_compatible(src_type, dst_type):
                converter = TypeConverter.suggest_converter(src_type, dst_type)
                error_msg = f"Tipi incompatibili: {src_id}.{src_port} ({src_type}) → {dst_id}.{dst_port} ({dst_type})"
                if converter:
                    error_msg += f"\nSuggerimento: inserisci blocco '{converter}'"
                errors.append(error_msg)
        
        return errors
    
    def _get_port_type(self, block: WorkflowBlock, port_name: str, port_direction: str) -> Optional[str]:
        """Ottiene tipo di una porta"""
        ports = block.get_output_ports() if port_direction == "output" else block.get_input_ports()
        for port in ports:
            if port["name"] == port_name:
                return port.get("type", DataType.ANY)
        return None
    
    def _add_connection(self, src_id: str, src_port: str, dst_id: str, dst_port: str) -> bool:
        """Aggiunge connessione con validazione tipi"""
        if src_id not in self.blocks or dst_id not in self.blocks or src_id == dst_id:
            return False
            
        src_block = self.blocks[src_id]
        dst_block = self.blocks[dst_id]
        
        # Verifica che le porte esistano
        src_ports = [p["name"] for p in src_block.get_output_ports()]
        dst_ports = [p["name"] for p in dst_block.get_input_ports()]
        
        if src_port not in src_ports or dst_port not in dst_ports:
            return False
        
        # Verifica compatibilità tipi
        src_type = self._get_port_type(src_block, src_port, "output")
        dst_type = self._get_port_type(dst_block, dst_port, "input")
        
        if src_type and dst_type and not DataType.is_compatible(src_type, dst_type):
            if messagebox.askyesno(
                "Tipi Incompatibili", 
                f"Tipi incompatibili:\n{src_port} ({src_type}) → {dst_port} ({dst_type})\n\n"
                f"Vuoi inserire automaticamente un blocco convertitore?"):
                
                bridge_id = self._suggest_auto_bridge(src_id, src_port, dst_id, dst_port)
                return bridge_id is not None
            else:
                return False
        
        # Rimuovi connessioni esistenti per questo input
        self.connections = [conn for conn in self.connections 
                          if not (conn[2] == dst_id and conn[3] == dst_port)]
        
        # Aggiungi nuova connessione
        self.connections.append((src_id, src_port, dst_id, dst_port))
        
        # Aggiorna strutture dati blocchi
        dst_block.inputs[dst_port] = src_id
        if src_port not in src_block.outputs:
            src_block.outputs[src_port] = []
        if dst_id not in src_block.outputs[src_port]:
            src_block.outputs[src_port].append(dst_id)
        
        if hasattr(self.app, 'log_message'):
            self.app.log_message(f"Connessione: {src_id}.{src_port} → {dst_id}.{dst_port}")
        return True
    
    def _suggest_auto_bridge(self, src_id: str, src_port: str, dst_id: str, dst_port: str) -> Optional[str]:
        """Inserisce blocco convertitore automatico"""
        if src_id not in self.blocks or dst_id not in self.blocks:
            return None
            
        src_block = self.blocks[src_id]
        dst_block = self.blocks[dst_id]
        
        src_type = self._get_port_type(src_block, src_port, "output")
        dst_type = self._get_port_type(dst_block, dst_port, "input")
        
        if not src_type or not dst_type:
            return None
        
        converter_type = TypeConverter.suggest_converter(src_type, dst_type)
        if not converter_type:
            return None
            
        # Inserisci blocco ponte
        bridge_x = (src_block.x + dst_block.x) // 2
        bridge_y = (src_block.y + dst_block.y) // 2
        bridge_id = self.add_block(converter_type, bridge_x, bridge_y)
        
        # Connetti automaticamente
        bridge_block = self.blocks[bridge_id]
        input_ports = bridge_block.get_input_ports()
        output_ports = bridge_block.get_output_ports()
        
        if input_ports and output_ports:
            self._add_connection(src_id, src_port, bridge_id, input_ports[0]["name"])
            self._add_connection(bridge_id, output_ports[0]["name"], dst_id, dst_port)
        
        self.redraw()
        return bridge_id
    
    def redraw(self):
        """Ridisegna canvas"""
        self.delete("all")
        
        # Disegna griglia
        self._draw_grid()
        
        # Disegna connessioni prima dei blocchi
        for i, connection in enumerate(self.connections):
            self._draw_connection(connection, i)
        
        # Disegna blocchi
        for block_id, block in self.blocks.items():
            self._draw_block(block_id, block)
    
    def _draw_grid(self):
        """Disegna griglia di background"""
        try:
            scrollregion = self.cget("scrollregion").split()
            canvas_width = int(scrollregion[2])
            canvas_height = int(scrollregion[3])
        except:
            canvas_width, canvas_height = 3000, 3000
        
        grid_size = 25
        
        # Linee verticali
        for x in range(0, canvas_width, grid_size):
            self.create_line(x, 0, x, canvas_height, fill="#f0f0f0", width=1)
        
        # Linee orizzontali  
        for y in range(0, canvas_height, grid_size):
            self.create_line(0, y, canvas_width, y, fill="#f0f0f0", width=1)
    
    def _draw_connection(self, connection: Tuple[str, str, str, str], index: int):
        """Disegna una connessione"""
        src_id, src_port, dst_id, dst_port = connection
        
        if src_id not in self.blocks or dst_id not in self.blocks:
            return
            
        src_block = self.blocks[src_id]
        dst_block = self.blocks[dst_id]
        
        src_pos = self._get_port_position(src_block, src_port, "output")
        dst_pos = self._get_port_position(dst_block, dst_port, "input")
        
        if not src_pos or not dst_pos:
            return
        
        # Stile connessione
        is_highlighted = connection in self.connection_points
        is_selected = self.selected_connection == index
        
        if is_selected:
            color, width = "red", 3
        elif is_highlighted:
            color, width = "blue", 3
        else:
            color, width = "#666666", 2
        
        self._draw_curved_line(src_pos, dst_pos, color, width)
    
    def _draw_curved_line(self, start_pos: Tuple[int, int], end_pos: Tuple[int, int], color: str, width: int):
        """Disegna linea curva tra due punti"""
        x1, y1 = start_pos
        x2, y2 = end_pos
        
        # Punti di controllo per curva Bezier
        control_dist = min(abs(x2 - x1) // 2, 80)
        cx1, cy1 = x1 + control_dist, y1
        cx2, cy2 = x2 - control_dist, y2
        
        # Genera punti della curva
        points = []
        steps = 20
        for i in range(steps + 1):
            t = i / steps
            # Curva Bezier cubica
            x = (1-t)**3*x1 + 3*(1-t)**2*t*cx1 + 3*(1-t)*t**2*cx2 + t**3*x2
            y = (1-t)**3*y1 + 3*(1-t)**2*t*cy1 + 3*(1-t)*t**2*cy2 + t**3*y2
            points.extend([x, y])
        
        # Disegna curva
        line_id = self.create_line(points, fill=color, width=width, smooth=True)
        
        # Freccia alla fine
        arrow_size = width + 3
        self.create_polygon(
            x2, y2,
            x2 - arrow_size, y2 - arrow_size//2,
            x2 - arrow_size, y2 + arrow_size//2,
            fill=color, outline=color
        )
    
    def _get_port_position(self, block: WorkflowBlock, port_name: str, port_type: str) -> Optional[Tuple[int, int]]:
        """Calcola posizione di una porta"""
        if port_type == "input":
            ports = [p["name"] for p in block.get_input_ports()]
            if port_name in ports:
                port_index = ports.index(port_name)
                return (block.x - 8, block.y + 40 + port_index * 18)
        else:  # output
            ports = [p["name"] for p in block.get_output_ports()]
            if port_name in ports:
                port_index = ports.index(port_name)
                return (block.x + block.width + 8, block.y + 40 + port_index * 18)
        
        return None
    
    def _draw_block(self, block_id: str, block: WorkflowBlock):
        """Disegna un blocco"""
        # Colori per categoria
        category_colors = {
            "Input": "#e3f2fd",
            "HTTP": "#fff8e1", 
            "Parse": "#fce4ec",
            "Transform": "#e8f5e8",
            "Output": "#e1f5fe",
            "Control": "#ffebee",
            "Cache": "#f3e5f5",
            "Variables": "#fff3e0"
        }
        
        base_color = category_colors.get(block.get_category(), "#f5f5f5")
        
        # Stato del blocco
        is_selected = block_id == self.selected_block
        has_errors = len(block.validate_connections(self.connections)) > 0
        is_executing = getattr(block, '_executing', False)
        
        # Colore bordo
        if is_executing:
            border_color, border_width = "orange", 3
        elif has_errors:
            border_color, border_width = "red", 2
        elif is_selected:
            border_color, border_width = "#2196f3", 2
        else:
            border_color, border_width = "#999999", 1
        
        # Ombra
        shadow_offset = 2
        self.create_rectangle(
            block.x + shadow_offset, block.y + shadow_offset,
            block.x + block.width + shadow_offset, block.y + block.height + shadow_offset,
            fill="#cccccc", outline="", width=0
        )
        
        # Rettangolo principale
        self.create_rectangle(
            block.x, block.y, block.x + block.width, block.y + block.height,
            fill=base_color, outline=border_color, width=border_width
        )
        
        # Header
        header_height = 22
        self.create_rectangle(
            block.x, block.y, block.x + block.width, block.y + header_height,
            fill=border_color, outline="", width=0
        )
        
        # Testo header (categoria)
        self.create_text(
            block.x + block.width//2, block.y + header_height//2,
            text=block.get_category(), fill="white", 
            font=("Arial", 8, "bold")
        )
        
        # Nome blocco
        block_name = block.block_type
        if len(block_name) > 15:
            block_name = block_name[:12] + "..."
        
        self.create_text(
            block.x + block.width//2, block.y + header_height + 12,
            text=block_name, font=("Arial", 9, "bold")
        )
        
        # Porte input
        self._draw_ports(block, "input")
        
        # Porte output  
        self._draw_ports(block, "output")
        
        # Indicatori di stato
        self._draw_status_indicators(block)
    
    def _draw_ports(self, block: WorkflowBlock, port_type: str):
        """Disegna porte di input o output"""
        ports = block.get_input_ports() if port_type == "input" else block.get_output_ports()
        
        for i, port_info in enumerate(ports):
            port_name = port_info["name"]
            is_optional = port_info.get("optional", False)
            
            port_y = block.y + 40 + i * 18
            
            if port_type == "input":
                # Porta input (sinistra)
                is_connected = port_name in block.inputs
                port_color = "green" if is_connected else ("orange" if is_optional else "#ff5722")
                
                self.create_rectangle(
                    block.x - 10, port_y - 4, block.x + 2, port_y + 4,
                    fill=port_color, outline="black", width=1
                )
                
                # Label porta
                label = port_name + ("?" if is_optional else "")
                self.create_text(
                    block.x + 8, port_y, text=label, anchor="w", 
                    font=("Arial", 7), fill="black"
                )
            else:
                # Porta output (destra)
                self.create_rectangle(
                    block.x + block.width - 2, port_y - 4,
                    block.x + block.width + 10, port_y + 4,
                    fill="#4caf50", outline="black", width=1
                )
                
                # Label porta
                self.create_text(
                    block.x + block.width - 8, port_y, text=port_name, anchor="e",
                    font=("Arial", 7), fill="black"
                )
    
    def _draw_status_indicators(self, block: WorkflowBlock):
        """Disegna indicatori di stato del blocco"""
        status_y = block.y + block.height - 12
        
        # Tempo esecuzione
        if block.execution_time > 0:
            time_text = f"{block.execution_time:.1f}s"
            self.create_text(
                block.x + 8, status_y, text=time_text, anchor="w",
                font=("Arial", 6), fill="blue"
            )
        
        # Cache hits
        if hasattr(block, 'cache_hits') and block.cache_hits > 0:
            cache_text = f"C:{block.cache_hits}"
            self.create_text(
                block.x + block.width - 8, status_y, text=cache_text, anchor="e",
                font=("Arial", 6), fill="green"
            )
    
    def on_click(self, event):
        """Gestisce click del mouse"""
        x, y = self.canvasx(event.x), self.canvasy(event.y)
        clicked_block = self._find_block_at(x, y)
        
        self.focus_set()
        
        if clicked_block:
            self._handle_block_click(clicked_block, x, y)
        else:
            clicked_connection = self._find_connection_at(x, y)
            if clicked_connection is not None:
                self._handle_connection_click(clicked_connection)
            else:
                self._handle_canvas_click()
        
        self.redraw()
    
    def _handle_block_click(self, block_id: str, x: int, y: int):
        """Gestisce click su blocco"""
        self.selected_block = block_id
        self.selected_connection = None
        
        if hasattr(self.app, 'show_block_properties'):
            self.app.show_block_properties(self.blocks[block_id])
        
        # Controlla click su porta
        port_info = self._find_port_at(x, y, block_id)
        if port_info:
            self._handle_port_click(block_id, port_info)
        else:
            # Inizia trascinamento blocco
            block = self.blocks[block_id]
            self.dragging = (block_id, x - block.x, y - block.y)
    
    def _handle_port_click(self, block_id: str, port_info: Tuple[str, str]):
        """Gestisce click su porta"""
        port_name, port_type = port_info
        
        if self.connecting_from:
            # Completa connessione
            src_id, src_port, src_type = self.connecting_from
            if src_type != port_type and block_id != src_id:
                if src_type == "output" and port_type == "input":
                    self._add_connection(src_id, src_port, block_id, port_name)
                elif src_type == "input" and port_type == "output":
                    self._add_connection(block_id, port_name, src_id, src_port)
            self.connecting_from = None
        else:
            # Inizia connessione
            self.connecting_from = (block_id, port_name, port_type)
            if hasattr(self.app, 'log_message'):
                self.app.log_message(f"Iniziando connessione da {block_id}.{port_name}")
    
    def _handle_connection_click(self, connection_index: int):
        """Gestisce click su connessione"""
        self.selected_connection = connection_index
        self.selected_block = None
        
        if hasattr(self.app, 'show_connection_properties'):
            self.app.show_connection_properties(self.connections[connection_index])
    
    def _handle_canvas_click(self):
        """Gestisce click su canvas vuoto"""
        self.selected_block = None
        self.selected_connection = None
        self.connecting_from = None
        
        if hasattr(self.app, 'clear_properties'):
            self.app.clear_properties()
    
    def on_drag(self, event):
        """Gestisce trascinamento"""
        if self.dragging:
            block_id, offset_x, offset_y = self.dragging
            x, y = self.canvasx(event.x), self.canvasy(event.y)
            
            self.blocks[block_id].x = max(0, x - offset_x)
            self.blocks[block_id].y = max(0, y - offset_y)
            self.redraw()
    
    def on_release(self, event):
        """Fine trascinamento"""
        self.dragging = None
    
    def on_double_click(self, event):
        """Doppio click"""
        x, y = self.canvasx(event.x), self.canvasy(event.y)
        clicked_block = self._find_block_at(x, y)
        
        if clicked_block and hasattr(self.app, 'edit_block_properties'):
            self.app.edit_block_properties(clicked_block)
    
    def on_right_click(self, event):
        """Menu contestuale"""
        x, y = self.canvasx(event.x), self.canvasy(event.y)
        clicked_block = self._find_block_at(x, y)
        
        context_menu = tk.Menu(self, tearoff=0)
        
        if clicked_block:
            self._create_block_context_menu(context_menu, clicked_block)
        else:
            self._create_canvas_context_menu(context_menu)
        
        try:
            context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            context_menu.grab_release()



    def _set_pending_connection(self, block_id, port_name, port_type):

        """Imposta una porta come origine di connessione in attesa"""

        self.pending_connection = (block_id, port_name, port_type)

        if hasattr(self.app, "log_message"):

            self.app.log_message(f"Selezionata porta {block_id}.{port_name} ({port_type}) per collegamento")



    def _finalize_connection(self, block_id, port_name, target_port_type):
        """Completa una connessione se esiste una porta pending"""
        if not self.pending_connection:
            return
        
        src_id, src_port, src_type = self.pending_connection
        if src_id == block_id:
            self.pending_connection = None
            return
        
        success = False
        # Direzioni opposte = valido
        if src_type == "output" and target_port_type == "input":
            success = self._add_connection(src_id, src_port, block_id, port_name)
        elif src_type == "input" and target_port_type == "output":
            success = self._add_connection(block_id, port_name, src_id, src_port)
        
        if success and hasattr(self.app, "log_message"):
            self.app.log_message(f"Connessione completata: {src_id}.{src_port} → {block_id}.{port_name}")
        
        self.pending_connection = None
        self.redraw()
    
    def _create_block_context_menu(self, menu: tk.Menu, block_id: str):
        """Crea menu contestuale per blocco"""
        self.selected_block = block_id
        block = self.blocks[block_id]

        # Opzioni standard
        menu.add_command(
            label=f"Duplica '{block.block_type}'", 
            command=lambda: self._duplicate_block(block_id)
        )
        menu.add_separator()

        # ===== Nuova parte: collegamenti =====
        connect_menu = tk.Menu(menu, tearoff=0)

        # Porte di output → "Collega da"
        outputs = block.get_output_ports()
        if outputs:
            out_menu = tk.Menu(connect_menu, tearoff=0)
            for p in outputs:
                out_menu.add_command(
                    label=p["name"],
                    command=lambda name=p["name"]: self._set_pending_connection(block_id, name, "output")
                )
            connect_menu.add_cascade(label="Collega da output", menu=out_menu)

        # Porte di input → "Collega da"
        inputs = block.get_input_ports()
        if inputs:
            in_menu = tk.Menu(connect_menu, tearoff=0)
            for p in inputs:
                in_menu.add_command(
                    label=p["name"],
                    command=lambda name=p["name"]: self._set_pending_connection(block_id, name, "input")
                )
            connect_menu.add_cascade(label="Collega da input", menu=in_menu)

        # Se esiste una pending_connection → "Collega a"
        if self.pending_connection:
            src_id, src_port, src_type = self.pending_connection
            target_ports = block.get_input_ports() if src_type == "output" else block.get_output_ports()

            if target_ports:
                target_menu = tk.Menu(connect_menu, tearoff=0)
                # 👇 qui il fix: target_type corretto in base a src_type
                target_type = "input" if src_type == "output" else "output"
                for p in target_ports:
                    target_menu.add_command(
                        label=p["name"],
                        command=lambda name=p["name"], t=target_type: self._finalize_connection(block_id, name, t)
                    )
                connect_menu.add_cascade(label="Collega a...", menu=target_menu)

        if connect_menu.index("end") is not None:  # aggiungi solo se ha voci
            menu.add_cascade(label="Collega porta", menu=connect_menu)
            menu.add_separator()
        # ===== Fine parte nuova =====

        menu.add_command(label="Elimina", command=lambda: self.delete_block(block_id))
        
    def _create_canvas_context_menu(self, menu: tk.Menu):
        """Crea menu contestuale per canvas"""
        menu.add_command(label="Incolla", 
                        command=lambda: self.on_paste(None))
        if hasattr(self.app, 'validate_workflow'):
            menu.add_separator()
            menu.add_command(label="Valida Workflow", 
                            command=self.app.validate_workflow)
    
    def _find_block_at(self, x: int, y: int) -> Optional[str]:
        """Trova blocco alle coordinate specificate"""
        for block_id, block in self.blocks.items():
            if (block.x <= x <= block.x + block.width and 
                block.y <= y <= block.y + block.height):
                return block_id
        return None
    
    def _find_port_at(self, x: int, y: int, block_id: str) -> Optional[Tuple[str, str]]:
        """Trova porta alle coordinate specificate"""
        if block_id not in self.blocks:
            return None
        
        block = self.blocks[block_id]
        
        # Check input ports
        for i, port_info in enumerate(block.get_input_ports()):
            port_y = block.y + 40 + i * 18
            if (block.x - 10 <= x <= block.x + 2 and 
                port_y - 4 <= y <= port_y + 4):
                return (port_info["name"], "input")
        
        # Check output ports
        for i, port_info in enumerate(block.get_output_ports()):
            port_y = block.y + 40 + i * 18
            if (block.x + block.width - 2 <= x <= block.x + block.width + 10 and 
                port_y - 4 <= y <= port_y + 4):
                return (port_info["name"], "output")
        
        return None
    
    def _find_connection_at(self, x: int, y: int) -> Optional[int]:
        """Trova connessione sotto il cursore"""
        tolerance = 10
        
        for i, (src_id, src_port, dst_id, dst_port) in enumerate(self.connections):
            if src_id not in self.blocks or dst_id not in self.blocks:
                continue
                
            src_pos = self._get_port_position(self.blocks[src_id], src_port, "output")
            dst_pos = self._get_port_position(self.blocks[dst_id], dst_port, "input")
            
            if src_pos and dst_pos:
                # Controllo semplificato: distanza dal punto medio della connessione
                mid_x = (src_pos[0] + dst_pos[0]) // 2
                mid_y = (src_pos[1] + dst_pos[1]) // 2
                
                distance = ((x - mid_x) ** 2 + (y - mid_y) ** 2) ** 0.5
                if distance <= tolerance:
                    return i
        
        return None
    
    def auto_layout(self):
        """Layout automatico dei blocchi"""
        if not self.blocks:
            return
        
        try:
            # Calcola ordine topologico
            from workflow_runner import WorkflowRunner
            runner = WorkflowRunner()
            order = runner._topological_sort(self.blocks, self.connections)
            
            # Raggruppa per livelli
            levels = self._calculate_levels(order)
            
            # Posiziona blocchi
            x_spacing = 250
            y_spacing = 150
            start_x, start_y = 50, 50
            
            for level, block_ids in levels.items():
                x = start_x + level * x_spacing
                for i, block_id in enumerate(block_ids):
                    y = start_y + i * y_spacing
                    self.blocks[block_id].x = x
                    self.blocks[block_id].y = y
            
            self.redraw()
            
            if hasattr(self.app, 'log_message'):
                self.app.log_message("Layout automatico applicato")
                
        except Exception as e:
            if hasattr(self.app, 'log_message'):
                self.app.log_message(f"Errore layout automatico: {e}")
    
    def _calculate_levels(self, topological_order: List[str]) -> Dict[int, List[str]]:
        """Calcola livelli per layout gerarchico"""
        levels = defaultdict(list)
        block_levels = {}
        
        # Calcola livello per ogni blocco
        for block_id in topological_order:
            max_input_level = -1
            
            # Trova livello massimo degli input
            for src_id, src_port, dst_id, dst_port in self.connections:
                if dst_id == block_id and src_id in block_levels:
                    max_input_level = max(max_input_level, block_levels[src_id])
            
            block_level = max_input_level + 1
            block_levels[block_id] = block_level
            levels[block_level].append(block_id)
        
        return dict(levels)
    
    def clear_all(self):
        """Pulisce tutto il canvas"""
        self.blocks.clear()
        self.connections.clear()
        self.selected_block = None
        self.selected_connection = None
        self.connecting_from = None
        self.connection_points.clear()
        self.block_counter = 0
        self.redraw()
    
    def get_workflow_data(self) -> Dict[str, Any]:
        """Ottiene dati workflow per salvataggio"""
        blocks_data = []
        for block_id, block in self.blocks.items():
            blocks_data.append({
                'id': block.block_id,
                'type': block.block_type,
                'x': block.x,
                'y': block.y,
                'params': block.params
            })
        
        return {
            'blocks': blocks_data,
            'connections': self.connections
        }
    
    def load_workflow_data(self, data: Dict[str, Any]):
        """Carica dati workflow"""
        self.clear_all()
        
        # Carica blocchi
        for block_data in data.get('blocks', []):
            block = WorkflowBlock(
                block_data['type'], 
                block_data['id'],
                block_data.get('x', 0),
                block_data.get('y', 0)
            )
            block.params = block_data.get('params', {})
            self.blocks[block.block_id] = block
            
            # Aggiorna contatore
            try:
                block_num = int(block.block_id.split('_')[-1])
                self.block_counter = max(self.block_counter, block_num)
            except:
                pass
        
        # Carica connessioni
        self.connections = data.get('connections', [])
        
        self.redraw()
    
    def zoom_to_fit(self):
        """Zoom per adattare tutti i blocchi alla vista"""
        if not self.blocks:
            return
        
        # Calcola bounding box
        min_x = min(block.x for block in self.blocks.values())
        max_x = max(block.x + block.width for block in self.blocks.values())
        min_y = min(block.y for block in self.blocks.values())
        max_y = max(block.y + block.height for block in self.blocks.values())
        
        # Aggiungi margine
        margin = 50
        min_x -= margin
        min_y -= margin
        max_x += margin
        max_y += margin
        
        # Calcola centro
        center_x = (min_x + max_x) / 2
        center_y = (min_y + max_y) / 2
        
        # Sposta vista
        canvas_width = self.winfo_width()
        canvas_height = self.winfo_height()
        
        if canvas_width > 0 and canvas_height > 0:
            self.xview_moveto((center_x - canvas_width/2) / 3000)
            self.yview_moveto((center_y - canvas_height/2) / 3000)
    
    def export_as_image(self, filename: str):
        """Esporta canvas come immagine (richiede PIL)"""
        try:
            from PIL import Image, ImageDraw
            
            if not self.blocks:
                return False
            
            # Calcola dimensioni
            min_x = min(block.x for block in self.blocks.values()) - 50
            max_x = max(block.x + block.width for block in self.blocks.values()) + 50
            min_y = min(block.y for block in self.blocks.values()) - 50
            max_y = max(block.y + block.height for block in self.blocks.values()) + 50
            
            width = int(max_x - min_x)
            height = int(max_y - min_y)
            
            # Crea immagine
            img = Image.new('RGB', (width, height), 'white')
            draw = ImageDraw.Draw(img)
            
            # Disegna blocchi (versione semplificata)
            for block in self.blocks.values():
                x1 = block.x - min_x
                y1 = block.y - min_y
                x2 = x1 + block.width
                y2 = y1 + block.height
                
                draw.rectangle([x1, y1, x2, y2], outline='black', fill='lightgray')
                
                # Testo blocco
                text_x = x1 + block.width // 2
                text_y = y1 + 20
                draw.text((text_x, text_y), block.block_type, fill='black', anchor='mm')
            
            # Disegna connessioni
            for src_id, src_port, dst_id, dst_port in self.connections:
                if src_id in self.blocks and dst_id in self.blocks:
                    src_block = self.blocks[src_id]
                    dst_block = self.blocks[dst_id]
                    
                    x1 = src_block.x + src_block.width - min_x
                    y1 = src_block.y + src_block.height // 2 - min_y
                    x2 = dst_block.x - min_x
                    y2 = dst_block.y + dst_block.height // 2 - min_y
                    
                    draw.line([x1, y1, x2, y2], fill='gray', width=2)
            
            img.save(filename)
            return True
            
        except ImportError:
            if hasattr(self.app, 'log_message'):
                self.app.log_message("PIL non disponibile per export immagine")
            return False
        except Exception as e:
            if hasattr(self.app, 'log_message'):
                self.app.log_message(f"Errore export immagine: {e}")
            return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """Ottiene statistiche del canvas"""
        if not self.blocks:
            return {}
        
        # Conta blocchi per categoria
        categories = defaultdict(int)
        for block in self.blocks.values():
            categories[block.get_category()] += 1
        
        # Statistiche connessioni
        total_connections = len(self.connections)
        connected_blocks = set()
        for src_id, _, dst_id, _ in self.connections:
            connected_blocks.add(src_id)
            connected_blocks.add(dst_id)
        
        return {
            'total_blocks': len(self.blocks),
            'total_connections': total_connections,
            'connected_blocks': len(connected_blocks),
            'isolated_blocks': len(self.blocks) - len(connected_blocks),
            'blocks_by_category': dict(categories),
            'canvas_size': {
                'width': max((block.x + block.width for block in self.blocks.values()), default=0),
                'height': max((block.y + block.height for block in self.blocks.values()), default=0)
            }
        }