import os
import yaml
from typing import Dict, Any, Optional

class ConfigLoader:
    """
    Utility class to load YAML configuration files
    """
    
    def __init__(self, config_dir: Optional[str] = None):
        """
        Initialize with a configuration directory
        
        Args:
            config_dir: Path to the configuration directory
        """
        # Default to a 'config' directory in the current directory
        self.config_dir = config_dir if config_dir is not None else os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'config')
        os.makedirs(self.config_dir, exist_ok=True)
    
    def load_config(self, filename: str) -> Dict[str, Any]:
        """
        Load a YAML configuration file
        
        Args:
            filename: Name of the configuration file
            
        Returns:
            Dictionary with configuration data
        """
        # Add .yaml extension if not provided
        if not filename.endswith('.yaml') and not filename.endswith('.yml'):
            filename += '.yaml'
        
        # Build full path
        file_path = os.path.join(self.config_dir, filename)
        
        try:
            with open(file_path, 'r') as f:
                config = yaml.safe_load(f)
            return config or {}
        except FileNotFoundError:
            # Return empty config if file doesn't exist
            return {}
        except Exception as e:
            raise ValueError(f"Error loading configuration file '{filename}': {str(e)}")
    
    def save_config(self, filename: str, config: Dict[str, Any]) -> None:
        """
        Save a configuration to a YAML file
        
        Args:
            filename: Name of the configuration file
            config: Configuration data to save
        """
        # Add .yaml extension if not provided
        if not filename.endswith('.yaml') and not filename.endswith('.yml'):
            filename += '.yaml'
        
        # Build full path
        file_path = os.path.join(self.config_dir, filename)
        
        try:
            with open(file_path, 'w') as f:
                yaml.dump(config, f, default_flow_style=False)
        except Exception as e:
            raise ValueError(f"Error saving configuration file '{filename}': {str(e)}")
    
    def create_default_configs(self) -> None:
        """
        Create default configuration files if they don't exist
        """
        # Create data quality config
        if not os.path.exists(os.path.join(self.config_dir, 'dataquality.yaml')):
            quality_config = {
                'dataquality': {
                    'checks': [
                        {
                            'check_name': 'completeness',
                            'columns': ['column1', 'column2'],
                            'expressions': [],
                            'values': [0.95]
                        },
                        {
                            'check_name': 'row_count',
                            'min_rows': 1,
                            'max_rows': None
                        }
                    ]
                }
            }
            self.save_config('dataquality.yaml', quality_config)
        
        # Create data standardization config
        if not os.path.exists(os.path.join(self.config_dir, 'standardization.yaml')):
            standardization_config = {
                'datastandardization': {
                    'checks': [
                        {
                            'check_name': 'date_conversion',
                            'columns': ['date_column'],
                            'format': '%Y-%m-%d'
                        },
                        {
                            'check_name': 'case_conversion',
                            'columns': ['text_column'],
                            'case_type': 'upper'
                        }
                    ]
                }
            }
            self.save_config('standardization.yaml', standardization_config)
        
        # Create data mapping config
        if not os.path.exists(os.path.join(self.config_dir, 'datamapping.yaml')):
            mapping_config = {
                'datamapping': {
                    'checks': [
                        {
                            'check_name': 'convert_to_datatype',
                            'source_columns': ['column1'],
                            'target_columns': ['column1_converted'],
                            'target_data_types': ['int']
                        },
                        {
                            'check_name': 'simple_field_mapping',
                            'source_columns': ['old_name'],
                            'target_columns': ['new_name']
                        }
                    ]
                }
            }
            self.save_config('datamapping.yaml', mapping_config)
        
        # Create data transformation config
        if not os.path.exists(os.path.join(self.config_dir, 'transform.yaml')):
            transform_config = {
                'datatransformation': {
                    'checks': [
                        {
                            'check_name': 'sum_column',
                            'columns': ['numeric_column1', 'numeric_column2']
                        },
                        {
                            'check_name': 'column_average',
                            'columns': ['numeric_column1', 'numeric_column2']
                        }
                    ]
                }
            }
            self.save_config('transform.yaml', transform_config)
        
        # Create master config
        if not os.path.exists(os.path.join(self.config_dir, 'master.yaml')):
            master_config = {
                'datapipeline': {
                    'version': '0.0.1',
                    'Catlog': 'Yes',
                    'pipelines': [
                        {
                            'pipelinetype': 'data_quality',
                            'pipelinename': 'Quality_Pipeline',
                            'checks': ['completeness', 'row_count']
                        },
                        {
                            'pipelinetype': 'data_standardization',
                            'pipelinename': 'Standardization_Pipeline',
                            'checks': ['date_conversion', 'case_conversion']
                        },
                        {
                            'pipelinetype': 'data_mapping',
                            'pipelinename': 'Mapping_Pipeline',
                            'checks': ['convert_to_datatype', 'simple_field_mapping']
                        },
                        {
                            'pipelinetype': 'data_transformation',
                            'pipelinename': 'Transformation_Pipeline',
                            'checks': ['sum_column', 'column_average']
                        }
                    ]
                }
            }
            self.save_config('master.yaml', master_config) 