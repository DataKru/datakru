import pandas as pd
import numpy as np
from typing import List, Dict, Any, Union
from datetime import datetime

class DataMapping:
    """
    Data mapping class that implements various data mapping operations
    based on the dataframeowrk implementation.
    """
    
    def __init__(self, df: pd.DataFrame):
        """
        Initialize with a pandas DataFrame
        """
        self.df = df
        self.results = {}
    
    def convert_to_type(self, source_columns: List[str], target_columns: List[str], 
                       target_data_types: List[str]) -> Dict[str, Any]:
        """
        Convert source columns to specified data types and store in target columns
        
        Args:
            source_columns: List of source column names
            target_columns: List of target column names (can be same as source)
            target_data_types: List of target data types
            
        Returns:
            Dictionary with mapping results
        """
        results = {}
        
        if len(source_columns) != len(target_columns) or len(source_columns) != len(target_data_types):
            return {"error": "Source columns, target columns, and data types must have the same length"}
        
        for i, (src_col, tgt_col, data_type) in enumerate(zip(source_columns, target_columns, target_data_types)):
            try:
                if src_col not in self.df.columns:
                    results[tgt_col] = {
                        "status": "error",
                        "message": f"Source column '{src_col}' not found"
                    }
                    continue
                
                # Convert data type
                if data_type.lower() == 'int' or data_type.lower() == 'integer':
                    self.df[tgt_col] = self.df[src_col].astype(int)
                elif data_type.lower() == 'float':
                    self.df[tgt_col] = self.df[src_col].astype(float)
                elif data_type.lower() == 'str' or data_type.lower() == 'string':
                    self.df[tgt_col] = self.df[src_col].astype(str)
                elif data_type.lower() == 'bool' or data_type.lower() == 'boolean':
                    self.df[tgt_col] = self.df[src_col].astype(bool)
                elif data_type.lower() == 'datetime':
                    self.df[tgt_col] = pd.to_datetime(self.df[src_col])
                else:
                    results[tgt_col] = {
                        "status": "error",
                        "message": f"Unsupported data type: {data_type}"
                    }
                    continue
                
                results[tgt_col] = {
                    "status": "success",
                    "message": f"Converted from '{src_col}' to '{tgt_col}' with type '{data_type}'"
                }
            except Exception as e:
                results[tgt_col] = {
                    "status": "error",
                    "message": f"Failed to convert: {str(e)}"
                }
        
        return results
    
    def simple_field_mapping(self, source_columns: List[str], target_columns: List[str]) -> Dict[str, Any]:
        """
        Map source columns to target columns (simple rename)
        
        Args:
            source_columns: List of source column names
            target_columns: List of target column names
            
        Returns:
            Dictionary with mapping results
        """
        results = {}
        
        if len(source_columns) != len(target_columns):
            return {"error": "Source columns and target columns must have the same length"}
        
        for src_col, tgt_col in zip(source_columns, target_columns):
            try:
                if src_col not in self.df.columns:
                    results[tgt_col] = {
                        "status": "error",
                        "message": f"Source column '{src_col}' not found"
                    }
                    continue
                
                # Copy source column to target column
                self.df[tgt_col] = self.df[src_col]
                
                results[tgt_col] = {
                    "status": "success",
                    "message": f"Mapped from '{src_col}' to '{tgt_col}'"
                }
            except Exception as e:
                results[tgt_col] = {
                    "status": "error",
                    "message": f"Failed to map: {str(e)}"
                }
        
        return results
    
    def concatenate_columns(self, source_columns_list: List[List[str]], 
                           target_columns: List[str], 
                           separators: List[str] = None) -> Dict[str, Any]:
        """
        Concatenate multiple source columns into target columns
        
        Args:
            source_columns_list: List of lists of source column names
            target_columns: List of target column names
            separators: List of separators to use (default: empty string)
            
        Returns:
            Dictionary with mapping results
        """
        results = {}
        
        if len(source_columns_list) != len(target_columns):
            return {"error": "Source columns list and target columns must have the same length"}
        
        if separators is None:
            separators = ["" for _ in range(len(target_columns))]
        elif len(separators) != len(target_columns):
            return {"error": "Separators and target columns must have the same length"}
        
        for i, (src_cols, tgt_col, sep) in enumerate(zip(source_columns_list, target_columns, separators)):
            try:
                # Check if all source columns exist
                missing_cols = [col for col in src_cols if col not in self.df.columns]
                if missing_cols:
                    results[tgt_col] = {
                        "status": "error",
                        "message": f"Source columns not found: {missing_cols}"
                    }
                    continue
                
                # Concatenate columns
                self.df[tgt_col] = self.df[src_cols[0]].astype(str)
                for col in src_cols[1:]:
                    self.df[tgt_col] = self.df[tgt_col] + sep + self.df[col].astype(str)
                
                results[tgt_col] = {
                    "status": "success",
                    "message": f"Concatenated {src_cols} into '{tgt_col}'"
                }
            except Exception as e:
                results[tgt_col] = {
                    "status": "error",
                    "message": f"Failed to concatenate: {str(e)}"
                }
        
        return results
    
    def code_value_mapping(self, source_columns: List[str], target_columns: List[str], 
                          mapping_dicts: List[Dict[str, str]]) -> Dict[str, Any]:
        """
        Map values from source columns to target columns using mapping dictionaries
        
        Args:
            source_columns: List of source column names
            target_columns: List of target column names
            mapping_dicts: List of mapping dictionaries
            
        Returns:
            Dictionary with mapping results
        """
        results = {}
        
        if len(source_columns) != len(target_columns) or len(source_columns) != len(mapping_dicts):
            return {"error": "Source columns, target columns, and mapping dicts must have the same length"}
        
        for src_col, tgt_col, mapping in zip(source_columns, target_columns, mapping_dicts):
            try:
                if src_col not in self.df.columns:
                    results[tgt_col] = {
                        "status": "error",
                        "message": f"Source column '{src_col}' not found"
                    }
                    continue
                
                # Apply mapping
                self.df[tgt_col] = self.df[src_col].map(mapping).fillna(self.df[src_col])
                
                results[tgt_col] = {
                    "status": "success",
                    "message": f"Mapped values from '{src_col}' to '{tgt_col}'"
                }
            except Exception as e:
                results[tgt_col] = {
                    "status": "error",
                    "message": f"Failed to map values: {str(e)}"
                }
        
        return results
    
    def get_mapped_dataframe(self) -> pd.DataFrame:
        """
        Get the mapped DataFrame
        
        Returns:
            Mapped pandas DataFrame
        """
        return self.df 