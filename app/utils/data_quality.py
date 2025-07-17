import pandas as pd
import numpy as np
from typing import List, Dict, Any, Union, Optional

class DataQualityChecker:
    """
    Data quality checking class that implements various data quality checks and cleaning operations
    based on the dataframeowrk implementation.
    """
    
    def __init__(self, df: pd.DataFrame):
        """
        Initialize with a pandas DataFrame
        """
        self.df = df.copy()  # Make a copy to avoid modifying original
        self.results = {}
    
    def completeness_check(self, check_name: str, columns: List[str], 
                          expressions: List[str], thresholds: List[float]) -> Dict[str, Any]:
        """
        Check for completeness of data and optionally clean missing values
        
        Args:
            check_name: Name of the check
            columns: List of column names to check
            expressions: List of expressions to evaluate
            thresholds: List of threshold values
            
        Returns:
            Dictionary with check results and cleaning actions
        """
        results = {}
        
        # Check for missing values in each column
        for col in columns:
            if col in self.df.columns:
                missing_count_before = self.df[col].isna().sum()
                total_count = len(self.df)
                completeness_ratio_before = (total_count - missing_count_before) / total_count if total_count > 0 else 0
                
                # Check against threshold if provided
                threshold = thresholds[0] if thresholds else 0.95
                
                # If completeness is below threshold, attempt to clean
                actions_taken = []
                if completeness_ratio_before < threshold:
                    # Strategy 1: Forward fill for some data types
                    if pd.api.types.is_numeric_dtype(self.df[col]):
                        # For numeric columns, fill with median
                        median_val = self.df[col].median()
                        if not pd.isna(median_val):
                            filled_count = self.df[col].isna().sum()
                            self.df[col] = self.df[col].fillna(median_val)
                            actions_taken.append(f"Filled {filled_count} missing values with median ({median_val})")
                    
                    elif pd.api.types.is_string_dtype(self.df[col]) or self.df[col].dtype == 'object':
                        # For text columns, fill with mode or "Unknown"
                        mode_val = self.df[col].mode()
                        if len(mode_val) > 0 and not pd.isna(mode_val[0]):
                            filled_count = self.df[col].isna().sum()
                            self.df[col] = self.df[col].fillna(mode_val[0])
                            actions_taken.append(f"Filled {filled_count} missing values with mode ('{mode_val[0]}')")
                        else:
                            filled_count = self.df[col].isna().sum()
                            self.df[col] = self.df[col].fillna("Unknown")
                            actions_taken.append(f"Filled {filled_count} missing values with 'Unknown'")
                    
                    else:
                        # For other types, try forward fill
                        filled_count = self.df[col].isna().sum()
                        self.df[col] = self.df[col].fillna(method='ffill')
                        remaining_missing = self.df[col].isna().sum()
                        if remaining_missing > 0:
                            self.df[col] = self.df[col].fillna("Unknown")
                        actions_taken.append(f"Applied forward fill, then filled remaining {remaining_missing} with 'Unknown'")
                
                # Recalculate after cleaning
                missing_count_after = self.df[col].isna().sum()
                completeness_ratio_after = (total_count - missing_count_after) / total_count if total_count > 0 else 0
                passed = completeness_ratio_after >= threshold
                
                results[col] = {
                    "total_records": int(total_count),
                    "missing_values_before": int(missing_count_before),
                    "missing_values_after": int(missing_count_after),
                    "completeness_ratio_before": float(completeness_ratio_before),
                    "completeness_ratio_after": float(completeness_ratio_after),
                    "threshold": float(threshold),
                    "passed": bool(passed),
                    "actions_taken": actions_taken,
                    "cleaned": len(actions_taken) > 0
                }
            else:
                results[col] = {
                    "error": f"Column '{col}' not found in DataFrame",
                    "passed": False,
                    "cleaned": False
                }
        
        # Store results
        self.results[check_name] = results
        return results
    
    def row_count_check(self, check_input: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check if the row count meets the specified criteria and optionally sample data
        
        Args:
            check_input: Dictionary with check parameters
            
        Returns:
            Dictionary with check results
        """
        check_name = check_input.get("check_name", "row_count")
        min_rows = check_input.get("min_rows", 0)
        max_rows = check_input.get("max_rows")
        
        row_count_before = len(self.df)
        actions_taken = []
        
        # Check against max rows and sample if necessary
        if max_rows is not None and row_count_before > max_rows:
            # Sample the data to meet max_rows requirement
            self.df = self.df.sample(n=max_rows, random_state=42).reset_index(drop=True)
            actions_taken.append(f"Sampled {max_rows} rows from {row_count_before} total rows")
        
        row_count_after = len(self.df)
        
        # Check against min and max after processing
        min_check = row_count_after >= min_rows
        max_check = True if max_rows is None else row_count_after <= max_rows
        passed = min_check and max_check
        
        results = {
            "row_count_before": int(row_count_before),
            "row_count_after": int(row_count_after),
            "min_rows": int(min_rows) if min_rows is not None else None,
            "max_rows": int(max_rows) if max_rows is not None else None,
            "passed": bool(passed),
            "actions_taken": actions_taken,
            "cleaned": len(actions_taken) > 0
        }
        
        # Store results
        self.results[check_name] = results
        return results
    
    def uniqueness_check(self, check_name: str, columns: List[str]) -> Dict[str, Any]:
        """
        Check for uniqueness of values and optionally remove duplicates
        
        Args:
            check_name: Name of the check
            columns: List of column names to check
            
        Returns:
            Dictionary with check results
        """
        results = {}
        
        for col in columns:
            if col in self.df.columns:
                total_count_before = len(self.df)
                unique_count_before = self.df[col].nunique()
                duplicate_count_before = total_count_before - unique_count_before
                
                actions_taken = []
                
                # If there are duplicates, remove them
                if duplicate_count_before > 0:
                    # Remove duplicates based on this column, keeping first occurrence
                    self.df = self.df.drop_duplicates(subset=[col], keep='first').reset_index(drop=True)
                    actions_taken.append(f"Removed {duplicate_count_before} duplicate rows based on column '{col}'")
                
                # Recalculate after cleaning
                total_count_after = len(self.df)
                unique_count_after = self.df[col].nunique()
                duplicate_count_after = total_count_after - unique_count_after
                uniqueness_ratio_after = unique_count_after / total_count_after if total_count_after > 0 else 1
                
                results[col] = {
                    "total_records_before": int(total_count_before),
                    "total_records_after": int(total_count_after),
                    "unique_values_before": int(unique_count_before),
                    "unique_values_after": int(unique_count_after),
                    "duplicate_values_before": int(duplicate_count_before),
                    "duplicate_values_after": int(duplicate_count_after),
                    "uniqueness_ratio_after": float(uniqueness_ratio_after),
                    "actions_taken": actions_taken,
                    "cleaned": len(actions_taken) > 0
                }
            else:
                results[col] = {
                    "error": f"Column '{col}' not found in DataFrame",
                    "cleaned": False
                }
        
        # Store results
        self.results[check_name] = results
        return results
    
    def get_cleaned_dataframe(self) -> pd.DataFrame:
        """
        Get the cleaned DataFrame after quality checks
        
        Returns:
            Cleaned pandas DataFrame
        """
        return self.df
    
    def get_all_results(self) -> Dict[str, Any]:
        """
        Get all check results
        
        Returns:
            Dictionary with all check results
        """
        return self.results 