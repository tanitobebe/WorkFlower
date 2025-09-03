#!/usr/bin/env python3
"""
Workflow Maker ETL - Utility Functions
"""

import os
import json
import hashlib
import time
from typing import Any, Dict, Optional
from pathlib import Path


def safe_json_loads(json_str: str, default=None) -> Any:
    """Parse JSON string in modo sicuro"""
    if not json_str or not isinstance(json_str, str):
        return default or {}
    
    try:
        return json.loads(json_str.strip())
    except json.JSONDecodeError:
        return default or {}


def get_file_hash(file_path: str, algorithm: str = "md5") -> Optional[str]:
    """Calcola hash di un file"""
    try:
        if not os.path.exists(file_path):
            return None
        
        hash_obj = hashlib.new(algorithm)
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_obj.update(chunk)
        return hash_obj.hexdigest()
    except Exception:
        return None


def ensure_directory(file_path: str) -> str:
    """Assicura che la directory per il file esista"""
    directory = os.path.dirname(file_path)
    if directory:
        Path(directory).mkdir(parents=True, exist_ok=True)
    return file_path


def format_size(size_bytes: int) -> str:
    """Formatta dimensione in bytes in formato human-readable"""
    if size_bytes == 0:
        return "0B"
    
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.1f}{unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.1f}PB"


def format_duration(seconds: float) -> str:
    """Formatta durata in secondi in formato human-readable"""
    if seconds < 1:
        return f"{seconds*1000:.1f}ms"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}m {secs}s"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}h {minutes}m"


def validate_url(url: str) -> bool:
    """Valida se una stringa è una URL valida"""
    if not url or not isinstance(url, str):
        return False
    
    url = url.strip()
    return url.startswith(('http://', 'https://'))


def sanitize_filename(filename: str) -> str:
    """Sanitizza nome file rimuovendo caratteri non validi"""
    import re
    # Rimuovi caratteri non validi per nomi file
    sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Rimuovi spazi multipli e trim
    sanitized = re.sub(r'\s+', '_', sanitized).strip('_')
    return sanitized or "unnamed"


class PerformanceTimer:
    """Context manager per misurare performance"""
    
    def __init__(self, name: str = "Operation"):
        self.name = name
        self.start_time = None
        self.end_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.time()
    
    @property
    def elapsed(self) -> float:
        """Tempo trascorso in secondi"""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        return 0.0
    
    def __str__(self):
        return f"{self.name}: {format_duration(self.elapsed)}"


class SimpleCache:
    """Cache semplice con TTL"""
    
    def __init__(self):
        self.cache = {}  # key -> (value, timestamp, ttl)
    
    def get(self, key: str, default=None) -> Any:
        """Recupera valore dalla cache"""
        if key not in self.cache:
            return default
        
        value, timestamp, ttl = self.cache[key]
        if time.time() - timestamp > ttl:
            del self.cache[key]
            return default
        
        return value
    
    def set(self, key: str, value: Any, ttl: int = 3600):
        """Memorizza valore in cache"""
        self.cache[key] = (value, time.time(), ttl)
    
    def clear(self):
        """Pulisce cache"""
        self.cache.clear()
    
    def size(self) -> int:
        """Numero di elementi in cache"""
        # Pulisci elementi scaduti
        current_time = time.time()
        expired_keys = [
            key for key, (_, timestamp, ttl) in self.cache.items()
            if current_time - timestamp > ttl
        ]
        for key in expired_keys:
            del self.cache[key]
        
        return len(self.cache)


def create_sample_data():
    """Crea dati di esempio per testing"""
    import pandas as pd
    
    # Crea directory se non esiste
    os.makedirs("data", exist_ok=True)
    
    # Sample CSV
    sample_df = pd.DataFrame({
        'id': range(1, 101),
        'name': [f'Item_{i}' for i in range(1, 101)],
        'value': [i * 10 for i in range(1, 101)],
        'category': ['A' if i % 2 == 0 else 'B' for i in range(1, 101)],
        'active': [i % 3 != 0 for i in range(1, 101)]
    })
    
    sample_df.to_csv("data/sample.csv", index=False)
    
    # Sample JSON
    sample_json = {
        'metadata': {'version': '1.0', 'created': '2024-01-01'},
        'data': [
            {'id': i, 'name': f'Record_{i}', 'score': i * 5}
            for i in range(1, 21)
        ]
    }
    
    with open("data/sample.json", 'w') as f:
        json.dump(sample_json, f, indent=2)
    
    return "data/sample.csv", "data/sample.json"


if __name__ == "__main__":
    # Test utilities
    print("Testing utilities...")
    
    # Test performance timer
    with PerformanceTimer("Test operation") as timer:
        time.sleep(0.1)
    print(timer)
    
    # Test cache
    cache = SimpleCache()
    cache.set("test", "value", 1)
    print(f"Cache get: {cache.get('test')}")
    time.sleep(1.1)
    print(f"Cache get after expire: {cache.get('test', 'default')}")
    
    # Create sample data
    csv_file, json_file = create_sample_data()
    print(f"Created sample files: {csv_file}, {json_file}")