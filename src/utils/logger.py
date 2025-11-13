"""
Logging Configuration Module

Sets up structured logging with Loguru.
"""

import sys
from pathlib import Path
from loguru import logger
from typing import Optional


def setup_logger(
    log_level: str = "INFO",
    log_to_file: bool = True,
    log_dir: str = "logs",
    log_format: Optional[str] = None,
    rotation: str = "10 MB",
    retention: str = "1 week"
):
    """
    Setup logger with console and file outputs.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        log_to_file: Whether to log to file.
        log_dir: Directory for log files.
        log_format: Custom log format string.
        rotation: Log file rotation size.
        retention: How long to keep old logs.
    """
    # Remove default logger
    logger.remove()
    
    # Default format
    if log_format is None:
        log_format = (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        )
    
    # Add console logger with colors
    logger.add(
        sys.stderr,
        format=log_format,
        level=log_level,
        colorize=True,
        backtrace=True,
        diagnose=True
    )
    
    # Add file logger
    if log_to_file:
        log_path = Path(log_dir)
        log_path.mkdir(exist_ok=True, parents=True)
        
        logger.add(
            log_path / "ufd_{time:YYYY-MM-DD}.log",
            format=log_format,
            level=log_level,
            rotation=rotation,
            retention=retention,
            compression="zip",
            backtrace=True,
            diagnose=True
        )
    
    logger.info(f"Logger initialized with level: {log_level}")


def get_logger():
    """
    Get the configured logger instance.
    
    Returns:
        logger: Loguru logger instance.
    """
    return logger


if __name__ == "__main__":
    # Test logger
    setup_logger(log_level="DEBUG")
    
    logger.debug("This is a debug message")
    logger.info("This is an info message")
    logger.warning("This is a warning message")
    logger.error("This is an error message")
    logger.success("This is a success message")
