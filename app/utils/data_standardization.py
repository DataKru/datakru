import pandas as pd
import numpy as np
from typing import List, Dict, Any, Union
from datetime import datetime
import re

class DataStandardizationChecker:
    """
    Data standardization class that implements various data standardization operations
    based on the dataframeowrk implementation.
    """
    
    def __init__(self, df: pd.DataFrame):
        """
        Initialize with a pandas DataFrame
        """
        self.df = df
        self.results = {}
    
    def convert_date_formats(self, column_names: List[str], new_format: str) -> Dict[str, Any]:
        """
        Convert date columns to a standardized format
        
        Args:
            column_names: List of column names to convert
            new_format: Target date format (e.g., '%Y-%m-%d')
            
        Returns:
            Dictionary with standardization results
        """
        results = {}
        common_formats = ['%Y-%m-%d', '%d-%m-%Y', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d', 
                         '%Y%m%d', '%d%m%Y', '%m%d%Y']
        
        for col in column_names:
            if col in self.df.columns:
                try:
                    # Try to infer the date format and convert
                    for fmt in common_formats:
                        try:
                            self.df[col] = pd.to_datetime(self.df[col], format=fmt)
                            break
                        except (ValueError, TypeError):
                            continue
                    
                    # Convert to the target format
                    self.df[col] = self.df[col].dt.strftime(new_format)
                    results[col] = {
                        "status": "success",
                        "message": f"Converted to format {new_format}"
                    }
                except Exception as e:
                    results[col] = {
                        "status": "error",
                        "message": f"Failed to convert: {str(e)}"
                    }
            else:
                results[col] = {
                    "status": "error",
                    "message": f"Column '{col}' not found in DataFrame"
                }
        
        return results
    
    def convert_case(self, column_names: List[str], case_type: str) -> Dict[str, Any]:
        """
        Convert text columns to specified case
        
        Args:
            column_names: List of column names to convert
            case_type: Target case type ('upper', 'lower', 'title')
            
        Returns:
            Dictionary with standardization results
        """
        results = {}
        
        for col in column_names:
            if col in self.df.columns:
                try:
                    if case_type.lower() == 'upper':
                        self.df[col] = self.df[col].astype(str).str.upper()
                    elif case_type.lower() == 'lower':
                        self.df[col] = self.df[col].astype(str).str.lower()
                    elif case_type.lower() == 'title':
                        self.df[col] = self.df[col].astype(str).str.title()
                    else:
                        results[col] = {
                            "status": "error",
                            "message": f"Unsupported case type: {case_type}"
                        }
                        continue
                    
                    results[col] = {
                        "status": "success",
                        "message": f"Converted to {case_type} case"
                    }
                except Exception as e:
                    results[col] = {
                        "status": "error",
                        "message": f"Failed to convert case: {str(e)}"
                    }
            else:
                results[col] = {
                    "status": "error",
                    "message": f"Column '{col}' not found in DataFrame"
                }
        
        return results
    
    def remove_special_characters(self, column_names: List[str]) -> Dict[str, Any]:
        """
        Remove special characters from text columns
        
        Args:
            column_names: List of column names to process
            
        Returns:
            Dictionary with standardization results
        """
        results = {}
        
        for col in column_names:
            if col in self.df.columns:
                try:
                    self.df[col] = self.df[col].astype(str).apply(
                        lambda x: re.sub(r'[^a-zA-Z0-9\s]', '', x)
                    )
                    results[col] = {
                        "status": "success",
                        "message": "Removed special characters"
                    }
                except Exception as e:
                    results[col] = {
                        "status": "error",
                        "message": f"Failed to remove special characters: {str(e)}"
                    }
            else:
                results[col] = {
                    "status": "error",
                    "message": f"Column '{col}' not found in DataFrame"
                }
        
        return results
    
    def trim_whitespace(self, column_names: List[str]) -> Dict[str, Any]:
        """
        Trim leading and trailing whitespace from text columns
        
        Args:
            column_names: List of column names to process
            
        Returns:
            Dictionary with standardization results
        """
        results = {}
        
        for col in column_names:
            if col in self.df.columns:
                try:
                    self.df[col] = self.df[col].astype(str).str.strip()
                    results[col] = {
                        "status": "success",
                        "message": "Trimmed whitespace"
                    }
                except Exception as e:
                    results[col] = {
                        "status": "error",
                        "message": f"Failed to trim whitespace: {str(e)}"
                    }
            else:
                results[col] = {
                    "status": "error",
                    "message": f"Column '{col}' not found in DataFrame"
                }
        
        return results
    
    def get_standardized_dataframe(self) -> pd.DataFrame:
        """
        Get the standardized DataFrame
        
        Returns:
            Standardized pandas DataFrame
        """
        return self.df 