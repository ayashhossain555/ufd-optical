"""
Validation and Metrics Module

Provides accuracy assessment and validation metrics for flood detection.
"""

import numpy as np
from typing import Dict, Optional, Tuple
from loguru import logger


class FloodMetrics:
    """
    Calculate validation metrics for flood detection results.
    """
    
    @staticmethod
    def confusion_matrix(predicted: np.ndarray, 
                        ground_truth: np.ndarray) -> Tuple[int, int, int, int]:
        """
        Calculate confusion matrix elements.
        
        Args:
            predicted: Predicted flood mask (binary).
            ground_truth: Ground truth flood mask (binary).
            
        Returns:
            tuple: (TP, TN, FP, FN)
        """
        predicted = predicted.astype(bool)
        ground_truth = ground_truth.astype(bool)
        
        TP = np.sum(predicted & ground_truth)
        TN = np.sum(~predicted & ~ground_truth)
        FP = np.sum(predicted & ~ground_truth)
        FN = np.sum(~predicted & ground_truth)
        
        return TP, TN, FP, FN
    
    @staticmethod
    def calculate_metrics(TP: int, TN: int, FP: int, FN: int) -> Dict:
        """
        Calculate accuracy metrics from confusion matrix.
        
        Args:
            TP: True positives.
            TN: True negatives.
            FP: False positives.
            FN: False negatives.
            
        Returns:
            dict: Dictionary of metrics.
        """
        total = TP + TN + FP + FN
        
        # Avoid division by zero
        accuracy = (TP + TN) / total if total > 0 else 0
        precision = TP / (TP + FP) if (TP + FP) > 0 else 0
        recall = TP / (TP + FN) if (TP + FN) > 0 else 0
        f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        iou = TP / (TP + FP + FN) if (TP + FP + FN) > 0 else 0
        
        return {
            'accuracy': accuracy,
            'precision': precision,
            'recall': recall,
            'f1_score': f1,
            'iou': iou,
            'true_positives': TP,
            'true_negatives': TN,
            'false_positives': FP,
            'false_negatives': FN
        }
    
    @staticmethod
    def validate(predicted: np.ndarray, 
                ground_truth: np.ndarray) -> Dict:
        """
        Complete validation with all metrics.
        
        Args:
            predicted: Predicted flood mask.
            ground_truth: Ground truth mask.
            
        Returns:
            dict: Validation metrics.
        """
        TP, TN, FP, FN = FloodMetrics.confusion_matrix(predicted, ground_truth)
        metrics = FloodMetrics.calculate_metrics(TP, TN, FP, FN)
        
        logger.info("Validation Metrics:")
        logger.info(f"  - Accuracy: {metrics['accuracy']:.4f}")
        logger.info(f"  - Precision: {metrics['precision']:.4f}")
        logger.info(f"  - Recall: {metrics['recall']:.4f}")
        logger.info(f"  - F1-Score: {metrics['f1_score']:.4f}")
        logger.info(f"  - IoU: {metrics['iou']:.4f}")
        
        return metrics


if __name__ == "__main__":
    # Test metrics
    pred = np.array([[1, 1, 0], [1, 0, 0], [0, 0, 1]])
    truth = np.array([[1, 0, 0], [1, 1, 0], [0, 0, 1]])
    
    metrics = FloodMetrics.validate(pred, truth)
    print(f"Test metrics: {metrics}")
