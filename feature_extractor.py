# feature_extractor.py
import numpy as np
from scipy import stats


def extract_gsr_features(window):
    """提取论文要求的7个时间域特征"""
    data = np.array(window)
    if len(data) == 0:
        return np.zeros(7).tolist()

    features = [
        np.mean(data),
        np.std(data),
        np.max(data),
        np.min(data),
        np.max(data) - np.min(data),
        float(stats.skew(data)),
        float(stats.kurtosis(data))
    ]
    return features