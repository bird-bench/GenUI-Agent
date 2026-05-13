"""
Code quality checker for detecting truncation and structural issues.
"""

import re
from typing import Dict, Optional


class CodeChecker:
    """
    Checks TypeScript code for completeness and structural issues.
    """

    @staticmethod
    def check_code_completeness(code: str) -> Dict[str, any]:
        """
        Check if code is complete (not truncated).

        Returns:
            dict with:
                - is_complete: bool
                - issue_type: str or None ('truncated', 'syntax_error', etc.)
                - issue_details: str with specific problem description
        """
        if not code or not code.strip():
            return {
                'is_complete': False,
                'issue_type': 'empty_code',
                'issue_details': 'Code is empty or contains only whitespace'
            }

        # 1. Check bracket balance
        bracket_result = CodeChecker._check_bracket_balance(code)
        if not bracket_result['balanced']:
            return {
                'is_complete': False,
                'issue_type': 'truncated',
                'issue_details': bracket_result['details']
            }

        # 2. Check for export statement
        if not CodeChecker._has_proper_export(code):
            return {
                'is_complete': False,
                'issue_type': 'truncated',
                'issue_details': 'Missing proper component export statement'
            }

        # 3. Check for truncation patterns
        truncation_issue = CodeChecker._detect_truncation_patterns(code)
        if truncation_issue:
            return {
                'is_complete': False,
                'issue_type': 'truncated',
                'issue_details': truncation_issue
            }

        # Code appears complete
        return {
            'is_complete': True,
            'issue_type': None,
            'issue_details': None
        }

    @staticmethod
    def _check_bracket_balance(code: str) -> Dict[str, any]:
        """Check if all brackets are balanced."""
        brackets = {'(': ')', '[': ']', '{': '}'}
        stack = []

        for i, char in enumerate(code):
            if char in brackets:
                stack.append((char, brackets[char], i))
            elif char in brackets.values():
                if not stack:
                    return {
                        'balanced': False,
                        'details': f'Unexpected closing bracket "{char}" at position {i}'
                    }
                open_char, expected_close, _ = stack.pop()
                if char != expected_close:
                    return {
                        'balanced': False,
                        'details': f'Mismatched bracket: expected "{expected_close}" but got "{char}" at position {i}'
                    }

        if stack:
            unclosed = ', '.join([f'"{item[0]}" at position {item[2]}' for item in stack])
            return {
                'balanced': False,
                'details': f'Unclosed brackets: {unclosed}'
            }

        return {'balanced': True, 'details': None}

    @staticmethod
    def _has_proper_export(code: str) -> bool:
        """Check if code has a proper export statement."""
        # Look for common export patterns
        export_patterns = [
            r'export\s+(?:default\s+)?function\s+Component',
            r'export\s+default\s+Component',
            r'export\s+{\s*Component\s*}',
        ]

        for pattern in export_patterns:
            if re.search(pattern, code):
                return True

        return False

    @staticmethod
    def _detect_truncation_patterns(code: str) -> Optional[str]:
        """
        Detect common truncation patterns.

        Returns:
            Issue description if truncation detected, None otherwise
        """
        code_stripped = code.strip()

        # Check for incomplete statements at the end
        # Note: String literal check removed due to false positives
        # (bracket balance check is sufficient for most truncation cases)
        truncation_patterns = [
            (r'\w+\s*=\s*$', 'Code ends with incomplete assignment'),
            (r'function\s+\w+\s*\([^)]*$', 'Code ends with incomplete function declaration'),
            (r'<\w+[^>]*$', 'Code ends with incomplete JSX tag'),
            (r'//.*$', None),  # Single line comment is OK
            (r'/\*(?!.*\*/)', 'Code ends with unclosed block comment'),
        ]

        for pattern, message in truncation_patterns:
            if message and re.search(pattern, code_stripped):
                return message

        return None

    @staticmethod
    def detect_truncation_type(code: str) -> str:
        """
        Classify truncation type for more specific error reporting.

        Returns:
            'not_truncated', 'bracket_truncation', 'statement_truncation', or 'unknown_truncation'
        """
        check_result = CodeChecker.check_code_completeness(code)

        if check_result['is_complete']:
            return 'not_truncated'

        if check_result['issue_type'] != 'truncated':
            return 'not_truncated'

        details = check_result['issue_details']

        if 'bracket' in details.lower() or 'unclosed' in details.lower():
            return 'bracket_truncation'
        elif 'incomplete' in details.lower() or 'missing' in details.lower():
            return 'statement_truncation'
        else:
            return 'unknown_truncation'
