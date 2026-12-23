"""The literature library: download, extract, tier, screen, index and search sources.

Run as: uv run python -I -m ti.tools.library <command>

Three parts, used in this order, shared by every study:
    collect/    gets material into a library and extracts its text
    catalogue/  keeps the ledger and the status of every source
    search/     finds evidence in a finished library
`paths.py` holds where a library keeps each kind of file; `cli.py` is the one command line.
"""
