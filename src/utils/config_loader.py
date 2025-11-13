"""
Configuration Loader Module

Handles loading and validation of YAML configuration files.
"""

import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from loguru import logger


class ConfigLoader:
    """
    Load and manage configuration from YAML files.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize configuration loader.
        
        Args:
            config_path: Path to config file. If None, uses default.
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / 'config' / 'config.yaml'
        
        self.config_path = Path(config_path)
        self.config = self.load_config()
        logger.info(f"Configuration loaded from: {self.config_path}")
    
    def load_config(self) -> Dict[str, Any]:
        """
        Load configuration from YAML file.
        
        Returns:
            dict: Configuration dictionary.
        """
        try:
            with open(self.config_path, 'r') as f:
                config = yaml.safe_load(f)
            return config
        except FileNotFoundError:
            logger.error(f"Config file not found: {self.config_path}")
            raise
        except yaml.YAMLError as e:
            logger.error(f"Error parsing YAML: {str(e)}")
            raise
    
    def get(self, key_path: str, default: Any = None) -> Any:
        """
        Get configuration value using dot notation.
        
        Args:
            key_path: Dot-separated path to config value (e.g., 'roi.coordinates').
            default: Default value if key not found.
            
        Returns:
            Configuration value or default.
        """
        keys = key_path.split('.')
        value = self.config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        
        return value
    
    def set(self, key_path: str, value: Any):
        """
        Set configuration value using dot notation.
        
        Args:
            key_path: Dot-separated path to config value.
            value: Value to set.
        """
        keys = key_path.split('.')
        config = self.config
        
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        
        config[keys[-1]] = value
    
    def save_config(self, output_path: Optional[str] = None):
        """
        Save configuration to YAML file.
        
        Args:
            output_path: Output path. If None, overwrites original.
        """
        output_path = output_path or self.config_path
        
        try:
            with open(output_path, 'w') as f:
                yaml.dump(self.config, f, default_flow_style=False, sort_keys=False)
            logger.info(f"Configuration saved to: {output_path}")
        except Exception as e:
            logger.error(f"Failed to save config: {str(e)}")
            raise
    
    def validate_config(self) -> bool:
        """
        Validate configuration for required fields.
        
        Returns:
            bool: True if valid, False otherwise.
        """
        required_fields = [
            'roi.coordinates',
            'dates.start_date',
            'dates.end_date',
            'gee.satellite'
        ]
        
        for field in required_fields:
            if self.get(field) is None:
                logger.error(f"Required configuration field missing: {field}")
                return False
        
        logger.info("✓ Configuration validated successfully")
        return True
    
    def __repr__(self) -> str:
        """String representation of config."""
        return f"ConfigLoader(config_path='{self.config_path}')"


# Convenience function
def load_config(config_path: Optional[str] = None) -> ConfigLoader:
    """
    Quick load configuration.
    
    Args:
        config_path: Path to config file.
        
    Returns:
        ConfigLoader: Configuration loader instance.
    """
    return ConfigLoader(config_path)


if __name__ == "__main__":
    # Test config loader
    config = ConfigLoader()
    print(f"ROI coordinates: {config.get('roi.coordinates')}")
    print(f"Start date: {config.get('dates.start_date')}")
    print(f"Satellite: {config.get('gee.satellite')}")
    print(f"Validation: {config.validate_config()}")
