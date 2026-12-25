"""预算裁剪的私有长度搜索。"""

from collections.abc import Callable


def _max_fitting_length(upper: int, fits: Callable[[int], bool]) -> int:
    """二分查找预算内的最大前缀长度；调用方保证 fits 单调且空前缀可用。"""
    low, high = 0, upper
    while low < high:
        middle = (low + high + 1) // 2
        if fits(middle):
            low = middle
        else:
            high = middle - 1
    return low
