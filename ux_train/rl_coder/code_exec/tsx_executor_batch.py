"""
Batch TSX code executor with async parallelization.

CRITICAL: This module maintains strict index alignment across async operations.
Each code in the input list corresponds to exactly one result in the output list,
even when operations fail or execute concurrently.
"""

import os
import sys
import asyncio
import hashlib
from typing import List, Dict, Tuple
from pathlib import Path

# Add ux-bench to path
# Resolve ux_infer/src path from env or repo layout
def _resolve_ux_bench_path() -> str:
    explicit_path = os.environ.get("UX_INFER_SRC")
    if explicit_path and Path(explicit_path).exists():
        return str(Path(explicit_path).resolve())

    candidate = Path(__file__).resolve().parents[3] / "ux_infer" / "src"
    if candidate.exists():
        return str(candidate)

    print(f"Warning: ux_infer/src not found at default location ({candidate}). "
          f"Please set UX_INFER_SRC to the correct path.")

    return str(candidate)


ux_bench_path = _resolve_ux_bench_path()
if ux_bench_path not in sys.path:
    sys.path.insert(0, ux_bench_path)

try:
    from show_ui.tsx_render import TSXRenderer
    HAS_TSX_RENDER = True
except ImportError:
    HAS_TSX_RENDER = False
    print("Warning: tsx_render not available, execution will be disabled")


