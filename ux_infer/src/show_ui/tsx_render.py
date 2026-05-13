#!/usr/bin/env python3
"""
TypeScript Component Renderer
-----------------------------
Processes JSONL data containing TypeScript React components, renders them using
the existing WebSocket infrastructure, and captures screenshots.

Based on the playwright_runner.py architecture but adapted for batch processing
of TypeScript components from JSONL data.
"""

import asyncio
import json
import uuid
import argparse
import shutil
import sys
import time
import signal
import atexit
import os
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from contextlib import asynccontextmanager

import aiofiles
import websockets
from playwright.async_api import async_playwright, Page, Browser

# Configuration
DEFAULT_WS_URL = "ws://localhost:8765"
DEFAULT_APP_URL = "http://localhost:5173"
DEFAULT_TIMEOUT = 15
DEFAULT_MAX_PARALLEL = 16


class ProgressTracker:
    """tqdm-like progress tracker for async operations"""

    def __init__(self, total: int, description: str = "Processing", width: int = 50):
        self.total = total
        self.description = description
        self.width = width
        self.completed = 0
        self.failed = 0
        self.start_time = time.time()
        self.last_update = 0
        self.update_interval = 0.1  # Update every 100ms

    def format_time(self, seconds: float) -> str:
        """Format time duration in human readable format"""
        if seconds < 60:
            return f"{seconds:.1f}s"
        elif seconds < 3600:
            minutes = int(seconds // 60)
            secs = int(seconds % 60)
            return f"{minutes}m{secs:02d}s"
        else:
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            return f"{hours}h{minutes:02d}m"

    def format_rate(self, rate: float) -> str:
        """Format processing rate"""
        if rate >= 1:
            return f"{rate:.1f}/s"
        else:
            return f"{1/rate:.1f}s/it"

    def update(self, success: bool = True, force: bool = False):
        """Update progress and optionally display"""
        if success:
            self.completed += 1
        else:
            self.failed += 1

        current_time = time.time()

        # Only update display if enough time has passed or forced
        if force or (current_time - self.last_update) >= self.update_interval:
            self.display()
            self.last_update = current_time

    def display(self):
        """Display current progress bar"""
        current_time = time.time()
        elapsed = current_time - self.start_time
        processed = self.completed + self.failed

        # Calculate percentage
        if self.total > 0:
            percentage = (processed / self.total) * 100
        else:
            percentage = 0

        # Create progress bar
        filled_width = (
            int((processed / self.total) * self.width) if self.total > 0 else 0
        )
        bar = "█" * filled_width + "░" * (self.width - filled_width)

        # Calculate rate and ETA
        if elapsed > 0 and processed > 0:
            rate = processed / elapsed
            eta_seconds = (self.total - processed) / rate if rate > 0 else 0
            rate_str = self.format_rate(rate)
            eta_str = self.format_time(eta_seconds)
        else:
            rate_str = "0/s"
            eta_str = "N/A"

        # Status counts
        status = f"✓{self.completed}"
        if self.failed > 0:
            status += f" ✗{self.failed}"

        # Print progress line
        print(
            f"\r{self.description}: {percentage:6.1f}%|{bar}| {processed}/{self.total} [{self.format_time(elapsed)}<{eta_str}, {rate_str}] {status}",
            end="",
            flush=True,
        )

    def close(self):
        """Final progress update"""
        self.display()
        print()  # New line after progress bar


async def get_completed_indices(result_path: Path) -> set:
    """
    Get the list of indices that have already been processed successfully by checking processing_status.
    """
    completed_indices = set()
    if result_path.exists():
        try:
            async with aiofiles.open(result_path, "r", encoding="utf-8") as f:
                content = await f.read()
                for line_num, line in enumerate(content.split("\n")):
                    if line.strip():
                        try:
                            data = json.loads(line)
                            # Only consider it completed if it has successful processing status
                            if data.get("processing_status") == "success":
                                completed_indices.add(line_num)
                        except json.JSONDecodeError:
                            print(
                                f"Warning: Skipping malformed line {line_num + 1} in existing output file"
                            )
                            continue
        except Exception as e:
            print(f"Warning: Could not read existing output file: {e}")
    return completed_indices


class TSXRenderer:
    """Main renderer class for processing TypeScript components"""

    def __init__(
        self,
        ws_url: str = DEFAULT_WS_URL,
        app_url: str = DEFAULT_APP_URL,
        timeout: int = DEFAULT_TIMEOUT,
        max_parallel: int = DEFAULT_MAX_PARALLEL,
        headless: bool = True,
        output_dir: Path = Path("screenshots"),
        verbose: bool = False,
    ):
        self.ws_url = ws_url
        self.app_url = app_url
        self.timeout = timeout
        self.max_parallel = max_parallel
        self.headless = headless
        self.output_dir = Path(output_dir)
        self.verbose = verbose
        self.browser: Optional[Browser] = None
        self.semaphore: Optional[asyncio.Semaphore] = None

        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def __aenter__(self):
        """Async context manager entry"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=self.headless)
        self.semaphore = asyncio.Semaphore(self.max_parallel)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()

    def get_screenshot_path(
        self, data: dict, stage: str, element_suffix: str = ""
    ) -> Tuple[Path, str]:
        """Generate meaningful screenshot file path using data fields"""
        # Extract metadata from data for meaningful naming
        domain = data.get("domain", "unknown")
        user_id = data.get("user_id", "unknown")
        sequence_id = data.get("sequence_id", "unknown")
        action_id = data.get("action_id", "unknown")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[
            :-3
        ]  # milliseconds precision

        # Create meaningful filename
        if element_suffix:
            filename = f"{domain}_{user_id}_{sequence_id}_{action_id}_{timestamp}_{stage}_{element_suffix}.png"
        else:
            filename = (
                f"{domain}_{user_id}_{sequence_id}_{action_id}_{timestamp}_{stage}.png"
            )

        full_path = self.output_dir / filename

        # Return both full path and relative path for saving in data
        relative_path = str(Path("screenshots") / filename)

        return full_path, relative_path

    async def save_debug_json(self, data: dict, filename: str) -> None:
        """Save debug JSON data"""
        if self.verbose:
            debug_path = self.output_dir / filename
            async with aiofiles.open(debug_path, "w") as fp:
                await fp.write(json.dumps(data, indent=2))

    async def render_component(
        self, tsx_code: str, component_id: str, data: dict
    ) -> Dict[str, Any]:
        """Render a single TypeScript component and capture screenshots"""
        if not self.browser or not self.semaphore:
            raise RuntimeError("Renderer not properly initialized")

        async with self.semaphore:
            guid = str(uuid.uuid4())
            result = {
                "component_id": component_id,
                "guid": guid,
                "status": "success",
                "screenshot_path": None,  # Only store the single screenshot path
                "error": None,
                "timestamp": datetime.now().isoformat(),
            }

            context = None
            try:
                # Create browser context and page
                context = await self.browser.new_context()
                page: Page = await context.new_page()

                # Setup console listeners for WebSocket connection
                ws_connected_event = asyncio.Event()
                component_loaded_event = asyncio.Event()

                def console_listener(msg):
                    if self.verbose:
                        print(f"Console [{guid[:8]}]: {msg.type} - {msg.text}")

                    if msg.type == "log":
                        if msg.text == "WebSocket connected successfully":
                            ws_connected_event.set()
                        elif msg.text == "loaded":
                            component_loaded_event.set()

                page.on("console", console_listener)

                # Navigate to app with GUID
                navigate_url = f"{self.app_url}?guid={guid}"
                await page.goto(navigate_url)

                # Wait for WebSocket connection
                await asyncio.wait_for(ws_connected_event.wait(), timeout=self.timeout)

                # Send WebSocket message with TypeScript component
                async with websockets.connect(f"{self.ws_url}/client/sender") as ws:
                    msg = {
                        "type": "runReactComponent",
                        "appCode": tsx_code,
                        "targetGuid": guid,
                    }
                    await ws.send(json.dumps(msg))
                    await self.save_debug_json(msg, f"ws_{guid}_request.json")

                # Wait for component to load
                await asyncio.wait_for(
                    component_loaded_event.wait(), timeout=self.timeout
                )

                # Only take screenshot after component loads (optimization)
                loaded_path, relative_path = self.get_screenshot_path(data, "loaded")
                await page.screenshot(path=loaded_path)
                result["screenshot_path"] = relative_path

                # Get ARIA snapshot for accessibility analysis
                try:
                    snapshot = await page.locator("body").aria_snapshot()
                    result["aria_snapshot"] = snapshot
                    if self.verbose:
                        print(f"ARIA Snapshot for {guid[:8]}:")
                        print(snapshot)
                except Exception as e:
                    if self.verbose:
                        print(f"Could not get ARIA snapshot: {e}")

            except Exception as e:
                result["status"] = "error"
                result["error"] = str(e)
                if self.verbose:
                    print(f"Error processing component {component_id}: {e}")

            finally:
                if context:
                    await context.close()

            return result

    async def process_jsonl_file(
        self, input_path: Path, output_path: Path, progress_callback=None
    ) -> None:
        """Process a JSONL file containing TypeScript components with streaming write and resume capability"""

        # Check what has already been completed
        completed_indices = await get_completed_indices(output_path)
        print(f"Found {len(completed_indices)} already completed items")

        # Read input file
        try:
            async with aiofiles.open(input_path, "r", encoding="utf-8") as f:
                content = await f.read()

            lines = [line.strip() for line in content.split("\n") if line.strip()]
            total_items = len(lines)

            # Filter to only unprocessed lines
            remaining_items = [
                (i, line) for i, line in enumerate(lines) if i not in completed_indices
            ]

            if not remaining_items:
                print("All lines have already been processed!")
                return

            print(
                f"Processing {len(remaining_items)} remaining items out of {total_items} total"
            )

            if progress_callback:
                progress = ProgressTracker(len(remaining_items), "Rendering components")

            # Initialize counters
            results_count = {"successful": 0, "failed": 0}

            # Process each remaining line and create tasks - save ALL data with appropriate processing_status
            tasks = []
            for i, line in remaining_items:
                try:
                    data = json.loads(line)

                    # Extract TypeScript code from the expected field
                    tsx_code = ""
                    if "typescript" in data:
                        tsx_code = data["typescript"]
                    elif "tsx_code" in data:
                        tsx_code = data["tsx_code"]
                    elif "generated_tsx" in data:
                        tsx_code = data["generated_tsx"]
                    elif "model_response" in data:
                        # Try to extract from model response
                        response = data["model_response"]
                        if isinstance(response, str):
                            # Look for code blocks
                            import re

                            code_match = re.search(
                                r"```(?:typescript|tsx|javascript|jsx)?\s*(.*?)```",
                                response,
                                re.DOTALL,
                            )
                            if code_match:
                                tsx_code = code_match.group(1).strip()

                    component_id = data.get(
                        "original_index", data.get("component_id", f"component_{i}")
                    )

                    # Create task for parallel processing (even if no tsx_code - will be marked as failure)
                    task = (
                        self.render_component(tsx_code, str(component_id), data)
                        if tsx_code
                        else None
                    )
                    tasks.append((task, data, i, tsx_code))

                except json.JSONDecodeError as e:
                    print(f"Error parsing line {i+1}: {e}")
                    # Create a task entry for JSON parse error
                    tasks.append(
                        (None, {"original_index": i, "json_parse_error": str(e)}, i, "")
                    )

            # Execute all tasks concurrently (limited by semaphore) with streaming write
            print(
                f"Processing {len(tasks)} components with {self.max_parallel} parallel threads..."
            )

            async def process_single_task(task_info):
                task, original_data, line_idx, tsx_code = task_info

                try:
                    if task is None:
                        # Handle cases where task is None (JSON parse error or no tsx_code)
                        if not tsx_code:
                            error_msg = "No TypeScript code found"
                        else:
                            error_msg = original_data.get(
                                "json_parse_error", "Unknown error"
                            )

                        result_data = {
                            **original_data,
                            "processing_status": "failure",
                            "render_guid": None,
                            "screenshot_path": None,
                            "aria_snapshot": None,
                            "error": error_msg,
                        }
                        success = False
                    else:
                        # Execute the render task
                        render_result = await task
                        success = render_result["status"] == "success"

                        # Create result data with appropriate processing_status
                        result_data = {
                            **original_data,
                            "processing_status": "success" if success else "failure",
                            "render_guid": render_result["guid"],
                            "screenshot_path": render_result.get("screenshot_path"),
                            "aria_snapshot": render_result.get("aria_snapshot"),
                            "error": render_result.get("error"),
                        }

                    # Update counters
                    if success:
                        results_count["successful"] += 1
                    else:
                        results_count["failed"] += 1

                    if progress_callback:
                        progress.update(success)

                    return (line_idx, result_data, success)

                except Exception as e:
                    # Handle unexpected errors during processing
                    result_data = {
                        **original_data,
                        "processing_status": "failure",
                        "render_guid": None,
                        "screenshot_path": None,
                        "aria_snapshot": None,
                        "error": f"Processing error: {str(e)}",
                    }

                    results_count["failed"] += 1
                    if progress_callback:
                        progress.update(False)

                    return (line_idx, result_data, False)

            # Process all tasks and collect results
            all_results = await asyncio.gather(
                *[process_single_task(task_info) for task_info in tasks]
            )

            # Sort by line_idx and write in order
            all_results.sort(key=lambda x: x[0])

            for line_idx, result_data, success in all_results:
                async with aiofiles.open(output_path, "a", encoding="utf-8") as outfile:
                    await outfile.write(json.dumps(result_data, ensure_ascii=False) + "\n")

            if progress_callback:
                progress.close()

            # Summary
            total = results_count["successful"] + results_count["failed"]
            successful = results_count["successful"]
            failed = results_count["failed"]

            print(f"\nSummary:")
            print(f"  Total components: {total}")
            print(f"  Successful: {successful}")
            print(f"  Failed: {failed}")
            print(f"  Screenshots saved to: {self.output_dir}")
            print(f"  Results saved to: {output_path}")

            # Record processing status consistently
            if successful > 0:
                processing_status = "success"
                print(
                    f"  Processing status: success (✓{successful} successful renders)"
                )
            else:
                processing_status = "failure"
                print(f"  Processing status: failure (no successful renders)")

            # Write processing status to status file
            status_file = output_path.with_suffix(output_path.suffix + ".status")
            async with aiofiles.open(status_file, "w") as f:
                await f.write(f'"processing_status": "{processing_status}"\n')

        except Exception as e:
            print(f"Error processing file {input_path}: {e}")
            raise

        except Exception as e:
            print(f"Error processing file {input_path}: {e}")
            raise


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Render TypeScript React components and capture screenshots"
    )

    parser.add_argument(
        "--input",
        type=str,
        required=True,
        help="Input JSONL file containing TypeScript components",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="screenshots",
        help="Output directory for screenshots",
    )
    parser.add_argument(
        "--output-file",
        type=str,
        required=True,
        help="Output JSONL file with screenshot paths",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=DEFAULT_MAX_PARALLEL,
        help="Maximum parallel threads",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help="Browser timeout in seconds",
    )
    parser.add_argument(
        "--ws-url", type=str, default=DEFAULT_WS_URL, help="WebSocket server URL"
    )
    parser.add_argument(
        "--app-url", type=str, default=DEFAULT_APP_URL, help="Frontend application URL"
    )
    parser.add_argument(
        "--no-headless", action="store_true", help="Run browser in visible mode"
    )
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")

    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output_file)
    output_dir = Path(args.output_dir)

    # Validate input file
    if not input_path.exists():
        print(f"Error: Input file not found: {input_path}")
        sys.exit(1)

    # Create output directories
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Starting TypeScript component renderer...")
    print(f"Input: {input_path}")
    print(f"Output directory: {output_dir}")
    print(f"Output file: {output_path}")
    print(f"WebSocket URL: {args.ws_url}")
    print(f"App URL: {args.app_url}")
    print(f"Max threads: {args.threads}")
    print(f"Timeout: {args.timeout}s")
    print(f"Headless: {not args.no_headless}")
    print("-" * 50)

    try:
        async with TSXRenderer(
            ws_url=args.ws_url,
            app_url=args.app_url,
            timeout=args.timeout,
            max_parallel=args.threads,
            headless=not args.no_headless,
            output_dir=output_dir,
            verbose=args.verbose,
        ) as renderer:

            await renderer.process_jsonl_file(
                input_path, output_path, progress_callback=True
            )

    except KeyboardInterrupt:
        print("\nOperation cancelled by user")
        # Record processing status: failure due to interruption
        status_file = Path(args.output_file).with_suffix(".status")
        try:
            with open(status_file, "w") as f:
                f.write('"processing_status": "failure"\n')
        except Exception:
            pass
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        # Record processing status: failure due to error
        status_file = Path(args.output_file).with_suffix(".status")
        try:
            with open(status_file, "w") as f:
                f.write('"processing_status": "failure"\n')
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
