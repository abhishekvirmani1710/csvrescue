"""csvrescue: find and undo the damage spreadsheets do to CSV files."""

from .compare import Change, Comparison, compare
from .scan import Finding, scan
from .table import Table, TableError, read_table

__version__ = "0.1.1"
__all__ = ["Change", "Comparison", "Finding", "Table", "TableError", "compare",
           "read_table", "scan", "__version__"]
