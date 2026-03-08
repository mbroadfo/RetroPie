# Copilot Skills for RetroPie Project

This file contains project-specific guidelines and reminders for GitHub Copilot when working in this repository.

## Code Quality Standards

### Always Check for Errors Before Completion

**Critical Rule:** Before marking any task as complete or responding to the user, ALWAYS verify:

1. **No Linting Errors** - Check the Problems panel for any linting issues
   - Run `get_errors` tool on files you've modified
   - For Python files: Ensure no Pylance errors
   - For Markdown files: Ensure no markdownlint errors (MD009, MD012, MD018, MD029, etc.)

2. **No Syntax Errors** - Verify code compiles/parses correctly
   - Python: Run `python -m py_compile` on scripts
   - Markdown: Run `npx markdownlint` if available

3. **Type Hints (Python)** - All functions should have proper type hints
   - Import `from typing import` as needed (Dict, List, etc.)
   - Explicitly type all variables when type inference is ambiguous

### Markdown Best Practices

**Common Issues to Avoid:**

- **MD009 (no-trailing-spaces)**: Remove all trailing spaces from lines
- **MD012 (no-multiple-blanks)**: Use only one blank line between sections
- **MD018 (no-missing-space-atx)**: Always add space after `#` in headings (e.g., `### Title` not `###Title`)
- **MD029 (ol-prefix)**: Ordered lists should use sequential numbering (1, 2, 3) within each list section

### Project-Specific Guidelines

#### RetroPie Configuration Files

- Document data sources (e.g., "Official MAME 2003 database")
- Include file paths for reference (e.g., `/opt/retropie/libretrocores/lr-mame2003/metadata/mame2003.xml`)
- Always validate compatibility percentages with actual data

#### Control Panel Analysis

- Hardware inventory must match user's actual components
- Button counts and color codes must be accurate
- Success rates should be calculated, not estimated
- Cross-reference with actual ROM inventory files

#### Python Scripts

- Include docstrings for all functions
- Use type hints for parameters and return values
- Explicitly type local variables where type inference is unclear
- Add error handling for file operations and parsing
- Use `Any` from `typing` for external library types (e.g., BeautifulSoup) when type stubs aren't installed
- Always use `Any` not `any` for type annotations
- Wrap external library imports in try/except with helpful error messages

## Workflow Checklist

Before completing any task:

- [ ] Run `get_errors` on all modified files
- [ ] Verify no linting errors in Problems panel
- [ ] Test code/scripts if applicable
- [ ] Check markdown files with markdownlint
- [ ] Verify type hints in Python files
- [ ] Ensure documentation is accurate and complete

## Remember

**Quality over speed** - The user prefers correct, error-free work over fast but flawed output. Taking 30 seconds to verify no errors remain is always worth it.

---

*Last Updated: March 1, 2026*
