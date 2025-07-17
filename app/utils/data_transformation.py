import pandas as pd
import numpy as np
from typing import List, Dict, Any, Union
import re

class DataTransformation:
    """
    Data transformation class that implements various data transformation operations
    based on the dataframeowrk implementation.
    """
    
    def __init__(self, df: pd.DataFrame):
        """
        Initialize with a pandas DataFrame
        """
        self.df = df.copy()  # Make a copy to avoid modifying original
        self.results = {}
    
    def sum_column(self, columns: List[str]) -> Dict[str, Any]:
        """
        Create a new column with the sum of specified columns for each row
        
        Args:
            columns: List of column names to sum
            
        Returns:
            Dictionary with transformation results
        """
        results = {}
        
        try:
            # Check if all columns exist
            missing_cols = [col for col in columns if col not in self.df.columns]
            if missing_cols:
                return {"error": f"Columns not found: {missing_cols}"}
            
            # Check if columns are numeric
            numeric_cols = []
            for col in columns:
                if pd.api.types.is_numeric_dtype(self.df[col]):
                    numeric_cols.append(col)
                else:
                    try:
                        self.df[col] = pd.to_numeric(self.df[col], errors='coerce')
                        numeric_cols.append(col)
                    except:
                        pass
            
            if not numeric_cols:
                return {"error": "No numeric columns found for sum calculation"}
            
            # Create new column with row-wise sum
            new_column_name = f"sum_of_{'_'.join(numeric_cols)}"
            self.df[new_column_name] = self.df[numeric_cols].sum(axis=1)
            
            results = {
                "status": "success",
                "message": f"Created new column '{new_column_name}' with sum of {numeric_cols}",
                "new_column": new_column_name,
                "source_columns": numeric_cols,
                "rows_processed": len(self.df)
            }
            
            # Store results
            self.results["sum_column"] = results
        except Exception as e:
            results = {"error": str(e)}
        
        return results
    
    def column_min(self, columns: List[str]) -> Dict[str, Any]:
        """
        Create a new column with the minimum value across specified columns for each row
        
        Args:
            columns: List of column names to process
            
        Returns:
            Dictionary with transformation results
        """
        results = {}
        
        try:
            # Check if all columns exist
            missing_cols = [col for col in columns if col not in self.df.columns]
            if missing_cols:
                return {"error": f"Columns not found: {missing_cols}"}
            
            # Check if columns are numeric
            numeric_cols = []
            for col in columns:
                if pd.api.types.is_numeric_dtype(self.df[col]):
                    numeric_cols.append(col)
                else:
                    try:
                        self.df[col] = pd.to_numeric(self.df[col], errors='coerce')
                        numeric_cols.append(col)
                    except:
                        pass
            
            if not numeric_cols:
                return {"error": "No numeric columns found for min calculation"}
            
            # Create new column with row-wise minimum
            new_column_name = f"min_of_{'_'.join(numeric_cols)}"
            self.df[new_column_name] = self.df[numeric_cols].min(axis=1)
            
            results = {
                "status": "success",
                "message": f"Created new column '{new_column_name}' with minimum of {numeric_cols}",
                "new_column": new_column_name,
                "source_columns": numeric_cols,
                "rows_processed": len(self.df)
            }
            
            # Store results
            self.results["column_min"] = results
        except Exception as e:
            results = {"error": str(e)}
        
        return results
    
    def column_max(self, columns: List[str]) -> Dict[str, Any]:
        """
        Create a new column with the maximum value across specified columns for each row
        
        Args:
            columns: List of column names to process
            
        Returns:
            Dictionary with transformation results
        """
        results = {}
        
        try:
            # Check if all columns exist
            missing_cols = [col for col in columns if col not in self.df.columns]
            if missing_cols:
                return {"error": f"Columns not found: {missing_cols}"}
            
            # Check if columns are numeric
            numeric_cols = []
            for col in columns:
                if pd.api.types.is_numeric_dtype(self.df[col]):
                    numeric_cols.append(col)
                else:
                    try:
                        self.df[col] = pd.to_numeric(self.df[col], errors='coerce')
                        numeric_cols.append(col)
                    except:
                        pass
            
            if not numeric_cols:
                return {"error": "No numeric columns found for max calculation"}
            
            # Create new column with row-wise maximum
            new_column_name = f"max_of_{'_'.join(numeric_cols)}"
            self.df[new_column_name] = self.df[numeric_cols].max(axis=1)
            
            results = {
                "status": "success",
                "message": f"Created new column '{new_column_name}' with maximum of {numeric_cols}",
                "new_column": new_column_name,
                "source_columns": numeric_cols,
                "rows_processed": len(self.df)
            }
            
            # Store results
            self.results["column_max"] = results
        except Exception as e:
            results = {"error": str(e)}
        
        return results
    
    def column_stddev(self, columns: List[str]) -> Dict[str, Any]:
        """
        Create a new column with the standard deviation across specified columns for each row
        
        Args:
            columns: List of column names to process
            
        Returns:
            Dictionary with transformation results
        """
        results = {}
        
        try:
            # Check if all columns exist
            missing_cols = [col for col in columns if col not in self.df.columns]
            if missing_cols:
                return {"error": f"Columns not found: {missing_cols}"}
            
            # Check if columns are numeric
            numeric_cols = []
            for col in columns:
                if pd.api.types.is_numeric_dtype(self.df[col]):
                    numeric_cols.append(col)
                else:
                    try:
                        self.df[col] = pd.to_numeric(self.df[col], errors='coerce')
                        numeric_cols.append(col)
                    except:
                        pass
            
            if not numeric_cols:
                return {"error": "No numeric columns found for standard deviation calculation"}
            
            # Create new column with row-wise standard deviation
            new_column_name = f"stddev_of_{'_'.join(numeric_cols)}"
            self.df[new_column_name] = self.df[numeric_cols].std(axis=1)
            
            results = {
                "status": "success",
                "message": f"Created new column '{new_column_name}' with standard deviation of {numeric_cols}",
                "new_column": new_column_name,
                "source_columns": numeric_cols,
                "rows_processed": len(self.df)
            }
            
            # Store results
            self.results["column_stddev"] = results
        except Exception as e:
            results = {"error": str(e)}
        
        return results
    
    def column_average(self, columns: List[str]) -> Dict[str, Any]:
        """
        Create a new column with the average (mean) across specified columns for each row
        
        Args:
            columns: List of column names to process
            
        Returns:
            Dictionary with transformation results
        """
        results = {}
        
        try:
            # Check if all columns exist
            missing_cols = [col for col in columns if col not in self.df.columns]
            if missing_cols:
                return {"error": f"Columns not found: {missing_cols}"}
            
            # Check if columns are numeric
            numeric_cols = []
            for col in columns:
                if pd.api.types.is_numeric_dtype(self.df[col]):
                    numeric_cols.append(col)
                else:
                    try:
                        self.df[col] = pd.to_numeric(self.df[col], errors='coerce')
                        numeric_cols.append(col)
                    except:
                        pass
            
            if not numeric_cols:
                return {"error": "No numeric columns found for average calculation"}
            
            # Create new column with row-wise average
            new_column_name = f"avg_of_{'_'.join(numeric_cols)}"
            self.df[new_column_name] = self.df[numeric_cols].mean(axis=1)
            
            results = {
                "status": "success",
                "message": f"Created new column '{new_column_name}' with average of {numeric_cols}",
                "new_column": new_column_name,
                "source_columns": numeric_cols,
                "rows_processed": len(self.df)
            }
            
            # Store results
            self.results["column_average"] = results
        except Exception as e:
            results = {"error": str(e)}
        
        return results
    
    def expression_column(self, expression: str, new_column: str) -> Dict[str, Any]:
        """
        Create a new column based on an expression
        
        Args:
            expression: Expression to evaluate (using column names)
            new_column: Name of the new column to create
            
        Returns:
            Dictionary with transformation results
        """
        results = {}
        
        try:
            # Extract column names from expression
            column_pattern = r'[a-zA-Z_][a-zA-Z0-9_]*'
            potential_columns = re.findall(column_pattern, expression)
            
            # Check if all columns exist
            missing_cols = [col for col in potential_columns if col not in self.df.columns 
                           and col not in ['np', 'pd', 'sin', 'cos', 'tan', 'exp', 'log', 'abs', 'round']]
            if missing_cols:
                return {"error": f"Columns not found: {missing_cols}"}
            
            # Create a safe expression by replacing column names with df references
            safe_expr = expression
            for col in self.df.columns:
                if col in expression:
                    # Use word boundaries to avoid partial matches
                    safe_expr = re.sub(r'\b' + re.escape(col) + r'\b', f"self.df['{col}']", safe_expr)
            
            # Add common math functions to the namespace
            namespace = {
                'self': self,
                'np': np,
                'pd': pd,
                'abs': abs,
                'round': round,
                'min': min,
                'max': max,
                'sum': sum
            }
            
            # Evaluate the expression
            self.df[new_column] = eval(safe_expr, namespace)
            
            results = {
                "status": "success",
                "message": f"Created new column '{new_column}' using expression: {expression}",
                "new_column": new_column,
                "expression": expression,
                "rows_processed": len(self.df)
            }
            
            # Store results
            self.results["expression_column"] = results
        except Exception as e:
            results = {"error": str(e)}
        
        return results
    
    def get_transformed_dataframe(self) -> pd.DataFrame:
        """
        Get the transformed DataFrame
        
        Returns:
            Transformed pandas DataFrame
        """
        return self.df 