class TSXExecutorBatch:
    """
    Batch executor for TypeScript code using async parallelization.

    Maintains strict index alignment: results[i] always corresponds to codes[i].
    """

    def __init__(self,
                 ws_url: str = os.environ.get("UX_RENDER_WS_URL", "ws://localhost:8765"),
                 app_url: str = os.environ.get("UX_RENDER_APP_URL", "http://localhost:5173"),
                 timeout: int = 15,
                 max_parallel: int = 16,
                 output_dir: str = os.environ.get("UX_TRAIN_RENDER_OUTPUT_DIR", "/tmp/batch_tsx_execution")):
        """
        Initialize batch executor.

        Args:
            ws_url: WebSocket server URL
            app_url: Frontend app URL
            timeout: Timeout in seconds per component
            max_parallel: Maximum concurrent executions
            output_dir: Directory for screenshots
        """
        self.ws_url = ws_url
        self.app_url = app_url
        self.timeout = timeout
        self.max_parallel = max_parallel
        self.output_dir = output_dir
        self.has_tsx_render = HAS_TSX_RENDER

    async def execute_batch_async(
        self,
        tsx_codes: List[str],
        component_ids: List[str] = None,
        metadata_list: List[Dict] = None
    ) -> List[Dict]:
        """
        Execute multiple TSX codes concurrently (async).

        ALIGNMENT GUARANTEE: Output list has same length and order as input list.
        Even if some executions fail, all indices get a result.

        Args:
            tsx_codes: List of TSX code strings
            component_ids: Optional list of component IDs (for logging)
            metadata_list: Optional list of metadata dicts for meaningful screenshot naming

        Returns:
            List of execution results, one per code, in same order:
            {
                'status': 'valid' | 'invalid',
                'error': dict or None,
                'aria_snapshot': str or None,
                'screenshot_path': str or None
            }

        Example:
            codes = ["code1", "code2", "code3"]
            results = await execute_batch_async(codes)
            # results[0] corresponds to codes[0]
            # results[1] corresponds to codes[1]
            # results[2] corresponds to codes[2]
        """
        if not self.has_tsx_render:
            # Return disabled results for all codes
            return [
                {
                    'status': 'invalid',
                    'error': {
                        'error_type': 'ExecutionDisabled',
                        'error_message': 'tsx_render is not available'
                    },
                    'aria_snapshot': None,
                    'screenshot_path': None
                }
                for _ in tsx_codes
            ]

        if not tsx_codes:
            return []

        # Generate component IDs if not provided
        if component_ids is None:
            component_ids = [
                f"batch_{hashlib.md5(code.encode()).hexdigest()[:8]}"
                for code in tsx_codes
            ]

        # Generate metadata if not provided
        if metadata_list is None:
            metadata_list = [
                {
                    'domain': 'training',
                    'user_id': 'batch',
                    'sequence_id': str(i),
                    'action_id': component_ids[i]
                }
                for i in range(len(tsx_codes))
            ]

        # Sanity check: component_ids must match codes length
        assert len(component_ids) == len(tsx_codes), \
            f"ALIGNMENT ERROR: {len(tsx_codes)} codes but {len(component_ids)} component_ids"
        assert len(metadata_list) == len(tsx_codes), \
            f"ALIGNMENT ERROR: {len(tsx_codes)} codes but {len(metadata_list)} metadata items"

        # Initialize renderer
        renderer = TSXRenderer(
            ws_url=self.ws_url,
            app_url=self.app_url,
            timeout=self.timeout,
            max_parallel=self.max_parallel,
            output_dir=self.output_dir
        )

        results = []

        async with renderer:
            # Create tasks for all codes
            # CRITICAL: tasks list order must match codes list order
            tasks = []
            for i, (code, comp_id, metadata) in enumerate(zip(tsx_codes, component_ids, metadata_list)):
                task = self._execute_single_async(
                    renderer=renderer,
                    tsx_code=code,
                    component_id=comp_id,
                    metadata=metadata,
                    index=i  # Pass index for debugging
                )
                tasks.append(task)

            # Execute all tasks concurrently
            # gather() preserves order AND captures exceptions
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Convert exceptions to error results
            # CRITICAL: Process results in order to maintain alignment
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    # Exception occurred -> convert to error result
                    processed_results.append({
                        'status': 'invalid',
                        'error': {
                            'error_type': 'ExecutionException',
                            'error_message': str(result)
                        },
                        'aria_snapshot': None,
                        'screenshot_path': None
                    })
                elif isinstance(result, dict):
                    # Normal result
                    processed_results.append(result)
                else:
                    # Unexpected result type -> error
                    processed_results.append({
                        'status': 'invalid',
                        'error': {
                            'error_type': 'UnexpectedResultType',
                            'error_message': f'Expected dict, got {type(result)}'
                        },
                        'aria_snapshot': None,
                        'screenshot_path': None
                    })

        # Final sanity check: ensure alignment
        assert len(processed_results) == len(tsx_codes), \
            f"ALIGNMENT ERROR: Expected {len(tsx_codes)} results, got {len(processed_results)}"

        return processed_results

    async def _execute_single_async(
        self,
        renderer: 'TSXRenderer',
        tsx_code: str,
        component_id: str,
        metadata: Dict,
        index: int
    ) -> Dict:
        """
        Execute a single TSX code (internal async method).

        Args:
            renderer: Shared TSXRenderer instance
            tsx_code: TSX code to execute
            component_id: Component ID
            metadata: Metadata dict for screenshot naming
            index: Original index in batch (for debugging)

        Returns:
            Execution result dict
        """
        try:
            # Merge metadata with tsx_code and batch_index for screenshot naming
            data = {
                'typescript': tsx_code,
                'batch_index': index,
                **metadata  # domain, user_id, sequence_id, action_id
            }

            render_result = await renderer.render_component(
                tsx_code=tsx_code,
                component_id=component_id,
                data=data
            )

            # Classify result
            return self._classify_result(render_result)

        except Exception as e:
            # Convert exception to error result
            return {
                'status': 'invalid',
                'error': {
                    'error_type': 'RenderException',
                    'error_message': str(e)
                },
                'aria_snapshot': None,
                'screenshot_path': None
            }

    def _classify_result(self, render_result: Dict) -> Dict:
        """
        Classify render result into valid/invalid.

        Args:
            render_result: Result from tsx_render

        Returns:
            Classified result dict
        """
        # Check for errors
        if render_result.get('status') == 'error' or render_result.get('error'):
            error_message = render_result.get('error', 'Unknown error')
            error_type = self._extract_error_type(error_message)

            return {
                'status': 'invalid',
                'error': {
                    'error_type': error_type,
                    'error_message': str(error_message)
                },
                'aria_snapshot': None,
                'screenshot_path': render_result.get('screenshot_path')
            }

        # Check ARIA snapshot
        aria_snapshot = render_result.get('aria_snapshot', '')

        # Valid execution
        return {
            'status': 'valid',
            'error': None,
            'aria_snapshot': aria_snapshot if aria_snapshot else '',
            'screenshot_path': render_result.get('screenshot_path')
        }

    @staticmethod
    def _extract_error_type(error_message: any) -> str:
        """Extract error type from error message."""
        if not error_message:
            return 'UnknownError'

        error_str = str(error_message)

        # Check for common error types
        if 'SyntaxError' in error_str:
            return 'SyntaxError'
        elif 'TypeError' in error_str:
            return 'TypeError'
        elif 'ReferenceError' in error_str:
            return 'ReferenceError'
        elif 'RangeError' in error_str:
            return 'RangeError'
        elif 'timeout' in error_str.lower():
            return 'TimeoutError'
        elif 'connection' in error_str.lower():
            return 'ConnectionError'
        else:
            return 'RuntimeError'

    def execute_batch_sync(
        self,
        tsx_codes: List[str],
        component_ids: List[str] = None,
        metadata_list: List[Dict] = None
    ) -> List[Dict]:
        """
        Execute multiple TSX codes concurrently (sync wrapper).

        ALIGNMENT GUARANTEE: Output list has same length and order as input list.

        Args:
            tsx_codes: List of TSX code strings
            component_ids: Optional list of component IDs
            metadata_list: Optional list of metadata dicts for meaningful screenshot naming

        Returns:
            List of execution results, one per code, in same order
        """
        # Create new event loop for this batch
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            results = loop.run_until_complete(
                self.execute_batch_async(tsx_codes, component_ids, metadata_list)
            )
            return results
        finally:
            loop.close()

    def execute_batch_with_indices(
        self,
        all_codes: List[str],
        indices: List[int],
        component_ids: List[str] = None
    ) -> List[Dict]:
        """
        Execute only certain codes identified by indices.

        This is useful when you want to execute only a subset of codes.

        Args:
            all_codes: Full list of codes
            indices: List of indices to execute (e.g., [0, 2, 5, 7])
            component_ids: Optional component IDs for selected codes

        Returns:
            List of results corresponding to the specified indices, in order.
            Length = len(indices)

        Example:
            codes = ["code0", "code1", "code2", "code3"]
            indices = [0, 2]  # Only execute codes[0] and codes[2]
            results = execute_batch_with_indices(codes, indices)
            # results[0] corresponds to codes[0]
            # results[1] corresponds to codes[2]
        """
        # Extract codes at specified indices
        selected_codes = [all_codes[i] for i in indices]

        # Execute them
        results = self.execute_batch_sync(selected_codes, component_ids)

        # Sanity check
        assert len(results) == len(indices), \
            f"ALIGNMENT ERROR: Expected {len(indices)} results, got {len(results)}"

        return results

    @staticmethod
    def get_statistics(exec_results: List[Dict]) -> Dict:
        """
        Get statistics from batch execution results.

        Args:
            exec_results: List of execution results from execute_batch

        Returns:
            Statistics dict with counts and percentages
        """
        total = len(exec_results)
        if total == 0:
            return {
                'total': 0,
                'valid': 0,
                'invalid': 0,
                'valid_rate': 0.0,
                'error_types': {}
            }

        valid_count = sum(1 for r in exec_results if r['status'] == 'valid')
        invalid_count = total - valid_count

        # Count error types
        error_types = {}
        for result in exec_results:
            if result['status'] == 'invalid' and result.get('error'):
                error_type = result['error'].get('error_type', 'Unknown')
                error_types[error_type] = error_types.get(error_type, 0) + 1

        return {
            'total': total,
            'valid': valid_count,
            'invalid': invalid_count,
            'valid_rate': valid_count / total,
            'error_types': error_types
        }
