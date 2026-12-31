"""Bounded local extraction from explicitly selected, trusted documents.

No network, macros, OCR or subprocesses. File size and output limits are not
an OS sandbox: only parse trusted inputs, particularly with the PDF parser.
"""
from dataclasses import dataclass
from pathlib import Path
import re
import stat
import zipfile
import xml.etree.ElementTree as ET

from bezzbrainos.storage.knowledge import MAX_IMPORTED_TEXT

MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_XML_BYTES = 8 * 1024 * 1024
MAX_PAGES = 1500
MAX_SECTIONS = 20000
SUPPORTED = {'.txt', '.md', '.markdown', '.docx', '.pdf'}
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


@dataclass(frozen=True)
class ExtractedDocument:
    title: str
    source_name: str
    source_type: str
    sections: tuple
    warnings: str = ''


def local_path(argument):
    value = argument.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
        value = value[1:-1]
    if not value:
        raise ValueError('Provide a local file path; paths with spaces may be quoted.')
    return Path(value).expanduser()


def text_sections(text, markdown=False):
    # Locations are physical line ranges, not inferred printed page numbers.
    block, start, heading, fenced = [], 1, '', None
    for number, line in enumerate(text.splitlines(), 1):
        fence = re.match(r'^\s{0,3}(`{3,}|~{3,})', line) if markdown else None
        is_heading = markdown and fenced is None and re.match(r'^\s{0,3}#{1,6}\s+(.+)', line)
        if block and (is_heading or len(block) >= 50):
            yield _location(start, number-1, heading), '\n'.join(block)
            block, start = [], number
        if is_heading:
            heading = is_heading[1].strip()[:100]
        if fence:
            marker = fence[1]
            if fenced is None:
                fenced = marker
            elif marker[0] == fenced[0] and len(marker) >= len(fenced):
                fenced = None
        block.append(line)
    if block:
        yield _location(start, start+len(block)-1, heading), '\n'.join(block)


def _location(start, end, heading):
    return f'Lines {start}–{end}' + (f' | {heading}' if heading else '')


def docx_sections(stream):
    with zipfile.ZipFile(stream) as archive:
        matches = [i for i in archive.infolist() if i.filename == 'word/document.xml']
        if len(matches) != 1 or matches[0].file_size > MAX_XML_BYTES:
            raise ValueError('DOCX main document is missing, ambiguous or exceeds the XML limit.')
        with archive.open(matches[0]) as member:
            raw = member.read(MAX_XML_BYTES+1)
    if len(raw) > MAX_XML_BYTES:
        raise ValueError('DOCX main document exceeds the XML limit.')
    # Only UTF-8 OOXML. Reject DTD/entity declarations before XML parsing.
    xml = raw.decode('utf-8-sig')
    if re.search(r'<!\s*(?:DOCTYPE|ENTITY)\b', xml, re.I) or '\x00' in xml:
        raise ValueError('DOCX DTD/entity declarations and NUL bytes are not supported.')
    root = ET.fromstring(xml)
    body = root.find(W+'body')
    if body is None:
        raise ValueError('DOCX body not found.')
    heading = ''
    paragraph, table = 0, 0
    for child in body:
        if child.tag == W+'p':
            paragraph += 1
            text = ''.join(n.text or '' for n in child.iter(W+'t'))
            style = child.find(f'{W}pPr/{W}pStyle')
            if style is not None and style.get(W+'val', '').casefold().startswith(('heading', 'titolo')):
                heading = text.strip()[:100]
            yield f'Paragraph {paragraph}' + (f' | {heading}' if heading else ''), text
        elif child.tag == W+'tbl':
            table += 1
            for row, tr in enumerate(child.findall(W+'tr'), 1):
                cells = [' '.join(''.join(n.text or '' for n in p.iter(W+'t')) for p in tc.iter(W+'p')) for tc in tr.findall(W+'tc')]
                yield f'Table {table}, row {row}', ' | '.join(cells)


def pdf_sections(stream):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError('PDF import requires optional pypdf. Install it in the BezzBrainOS virtual environment.') from exc
    reader = PdfReader(stream, strict=False)
    if reader.is_encrypted:
        raise ValueError('Encrypted PDF is not supported.')
    if len(reader.pages) > MAX_PAGES:
        raise ValueError(f'PDF exceeds the {MAX_PAGES}-page limit.')
    for number, page in enumerate(reader.pages, 1):
        yield f'Page {number}', page.extract_text() or ''


def extract(path):
    path = Path(path)
    suffix = path.suffix.casefold()
    if suffix not in SUPPORTED:
        raise ValueError('Supported documents: TXT, Markdown, DOCX and PDF.')
    if path.is_symlink() or not path.is_file():
        raise ValueError('Choose an existing regular local file, not a symbolic link.')
    try:
        with path.open('rb') as stream:
            import os
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_FILE_BYTES:
                raise ValueError('Document must be a regular file of at most 25 MiB.')
            if suffix in ('.txt', '.md', '.markdown'):
                text = stream.read(MAX_FILE_BYTES+1)
                if len(text) > MAX_FILE_BYTES:
                    raise ValueError('Document exceeds the file limit.')
                sections = text_sections(text.decode('utf-8-sig'), suffix != '.txt')
            elif suffix == '.docx':
                sections = docx_sections(stream)
            else:
                sections = pdf_sections(stream)
            result, total, empty = [], 0, 0
            for index, (location, text) in enumerate(sections, 1):
                if index > MAX_SECTIONS:
                    raise ValueError('Too many document sections.')
                text = text.strip()
                if not text:
                    empty += 1
                    continue
                if '\x00' in text:
                    raise ValueError('Extracted text contains NUL bytes.')
                total += len(text) + 2
                if total > MAX_IMPORTED_TEXT:
                    raise ValueError('Extracted text exceeds the 2,000,000-character limit; split the document.')
                result.append((location, text))
    except (OSError, UnicodeError, zipfile.BadZipFile, ET.ParseError, RuntimeError) as exc:
        raise ValueError('Cannot extract this document. Check format, permissions and encoding.') from exc
    except Exception as exc:
        if suffix == '.pdf' and not isinstance(exc, ValueError):
            raise ValueError('PDF extraction failed; use a trusted readable text PDF.') from exc
        raise
    if not result:
        raise ValueError('No extractable text. Scanned/image-only documents require external OCR.')
    warnings = []
    if suffix == '.pdf':
        warnings.append('Text extraction only; page numbers are physical PDF pages. Layout, images and formulas may be incomplete.')
        if empty:
            warnings.append(f'{empty} page(s) had no extractable text.')
    elif suffix == '.docx':
        warnings.append('Main-body paragraphs and table rows only; images, headers, footnotes and rendered page numbers are not extracted.')
    return ExtractedDocument(path.stem, path.name, suffix.lstrip('.'), tuple(result), ' '.join(warnings))
