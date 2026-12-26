"""Documents that are made from the notes of a course: handbook, cheat sheet, references and more.

`base.py` says what a kind of document and a file format are, `kinds.py` and `formats.py` hold the built-in ones, and
`shelf.py` keeps the documents, their chapters and the person's changes.
"""

from .base import Chapter, Course, DocumentFormat, DocumentKind, Finished

__all__ = ["Chapter", "Course", "DocumentFormat", "DocumentKind", "Finished"]
