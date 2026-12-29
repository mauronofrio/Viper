"""As in CPython, whose own code this is, but without the source lines, which a compiled program does not contain:
they are shown only for files that a program reads through linecache itself."""
import builtins
import itertools
import sys

_cpython_ = """__all__ print_list format_list print_tb format_tb extract_tb _cause_message _context_message _Sentinel _sentinel _parse_value_tb
print_exception BUILTIN_EXCEPTION_LIMIT format_exception format_exception_only _format_final_exc_line _safe_string
print_exc format_exc print_last print_stack format_stack extract_stack clear_frames FrameSummary walk_stack walk_tb _RECURSIVE_CUTOFF
StackSummary _ExceptionPrintContext TracebackException _MAX_CANDIDATE_ITEMS _MAX_STRING_SIZE _MOVE_COST _CASE_COST _substitution_cost
_compute_suggestion_error _levenshtein_distance"""


class ANSIColors:
    __module__ = "_colorize"
    BOLD_GREEN, BOLD_MAGENTA, BOLD_RED, GREEN, GREY = "\x1b[1;32m", "\x1b[1;35m", "\x1b[1;31m", "\x1b[32m", "\x1b[90m"
    MAGENTA, RED, RESET, YELLOW = "\x1b[35m", "\x1b[31m", "\x1b[0m", "\x1b[33m"


def _print_exception_bltin(exc, /):
    import _colorize
    file = sys.stderr if sys.stderr is not None else sys.__stderr__
    return print_exception(exc, limit=BUILTIN_EXCEPTION_LIMIT, file=file, colorize=_colorize.can_colorize(file=file))


def _is_sequence(x):      # one of another type needs its module, which is then loaded
    abc = sys.modules.get("_collections_abc")
    return isinstance(x, (list, tuple, range)) or abc is not None and isinstance(x, abc.Sequence)


def _warn(text):          # there is no one to tell if the module is not loaded
    warnings = sys.modules.get("warnings")
    if warnings is not None:
        warnings.warn(text, DeprecationWarning, stacklevel=3)


def _getline(filename, lineno):
    cache = sys.modules.get("linecache")
    return cache.getline(filename, lineno) if cache is not None else ""


def _indent(text, prefix):
    return "".join([prefix + line for line in text.splitlines(True)])


def _walk_tb_with_full_positions(tb):
    while tb is not None:
        yield tb.tb_frame, (tb.tb_lineno, None, None, None)
        tb = tb.tb_next
