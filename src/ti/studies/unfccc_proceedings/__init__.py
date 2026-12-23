"""Part two of the COP31 study: the session documents of the negotiations.

Steps, each one command (``python -m ti.studies.unfccc_proceedings <step>``):

collect   download the UNFCCC session-document index and the files it lists
extract   turn each PDF into text, page by page
segment   split each text into numbered paragraphs, options and bracketed passages
diff      line each version of a text up with the next and list what changed

Raw downloads go to ``<study>/data/raw/proceedings/`` and are never edited.
Everything derived goes to ``<study>/data/processed/proceedings/``.
"""
