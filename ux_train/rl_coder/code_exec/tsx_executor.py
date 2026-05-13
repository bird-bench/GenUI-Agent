"""
TypeScript code executor using ux-bench infrastructure.
"""

import os
import sys
import asyncio
from pathlib import Path
from typing import Dict, Optional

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


class TSXExecutor:
    """
    Executes TypeScript code using ux-bench's tsx_render infrastructure.

    Note: This is a synchronous wrapper around async tsx_render.
    For training, we'll execute code synchronously per sample.
    """

    def __init__(self,
                 ws_url: str = os.environ.get("UX_RENDER_WS_URL", "ws://localhost:8765"),
                 app_url: str = os.environ.get("UX_RENDER_APP_URL", "http://localhost:5173"),
                 timeout: int = 15,
                 output_dir: str = os.environ.get("UX_TRAIN_RENDER_OUTPUT_DIR", "/tmp/tsx_execution_results")):
        """
        Initialize executor.

        Args:
            ws_url: WebSocket server URL
            app_url: Frontend app URL
            timeout: Timeout in seconds per component
            output_dir: Directory for screenshots
        """
        self.ws_url = ws_url
        self.app_url = app_url
        self.timeout = timeout
        self.output_dir = output_dir
        self.has_tsx_render = HAS_TSX_RENDER

    def execute_code_sync(self, tsx_code: str, component_id: str = "reward_eval") -> Dict:
        """
        Execute TypeScript code synchronously.

        Args:
            tsx_code: TypeScript code to execute
            component_id: Unique identifier for this execution

        Returns:
            dict with:
                - status: 'valid' or 'invalid'
                - error: dict with error_type and error_message (if invalid)
                - aria_snapshot: str (if valid)
                - screenshot_path: str (if available)
        """
        if not self.has_tsx_render:
            return {
                'status': 'invalid',
                'error': {
                    'error_type': 'ExecutionDisabled',
                    'error_message': 'tsx_render is not available'
                },
                'aria_snapshot': None,
                'screenshot_path': None
            }

        # Run async execution in a new event loop
        try:
            # Create new event loop for this execution
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(
                    self._execute_async(tsx_code, component_id)
                )
                return result
            finally:
                loop.close()
        except Exception as e:
            return {
                'status': 'invalid',
                'error': {
                    'error_type': 'ExecutionError',
                    'error_message': str(e)
                },
                'aria_snapshot': None,
                'screenshot_path': None
            }

    async def _execute_async(self, tsx_code: str, component_id: str) -> Dict:
        """
        Internal async execution method.
        """
        renderer = TSXRenderer(
            ws_url=self.ws_url,
            app_url=self.app_url,
            timeout=self.timeout,
            max_parallel=1,
            output_dir=self.output_dir
        )

        async with renderer:
            try:
                render_result = await renderer.render_component(
                    tsx_code=tsx_code,
                    component_id=component_id,
                    data={'typescript': tsx_code}
                )

                # Classify result
                return self._classify_result(render_result)

            except Exception as e:
                return {
                    'status': 'invalid',
                    'error': {
                        'error_type': 'RenderError',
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
