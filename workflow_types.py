#!/usr/bin/env python3
"""
Workflow Maker ETL - Tipi di dati e definizioni
"""

from enum import Enum
from typing import Dict, List, Any, Optional, Tuple
import pandas as pd
import os
import json


class DataType:
    """Enumerazione tipi di dati supportati"""
    DATAFRAME = "dataframe"
    JSON = "json"
    TEXT = "text"
    BYTES = "bytes"
    FILE_PATH = "file_path"
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    LIST = "list"
    DICT = "dict"
    SESSION = "session"
    CONNECTION = "connection"
    ANY = "any"
    
    @classmethod
    def infer_type(cls, value) -> str:
        """Inferisce il tipo dal valore runtime"""
        if value is None:
            return cls.ANY
        elif isinstance(value, pd.DataFrame):
            return cls.DATAFRAME
        elif isinstance(value, (dict, list)) and not isinstance(value, str):
            return cls.JSON if isinstance(value, dict) else cls.LIST
        elif isinstance(value, str):
            # Controlla se è un path esistente
            if os.path.exists(value) or value.endswith(('.csv', '.xlsx', '.json', '.xml', '.html')):
                return cls.FILE_PATH
            return cls.TEXT
        elif isinstance(value, bytes):
            return cls.BYTES
        elif isinstance(value, int):
            return cls.INT
        elif isinstance(value, float):
            return cls.FLOAT
        elif isinstance(value, bool):
            return cls.BOOL
        elif hasattr(value, 'request'):  # requests.Session-like
            return cls.SESSION
        else:
            return cls.ANY
    
    @classmethod
    def is_compatible(cls, source_type: str, target_type: str) -> bool:
        """Verifica compatibilità tipi"""
        if source_type == cls.ANY or target_type == cls.ANY:
            return True
        if source_type == target_type:
            return True
        
        # Regole di compatibilità
        compatible_map = {
            cls.TEXT: [cls.FILE_PATH, cls.JSON],
            cls.JSON: [cls.TEXT, cls.DATAFRAME],
            cls.DICT: [cls.JSON],
            cls.LIST: [cls.JSON],
            cls.FILE_PATH: [cls.TEXT]
        }
        
        return target_type in compatible_map.get(source_type, [])


class TypeConverter:
    """Utilità per conversione automatica tipi"""
    
    @staticmethod
    def suggest_converter(source_type: str, target_type: str) -> Optional[str]:
        """Suggerisce blocco convertitore per tipi incompatibili"""
        conversion_map = {
            (DataType.JSON, DataType.DATAFRAME): "json.to_df",
            (DataType.DATAFRAME, DataType.JSON): "df.to_json",
            (DataType.TEXT, DataType.JSON): "json.parse",
            (DataType.TEXT, DataType.DATAFRAME): "csv.parse",
            (DataType.BYTES, DataType.FILE_PATH): "bytes.to_file",
            (DataType.TEXT, DataType.FILE_PATH): "text.to_file",
            (DataType.ANY, DataType.DATAFRAME): "ensure.dataframe"
        }
        return conversion_map.get((source_type, target_type))
    
    @staticmethod
    def can_auto_convert(value: Any, target_type: str) -> bool:
        """Verifica se un valore può essere convertito automaticamente"""
        current_type = DataType.infer_type(value)
        return DataType.is_compatible(current_type, target_type)
    
    @staticmethod
    def auto_convert(value: Any, target_type: str) -> Any:
        """Converte automaticamente un valore al tipo target"""
        if value is None:
            return None
            
        current_type = DataType.infer_type(value)
        
        if current_type == target_type:
            return value
            
        # Conversioni automatiche sicure
        try:
            if target_type == DataType.DATAFRAME:
                if isinstance(value, (dict, list)):
                    return pd.DataFrame(value) if isinstance(value, list) else pd.DataFrame([value])
                elif isinstance(value, str):
                    # Prova a parsare come CSV
                    import io
                    return pd.read_csv(io.StringIO(value))
                    
            elif target_type == DataType.JSON:
                if isinstance(value, pd.DataFrame):
                    return value.to_dict('records')
                elif isinstance(value, str):
                    return json.loads(value)
                    
            elif target_type == DataType.TEXT:
                if isinstance(value, (dict, list)):
                    return json.dumps(value)
                else:
                    return str(value)
                    
            elif target_type == DataType.INT:
                return int(float(str(value)))
                
            elif target_type == DataType.FLOAT:
                return float(str(value))
                
            elif target_type == DataType.BOOL:
                if isinstance(value, str):
                    return value.lower() in ('true', '1', 'yes', 'on')
                return bool(value)
                
        except (ValueError, TypeError, json.JSONDecodeError):
            pass
            
        return value