#!/usr/bin/env python3
"""
Workflow Maker ETL - Definizione blocchi workflow
"""

import json
import os
from typing import Dict, List, Any, Optional, Tuple
from workflow_types import DataType


class WorkflowBlock:
    """Blocco workflow con tipi avanzati e validazione"""
    
    # Definizione blocchi estesa
    BLOCK_TYPES = {
        # === INPUT BLOCKS ===
        "file.csv": {
            "category": "Input",
            "inputs": [],
            "outputs": [{"name": "data", "type": DataType.DATAFRAME}],
            "params": {
                "file_path": "", "delimiter": ",", "encoding": "utf-8", 
                "header": 0, "nrows": "", "skiprows": "", "dtype": "{}"
            }
        },
        "file.excel": {
            "category": "Input",
            "inputs": [],
            "outputs": [{"name": "data", "type": DataType.DATAFRAME}],
            "params": {
                "file_path": "", "sheet_name": "0", "header": 0, 
                "nrows": "", "skiprows": "", "dtype": "{}"
            }
        },
        "file.json": {
            "category": "Input",
            "inputs": [],
            "outputs": [{"name": "data", "type": DataType.JSON}],
            "params": {"file_path": "", "encoding": "utf-8"}
        },
        "file.text": {
            "category": "Input",
            "inputs": [],
            "outputs": [{"name": "content", "type": DataType.TEXT}],
            "params": {"file_path": "", "encoding": "utf-8"}
        },
        "file.binary": {
            "category": "Input",
            "inputs": [],
            "outputs": [
                {"name": "content", "type": DataType.BYTES},
                {"name": "size", "type": DataType.INT},
                {"name": "hash", "type": DataType.TEXT}
            ],
            "params": {"file_path": "", "hash_algo": "md5"}
        },
        
        # === HTTP BLOCKS ===
        "http.get": {
            "category": "HTTP",
            "inputs": [{"name": "session", "type": DataType.SESSION, "optional": True}],
            "outputs": [
                {"name": "status_code", "type": DataType.INT},
                {"name": "headers", "type": DataType.DICT},
                {"name": "text", "type": DataType.TEXT},
                {"name": "json", "type": DataType.JSON},
                {"name": "content", "type": DataType.BYTES}
            ],
            "params": {
                "url": "", "params": "{}", "headers": "{}", "timeout": "30",
                "verify": True, "allow_redirects": True, "stream": False,
                "retry_count": "3", "retry_delay": "1.0", "rate_limit": "0"
            }
        },
        "http.post": {
            "category": "HTTP",
            "inputs": [
                {"name": "session", "type": DataType.SESSION, "optional": True},
                {"name": "data", "type": DataType.ANY, "optional": True}
            ],
            "outputs": [
                {"name": "status_code", "type": DataType.INT},
                {"name": "headers", "type": DataType.DICT},
                {"name": "text", "type": DataType.TEXT},
                {"name": "json", "type": DataType.JSON},
                {"name": "content", "type": DataType.BYTES}
            ],
            "params": {
                "url": "", "params": "{}", "headers": "{}", "json_data": "{}",
                "form_data": "{}", "files": "{}", "timeout": "30",
                "verify": True, "allow_redirects": True,
                "retry_count": "3", "retry_delay": "1.0", "rate_limit": "0"
            }
        },
        
        # === PARSING BLOCKS ===
        "json.parse": {
            "category": "Parse",
            "inputs": [{"name": "input", "type": DataType.TEXT}],
            "outputs": [{"name": "data", "type": DataType.JSON}],
            "params": {"jsonpath": "", "default_value": "null"}
        },
        "html.parse": {
            "category": "Parse",
            "inputs": [{"name": "html", "type": DataType.TEXT}],
            "outputs": [{"name": "data", "type": DataType.JSON}],
            "params": {"selector": "", "selector_type": "css", "extract": "text"}
        },
        "html.table": {
            "category": "Parse",
            "inputs": [{"name": "html", "type": DataType.TEXT}],
            "outputs": [{"name": "data", "type": DataType.DATAFRAME}],
            "params": {"table_index": "0", "header": "0", "attrs": "{}"}
        },
        
        # === TRANSFORM BLOCKS ===
        "table.filter": {
            "category": "Transform",
            "inputs": [{"name": "data", "type": DataType.DATAFRAME}],
            "outputs": [
                {"name": "data", "type": DataType.DATAFRAME},
                {"name": "filtered_out", "type": DataType.DATAFRAME}
            ],
            "params": {"condition": "", "keep_filtered": False}
        },
        "table.sort": {
            "category": "Transform",
            "inputs": [{"name": "data", "type": DataType.DATAFRAME}],
            "outputs": [{"name": "data", "type": DataType.DATAFRAME}],
            "params": {"columns": "", "ascending": True, "na_position": "last"}
        },
        "table.join": {
            "category": "Transform",
            "inputs": [
                {"name": "left", "type": DataType.DATAFRAME},
                {"name": "right", "type": DataType.DATAFRAME}
            ],
            "outputs": [{"name": "data", "type": DataType.DATAFRAME}],
            "params": {
                "left_on": "", "right_on": "", "how": "inner",
                "suffixes": "_x,_y", "validate": "one_to_one"
            }
        },
        
        # === OUTPUT BLOCKS ===
        "file.write_csv": {
            "category": "Output",
            "inputs": [{"name": "data", "type": DataType.DATAFRAME}],
            "outputs": [{"name": "file_path", "type": DataType.FILE_PATH}],
            "params": {
                "output_path": "", "index": False, "header": True,
                "sep": ",", "encoding": "utf-8", "mode": "w"
            }
        },
        "file.write_json": {
            "category": "Output",
            "inputs": [{"name": "data", "type": DataType.ANY}],
            "outputs": [{"name": "file_path", "type": DataType.FILE_PATH}],
            "params": {
                "output_path": "", "orient": "records", "indent": 2,
                "ensure_ascii": False, "date_format": "iso"
            }
        },
        
        # === CONTROL FLOW ===
        "for.each": {
            "category": "Control",
            "inputs": [{"name": "data", "type": DataType.DATAFRAME}],
            "outputs": [
                {"name": "data", "type": DataType.DATAFRAME},
                {"name": "errors", "type": DataType.DATAFRAME}
            ],
            "params": {
                "mode": "per_row", "batch_size": "1", 
                "aggregation": "append", "stop_on_first_success": False,
                "max_workers": "1", "timeout": "300"
            }
        },
        
        # === CACHE & UTILITIES ===
        "cache.store": {
            "category": "Cache",
            "inputs": [{"name": "data", "type": DataType.ANY}],
            "outputs": [{"name": "data", "type": DataType.ANY}],
            "params": {"cache_key": "", "ttl": "3600", "force_refresh": False}
        },
        "variable.set": {
            "category": "Variables",
            "inputs": [{"name": "value", "type": DataType.ANY}],
            "outputs": [{"name": "value", "type": DataType.ANY}],
            "params": {"variable_name": "", "scope": "workflow"}
        },
    }
    
    def __init__(self, block_type: str, block_id: str, x: int = 0, y: int = 0):
        self.block_type = block_type
        self.block_id = block_id
        self.x = x
        self.y = y
        self.width = 180
        self.height = 120
        
        # Copia parametri dalla definizione
        if block_type not in self.BLOCK_TYPES:
            raise ValueError(f"Tipo di blocco non supportato: {block_type}")
            
        self.params = self.BLOCK_TYPES[block_type]["params"].copy()
        self.inputs = {}  # input_name -> connected_block_id
        self.outputs = {}  # output_name -> [connected_block_ids]
        
        # Inizializza struttura output
        for output in self.BLOCK_TYPES[block_type]["outputs"]:
            output_name = output["name"]
            self.outputs[output_name] = []
        
        # Metadati per esecuzione
        self.execution_time = 0.0
        self.last_error = None
        self.cache_hits = 0
        self._executing = False
    
    def get_input_ports(self) -> List[Dict]:
        """Ritorna lista di dict con info porte input"""
        return self.BLOCK_TYPES[self.block_type]["inputs"]
    
    def get_output_ports(self) -> List[Dict]:
        """Ritorna lista di dict con info porte output"""
        return self.BLOCK_TYPES[self.block_type]["outputs"]
    
    def get_category(self) -> str:
        """Ritorna categoria del blocco"""
        return self.BLOCK_TYPES[self.block_type]["category"]
    
    def validate_connections(self, connections: List[Tuple]) -> List[str]:
        """Valida le connessioni del blocco con controllo tipi"""
        errors = []
        
        # Controlla input obbligatori
        for input_port in self.get_input_ports():
            input_name = input_port["name"]
            is_optional = input_port.get("optional", False)
            expected_type = input_port.get("type", DataType.ANY)
            
            if not is_optional and input_name not in self.inputs:
                # Verifica se ha valore nei parametri
                if not self._has_parameter_value(input_name):
                    errors.append(f"Input '{input_name}' ({expected_type}) è obbligatorio ma non connesso")
        
        # Valida parametri specifici
        param_errors = self._validate_parameters()
        errors.extend(param_errors)
        
        return errors
    
    def _has_parameter_value(self, param_name: str) -> bool:
        """Verifica se un parametro ha un valore valido"""
        if param_name not in self.params:
            return False
        value = self.params[param_name]
        return value is not None and str(value).strip() != ""
    
    def _validate_parameters(self) -> List[str]:
        """Valida parametri specifici del blocco"""
        errors = []
        
        # Validazioni comuni
        for param_name, param_value in self.params.items():
            # Valida JSON
            if param_name in ["params", "headers", "json_data", "form_data", "attrs", "dtype"]:
                if param_value and isinstance(param_value, str) and param_value.strip():
                    try:
                        json.loads(param_value)
                    except json.JSONDecodeError as e:
                        errors.append(f"Parametro '{param_name}' non è JSON valido: {e}")
            
            # Valida numerici
            if param_name in ["timeout", "retry_count", "retry_delay", "rate_limit", 
                             "batch_size", "max_workers", "ttl", "header", "nrows", "skiprows"]:
                if param_value and str(param_value).strip():
                    try:
                        float(param_value)
                    except ValueError:
                        errors.append(f"Parametro '{param_name}' deve essere numerico")
            
            # Valida booleani
            if param_name in ["verify", "allow_redirects", "stream", "ascending", 
                             "keep_filtered", "force_refresh", "index"]:
                if param_value not in [True, False, "True", "False", "true", "false", 1, 0]:
                    errors.append(f"Parametro '{param_name}' deve essere booleano")
            
            # Valida percorsi file per input
            if param_name == "file_path" and self.block_type.startswith("file.") and param_value:
                file_path = str(param_value).strip().strip('"').strip("'")
                if file_path and not os.path.exists(file_path):
                    errors.append(f"File non trovato: {file_path}")
            
            # Valida URL
            if param_name in ["url"] and param_value:
                url = str(param_value).strip()
                if url and not (url.startswith("http://") or url.startswith("https://")):
                    errors.append(f"URL non valida: {url}")
        
        return errors