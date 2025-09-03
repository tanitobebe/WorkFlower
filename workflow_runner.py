#!/usr/bin/env python3
"""
Workflow Maker ETL - Motore di esecuzione
"""

import time
import logging
import hashlib
import json
import os
from datetime import datetime
from collections import defaultdict, deque
from typing import Dict, List, Any, Optional, Tuple
from urllib.parse import urlparse

import pandas as pd
import requests

from workflow_context import WorkflowContext
from workflow_blocks import WorkflowBlock
from workflow_types import DataType, TypeConverter


class WorkflowRunner:
    """Motore di esecuzione workflow avanzato"""
    
    def __init__(self, console_callback=None):
        self.console_callback = console_callback
        self.context = WorkflowContext()
        self.block_outputs = {}  # (block_id, port_name) -> value
        self.execution_stats = {}  # block_id -> stats
        self.cache = {}  # cache_key -> (value, timestamp, ttl)
        self.retry_attempts = defaultdict(int)
        self.rate_limiters = {}  # url_base -> last_request_time
        
    def log(self, message: str, level: str = "INFO"):
        """Log con livelli"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {level}: {message}"
        
        if self.console_callback:
            self.console_callback(formatted_message)
        
        # Log anche su file se configurato
        logging.getLogger().log(
            getattr(logging, level.upper(), logging.INFO), 
            message
        )
    
    def validate_workflow(self, blocks: Dict[str, WorkflowBlock], 
                         connections: List[Tuple]) -> List[str]:
        """Valida l'intero workflow"""
        errors = []
        
        # Validazione base
        if not blocks:
            errors.append("Nessun blocco nel workflow")
            return errors
        
        # Validazione singoli blocchi
        for block_id, block in blocks.items():
            block_errors = block.validate_connections(connections)
            for error in block_errors:
                errors.append(f"Blocco {block_id}: {error}")
        
        # Validazione topologica (cicli)
        try:
            self._topological_sort(blocks, connections)
        except ValueError as e:
            errors.append(f"Errore struttura workflow: {e}")
        
        return errors
    
    def run_workflow(self, blocks: Dict[str, WorkflowBlock], connections: List[Tuple], 
                    variables: Dict[str, Any] = None, secrets: Dict[str, str] = None):
        """Esegue workflow completo con gestione avanzata"""
        
        try:
            # Inizializza contesto
            if variables:
                for k, v in variables.items():
                    self.context.set_variable(k, v)
            if secrets:
                for k, v in secrets.items():
                    self.context.set_secret(k, v)
            
            self.log("🔍 Validazione workflow...")
            validation_errors = self.validate_workflow(blocks, connections)
            if validation_errors:
                self.log("❌ Errori di validazione:", "ERROR")
                for error in validation_errors:
                    self.log(f"  • {error}", "ERROR")
                raise ValueError(f"Workflow non valido: {len(validation_errors)} errori")
            
            self.log("🚀 Avvio workflow...")
            self.block_outputs.clear()
            self.execution_stats.clear()
            
            # Ordine topologico
            order = self._topological_sort(blocks, connections)
            self.log(f"📋 Ordine esecuzione: {' → '.join(order)}")
            
            # Esegui blocchi
            total_start_time = time.time()
            
            for i, block_id in enumerate(order):
                block = blocks[block_id]
                self.log(f"⚙️ [{i+1}/{len(order)}] Eseguendo '{block_id}' ({block.block_type})...")
                
                block_start_time = time.time()
                block._executing = True
                
                try:
                    # Esegui con resilienza
                    outputs = self._execute_block_with_resilience(block, blocks, connections)
                    
                    # Salva output
                    for port_name, value in outputs.items():
                        self.block_outputs[(block_id, port_name)] = value
                    
                    # Stats
                    execution_time = time.time() - block_start_time
                    block.execution_time = execution_time
                    block.last_error = None
                    
                    self.execution_stats[block_id] = {
                        'execution_time': execution_time,
                        'success': True,
                        'output_sizes': self._calculate_output_sizes(outputs),
                        'cache_used': block.cache_hits > 0
                    }
                    
                    self.log(f"✅ Blocco '{block_id}' completato in {execution_time:.2f}s")
                    
                except Exception as e:
                    execution_time = time.time() - block_start_time
                    block.execution_time = execution_time
                    block.last_error = str(e)
                    
                    self.execution_stats[block_id] = {
                        'execution_time': execution_time,
                        'success': False,
                        'error': str(e),
                        'retry_attempts': self.retry_attempts[block_id]
                    }
                    
                    self.log(f"❌ Errore nel blocco '{block_id}': {str(e)}", "ERROR")
                    raise
                finally:
                    block._executing = False
            
            total_time = time.time() - total_start_time
            self.log(f"🎉 Workflow completato in {total_time:.2f}s!")
            
            # Report finale
            self._print_execution_summary()
            
        except Exception as e:
            self.log(f"💥 Errore workflow: {str(e)}", "ERROR")
            raise
        finally:
            # Cleanup
            self.context.cleanup()
    
    def _topological_sort(self, blocks: Dict[str, WorkflowBlock], 
                         connections: List[Tuple]) -> List[str]:
        """Ordinamento topologico dei blocchi"""
        
        # Costruisci grafo delle dipendenze
        in_degree = {block_id: 0 for block_id in blocks}
        adjacency_list = defaultdict(list)
        
        for src_id, _, dst_id, _ in connections:
            if src_id in blocks and dst_id in blocks:
                adjacency_list[src_id].append(dst_id)
                in_degree[dst_id] += 1
        
        # Kahn's algorithm
        queue = deque([block_id for block_id, degree in in_degree.items() if degree == 0])
        result = []
        
        while queue:
            current = queue.popleft()
            result.append(current)
            
            for neighbor in adjacency_list[current]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        
        # Verifica cicli
        if len(result) != len(blocks):
            raise ValueError("Ciclo rilevato nel workflow")
        
        return result
    
    def _execute_block_with_resilience(self, block: WorkflowBlock, 
                                     blocks: Dict[str, WorkflowBlock], 
                                     connections: List[Tuple]) -> Dict[str, Any]:
        """Esegue blocco con retry, timeout e cache"""
        
        # Controlla cache
        cache_key = self._generate_cache_key(block)
        cached_result = self._get_from_cache(cache_key)
        if cached_result is not None:
            block.cache_hits += 1
            self.log(f"📁 Cache hit per blocco {block.block_id}")
            return cached_result
        
        # Retry logic
        max_retries = int(block.params.get("max_retries", 3))
        retry_delay = float(block.params.get("retry_delay", 1.0))
        
        for attempt in range(max_retries + 1):
            try:
                if attempt > 0:
                    self.log(f"🔄 Tentativo {attempt + 1}/{max_retries + 1} per blocco {block.block_id}")
                    time.sleep(retry_delay * (2 ** (attempt - 1)))  # Exponential backoff
                
                self.retry_attempts[block.block_id] = attempt
                
                # Rate limiting per HTTP
                if block.block_type.startswith("http."):
                    self._apply_rate_limit(block)
                
                # Esegui blocco
                result = self._execute_block(block, blocks, connections)
                
                # Salva in cache
                if cache_key:
                    self._save_to_cache(cache_key, result, block)
                
                return result
                
            except Exception as e:
                if attempt == max_retries:
                    raise e
                else:
                    self.log(f"⚠️ Tentativo {attempt + 1} fallito: {str(e)}", "WARNING")
        
        # Non dovrebbe mai arrivare qui
        raise Exception("Tutti i tentativi esauriti")
    
    def _execute_block(self, block: WorkflowBlock, blocks: Dict[str, WorkflowBlock], 
                      connections: List[Tuple]) -> Dict[str, Any]:
        """Esegue un singolo blocco con logica avanzata"""
        
        # Raccogli input dal workflow
        inputs = {}
        for input_port in block.get_input_ports():
            input_name = input_port["name"]
            
            # Trova valore connesso
            connected_value = None
            for src_id, src_port, dst_id, dst_port in connections:
                if dst_id == block.block_id and dst_port == input_name:
                    if (src_id, src_port) in self.block_outputs:
                        connected_value = self.block_outputs[(src_id, src_port)]
                    break
            
            # Auto-conversione tipi se necessario
            expected_type = input_port.get("type", DataType.ANY)
            if connected_value is not None and expected_type != DataType.ANY:
                if not TypeConverter.can_auto_convert(connected_value, expected_type):
                    self.log(f"⚠️ Tipo incompatibile per {input_name}", "WARNING")
                else:
                    connected_value = TypeConverter.auto_convert(connected_value, expected_type)
            
            inputs[input_name] = connected_value
        
        # Render template nei parametri
        rendered_params = {}
        for param_name, param_value in block.params.items():
            if isinstance(param_value, str):
                rendered_params[param_name] = self.context.render_template(param_value)
            else:
                rendered_params[param_name] = param_value
        
        # Log input info
        for input_name, value in inputs.items():
            if value is not None:
                size_info = self._get_value_size_info(value)
                self.log(f"   📥 Input {input_name}: {size_info or type(value).__name__}")
        
        # Dispatch per tipo blocco
        return self._dispatch_block_execution(block, inputs, rendered_params)
    
    def _dispatch_block_execution(self, block: WorkflowBlock, inputs: Dict[str, Any], 
                                 params: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatch esecuzione per tipo blocco"""
        
        block_type = block.block_type
        
        # === INPUT BLOCKS ===
        if block_type == "file.csv":
            return {"data": self._execute_file_csv(params)}
        elif block_type == "file.json":
            return {"data": self._execute_file_json(params)}
        elif block_type == "file.text":
            return {"content": self._execute_file_text(params)}
            
        # === HTTP BLOCKS ===
        elif block_type in ["http.get", "http.post"]:
            return self._execute_http_request(block_type, inputs, params)
            
        # === PARSING BLOCKS ===
        elif block_type == "json.parse":
            return {"data": self._execute_json_parse(inputs["input"], params)}
        elif block_type == "html.parse":
            return {"data": self._execute_html_parse(inputs["html"], params)}
            
        # === TRANSFORM BLOCKS ===
        elif block_type == "table.filter":
            return self._execute_table_filter(inputs["data"], params)
        elif block_type == "table.sort":
            return {"data": self._execute_table_sort(inputs["data"], params)}
        elif block_type == "table.join":
            return {"data": self._execute_table_join(inputs["left"], inputs["right"], params)}
            
        # === OUTPUT BLOCKS ===
        elif block_type == "file.write_csv":
            return {"file_path": self._execute_file_write_csv(inputs["data"], params)}
        elif block_type == "file.write_json":
            return {"file_path": self._execute_file_write_json(inputs["data"], params)}
            
        # === CACHE & VARIABLES ===
        elif block_type == "cache.store":
            return {"data": self._execute_cache_store(inputs["data"], params)}
        elif block_type == "variable.set":
            return {"value": self._execute_variable_set(inputs["value"], params)}
            
        else:
            raise NotImplementedError(f"Blocco '{block_type}' non implementato")
    
    # === IMPLEMENTAZIONI BLOCCHI SPECIFICI ===
    
    def _execute_file_csv(self, params: Dict[str, Any]) -> pd.DataFrame:
        """Legge file CSV con opzioni avanzate"""
        file_path = params["file_path"].strip().strip('"').strip("'")
        if not file_path:
            raise ValueError("file_path è richiesto")
            
        kwargs = {
            'delimiter': params.get("delimiter", ","),
            'encoding': params.get("encoding", "utf-8"),
        }
        
        # Parse header
        header = params.get("header", 0)
        if header != "" and header is not None:
            kwargs['header'] = int(header)
        
        # Parse dtype JSON
        dtype_str = params.get("dtype", "{}")
        if dtype_str.strip():
            try:
                kwargs['dtype'] = json.loads(dtype_str)
            except json.JSONDecodeError:
                pass
        
        return pd.read_csv(file_path, **kwargs)
    
    def _execute_file_json(self, params: Dict[str, Any]) -> Any:
        """Legge file JSON"""
        file_path = params["file_path"].strip().strip('"').strip("'")
        with open(file_path, 'r', encoding=params.get("encoding", "utf-8")) as f:
            return json.load(f)
    
    def _execute_file_text(self, params: Dict[str, Any]) -> str:
        """Legge file di testo"""
        file_path = params["file_path"].strip().strip('"').strip("'")
        with open(file_path, 'r', encoding=params.get("encoding", "utf-8")) as f:
            return f.read()
    
    def _execute_http_request(self, method: str, inputs: Dict[str, Any], 
                            params: Dict[str, Any]) -> Dict[str, Any]:
        """Esegue richiesta HTTP"""
        url = params.get("url", "").strip()
        if not url:
            raise ValueError("URL è richiesta")
        
        session = inputs.get("session") or requests
        timeout = float(params.get("timeout", 30))
        
        # Parse JSON parameters
        request_params = self._parse_json_param(params.get("params", "{}"))
        headers = self._parse_json_param(params.get("headers", "{}"))
        
        request_kwargs = {'timeout': timeout}
        if request_params:
            request_kwargs['params'] = request_params
        if headers:
            request_kwargs['headers'] = headers
        
        # Execute request
        http_method = method.split('.')[-1].upper()
        response = session.request(http_method, url, **request_kwargs)
        
        # Parse response
        result = {
            "status_code": response.status_code,
            "headers": dict(response.headers),
            "text": response.text,
            "content": response.content
        }
        
        # Try to parse JSON
        try:
            result["json"] = response.json()
        except (ValueError, json.JSONDecodeError):
            result["json"] = None
        
        response.raise_for_status()
        return result
    
    def _execute_json_parse(self, input_text: str, params: Dict[str, Any]) -> Any:
        """Parse JSON"""
        if not input_text:
            return None
            
        try:
            return json.loads(input_text)
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON non valido: {e}")
    
    def _execute_html_parse(self, html: str, params: Dict[str, Any]) -> Any:
        """Parse HTML con BeautifulSoup (placeholder)"""
        # Implementazione semplificata - richiederebbe BeautifulSoup
        if not html:
            return None
        return {"html_length": len(html), "text": html[:100]}
    
    def _execute_table_filter(self, data: pd.DataFrame, params: Dict[str, Any]) -> Dict[str, Any]:
        """Filtra DataFrame"""
        if data is None or data.empty:
            return {"data": pd.DataFrame(), "filtered_out": pd.DataFrame()}
        
        condition = params.get("condition", "").strip()
        if not condition:
            return {"data": data, "filtered_out": pd.DataFrame()}
        
        try:
            # Valutazione sicura della condizione
            mask = data.eval(condition)
            filtered_data = data[mask].copy()
            filtered_out = data[~mask].copy() if params.get("keep_filtered", False) else pd.DataFrame()
            
            return {"data": filtered_data, "filtered_out": filtered_out}
        except Exception as e:
            raise ValueError(f"Errore nella condizione di filtro: {e}")
    
    def _execute_table_sort(self, data: pd.DataFrame, params: Dict[str, Any]) -> pd.DataFrame:
        """Ordina DataFrame"""
        if data is None or data.empty:
            return data
        
        columns_str = params.get("columns", "").strip()
        if not columns_str:
            return data
        
        columns = [col.strip() for col in columns_str.split(",")]
        ascending = params.get("ascending", True)
        
        # Converte stringa booleana
        if isinstance(ascending, str):
            ascending = ascending.lower() in ('true', '1', 'yes')
        
        return data.sort_values(by=columns, ascending=ascending).reset_index(drop=True)
    
    def _execute_table_join(self, left: pd.DataFrame, right: pd.DataFrame, 
                          params: Dict[str, Any]) -> pd.DataFrame:
        """Join tra DataFrame"""
        if left is None or right is None:
            raise ValueError("DataFrame left e right sono richiesti")
        
        left_on = params.get("left_on", "").strip()
        right_on = params.get("right_on", "").strip()
        how = params.get("how", "inner")
        
        if not left_on or not right_on:
            raise ValueError("left_on e right_on sono richiesti")
        
        return pd.merge(left, right, left_on=left_on, right_on=right_on, how=how)
    
    def _execute_file_write_csv(self, data: pd.DataFrame, params: Dict[str, Any]) -> str:
        """Scrive DataFrame in CSV"""
        if data is None:
            raise ValueError("Data è richiesto")
        
        output_path = params.get("output_path", "").strip()
        if not output_path:
            output_path = f"output_{int(time.time())}.csv"
        
        kwargs = {
            'index': params.get("index", False),
            'header': params.get("header", True),
            'sep': params.get("sep", ","),
            'encoding': params.get("encoding", "utf-8")
        }
        
        data.to_csv(output_path, **kwargs)
        return output_path
    
    def _execute_file_write_json(self, data: Any, params: Dict[str, Any]) -> str:
        """Scrive dati in JSON"""
        if data is None:
            raise ValueError("Data è richiesto")
        
        output_path = params.get("output_path", "").strip()
        if not output_path:
            output_path = f"output_{int(time.time())}.json"
        
        # Converte DataFrame in dict se necessario
        if isinstance(data, pd.DataFrame):
            data = data.to_dict(params.get("orient", "records"))
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=int(params.get("indent", 2)), ensure_ascii=False)
        
        return output_path
    
    def _execute_cache_store(self, data: Any, params: Dict[str, Any]) -> Any:
        """Memorizza dati in cache"""
        cache_key = params.get("cache_key", "").strip()
        if cache_key:
            ttl = int(params.get("ttl", 3600))
            self._save_to_cache(cache_key, {"data": data}, None, ttl)
        return data
    
    def _execute_variable_set(self, value: Any, params: Dict[str, Any]) -> Any:
        """Imposta variabile workflow"""
        var_name = params.get("variable_name", "").strip()
        if var_name:
            self.context.set_variable(var_name, value)
        return value
    
    # === METODI HELPER ===
    
    def _parse_json_param(self, param_value: str) -> Dict[str, Any]:
        """Parse parametro JSON con fallback sicuro"""
        if not param_value or not isinstance(param_value, str) or not param_value.strip():
            return {}
        try:
            return json.loads(param_value)
        except json.JSONDecodeError:
            return {}
    
    def _generate_cache_key(self, block: WorkflowBlock) -> Optional[str]:
        """Genera chiave cache per blocco"""
        cacheable_types = ["http.get", "file.csv", "file.json"]
        
        if block.block_type not in cacheable_types:
            return None
        
        # Crea hash dai parametri critici
        cache_params = {}
        if block.block_type.startswith("http."):
            cache_params = {
                "url": block.params.get("url"),
                "params": block.params.get("params")
            }
        elif block.block_type.startswith("file."):
            cache_params = {
                "file_path": block.params.get("file_path"),
                "file_mtime": self._get_file_mtime(block.params.get("file_path"))
            }
        
        if cache_params:
            cache_string = json.dumps(cache_params, sort_keys=True)
            return hashlib.md5(cache_string.encode()).hexdigest()
        
        return None
    
    def _get_file_mtime(self, file_path: str) -> Optional[float]:
        """Ottieni timestamp modifica file"""
        try:
            if file_path and os.path.exists(file_path):
                return os.path.getmtime(file_path)
        except:
            pass
        return None
    
    def _get_from_cache(self, cache_key: str) -> Optional[Any]:
        """Recupera valore dalla cache"""
        if not cache_key or cache_key not in self.cache:
            return None
        
        value, timestamp, ttl = self.cache[cache_key]
        if time.time() - timestamp > ttl:
            del self.cache[cache_key]
            return None
        
        return value
    
    def _save_to_cache(self, cache_key: str, value: Any, block: Optional[WorkflowBlock], ttl: int = 3600):
        """Salva valore in cache"""
        if cache_key:
            self.cache[cache_key] = (value, time.time(), ttl)
    
    def _apply_rate_limit(self, block: WorkflowBlock):
        """Applica rate limiting per richieste HTTP"""
        rate_limit = float(block.params.get("rate_limit", 0))
        if rate_limit <= 0:
            return
        
        url = block.params.get("url", "")
        if not url:
            return
        
        base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
        
        if base_url in self.rate_limiters:
            time_since_last = time.time() - self.rate_limiters[base_url]
            min_interval = 1.0 / rate_limit
            
            if time_since_last < min_interval:
                sleep_time = min_interval - time_since_last
                self.log(f"⏱️ Rate limiting: attendo {sleep_time:.2f}s")
                time.sleep(sleep_time)
        
        self.rate_limiters[base_url] = time.time()
    
    def _get_value_size_info(self, value: Any) -> Optional[str]:
        """Ottieni info dimensioni valore"""
        if isinstance(value, pd.DataFrame):
            return f"DataFrame {len(value)} righe × {len(value.columns)} colonne"
        elif isinstance(value, (list, dict)):
            return f"{type(value).__name__} ({len(value)} elementi)"
        elif isinstance(value, str):
            return f"String ({len(value)} caratteri)"
        elif isinstance(value, bytes):
            return f"Bytes ({len(value)} bytes)"
        return None
    
    def _calculate_output_sizes(self, outputs: Dict[str, Any]) -> Dict[str, str]:
        """Calcola dimensioni output"""
        sizes = {}
        for port_name, value in outputs.items():
            size_info = self._get_value_size_info(value)
            if size_info:
                sizes[port_name] = size_info
        return sizes
    
    def _print_execution_summary(self):
        """Stampa sommario esecuzione"""
        if not self.execution_stats:
            return
        
        total_blocks = len(self.execution_stats)
        successful_blocks = sum(1 for stats in self.execution_stats.values() if stats['success'])
        failed_blocks = total_blocks - successful_blocks
        total_time = sum(stats['execution_time'] for stats in self.execution_stats.values())
        
        self.log("=" * 50)
        self.log("📊 SOMMARIO ESECUZIONE")
        self.log(f"Blocchi totali: {total_blocks}")
        self.log(f"Successi: {successful_blocks}")
        self.log(f"Errori: {failed_blocks}")
        self.log(f"Tempo totale: {total_time:.2f}s")
        
        if failed_blocks > 0:
            self.log("❌ Blocchi falliti:")
            for block_id, stats in self.execution_stats.items():
                if not stats['success']:
                    self.log(f"  • {block_id}: {stats.get('error', 'Errore sconosciuto')}")
        
        self.log("=" * 50)