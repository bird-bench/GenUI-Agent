#!/usr/bin/env python3
"""
User Simulation Executor with Static Components
-----------------------------------------------
Processes JSONL data containing TypeScript React components and playwright functions,
renders the components, executes playwright interactions, and captures post-interaction screenshots.

Based on tsx_renderer.py but extended with playwright execution capabilities from playwright_runner.py.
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
DEFAULT_MAX_PARALLEL = 4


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
            if rate > 0 and processed < self.total:
                eta_seconds = (self.total - processed) / rate
                eta_str = self.format_time(eta_seconds)
            else:
                eta_str = "00:00"
        else:
            rate = 0
            eta_str = "??:??"

        # Status indicators
        success_indicator = f"✅{self.completed}" if self.completed > 0 else ""
        failed_indicator = f"❌{self.failed}" if self.failed > 0 else ""
        status_parts = [s for s in [success_indicator, failed_indicator] if s]
        status_str = " ".join(status_parts)

        # Build progress line
        progress_line = (
            f"\r{self.description}: "
            f"{percentage:5.1f}% |{bar}| "
            f"{processed}/{self.total} "
            f"[{self.format_time(elapsed)}<{eta_str}, {self.format_rate(rate)}]"
        )

        if status_str:
            progress_line += f" {status_str}"

        # Print with carriage return to overwrite previous line
        print(progress_line, end="", flush=True)

    def close(self):
        """Close progress bar and print final summary"""
        self.display()
        print()  # New line after progress bar

        elapsed = time.time() - self.start_time
        total_processed = self.completed + self.failed

        print(f"{'='*60}")
        print(f"📊 Final Summary:")
        print(f"   Total items: {self.total}")
        print(f"   Successful: {self.completed}")
        print(f"   ❌ Failed: {self.failed}")
        print(f"   ⏱️  Total time: {self.format_time(elapsed)}")
        if total_processed > 0:
            print(f"   ⚡ Average rate: {self.format_rate(total_processed / elapsed)}")
        print(f"{'='*60}")


class CheckpointManager:
    """Manages checkpoint/resume functionality for robust batch processing"""

    def __init__(self, output_file: Path):
        self.output_file = output_file
        self.checkpoint_file = output_file.with_suffix(".checkpoint.json")
        self.temp_output_file = output_file.with_suffix(".tmp.jsonl")
        self.processed_ids = set()
        self.total_items = 0
        self.start_time = time.time()

    async def load_checkpoint(self) -> Dict[str, Any]:
        """Load existing checkpoint data"""
        if self.checkpoint_file.exists():
            try:
                async with aiofiles.open(self.checkpoint_file, "r") as f:
                    data = json.loads(await f.read())
                    self.processed_ids = set(data.get("processed_ids", []))
                    self.total_items = data.get("total_items", 0)
                    self.start_time = data.get("start_time", time.time())
                    return data
            except Exception as e:
                print(f"⚠️  Could not load checkpoint: {e}")
        return {}

    async def save_checkpoint(self, progress_data: Dict[str, Any]):
        """Save current progress to checkpoint"""
        checkpoint_data = {
            "timestamp": time.time(),
            "processed_ids": list(self.processed_ids),
            "total_items": self.total_items,
            "start_time": self.start_time,
            "progress": progress_data,
        }

        try:
            async with aiofiles.open(self.checkpoint_file, "w") as f:
                await f.write(json.dumps(checkpoint_data, indent=2))
        except Exception as e:
            print(f"⚠️  Could not save checkpoint: {e}")

    async def append_result(self, entry: Dict[str, Any]):
        """Append a processed entry to the temporary output file"""
        try:
            # Append to temp file immediately
            async with aiofiles.open(self.temp_output_file, "a") as f:
                await f.write(json.dumps(entry) + "\n")

            # Update processed IDs
            entry_id = entry.get("id", str(uuid.uuid4()))
            self.processed_ids.add(entry_id)

            # Save checkpoint periodically
            if len(self.processed_ids) % 5 == 0:  # Every 5 items
                await self.save_checkpoint(
                    {
                        "processed_count": len(self.processed_ids),
                        "last_processed_id": entry_id,
                    }
                )

        except Exception as e:
            print(f"⚠️  Could not append result: {e}")

    def is_processed(self, entry_id: str) -> bool:
        """Check if an entry has already been processed"""
        return entry_id in self.processed_ids

    async def get_resume_info(self) -> str:
        """Get human-readable resume information"""
        if not self.processed_ids:
            return "Starting fresh processing"

        elapsed = time.time() - self.start_time
        rate = len(self.processed_ids) / elapsed if elapsed > 0 else 0

        return (
            f"Resuming from checkpoint: {len(self.processed_ids)}/{self.total_items} "
            f"completed in {self.format_time(elapsed)} "
            f"(avg rate: {rate:.1f}/s)"
        )

    def format_time(self, seconds: float) -> str:
        """Format time duration"""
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

    async def finalize(self):
        """Move temp file to final location and clean up"""
        # Read temp file, sort by _index, write in correct order
        try:
            if self.temp_output_file.exists():
                print(f"📁 Sorting results by _index before finalizing...")

                # Read all results from temp file
                all_results = []
                async with aiofiles.open(self.temp_output_file, "r") as f:
                    async for line in f:
                        if line.strip():
                            try:
                                data = json.loads(line)
                                all_results.append(data)
                            except json.JSONDecodeError:
                                print(f"⚠️  Skipping malformed line in temp file")

                # Sort by _index field to maintain input order
                all_results.sort(key=lambda x: x.get('_index', 999999))

                # Write sorted results to final output
                async with aiofiles.open(self.output_file, "w") as f:
                    for data in all_results:
                        await f.write(json.dumps(data) + "\n")

                print(f"Final output saved in correct order: {self.output_file} ({len(all_results)} items)")

            # Clean up temp and checkpoint files
            if self.temp_output_file.exists():
                self.temp_output_file.unlink()
            if self.checkpoint_file.exists():
                self.checkpoint_file.unlink()
                print(f"🧹 Checkpoint and temp files cleaned up")

        except Exception as e:
            print(f"⚠️  Error during finalization: {e}")


class GracefulShutdownHandler:
    """Handles graceful shutdown for long-running processes"""

    def __init__(self):
        self.shutdown_requested = False
        self.cleanup_callbacks = []

        # Register signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        atexit.register(self._cleanup)

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        print(
            f"\n🛑 Received shutdown signal ({signum}). Initiating graceful shutdown..."
        )
        self.shutdown_requested = True

    def _cleanup(self):
        """Run cleanup callbacks"""
        for callback in self.cleanup_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    # For async callbacks, try to get event loop or skip
                    try:
                        loop = asyncio.get_event_loop()
                        if loop.is_running():
                            loop.create_task(callback())
                        else:
                            asyncio.run(callback())
                    except RuntimeError:
                        # No event loop available, skip async cleanup
                        print(f"⚠️  Skipping async cleanup - no event loop available")
                else:
                    callback()
            except Exception as e:
                print(f"⚠️  Error in cleanup callback: {e}")

    def add_cleanup_callback(self, callback):
        """Add a cleanup callback to run on shutdown"""
        self.cleanup_callbacks.append(callback)

    def should_shutdown(self) -> bool:
        """Check if shutdown has been requested"""
        return self.shutdown_requested


class ComponentProcessor:
    """Wrapper to track individual component processing"""

    def __init__(self, entry_id: str, progress_tracker: ProgressTracker):
        self.entry_id = entry_id
        self.progress_tracker = progress_tracker
        self.start_time = time.time()

    def log(self, message: str, level: str = "INFO"):
        """Log a message with entry ID prefix"""
        current_time = time.time()
        elapsed = current_time - self.start_time
        timestamp = f"{elapsed:6.2f}s"
        print(f"\n[{self.entry_id}] [{timestamp}] {level}: {message}")

    def success(self, message: str = ""):
        """Mark as successful and update progress"""
        if message:
            self.log(message, "SUCCESS")
        self.progress_tracker.update(success=True)

    def failure(self, message: str = ""):
        """Mark as failed and update progress"""
        if message:
            self.log(message, "ERROR")
        self.progress_tracker.update(success=False)


class UserSimulationExecutor:
    """Main executor class for processing TypeScript components with playwright execution"""

    def __init__(
        self,
        ws_url: str = DEFAULT_WS_URL,
        app_url: str = DEFAULT_APP_URL,
        timeout: int = DEFAULT_TIMEOUT,
        max_parallel: int = DEFAULT_MAX_PARALLEL,
        headless: bool = True,
    ):
        self.ws_url = ws_url
        self.app_url = app_url
        self.timeout = timeout
        self.max_parallel = max_parallel
        self.headless = headless
        self.semaphore = asyncio.Semaphore(max_parallel)

    async def load_jsonl_data(self, input_file: Path) -> List[Dict[str, Any]]:
        """Load and parse JSONL data"""
        data = []
        async with aiofiles.open(input_file, "r", encoding="utf-8") as f:
            async for line in f:
                line = line.strip()
                if line:
                    try:
                        entry = json.loads(line)
                        data.append(entry)
                    except json.JSONDecodeError as e:
                        print(f"Error parsing JSON line: {e}")
                        continue
        return data

    def extract_component_data(
        self, entry: Dict[str, Any]
    ) -> Tuple[Optional[str], Optional[str]]:
        """Extract TypeScript code and playwright function from entry"""
        typescript_code = entry.get("typescript", "")
        playwright_function = entry.get("playwright_function", "")

        if not typescript_code:
            print(f"No TypeScript code found in entry {entry.get('id', 'unknown')}")
            return None, None

        if not playwright_function:
            print(f"No playwright function found in entry {entry.get('id', 'unknown')}")
            return None, None

        return typescript_code, playwright_function

    def generate_screenshot_path(self, output_dir: Path, entry_id: str) -> Path:
        """Generate unique screenshot path"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return output_dir / f"{entry_id}_{timestamp}.png"

    async def execute_playwright_function(
        self, page: Page, playwright_function: str, entry_id: str
    ) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
        """Execute playwright function safely and capture interaction data

        Returns:
            Tuple of (success, interaction_json, error_log)
        """
        # 2024-12-19: Added detailed error logging to diagnose 19/20 task failures
        error_log = None
        interaction_json = None

        try:
            # Clean up the function if needed - remove leading/trailing whitespace
            playwright_function = playwright_function.strip()

            print(f"[{entry_id}] 🔍 Starting Playwright function execution...")

            # Prepare execution environment
            global_vars = {
                # Essential imports for playwright functions
                "asyncio": asyncio,
                "json": json,
                "time": time,
                "uuid": uuid,
                "Page": Page,
                "Browser": Browser,
                # Built-in functions
                "__builtins__": __builtins__,
            }

            # Compile and execute the function definition
            print(f"[{entry_id}] 🔧 Compiling playwright function...")
            exec(compile(playwright_function, "<string>", "exec"), global_vars)

            # Call the function and await it
            if "interact_with_page" in global_vars:
                print(f"[{entry_id}] ▶️  Executing interact_with_page...")

                # 2024-12-19: Added detailed exception handling with traceback
                try:
                    await global_vars["interact_with_page"](page)
                    print(f"[{entry_id}] Playwright function executed successfully")
                except Exception as playwright_error:
                    # 2024-12-19: Capture detailed error information
                    import traceback
                    error_traceback = traceback.format_exc()

                    error_log = {
                        "stage": "playwright_interaction",
                        "error_type": type(playwright_error).__name__,
                        "error_message": str(playwright_error),
                        "traceback": error_traceback,
                        "playwright_code": playwright_function,  # First 1000 chars
                    }

                    print(f"[{entry_id}] ❌ Playwright interaction failed: {type(playwright_error).__name__}")
                    print(f"[{entry_id}] ❌ Error message: {str(playwright_error)}")
                    print(f"[{entry_id}] ❌ Traceback:\n{error_traceback}")

                    # Return failure immediately
                    return False, None, error_log

                # 2024-12-19: Check page state before reading localStorage
                print(f"[{entry_id}] 📦 Checking page state...")
                try:
                    page_url = page.url
                    print(f"[{entry_id}] 📍 Current page URL: {page_url}")
                except Exception as e:
                    print(f"[{entry_id}] ⚠️  Warning: Could not get page URL: {e}")

                # Capture interaction data from localStorage
                print(f"[{entry_id}] 💾 Reading localStorage.userState...")
                try:
                    # 2024-12-19: First check if localStorage is accessible
                    try:
                        all_storage = await page.evaluate("() => JSON.stringify(localStorage)")
                        print(f"[{entry_id}] 🗂️  All localStorage keys: {all_storage[:200]}...")
                    except Exception as e:
                        print(f"[{entry_id}] ⚠️  Warning: Could not read all localStorage: {e}")

                    raw_interaction_data = await page.evaluate(
                        "() => localStorage.getItem('userState')"
                    )

                    if raw_interaction_data:
                        # Parse the JSON to validate it
                        parsed_interaction = json.loads(raw_interaction_data)
                        interaction_json = raw_interaction_data
                        print(
                            f"[{entry_id}] Captured interaction JSON: {len(raw_interaction_data)} characters"
                        )
                        print(f"[{entry_id}] 📝 interaction_json keys: {list(parsed_interaction.keys())}")
                    else:
                        # 2024-12-19: This is a failure condition - log as warning
                        print(f"[{entry_id}] ⚠️  WARNING: No userState found in localStorage!")
                        print(f"[{entry_id}] ⚠️  This means submitData() was not called or failed")
                        interaction_json = None

                        # 2024-12-19: Add warning to error_log
                        error_log = {
                            "stage": "interaction_capture",
                            "error_type": "MissingUserState",
                            "error_message": "localStorage.getItem('userState') returned null - submitData() not called or failed",
                            "note": "This is the most common failure reason",
                        }

                except json.JSONDecodeError as e:
                    error_log = {
                        "stage": "interaction_capture",
                        "error_type": "JSONDecodeError",
                        "error_message": str(e),
                        "raw_data": (
                            raw_interaction_data[:500] if raw_interaction_data else None
                        ),  # Truncate for safety
                    }
                    print(f"[{entry_id}] ❌ Invalid interaction JSON: {e}")
                    interaction_json = None
                except Exception as e:
                    # 2024-12-19: Enhanced error logging
                    import traceback
                    error_log = {
                        "stage": "interaction_capture",
                        "error_type": type(e).__name__,
                        "error_message": str(e),
                        "traceback": traceback.format_exc(),
                    }
                    print(f"[{entry_id}] ❌ Error capturing interaction data: {e}")
                    print(f"[{entry_id}] ❌ Traceback:\n{traceback.format_exc()}")
                    interaction_json = None

                # 2024-12-19: Log final status clearly
                if interaction_json:
                    print(f"[{entry_id}] 🎉 SUCCESS: Playwright execution completed with interaction_json")
                else:
                    print(f"[{entry_id}] ⚠️  PARTIAL SUCCESS: Playwright executed but no interaction_json")

                return True, interaction_json, error_log
            else:
                # 2024-12-19: Enhanced error message
                error_log = {
                    "stage": "playwright_execution",
                    "error_type": "FunctionNotFound",
                    "error_message": "No 'interact_with_page' function found in playwright code",
                    "playwright_code": playwright_function[:1000],  # First 1000 chars
                    "available_functions": list(global_vars.keys()),
                }
                print(
                    f"[{entry_id}] ❌ No 'interact_with_page' function found in playwright code"
                )
                print(f"[{entry_id}] 📋 Available functions: {[k for k in global_vars.keys() if callable(global_vars.get(k))]}")
                return False, None, error_log

        except Exception as e:
            # 2024-12-19: Enhanced top-level exception handling with full traceback
            import traceback
            error_traceback = traceback.format_exc()

            error_log = {
                "stage": "playwright_execution",
                "error_type": type(e).__name__,
                "error_message": str(e),
                "traceback": error_traceback,
                "playwright_code": playwright_function[:1000] if playwright_function else None,
            }
            print(f"[{entry_id}] ❌ EXCEPTION in execute_playwright_function: {type(e).__name__}")
            print(f"[{entry_id}] ❌ Error message: {str(e)}")
            print(f"[{entry_id}] ❌ Full traceback:\n{error_traceback}")
            return False, None, error_log

    async def render_and_execute_component(
        self, entry: Dict[str, Any], browser: Browser, output_dir: Path
    ) -> Tuple[Optional[str], bool, Optional[str], Optional[Dict[str, Any]]]:
        """
        Render TypeScript component, execute playwright function, and capture screenshot and interaction data

        Args:
            entry: JSONL data entry containing TypeScript and playwright code
            browser: Playwright browser instance
            output_dir: Directory to save screenshots

        Returns:
            Tuple of (screenshot_path, success, interaction_json, error_log) if successful, (None, False, None, error_log) otherwise
        """
        async with self.semaphore:
            # Extract data
            typescript_code, playwright_function = self.extract_component_data(entry)
            if not typescript_code or not playwright_function:
                error_log = {
                    "stage": "data_extraction",
                    "error_type": "MissingData",
                    "error_message": f"Missing typescript_code: {not typescript_code}, Missing playwright_function: {not playwright_function}",
                }
                return None, False, None, error_log

            # Generate unique identifiers
            guid = str(uuid.uuid4())
            entry_id = entry.get("id", f"entry_{guid[:8]}")
            screenshot_path = self.generate_screenshot_path(output_dir, entry_id)

            try:
                # Create browser context with global timeout settings
                context = await browser.new_context()
                # Set default timeout for all Playwright operations (convert seconds to milliseconds)
                context.set_default_timeout(self.timeout * 1000)
                context.set_default_navigation_timeout(self.timeout * 1000)
                page: Page = await context.new_page()
                # Also set page-level timeout as additional safeguard
                page.set_default_timeout(self.timeout * 1000)
                page.set_default_navigation_timeout(self.timeout * 1000)

                # Set up console listeners for WebSocket connection and code execution
                websocket_connected = asyncio.Event()
                component_loaded = asyncio.Event()
                result_type = None
                error_message = None

                def console_handler(msg):
                    nonlocal result_type, error_message
                    print(f"[{entry_id}] Console: {msg.type} - {msg.text}")
                    if msg.type == "log":
                        if msg.text == "WebSocket connected successfully":
                            websocket_connected.set()
                        elif msg.text == "loaded":
                            result_type = "code_success"
                            component_loaded.set()
                        elif msg.text.startswith("code error"):
                            result_type = "code_error"
                            error_message = msg.text
                            component_loaded.set()
                        elif msg.text.startswith("unknown error"):
                            result_type = "unknown_code_error"
                            error_message = msg.text
                            component_loaded.set()
                    # Also capture JavaScript errors and warnings
                    elif msg.type == "error":
                        if (
                            not component_loaded.is_set()
                        ):  # Only set if component hasn't loaded yet
                            result_type = "javascript_error"
                            error_message = f"JavaScript error: {msg.text}"
                            component_loaded.set()
                    elif msg.type == "warning":
                        # Log warnings but don't stop execution
                        print(f"[{entry_id}] Browser warning: {msg.text}")

                page.on("console", console_handler)

                # Phase 1: Navigate and render component
                navigate_url = f"{self.app_url}?guid={guid}"
                await page.goto(navigate_url)

                # Wait for WebSocket connection
                try:
                    await asyncio.wait_for(
                        websocket_connected.wait(), timeout=self.timeout
                    )
                    print(f"[{entry_id}] WebSocket connected")
                except asyncio.TimeoutError:
                    error_log = {
                        "stage": "websocket_connection",
                        "error_type": "TimeoutError",
                        "error_message": f"Timeout waiting for WebSocket connection after {self.timeout}s",
                        "timeout_seconds": self.timeout,
                        "app_url": navigate_url,
                    }
                    print(f"[{entry_id}] Timeout waiting for WebSocket connection")
                    await context.close()
                    return None, False, None, error_log

                # Send TypeScript component via WebSocket
                async with websockets.connect(f"{self.ws_url}/client/sender") as ws:
                    message = {
                        "type": "runReactComponent",
                        "appCode": typescript_code,
                        "targetGuid": guid,
                    }
                    await ws.send(json.dumps(message))
                    print(f"[{entry_id}] Component sent via WebSocket")

                # Wait for component to load or fail
                try:
                    await asyncio.wait_for(
                        component_loaded.wait(), timeout=self.timeout
                    )
                except asyncio.TimeoutError:
                    error_log = {
                        "stage": "component_loading",
                        "error_type": "TimeoutError",
                        "error_message": f"Timeout waiting for component to load after {self.timeout}s - no console response received",
                        "timeout_seconds": self.timeout,
                        "typescript_code": typescript_code if typescript_code else None,
                    }
                    print(
                        f"[{entry_id}] Timeout waiting for component to load - no console response"
                    )
                    await context.close()
                    return None, False, None, error_log

                # Check the result type and handle errors
                if result_type == "code_success":
                    print(f"[{entry_id}] Component loaded successfully")
                elif result_type == "code_error":
                    error_log = {
                        "stage": "component_rendering",
                        "error_type": "CodeError",
                        "error_message": error_message
                        or "Code error occurred during component execution",
                        "typescript_code": typescript_code if typescript_code else None,
                    }
                    print(
                        f"[{entry_id}] Code error during component loading: {error_message}"
                    )
                    await context.close()
                    return None, False, None, error_log
                elif result_type == "unknown_code_error":
                    error_log = {
                        "stage": "component_rendering",
                        "error_type": "UnknownCodeError",
                        "error_message": error_message
                        or "Unknown error occurred during component execution",
                        "typescript_code": typescript_code if typescript_code else None,
                    }
                    print(
                        f"[{entry_id}] Unknown code error during component loading: {error_message}"
                    )
                    await context.close()
                    return None, False, None, error_log
                elif result_type == "javascript_error":
                    error_log = {
                        "stage": "component_rendering",
                        "error_type": "JavaScriptError",
                        "error_message": error_message
                        or "JavaScript error occurred during component execution",
                        "typescript_code": typescript_code if typescript_code else None,
                    }
                    print(
                        f"[{entry_id}] JavaScript error during component loading: {error_message}"
                    )
                    await context.close()
                    return None, False, None, error_log
                else:
                    # If component_loaded was set but result_type is None, it might be a timeout or other issue
                    error_log = {
                        "stage": "component_rendering",
                        "error_type": "UnexpectedState",
                        "error_message": f"Component loaded event was set but result_type is: {result_type}",
                        "typescript_code": typescript_code if typescript_code else None,
                    }
                    print(
                        f"[{entry_id}] Unexpected state after component loading: result_type={result_type}"
                    )
                    await context.close()
                    return None, False, None, error_log

                # Small delay to ensure rendering is complete
                await asyncio.sleep(1)

                # Phase 2: Execute playwright function with timeout wrapper
                try:
                    # Wrap playwright execution with asyncio timeout as additional safeguard
                    # Use 2x timeout to allow Playwright's internal timeout to fire first
                    execution_task = self.execute_playwright_function(
                        page, playwright_function, entry_id
                    )
                    execution_success, interaction_json, execution_error_log = (
                        await asyncio.wait_for(execution_task, timeout=self.timeout * 2)
                    )
                except asyncio.TimeoutError:
                    error_log = {
                        "stage": "playwright_execution",
                        "error_type": "TimeoutError",
                        "error_message": f"Playwright function execution exceeded timeout of {self.timeout * 2}s",
                        "timeout_seconds": self.timeout * 2,
                        "playwright_function": (
                            playwright_function[:500] if playwright_function else None
                        ),
                    }
                    print(f"[{entry_id}] Timeout during playwright function execution")
                    # Force close context to clean up any hanging operations
                    try:
                        await context.close()
                    except:
                        pass
                    return None, False, None, error_log

                if not execution_success:
                    await context.close()
                    return None, False, None, execution_error_log

                # Small delay to ensure interaction effects are visible
                await asyncio.sleep(1)

                # Phase 3: Capture post-interaction screenshot
                await page.screenshot(path=screenshot_path)
                print(
                    f"[{entry_id}] Post-interaction screenshot saved: {screenshot_path}"
                )

                await context.close()
                return str(screenshot_path), True, interaction_json, execution_error_log

            except asyncio.TimeoutError as e:
                # Determine which stage the timeout occurred in based on event states
                if not websocket_connected.is_set():
                    error_log = {
                        "stage": "websocket_connection",
                        "error_type": "TimeoutError",
                        "error_message": "Timeout waiting for WebSocket connection",
                        "timeout_seconds": self.timeout,
                    }
                    print(f"[{entry_id}] Timeout waiting for WebSocket connection")
                elif not component_loaded.is_set():
                    error_log = {
                        "stage": "component_loading",
                        "error_type": "TimeoutError",
                        "error_message": "Timeout waiting for component to load (no console response)",
                        "timeout_seconds": self.timeout,
                        "typescript_code": (
                            typescript_code[:500] if typescript_code else None
                        ),
                    }
                    print(f"[{entry_id}] Timeout waiting for component to load")
                else:
                    error_log = {
                        "stage": "component_rendering",
                        "error_type": "TimeoutError",
                        "error_message": "Timeout during component render or execution",
                        "timeout_seconds": self.timeout,
                    }
                    print(f"[{entry_id}] Timeout during component render or execution")

                # Force close context to prevent hanging resources
                try:
                    await asyncio.wait_for(context.close(), timeout=5)
                except:
                    print(
                        f"[{entry_id}] Warning: Failed to close context cleanly after timeout"
                    )
                    pass
                return None, False, None, error_log
            except Exception as e:
                error_log = {
                    "stage": "component_rendering",
                    "error_type": type(e).__name__,
                    "error_message": str(e),
                }
                print(f"[{entry_id}] Error during render and execution: {e}")
                # Force close context to prevent resource leaks
                try:
                    await asyncio.wait_for(context.close(), timeout=5)
                except:
                    print(
                        f"[{entry_id}] Warning: Failed to close context cleanly after error"
                    )
                    pass
                return None, False, None, error_log

    async def process_entry_with_streaming(
        self,
        entry: Dict[str, Any],
        browser: Browser,
        output_dir: Path,
        progress_tracker: ProgressTracker,
        checkpoint_manager: CheckpointManager,
        shutdown_handler: GracefulShutdownHandler,
    ) -> Tuple[Optional[str], bool]:
        """Process a single entry with streaming write and checkpoint"""
        entry_id = entry.get("id", str(uuid.uuid4()))
        processor = ComponentProcessor(entry_id, progress_tracker)

        try:
            # Check for shutdown request before processing
            if shutdown_handler.should_shutdown():
                processor.log("Shutdown requested before processing")
                return None, False

            processor.log("Starting render and execution...")
            # Wrap the entire render and execute process with a hard timeout
            # This provides a final safeguard if internal timeouts fail
            try:
                render_task = self.render_and_execute_component(
                    entry, browser, output_dir
                )
                screenshot_path, execution_success, interaction_json, error_log = (
                    await asyncio.wait_for(
                        render_task,
                        timeout=self.timeout * 7,  # Increased: 45*7 = 315s (was 135s)
                    )
                )
            except asyncio.TimeoutError:
                processor.failure(
                    f"Hard timeout exceeded ({self.timeout * 7}s) for entire rendering process"
                )
                entry["processing_status"] = "error"
                entry["error"] = f"Hard timeout exceeded: {self.timeout * 7}s"
                return None, False

            # Check for shutdown after processing
            if shutdown_handler.should_shutdown():
                processor.log("Shutdown requested after processing")
                # Still return result since processing completed

            if screenshot_path and execution_success:
                # Save new screenshot field
                entry["user_clicked_screenshot"] = screenshot_path

                # Add interaction_json field
                if interaction_json:
                    try:
                        # Parse and validate JSON
                        parsed_json = json.loads(interaction_json)
                        entry["interaction_json"] = parsed_json
                        processor.log(
                            f"Captured interaction JSON: {len(interaction_json)} characters"
                        )
                    except json.JSONDecodeError as e:
                        entry["interaction_json"] = None
                        processor.log(
                            f"Invalid interaction JSON during parsing: {e}", "WARNING"
                        )
                else:
                    entry["interaction_json"] = None

                # Update processing status
                entry["processing_status"] = "success"

                processor.success(
                    f"Execution completed, screenshot saved: {screenshot_path}"
                )
                return screenshot_path, True
            else:
                # Update processing status for failed execution
                entry["processing_status"] = "failed"
                # 2024-12-19: Write error_log to entry for debugging
                if error_log:
                    entry["error"] = error_log
                processor.failure("Execution failed")
                return None, False

        except Exception as e:
            entry["processing_status"] = "error"
            processor.failure(f"Exception during processing: {str(e)}")
            return None, False

    async def process_all_entries_with_execution(
        self, input_file: Path, output_dir: Path, output_file: Path
    ) -> None:
        """Process all entries with checkpoint/resume and streaming write - failure cases first, then success cases"""

        # Initialize shutdown handler
        shutdown_handler = GracefulShutdownHandler()

        # Initialize checkpoint manager
        checkpoint_manager = CheckpointManager(output_file)

        # Add cleanup callback
        shutdown_handler.add_cleanup_callback(checkpoint_manager.finalize)

        # Create output directory
        output_dir.mkdir(parents=True, exist_ok=True)

        # Load existing checkpoint
        await checkpoint_manager.load_checkpoint()
        resume_info = await checkpoint_manager.get_resume_info()
        print(f"🔄 {resume_info}")

        # Create backup of original file (only if not resuming)
        if not checkpoint_manager.processed_ids:
            backup_file = input_file.with_suffix(".jsonl.backup")
            shutil.copy2(input_file, backup_file)
            print(f"📋 Created backup: {backup_file}")

        # Load data
        print(f"📂 Loading data from {input_file}")
        data = await self.load_jsonl_data(input_file)
        print(f"📊 Loaded {len(data)} entries")

        if not data:
            print("❌ No data to process")
            return

        # Update checkpoint manager with total count
        checkpoint_manager.total_items = len(data)

        # Filter out already processed entries
        remaining_data = []
        skipped_count = 0
        for entry in data:
            entry_id = entry.get("id", str(uuid.uuid4()))
            if checkpoint_manager.is_processed(entry_id):
                skipped_count += 1
            else:
                remaining_data.append(entry)

        if skipped_count > 0:
            print(f"⏭️  Skipping {skipped_count} already processed entries")

        if not remaining_data:
            print("All entries already processed!")
            await checkpoint_manager.finalize()
            return

        # STEP 1: Separate failure cases and success cases
        failure_cases = []
        success_cases = []

        for entry in remaining_data:
            # Check if entry has processing_status != 'success' from previous step
            processing_status = entry.get("processing_status", "")
            if processing_status and processing_status != "success":
                failure_cases.append(entry)
            elif processing_status == "success":
                success_cases.append(entry)
            else:
                # No processing_status - treat as potential success case for processing
                success_cases.append(entry)

        print(f"\n📊 Data classification:")
        print(f"   ❌ Failure cases (will be saved as-is): {len(failure_cases)}")
        print(f"   Success cases (will be processed): {len(success_cases)}")

        # STEP 2: Save all failure cases first (no processing needed)
        if failure_cases:
            print(f"\n💾 Saving {len(failure_cases)} failure cases first...")
            for entry in failure_cases:
                # Ensure processing_status is set to failure
                entry["processing_status"] = "failure"
                await checkpoint_manager.append_result(entry)
            print(f"All failure cases saved")

        # STEP 3: Process success cases only
        if not success_cases:
            print("No success cases to process!")
            await checkpoint_manager.finalize()
            return

        # Initialize progress tracker for success cases only
        progress_tracker = ProgressTracker(
            total=len(success_cases),
            description="Executing User Simulations (Success Cases)",
        )

        print(f"\n🚀 Processing {len(success_cases)} success cases...")
        print(f"   Max parallel: {self.max_parallel}")
        print(f"   Output dir: {output_dir}")
        print(f"   Streaming writes enabled with checkpoints every 5 items")
        print(f"   Press Ctrl+C for graceful shutdown with checkpoint save")
        print("=" * 60)

        # Start browser
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            print(f"🌐 Browser launched (headless={self.headless})\n")

            try:
                # Process success cases with streaming and checkpointing
                tasks = []
                for entry in success_cases:
                    # Check for shutdown request
                    if shutdown_handler.should_shutdown():
                        print(f"\n🛑 Shutdown requested. Stopping new tasks...")
                        break

                    task = asyncio.create_task(
                        self.process_entry_with_streaming(
                            entry,
                            browser,
                            output_dir,
                            progress_tracker,
                            checkpoint_manager,
                            shutdown_handler,
                        )
                    )
                    tasks.append((entry, task))

                # Wait for all tasks with graceful shutdown handling
                processed_count = 0
                failed_count = 0

                for entry, task in tasks:
                    # Check for shutdown request before each task
                    if shutdown_handler.should_shutdown():
                        print(
                            f"\n🛑 Graceful shutdown in progress. Cancelling remaining tasks..."
                        )
                        task.cancel()
                        continue

                    try:
                        screenshot_path, success = await task
                        if success:
                            # Stream write immediately
                            await checkpoint_manager.append_result(entry)
                            processed_count += 1
                        else:
                            # Still write failed entries for completeness
                            await checkpoint_manager.append_result(entry)
                            failed_count += 1
                    except asyncio.CancelledError:
                        print(f"\n⏸️  Task cancelled for {entry.get('id', 'unknown')}")
                        break
                    except Exception as e:
                        failed_count += 1
                        print(
                            f"\n❌ Critical error processing {entry.get('id', 'unknown')}: {e}"
                        )
                        # Still write entry with error status
                        entry["processing_status"] = "failure"
                        await checkpoint_manager.append_result(entry)

                progress_tracker.close()
                print(
                    f"\n📈 Processing summary: {processed_count} successful, {failed_count} failed"
                )

            finally:
                await browser.close()
                print(f"🌐 Browser closed")

        # Finalize output
        await checkpoint_manager.finalize()
        print(f"User simulation execution completed!")

    async def get_resume_info(self) -> str:
        """Get human-readable resume information"""
        if not hasattr(self, "processed_ids") or not self.processed_ids:
            return "Starting fresh processing"

        return f"Resuming from checkpoint: {len(self.processed_ids)} entries already processed"


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Execute user simulations with TypeScript components and playwright"
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Input JSONL file containing TypeScript components and playwright functions",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Output directory for screenshots",
    )
    parser.add_argument(
        "--output-file",
        type=Path,
        required=True,
        help="Output JSONL file with execution results and screenshot paths",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=DEFAULT_MAX_PARALLEL,
        help=f"Maximum parallel threads (default: {DEFAULT_MAX_PARALLEL})",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"Browser timeout in seconds (default: {DEFAULT_TIMEOUT})",
    )
    parser.add_argument(
        "--ws-url",
        default=DEFAULT_WS_URL,
        help=f"WebSocket server URL (default: {DEFAULT_WS_URL})",
    )
    parser.add_argument(
        "--app-url",
        default=DEFAULT_APP_URL,
        help=f"Frontend application URL (default: {DEFAULT_APP_URL})",
    )
    parser.add_argument(
        "--no-headless", action="store_true", help="Run browser in non-headless mode"
    )
    parser.add_argument(
        "--force-restart",
        action="store_true",
        help="Force restart from beginning, ignoring any existing checkpoints",
    )

    args = parser.parse_args()

    # Handle force restart
    if args.force_restart:
        checkpoint_file = args.output_file.with_suffix(".checkpoint.json")
        temp_file = args.output_file.with_suffix(".tmp.jsonl")
        if checkpoint_file.exists():
            checkpoint_file.unlink()
            print(f"🗑️  Removed existing checkpoint: {checkpoint_file}")
        if temp_file.exists():
            temp_file.unlink()
            print(f"🗑️  Removed existing temp file: {temp_file}")

    # Validate input file exists
    if not args.input.exists():
        print(f"Error: Input file does not exist: {args.input}")
        return 1

    # Create executor
    executor = UserSimulationExecutor(
        ws_url=args.ws_url,
        app_url=args.app_url,
        timeout=args.timeout,
        max_parallel=args.threads,
        headless=not args.no_headless,
    )

    try:
        await executor.process_all_entries_with_execution(
            args.input, args.output_dir, args.output_file
        )
        return 0
    except KeyboardInterrupt:
        print("\n⏹  Interrupted by user")
        return 1
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1


if __name__ == "__main__":
    import sys

    sys.exit(asyncio.run(main()))
