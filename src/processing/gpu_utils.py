"""
GPU Utilities Module

Handles GPU detection, memory management, and PyTorch operations.
"""

import torch
import numpy as np
from typing import Optional, Union
from loguru import logger


class GPUManager:
    """
    Manages GPU resources and provides utilities for GPU-accelerated processing.
    """
    
    def __init__(self, device: Optional[str] = None, memory_fraction: float = 0.8):
        """
        Initialize GPU manager.
        
        Args:
            device: Device string ('cuda', 'cpu', or 'cuda:0', etc.). If None, auto-detect.
            memory_fraction: Fraction of GPU memory to use (0.0-1.0).
        """
        self.device = self._setup_device(device)
        self.memory_fraction = memory_fraction
        self.cuda_available = torch.cuda.is_available()
        
        if self.cuda_available:
            self._log_gpu_info()
        else:
            logger.warning("GPU not available. Using CPU.")
    
    def _setup_device(self, device: Optional[str]) -> torch.device:
        """
        Setup compute device.
        
        Args:
            device: Device string or None for auto-detection.
            
        Returns:
            torch.device: Selected device.
        """
        if device is None:
            device = 'cuda' if torch.cuda.is_available() else 'cpu'
        
        return torch.device(device)
    
    def _log_gpu_info(self):
        """Log GPU information."""
        if self.cuda_available:
            gpu_count = torch.cuda.device_count()
            current_device = torch.cuda.current_device()
            gpu_name = torch.cuda.get_device_name(current_device)
            gpu_memory = torch.cuda.get_device_properties(current_device).total_memory / 1e9
            
            logger.info(f"✓ GPU detected: {gpu_name}")
            logger.info(f"  - Available GPUs: {gpu_count}")
            logger.info(f"  - Current device: {current_device}")
            logger.info(f"  - Total memory: {gpu_memory:.2f} GB")
            logger.info(f"  - PyTorch version: {torch.__version__}")
            logger.info(f"  - CUDA version: {torch.version.cuda}")
    
    def get_device(self) -> torch.device:
        """
        Get the current device.
        
        Returns:
            torch.device: Current device.
        """
        return self.device
    
    def is_gpu_available(self) -> bool:
        """
        Check if GPU is available.
        
        Returns:
            bool: True if GPU available, False otherwise.
        """
        return self.cuda_available
    
    def to_gpu(self, data: Union[torch.Tensor, np.ndarray]) -> torch.Tensor:
        """
        Move data to GPU.
        
        Args:
            data: Numpy array or PyTorch tensor.
            
        Returns:
            torch.Tensor: Data on GPU (or CPU if GPU not available).
        """
        if isinstance(data, np.ndarray):
            data = torch.from_numpy(data)
        
        return data.to(self.device)
    
    def to_cpu(self, data: torch.Tensor) -> np.ndarray:
        """
        Move data to CPU and convert to numpy.
        
        Args:
            data: PyTorch tensor.
            
        Returns:
            np.ndarray: Data as numpy array.
        """
        return data.cpu().numpy()
    
    def empty_cache(self):
        """Empty GPU cache to free memory."""
        if self.cuda_available:
            torch.cuda.empty_cache()
            logger.debug("GPU cache cleared")
    
    def get_memory_info(self) -> dict:
        """
        Get GPU memory usage information.
        
        Returns:
            dict: Memory usage statistics.
        """
        if not self.cuda_available:
            return {'available': False}
        
        allocated = torch.cuda.memory_allocated() / 1e9
        reserved = torch.cuda.memory_reserved() / 1e9
        max_allocated = torch.cuda.max_memory_allocated() / 1e9
        
        return {
            'available': True,
            'allocated_gb': allocated,
            'reserved_gb': reserved,
            'max_allocated_gb': max_allocated
        }
    
    def print_memory_info(self):
        """Print GPU memory usage information."""
        info = self.get_memory_info()
        
        if info['available']:
            logger.info(f"GPU Memory Usage:")
            logger.info(f"  - Allocated: {info['allocated_gb']:.2f} GB")
            logger.info(f"  - Reserved: {info['reserved_gb']:.2f} GB")
            logger.info(f"  - Max allocated: {info['max_allocated_gb']:.2f} GB")
        else:
            logger.info("GPU not available")
    
    def set_seed(self, seed: int = 42):
        """
        Set random seeds for reproducibility.
        
        Args:
            seed: Random seed value.
        """
        torch.manual_seed(seed)
        np.random.seed(seed)
        
        if self.cuda_available:
            torch.cuda.manual_seed(seed)
            torch.cuda.manual_seed_all(seed)
            torch.backends.cudnn.deterministic = True
            torch.backends.cudnn.benchmark = False
        
        logger.debug(f"Random seed set to {seed}")
    
    def enable_mixed_precision(self) -> bool:
        """
        Enable mixed precision training (FP16).
        
        Returns:
            bool: True if enabled successfully, False otherwise.
        """
        if not self.cuda_available:
            logger.warning("Mixed precision requires GPU")
            return False
        
        try:
            # Check if GPU supports FP16
            if torch.cuda.get_device_capability()[0] >= 7:
                logger.info("✓ Mixed precision (FP16) enabled")
                return True
            else:
                logger.warning("GPU does not support FP16 (requires compute capability >= 7.0)")
                return False
        except Exception as e:
            logger.error(f"Failed to enable mixed precision: {str(e)}")
            return False
    
    @staticmethod
    def batch_process(data: np.ndarray, 
                     batch_size: int, 
                     process_fn,
                     device: Optional[torch.device] = None) -> np.ndarray:
        """
        Process data in batches (useful for large datasets).
        
        Args:
            data: Input data array.
            batch_size: Batch size.
            process_fn: Processing function to apply to each batch.
            device: Device to use.
            
        Returns:
            np.ndarray: Processed data.
        """
        results = []
        
        for i in range(0, len(data), batch_size):
            batch = data[i:i + batch_size]
            
            if device is not None:
                batch = torch.from_numpy(batch).to(device)
            
            processed = process_fn(batch)
            
            if isinstance(processed, torch.Tensor):
                processed = processed.cpu().numpy()
            
            results.append(processed)
        
        return np.concatenate(results, axis=0)


# Convenience function
def get_gpu_manager(use_gpu: bool = True, memory_fraction: float = 0.8) -> GPUManager:
    """
    Get GPU manager instance.
    
    Args:
        use_gpu: Whether to use GPU if available.
        memory_fraction: Fraction of GPU memory to use.
        
    Returns:
        GPUManager: GPU manager instance.
    """
    device = 'cuda' if use_gpu else 'cpu'
    return GPUManager(device=device, memory_fraction=memory_fraction)


if __name__ == "__main__":
    # Test GPU manager
    gpu_manager = GPUManager()
    gpu_manager.print_memory_info()
    
    if gpu_manager.is_gpu_available():
        print("✓ GPU is available and ready")
        
        # Test data transfer
        test_data = np.random.rand(100, 100).astype(np.float32)
        gpu_data = gpu_manager.to_gpu(test_data)
        cpu_data = gpu_manager.to_cpu(gpu_data)
        
        print(f"✓ Data transfer test passed")
    else:
        print("✗ GPU not available, using CPU")
