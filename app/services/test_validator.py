"""
Test Validator Service

This module provides validators for various data quality test types.
Each validator takes a pandas DataFrame and test configuration, then returns validation results.
"""

import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, Any, List, Optional
import re


class TestValidator:
    """Base class for test validators"""
    
    @staticmethod
    def validate_schema(df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate table/file schema matches expected structure.
        
        Config structure:
        {
            "expected_schema": {
                "columns": ["col1", "col2", ...],
                "types": {"col1": "integer", "col2": "string", ...}
            },
            "tolerance": "strict" | "lenient"  # strict: no extra cols, lenient: allow extra
        }
        """
        errors = []
        warnings = []
        
        expected_schema = config.get("expected_schema", {})
        tolerance = config.get("tolerance", "strict")
        
        # Check columns
        expected_cols = set(expected_schema.get("columns", []))
        actual_cols = set(df.columns)
        
        missing_cols = expected_cols - actual_cols
        extra_cols = actual_cols - expected_cols
        
        if missing_cols:
            errors.append(f"Missing columns: {list(missing_cols)}")
        
        if extra_cols and tolerance == "strict":
            errors.append(f"Extra columns: {list(extra_cols)}")
        elif extra_cols:
            warnings.append(f"Extra columns found: {list(extra_cols)}")
        
        # Check types
        type_mapping = {
            "integer": ["int64", "int32", "Int64", "int"],
            "string": ["object", "string", "str"],
            "float": ["float64", "float32", "float"],
            "datetime": ["datetime64[ns]", "datetime64", "datetime"],
            "boolean": ["bool", "boolean"]
        }
        
        expected_types = expected_schema.get("types", {})
        for col, expected_type in expected_types.items():
            if col in df.columns:
                actual_type = str(df[col].dtype)
                valid_types = type_mapping.get(expected_type.lower(), [expected_type])
                
                # Check if actual type matches any valid type
                type_matched = any(
                    actual_type.startswith(t) or actual_type == t 
                    for t in valid_types
                )
                
                if not type_matched:
                    errors.append(
                        f"Column '{col}': expected type '{expected_type}', got '{actual_type}'"
                    )
        
        passed = len(errors) == 0
        
        return {
            "passed": passed,
            "errors": errors,
            "warnings": warnings,
            "expected_columns": list(expected_cols),
            "actual_columns": list(actual_cols),
            "missing_columns": list(missing_cols),
            "extra_columns": list(extra_cols)
        }
    
    @staticmethod
    def validate_freshness(df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check data freshness based on timestamp column.
        
        Config structure:
        {
            "timestamp_column": "created_at",
            "max_age_hours": 24
        }
        """
        timestamp_col = config.get("timestamp_column")
        max_age_hours = config.get("max_age_hours", 24)
        
        if not timestamp_col:
            return {
                "passed": False,
                "error": "timestamp_column not specified in config"
            }
        
        if timestamp_col not in df.columns:
            return {
                "passed": False,
                "error": f"Column '{timestamp_col}' not found in data"
            }
        
        try:
            # Convert to datetime if not already
            df[timestamp_col] = pd.to_datetime(df[timestamp_col], errors='coerce')
            latest_timestamp = df[timestamp_col].max()
            
            if pd.isna(latest_timestamp):
                return {
                    "passed": False,
                    "error": f"Column '{timestamp_col}' contains no valid timestamps"
                }
            
            # Calculate age
            if isinstance(latest_timestamp, pd.Timestamp):
                latest_dt = latest_timestamp.to_pydatetime()
            else:
                latest_dt = latest_timestamp
            
            now = datetime.utcnow()
            age_hours = (now - latest_dt).total_seconds() / 3600
            passed = age_hours <= max_age_hours
            
            return {
                "passed": passed,
                "latest_timestamp": latest_timestamp.isoformat() if hasattr(latest_timestamp, 'isoformat') else str(latest_timestamp),
                "age_hours": round(age_hours, 2),
                "max_age_hours": max_age_hours,
                "message": f"Data is {age_hours:.2f} hours old (max: {max_age_hours} hours)"
            }
        except Exception as e:
            return {
                "passed": False,
                "error": f"Error checking freshness: {str(e)}"
            }
    
    @staticmethod
    def validate_row_count(df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate row count matches expected value.
        
        Config structure (supports multiple formats):
        Format 1 (from UI):
        {
            "min_rows": 0,      # optional
            "max_rows": 1000    # optional
        }
        
        Format 2 (original):
        {
            "tolerance": "exact" | "min" | "max" | "range",
            "expected_count": 1000,  # for exact
            "min_count": 100,        # for min/range
            "max_count": 2000        # for max/range
        }
        """
        actual_count = len(df)
        
        # Handle UI format (min_rows/max_rows)
        if "min_rows" in config or "max_rows" in config:
            min_rows = config.get("min_rows")
            max_rows = config.get("max_rows")
            
            # Convert to range tolerance format
            if min_rows is not None and max_rows is not None:
                tolerance = "range"
                min_count = min_rows
                max_count = max_rows
            elif min_rows is not None:
                tolerance = "min"
                min_count = min_rows
                max_count = None
            elif max_rows is not None:
                tolerance = "max"
                min_count = None
                max_count = max_rows
            else:
                # Both None - pass anything
                return {
                    "passed": True,
                    "actual_count": actual_count,
                    "message": f"Row count: {actual_count}"
                }
        else:
            # Original format
            tolerance = config.get("tolerance", "exact")
            min_count = config.get("min_count")
            max_count = config.get("max_count")
        
        if tolerance == "exact":
            expected_count = config.get("expected_count")
            if expected_count is None:
                return {
                    "passed": False,
                    "error": "expected_count required for exact tolerance"
                }
            passed = actual_count == expected_count
            return {
                "passed": passed,
                "actual_count": actual_count,
                "expected_count": expected_count,
                "difference": actual_count - expected_count,
                "message": f"Expected {expected_count} rows, got {actual_count}"
            }
        
        elif tolerance == "min":
            if min_count is None:
                min_count = 0
            passed = actual_count >= min_count
            return {
                "passed": passed,
                "actual_count": actual_count,
                "min_count": min_count,
                "message": f"Expected at least {min_count} rows, got {actual_count}"
            }
        
        elif tolerance == "max":
            if max_count is None:
                return {
                    "passed": False,
                    "error": "max_count/max_rows required for max tolerance"
                }
            passed = actual_count <= max_count
            return {
                "passed": passed,
                "actual_count": actual_count,
                "max_count": max_count,
                "message": f"Expected at most {max_count} rows, got {actual_count}"
            }
        
        elif tolerance == "range":
            if min_count is None:
                min_count = 0
            if max_count is None:
                return {
                    "passed": False,
                    "error": "max_count/max_rows required for range tolerance"
                }
            passed = min_count <= actual_count <= max_count
            return {
                "passed": passed,
                "actual_count": actual_count,
                "min_count": min_count,
                "max_count": max_count,
                "message": f"Expected {min_count}-{max_count} rows, got {actual_count}"
            }
        
        else:
            return {
                "passed": False,
                "error": f"Unknown tolerance type: {tolerance}"
            }
    
    @staticmethod
    def validate_duplicates(df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check for duplicate rows or key columns.
        
        Config structure:
        {
            "columns": ["id", "email"],  # If empty, checks entire row
            "allow_duplicates": False,
            "max_duplicates": 0
        }
        """
        columns = config.get("columns", [])
        allow_duplicates = config.get("allow_duplicates", False)
        max_duplicates = config.get("max_duplicates", 0)
        
        if not columns:
            # Check entire row duplicates
            duplicates = df.duplicated()
        else:
            # Check duplicates in specified columns
            missing_cols = [col for col in columns if col not in df.columns]
            if missing_cols:
                return {
                    "passed": False,
                    "error": f"Columns not found: {missing_cols}"
                }
            duplicates = df.duplicated(subset=columns)
        
        duplicate_count = int(duplicates.sum())
        
        if allow_duplicates:
            passed = duplicate_count <= max_duplicates
        else:
            passed = duplicate_count == 0
        
        # Get sample duplicate rows (limit to 10)
        duplicate_rows = []
        if duplicate_count > 0:
            duplicate_df = df[duplicates].head(10)
            duplicate_rows = duplicate_df.to_dict('records')
        
        return {
            "passed": passed,
            "duplicate_count": duplicate_count,
            "max_allowed": max_duplicates if allow_duplicates else 0,
            "total_rows": len(df),
            "sample_duplicates": duplicate_rows
        }
    
    @staticmethod
    def validate_completeness(df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check for missing/null values in columns.
        
        Config structure:
        {
            "columns": ["col1", "col2"],  # If empty, checks all columns
            "threshold": 0.95,  # Minimum completeness ratio (0-1)
            "null_values": [None, "", "N/A", "NULL"]  # Values to treat as null
        }
        """
        columns = config.get("columns", df.columns.tolist())
        threshold = config.get("threshold", 0.95)
        null_values = config.get("null_values", [None, "", "N/A", "NULL"])
        
        results = {}
        overall_passed = True
        
        for col in columns:
            if col not in df.columns:
                results[col] = {
                    "passed": False,
                    "error": "Column not found"
                }
                overall_passed = False
                continue
            
            # Count nulls (including custom null values)
            null_count = df[col].isna().sum()
            for null_val in null_values:
                if null_val is not None:
                    null_count += (df[col] == null_val).sum()
            
            total_rows = len(df)
            completeness = 1 - (null_count / total_rows) if total_rows > 0 else 0
            passed = completeness >= threshold
            
            if not passed:
                overall_passed = False
            
            results[col] = {
                "passed": passed,
                "completeness": round(completeness, 4),
                "threshold": threshold,
                "null_count": int(null_count),
                "total_rows": total_rows
            }
        
        return {
            "passed": overall_passed,
            "columns": results
        }
    
    @staticmethod
    def validate_uniqueness(df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ensure column values are unique.
        
        Config structure:
        {
            "columns": ["id", "email"],
            "allow_nulls": True  # Whether null values are allowed
        }
        """
        columns = config.get("columns", [])
        allow_nulls = config.get("allow_nulls", True)
        
        if not columns:
            return {
                "passed": False,
                "error": "No columns specified for uniqueness check"
            }
        
        missing_cols = [col for col in columns if col not in df.columns]
        if missing_cols:
            return {
                "passed": False,
                "error": f"Columns not found: {missing_cols}"
            }
        
        results = {}
        overall_passed = True
        
        for col in columns:
            if allow_nulls:
                # Count non-null duplicates
                non_null_df = df[df[col].notna()]
                duplicates = non_null_df.duplicated(subset=[col])
            else:
                duplicates = df.duplicated(subset=[col])
            
            duplicate_count = int(duplicates.sum())
            passed = duplicate_count == 0
            
            if not passed:
                overall_passed = False
            
            unique_count = int(df[col].nunique())
            total_count = len(df)
            
            results[col] = {
                "passed": passed,
                "unique_count": unique_count,
                "total_count": total_count,
                "duplicate_count": duplicate_count
            }
        
        return {
            "passed": overall_passed,
            "columns": results
        }
    
    @staticmethod
    def validate_range(df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate values are within expected range.
        
        Config structure:
        {
            "column": "age",
            "min_value": 0,
            "max_value": 120,
            "inclusive": True  # Whether min/max are inclusive
        }
        """
        column = config.get("column")
        min_value = config.get("min_value")
        max_value = config.get("max_value")
        inclusive = config.get("inclusive", True)
        
        if not column:
            return {
                "passed": False,
                "error": "column not specified in config"
            }
        
        if column not in df.columns:
            return {
                "passed": False,
                "error": f"Column '{column}' not found"
            }
        
        if min_value is None and max_value is None:
            return {
                "passed": False,
                "error": "At least min_value or max_value must be specified"
            }
        
        try:
            series = pd.to_numeric(df[column], errors='coerce')
            invalid_count = int(series.isna().sum())
            
            # Check range
            if min_value is not None and max_value is not None:
                if inclusive:
                    out_of_range = (series < min_value) | (series > max_value)
                else:
                    out_of_range = (series <= min_value) | (series >= max_value)
            elif min_value is not None:
                if inclusive:
                    out_of_range = series < min_value
                else:
                    out_of_range = series <= min_value
            else:  # max_value is not None
                if inclusive:
                    out_of_range = series > max_value
                else:
                    out_of_range = series >= max_value
            
            out_of_range_count = int(out_of_range.sum())
            passed = out_of_range_count == 0
            
            # Get sample out-of-range values (limit to 10)
            out_of_range_values = []
            if out_of_range_count > 0:
                out_of_range_values = series[out_of_range].head(10).tolist()
            
            return {
                "passed": passed,
                "out_of_range_count": out_of_range_count,
                "invalid_count": invalid_count,
                "min_value": min_value,
                "max_value": max_value,
                "inclusive": inclusive,
                "sample_out_of_range": out_of_range_values
            }
        except Exception as e:
            return {
                "passed": False,
                "error": f"Error validating range: {str(e)}"
            }
    
    @staticmethod
    def validate_format(df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate data format (email, phone, URL, or custom regex).
        
        Config structure:
        {
            "column": "email",
            "format": "email" | "phone" | "url" | "regex",
            "pattern": "^[a-z]+$"  # Required if format is "regex"
        }
        """
        column = config.get("column")
        format_type = config.get("format", "email")
        pattern = config.get("pattern")
        
        if not column:
            return {
                "passed": False,
                "error": "column not specified in config"
            }
        
        if column not in df.columns:
            return {
                "passed": False,
                "error": f"Column '{column}' not found"
            }
        
        # Define format patterns
        patterns = {
            "email": r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',
            "phone": r'^\+?[\d\s\-\(\)]{10,}$',
            "url": r'^https?://[^\s/$.?#].[^\s]*$',
            "uuid": r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
            "date": r'^\d{4}-\d{2}-\d{2}$',
            "datetime": r'^\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}:\d{2}'
        }
        
        if format_type == "regex":
            if not pattern:
                return {
                    "passed": False,
                    "error": "pattern required when format is 'regex'"
                }
            regex_pattern = pattern
        elif format_type in patterns:
            regex_pattern = patterns[format_type]
        else:
            return {
                "passed": False,
                "error": f"Unknown format type: {format_type}. Supported: {list(patterns.keys())}, regex"
            }
        
        try:
            series = df[column].astype(str)
            # Use match for full string matching
            invalid = ~series.str.match(regex_pattern, na=False)
            invalid_count = int(invalid.sum())
            passed = invalid_count == 0
            
            # Get sample invalid values (limit to 10)
            invalid_values = []
            if invalid_count > 0:
                invalid_values = series[invalid].head(10).tolist()
            
            return {
                "passed": passed,
                "invalid_count": invalid_count,
                "total_count": len(df),
                "format_type": format_type,
                "pattern": regex_pattern if format_type == "regex" else None,
                "sample_invalid": invalid_values
            }
        except Exception as e:
            return {
                "passed": False,
                "error": f"Error validating format: {str(e)}"
            }
    
    @staticmethod
    def validate_custom(df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a custom validation function.
        
        Config structure:
        {
            "function": "lambda df: len(df) > 100",  # Python expression as string
            "description": "Custom validation description"
        }
        
        Note: This is a basic implementation. For production, consider using
        a safer evaluation method or predefined custom validators.
        """
        function_code = config.get("function")
        description = config.get("description", "Custom validation")
        
        if not function_code:
            return {
                "passed": False,
                "error": "function not specified in config"
            }
        
        try:
            # WARNING: Using eval is not secure for user-provided code
            # In production, use a sandboxed execution environment or predefined functions
            result = eval(function_code)
            
            if isinstance(result, bool):
                passed = result
                message = description
            elif isinstance(result, dict):
                passed = result.get("passed", False)
                message = result.get("message", description)
            else:
                passed = bool(result)
                message = description
            
            return {
                "passed": passed,
                "message": message,
                "description": description
            }
        except Exception as e:
            return {
                "passed": False,
                "error": f"Error executing custom validation: {str(e)}"
            }
    
    @staticmethod
    def validate(test_type: str, df: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main validation method that routes to the appropriate validator.
        
        Args:
            test_type: Type of test (schema, freshness, row_count, etc.)
            df: DataFrame to validate
            config: Test configuration dictionary
            
        Returns:
            Dictionary with validation results
        """
        validator_map = {
            "schema": TestValidator.validate_schema,
            "freshness": TestValidator.validate_freshness,
            "row_count": TestValidator.validate_row_count,
            "duplicates": TestValidator.validate_duplicates,
            "completeness": TestValidator.validate_completeness,
            "uniqueness": TestValidator.validate_uniqueness,
            "range": TestValidator.validate_range,
            "format": TestValidator.validate_format,
            "custom": TestValidator.validate_custom
        }
        
        validator_method = validator_map.get(test_type)
        
        if not validator_method:
            return {
                "passed": False,
                "error": f"Unknown test type: {test_type}. Supported types: {list(validator_map.keys())}"
            }
        
        try:
            return validator_method(df, config)
        except Exception as e:
            return {
                "passed": False,
                "error": f"Validation error: {str(e)}"
            }
