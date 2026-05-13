"""
Batch code completeness checker.

CRITICAL: This module maintains index alignment across batch operations.
"""

from typing import List, Dict
from concurrent.futures import ThreadPoolExecutor
import multiprocessing

from .code_checker import CodeChecker


class CodeCheckerBatch:
    """
    Batch version of code completeness checker.

    Thread-safe implementation using multiprocessing for CPU-bound tasks.
    """

    @staticmethod
    def check_completeness_batch(codes: List[str], max_workers: int = None) -> List[Dict]:
        """
        Check code completeness for a batch of codes in parallel.

        ALIGNMENT GUARANTEE: Output list has same length and order as input list.

        Args:
            codes: List of code strings to check
            max_workers: Number of parallel workers (default: CPU count)

        Returns:
            List of dicts, one per code, in same order:
            {
                'is_complete': bool,
                'issue_type': str or None,
                'issue_details': str or None
            }

        Example:
            codes = ["code1", "code2", "code3"]
            results = check_completeness_batch(codes)
            # results[0] corresponds to codes[0]
            # results[1] corresponds to codes[1]
            # results[2] corresponds to codes[2]
        """
        if not codes:
            return []

        if max_workers is None:
            max_workers = min(16, multiprocessing.cpu_count())

        # Use ThreadPoolExecutor for I/O-like operations
        # (though code checking is CPU-bound, it's lightweight enough)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # map() preserves order - critical for alignment!
            results = list(executor.map(
                CodeChecker.check_code_completeness,
                codes
            ))

        # Sanity check: ensure output length matches input length
        assert len(results) == len(codes), \
            f"ALIGNMENT ERROR: Expected {len(codes)} results, got {len(results)}"

        return results

    @staticmethod
    def check_completeness_batch_with_indices(
        codes: List[str],
        indices: List[int],
        max_workers: int = None
    ) -> List[Dict]:
        """
        Check completeness for a subset of codes identified by indices.

        This is useful when you want to check only certain codes from a larger batch.

        Args:
            codes: Full list of codes
            indices: List of indices to check (e.g., [0, 2, 5, 7])
            max_workers: Number of parallel workers

        Returns:
            List of dicts corresponding to the specified indices, in order.
            Length = len(indices)

        Example:
            codes = ["code0", "code1", "code2", "code3"]
            indices = [0, 2]  # Only check codes[0] and codes[2]
            results = check_completeness_batch_with_indices(codes, indices)
            # results[0] corresponds to codes[0]
            # results[1] corresponds to codes[2]
        """
        # Extract codes at specified indices
        selected_codes = [codes[i] for i in indices]

        # Check them
        results = CodeCheckerBatch.check_completeness_batch(
            selected_codes,
            max_workers=max_workers
        )

        # Sanity check
        assert len(results) == len(indices), \
            f"ALIGNMENT ERROR: Expected {len(indices)} results, got {len(results)}"

        return results

    @staticmethod
    def get_statistics(check_results: List[Dict]) -> Dict:
        """
        Get statistics from batch check results.

        Args:
            check_results: List of check results from check_completeness_batch

        Returns:
            Statistics dict with counts and percentages
        """
        total = len(check_results)
        if total == 0:
            return {
                'total': 0,
                'complete': 0,
                'incomplete': 0,
                'complete_rate': 0.0,
                'issue_types': {}
            }

        complete_count = sum(1 for r in check_results if r['is_complete'])
        incomplete_count = total - complete_count

        # Count issue types
        issue_types = {}
        for result in check_results:
            if not result['is_complete']:
                issue_type = result.get('issue_type', 'unknown')
                issue_types[issue_type] = issue_types.get(issue_type, 0) + 1

        return {
            'total': total,
            'complete': complete_count,
            'incomplete': incomplete_count,
            'complete_rate': complete_count / total,
            'issue_types': issue_types
        }
