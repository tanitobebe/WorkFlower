#!/usr/bin/env python3
"""
Workflow Maker ETL - Contesto di esecuzione
"""

import os
from typing import Dict, Any, Optional, List


class WorkflowContext:
    """Contesto di esecuzione del workflow con variabili e segreti"""
    
    def __init__(self):
        self.variables = {}
        self.secrets = {}
        self.cache = {}
        self.session_pool = {}
        self.temp_files = []
        
    def set_variable(self, name: str, value: Any):
        """Imposta una variabile del workflow"""
        self.variables[name] = value
        
    def get_variable(self, name: str, default=None):
        """Ottiene una variabile del workflow"""
        return self.variables.get(name, default)
        
    def set_secret(self, name: str, value: str):
        """Memorizza un segreto (password, API key, etc.)"""
        self.secrets[name] = value
        
    def get_secret(self, name: str) -> Optional[str]:
        """Ottiene un segreto"""
        return self.secrets.get(name)
        
    def render_template(self, template: str, row_data: dict = None) -> str:
        """Render template con variabili e dati riga"""
        if not template or not isinstance(template, str):
            return template
            
        result = template
        
        # Sostituisci variabili globali {{vars.name}}
        for var_name, var_value in self.variables.items():
            placeholder = f"{{{{vars.{var_name}}}}}"
            result = result.replace(placeholder, str(var_value))
            
        # Sostituisci segreti {{secrets.name}}
        for secret_name, secret_value in self.secrets.items():
            placeholder = f"{{{{secrets.{secret_name}}}}}"
            result = result.replace(placeholder, secret_value)
            
        # Sostituisci dati riga {{row.column}}
        if row_data:
            for col_name, col_value in row_data.items():
                placeholder = f"{{{{row.{col_name}}}}}"
                result = result.replace(placeholder, str(col_value))
                
        return result
        
    def cleanup(self):
        """Pulizia risorse"""
        # Chiudi sessioni
        for session in self.session_pool.values():
            if hasattr(session, 'close'):
                session.close()
        
        # Rimuovi file temporanei
        for temp_file in self.temp_files:
            try:
                if os.path.exists(temp_file):
                    os.unlink(temp_file)
            except:
                pass
                
        # Pulisci cache
        self.cache.clear()
        self.variables.clear()
        # Non pulire i segreti per sicurezza - lascia che il garbage collector li gestisca