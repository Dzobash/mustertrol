"""Document metadata: findings name places only; values never leave this module."""
import io
import re
import struct
import zipfile
import zlib
import xml.etree.ElementTree as ET

# Bounds keep hostile archives and PDFs bounded in time and memory. The PDF
# stream caps bound size, count, ratio and total work, and so bound time.
MAX_PARTS = 5000
MAX_PART_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_STREAM_BYTES = 64 * 1024 * 1024
MAX_PDF_OBJECTS = 20000
MAX_PDF_STREAMS = 2000
MAX_PDF_INFLATED = 256 * 1024 * 1024
MAX_PDF_RATIO = 1000

_DC = "http://purl.org/dc/elements/1.1/"
_DCTERMS = "http://purl.org/dc/terms/"
_CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
_CUSTOM = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
_APP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
_WML = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_META = "urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
_CONFIG = "urn:oasis:names:tc:opendocument:xmlns:config:1.0"
_OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
_TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
_ODF_MIME = b"application/vnd.oasis.opendocument"


def _q(uri, local):
    return "{" + uri + "}" + local


_CONFIG_ITEM = _q(_CONFIG, "config-item")
_CONFIG_NAME = _q(_CONFIG, "name")

# Each table maps an element tag to (kind, where, strippable).
_OOXML_CORE = {
    _q(_DC, "creator"): ("author", "docProps/core.xml dc:creator", True),
    _q(_CP, "lastModifiedBy"): ("author", "docProps/core.xml cp:lastModifiedBy", True),
    _q(_DCTERMS, "created"): ("date", "docProps/core.xml dcterms:created", True),
    _q(_DCTERMS, "modified"): ("date", "docProps/core.xml dcterms:modified", True),
    _q(_CP, "lastPrinted"): ("date", "docProps/core.xml cp:lastPrinted", True),
    _q(_CP, "revision"): ("custom", "docProps/core.xml cp:revision", True),
    _q(_CP, "keywords"): ("custom", "docProps/core.xml cp:keywords", True),
    _q(_CP, "contentStatus"): ("custom", "docProps/core.xml cp:contentStatus", True),
}
_OOXML_APP = {
    _q(_APP, "Company"): ("organisation", "docProps/app.xml Company", True),
    _q(_APP, "Manager"): ("organisation", "docProps/app.xml Manager", True),
    _q(_APP, "TotalTime"): ("custom", "docProps/app.xml TotalTime", True),
    _q(_APP, "Template"): ("custom", "docProps/app.xml Template", True),
    _q(_APP, "HyperlinkBase"): ("custom", "docProps/app.xml HyperlinkBase", True),
}
_OOXML_CUSTOM = {_q(_CUSTOM, "property"): ("custom", "docProps/custom.xml cp:property", True)}
_OOXML_SETTINGS = {_q(_WML, "attachedTemplate"): ("software-path", "word/settings.xml w:attachedTemplate", True)}
_OOXML_TRACKED = {_q(_WML, "ins"): "w:ins", _q(_WML, "del"): "w:del",
                  _q(_WML, "moveFrom"): "w:moveFrom", _q(_WML, "moveTo"): "w:moveTo"}
_ODF_META = {
    _q(_META, "initial-creator"): ("author", "meta.xml meta:initial-creator", True),
    _q(_DC, "creator"): ("author", "meta.xml dc:creator", True),
    _q(_META, "printed-by"): ("author", "meta.xml meta:printed-by", True),
    _q(_META, "creation-date"): ("date", "meta.xml meta:creation-date", True),
    _q(_DC, "date"): ("date", "meta.xml dc:date", True),
    _q(_META, "print-date"): ("date", "meta.xml meta:print-date", True),
    _q(_META, "editing-cycles"): ("custom", "meta.xml meta:editing-cycles", True),
    _q(_META, "editing-duration"): ("custom", "meta.xml meta:editing-duration", True),
    _q(_META, "user-defined"): ("custom", "meta.xml meta:user-defined", True),
    _q(_META, "template"): ("software-path", "meta.xml meta:template", True),
}
_ODF_PRINTERS = ("PrinterName", "PrinterSetup")
_ODF_ANNOTATION = _q(_OFFICE, "annotation")
_ODF_TRACKED = _q(_TEXT, "tracked-changes")

_MS_ZIP_SUFFIXES = (".docx", ".docm", ".dotx", ".dotm", ".xlsx", ".xlsm", ".xltx", ".xltm",
                    ".xlam", ".pptx", ".pptm", ".potx", ".potm", ".ppsx", ".ppsm", ".sldx", ".sldm")
_ODF_ZIP_SUFFIXES = (".odt", ".ods", ".odp", ".odg", ".odm", ".odi", ".odf",
                     ".ott", ".ots", ".otp", ".otg")
_OLD_OFFICE_SUFFIXES = (".doc", ".xls", ".ppt")
_EMBEDDING_DIRS = ("word/embeddings/", "xl/embeddings/", "ppt/embeddings/")
_ODF_EMBEDDINGS = re.compile(r"(Object \d+/)")
# A drive letter takes either slash; it must not follow a letter or digit,
# as the end of a URL scheme does (ftp://). Schemes ending in - . + are rare.
_EXTERNAL_PATH = re.compile(r"~[/\\]|(?<![a-z0-9])[a-z]:[\\/]|/users/|\\users\\|/home/")

_LOCAL_SIG = b"PK\x03\x04"
_CENTRAL_SIG = b"PK\x01\x02"
_EOCD_SIG = b"PK\x05\x06"
_DESCRIPTOR_SIG = b"PK\x07\x08"
_LOCAL_SIG_INT = 0x04034b50
_CENTRAL_SIG_INT = 0x02014b50
_EOCD_SIG_INT = 0x06054b50
_OLE2_MAGIC = b"\xd0\xcf\x11\xe0"
_OLE2_ROW = ("fail", "unsupported", "old Office format: save as .docx/.xlsx/.pptx or PDF first")
_PDF_HEADER = b"%PDF-"
_PDF_VERSION = re.compile(rb"%PDF-[0-9]+\.[0-9]+")
_PDF_OBJECT = re.compile(rb"(\d+)\s+\d+\s+obj\b")
_PDF_STREAM = re.compile(rb"stream(?:\r\n|\n)")
_PDF_PREV = re.compile(rb"/Prev\s+[1-9]")
_PDF_TRAILER = re.compile(rb"trailer\b")
_PDF_DICT_START = re.compile(rb"\s*<<")
_PDF_XREF_TYPE = re.compile(rb"/Type\s*/XRef\b")
_PDF_T_KEY = re.compile(rb"/T\b")
_PDF_OBJSTM = re.compile(rb"/Type\s*/ObjStm\b")
_PDF_FIRST = re.compile(rb"/First\s+(\d+)")
_PDF_COUNT = re.compile(rb"/N\s+(\d+)")
_PDF_INDIRECT = re.compile(rb"\d+\s+\d+\s+R\b")
_PDF_NAME_ESCAPE = re.compile(rb"#([0-9A-Fa-f]{2})")
_PDF_INSPECTED_FILTERS = (b"/FlateDecode", b"/DCTDecode")
_PDF_SCANNED_FILTERS = (b"/JBIG2Decode", b"/CCITTFaxDecode")
# Anchored to /Subtype: an object stream can hold a page whose
# /ProcSet [/PDF /Text] would otherwise look like a /Text annotation.
_PDF_ANNOT_SUBTYPES = re.compile(rb"/Subtype[\s\x00]*(?:%[^\r\n]*[\r\n][\s\x00]*)*/(?:Text|Link|3D|FreeText|Line|Square|Circle|Polygon|PolyLine|"
                                 rb"Highlight|Underline|Squiggly|StrikeOut|Stamp|Caret|Ink|"
                                 rb"Popup|FileAttachment|Sound|Movie|Screen|PrinterMark|"
                                 rb"TrapNet|Watermark|RichMedia|Redact)\b")
_PDF_WS = b" \t\r\n\x0c\x00"
_PDF_STRING_KEYS = ((b"/Author", ("fail", "author", "PDF Info /Author")),
                    (b"/Keywords", ("fail", "custom", "PDF Info /Keywords")))
_PDF_PATH_KEYS = (b"/Creator", b"/Producer")
_PDF_DATE_KEYS = ((b"/CreationDate", ("warn", "date", "PDF Info /CreationDate")),
                  (b"/ModDate", ("warn", "date", "PDF Info /ModDate")))
_XMP_SPECIFIC = ((b"dc:creator", ("fail", "author", "PDF XMP dc:creator")),
                (b"pdf:Author", ("fail", "author", "PDF XMP pdf:Author")),
                (b"xmpMM:History", ("fail", "earlier-version", "PDF XMP xmpMM:History")))
_XMP_ROWS = {row for _marker, row in _XMP_SPECIFIC}
_XMP_PACKET = b"adobe:ns:meta/"

_IMAGES = None  # None: not attempted yet, False: absent, otherwise the module.


class _Unsafe(Exception):
    """The input cannot be handled safely; findings report it as unreadable."""


def handles(path, data):
    return _document_kind(path, data) is not None


def findings(path, data):
    data = bytes(data)
    kind = _document_kind(path, data)
    if kind is None:
        return []
    if kind == "pdf":
        return _pdf_findings(data)
    if kind == "ole2":
        return [_OLE2_ROW]
    if kind == "mismatch":
        return [("fail", "unreadable", _claimed_label(path))]
    return _zip_findings(kind, data)


def strip(path, data):
    data = bytes(data)
    kind = _document_kind(path, data)
    if kind is None:
        raise ValueError("not a document type handled here")
    if kind == "pdf":
        raise ValueError("PDF metadata is not rewritten here; export a clean copy from the PDF program")
    if kind == "ole2":
        raise ValueError(_OLE2_ROW[2])
    if kind == "mismatch":
        raise ValueError("file content does not match a readable " + _claimed_label(path))
    try:
        parts = _read_parts(data, strict=True)
        edits = _document_edits(kind, parts)
        images = _images_module()
        if images is not None:
            for name, blob in parts:
                if _is_embedded(name) or not images.handles(name, blob):
                    continue
                try:
                    cleaned = images.strip(name, blob)
                except ValueError:
                    raise
                except Exception as exc:
                    raise ValueError("cannot safely strip embedded image " + name) from exc
                if cleaned != blob:
                    edits[name] = cleaned
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("cannot safely strip this document") from exc
    if not edits:
        return data
    result = _rewrite_zip(data, edits)
    _verify_rewrite(result, edits)
    return result


def _images_module():
    # The image module may be absent; this module still reports document findings.
    global _IMAGES
    if _IMAGES is not None:
        return _IMAGES or None
    try:
        import metadata_images
        _IMAGES = metadata_images
    except Exception:
        _IMAGES = False
    return _IMAGES or None


def _suffix(path):
    name = str(path).rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    if "." not in name:
        return ""
    return "." + name.rsplit(".", 1)[-1].lower()


def _claimed_label(path):
    suffix = _suffix(path)
    if suffix == ".pdf":
        return "PDF"
    if suffix in _ODF_ZIP_SUFFIXES:
        return "ODF zip"
    return "OOXML zip"


def _is_pdf(data):
    if data.startswith(_PDF_HEADER):
        return True
    # The header may follow a few leading bytes, but a version marker quoted
    # in text is not a PDF: the indirect-object syntax must be present too.
    return _PDF_VERSION.search(data[:1024]) is not None and _PDF_OBJECT.search(data) is not None


def _document_kind(path, data):
    if _is_pdf(data):
        return "pdf"
    if data[:4] == _OLE2_MAGIC:
        return "ole2"
    suffix = _suffix(path)
    hinted = (suffix in _MS_ZIP_SUFFIXES or suffix in _ODF_ZIP_SUFFIXES
              or suffix in _OLD_OFFICE_SUFFIXES or suffix == ".pdf")
    if data[:4] != _LOCAL_SIG:
        return "mismatch" if hinted else None
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        names = archive.namelist()
    except Exception:
        return "mismatch" if hinted else None
    if "[Content_Types].xml" in names:
        return "ooxml"
    try:
        if (archive.getinfo("mimetype").file_size <= 4096
                and archive.read("mimetype").startswith(_ODF_MIME)):
            return "odf"
    except Exception:
        pass
    return "mismatch" if hinted else None


def _decode_name(raw, flags):
    if flags & 0x800:
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("cp437")
    return raw.decode("cp437")


def _read_parts(data, strict=False):
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except Exception as exc:
        raise _Unsafe("zip parse") from exc
    infos = archive.infolist()
    if len(infos) > MAX_PARTS:
        raise _Unsafe("too many zip entries")
    total = 0
    for info in infos:
        if info.flag_bits & 0x1:
            raise _Unsafe("encrypted zip entry")
        total += info.file_size
        if info.file_size > MAX_PART_BYTES or total > MAX_TOTAL_BYTES:
            raise _Unsafe("zip entry larger than the limit")
    parts = []
    names = set()
    for info in infos:
        if strict and info.filename in names:
            raise _Unsafe("duplicate zip entry")
        names.add(info.filename)
        try:
            blob = archive.read(info)
        except Exception as exc:
            raise _Unsafe("unreadable zip entry") from exc
        parts.append((info.filename, blob))
    return parts


def _parse_xml(blob):
    try:
        return ET.fromstring(blob)
    except Exception as exc:
        raise _Unsafe("xml parse") from exc


def _table_scan(root, table):
    found = []
    for element in root.iter():
        hit = table.get(element.tag)
        if hit is not None:
            found.append(("fail", hit[0], hit[1]))
    return found


def _comment_part(name):
    lowered = name.lower()
    if not lowered.endswith(".xml"):
        return False
    return any("comment" in segment or segment.rsplit(".", 1)[0] in ("people", "persons")
               for segment in lowered.split("/"))


def _is_embedded(name):
    return name.startswith(_EMBEDDING_DIRS) or bool(_ODF_EMBEDDINGS.match(name))


def _embedded_findings(parts):
    out = []
    seen = set()
    for name, _blob in parts:
        if not _is_embedded(name):
            continue
        match = _ODF_EMBEDDINGS.match(name)
        key = match.group(1) if match else name
        if key not in seen:
            seen.add(key)
            out.append(("fail", "embedded-file", key))
    return out


def _is_relationship(element):
    tag = element.tag
    return isinstance(tag, str) and (tag == "Relationship" or tag.endswith("}Relationship"))


def _external_path_target(target):
    """True for file:, drive, UNC and home targets; web links never count."""
    lowered = target.lower()
    if lowered.startswith(("http:", "https:", "mailto:")):
        return False
    return lowered.startswith(("file:", "\\\\")) or _EXTERNAL_PATH.search(lowered) is not None


def _rels_target_finding(name, element):
    target = element.get("Target") or ""
    attached = (element.get("Type") or "").endswith("/attachedTemplate")
    out = []
    if attached and target:
        out.append(("fail", "software-path", name + " attachedTemplate"))
    if (element.get("TargetMode") or "").lower() == "external" and _external_path_target(target):
        out.append(("fail", "software-path", name + " external target"))
    return out


def _rels_findings(name, blob):
    out = []
    for element in _parse_xml(blob).iter():
        if _is_relationship(element):
            out += _rels_target_finding(name, element)
    return out


def _rels_clear(root):
    changed = 0
    for element in root.iter():
        if _is_relationship(element) and _rels_target_finding("", element):
            element.set("Target", "")
            changed += 1
    return changed


def _ooxml_findings(parts):
    by_name = dict(parts)
    parsed = {}
    out = []
    for name, table in (("docProps/core.xml", _OOXML_CORE), ("docProps/app.xml", _OOXML_APP)):
        blob = by_name.get(name)
        if blob is not None:
            parsed[name] = root = _parse_xml(blob)
            out += _table_scan(root, table)
    custom = by_name.get("docProps/custom.xml")
    if custom is not None:
        parsed["docProps/custom.xml"] = root = _parse_xml(custom)
        if any(element.tag in _OOXML_CUSTOM for element in root.iter()):
            out.append(("fail", "custom", "docProps/custom.xml cp:property"))
    settings = by_name.get("word/settings.xml")
    if settings is not None:
        parsed["word/settings.xml"] = root = _parse_xml(settings)
        if any(element.tag in _OOXML_SETTINGS for element in root.iter()):
            out.append(("fail", "software-path", "word/settings.xml w:attachedTemplate"))
    out += _embedded_findings(parts)
    for name, _blob in parts:
        if not _is_embedded(name) and _comment_part(name):
            out.append(("fail", "comment", name))
    for name, blob in parts:
        if _is_embedded(name) or name in parsed:
            continue
        lowered = name.lower()
        if lowered.endswith(".rels"):
            out += _rels_findings(name, blob)
        elif lowered.endswith(".xml"):
            for element in _parse_xml(blob).iter():
                label = _OOXML_TRACKED.get(element.tag)
                if label is not None:
                    out.append(("fail", "tracked-change", name + " " + label))
    return out


def _odf_findings(parts):
    by_name = dict(parts)
    parsed = {}
    out = []
    meta = by_name.get("meta.xml")
    if meta is not None:
        parsed["meta.xml"] = root = _parse_xml(meta)
        out += _table_scan(root, _ODF_META)
    settings = by_name.get("settings.xml")
    if settings is not None:
        parsed["settings.xml"] = root = _parse_xml(settings)
        for element in root.iter():
            if element.tag == _CONFIG_ITEM and element.get(_CONFIG_NAME) in _ODF_PRINTERS:
                out.append(("fail", "device", "settings.xml " + element.get(_CONFIG_NAME)))
    out += _embedded_findings(parts)
    for name, blob in parts:
        if _is_embedded(name) or not name.lower().endswith(".xml") or name in parsed:
            continue
        for element in _parse_xml(blob).iter():
            if element.tag == _ODF_ANNOTATION:
                out.append(("fail", "comment", name + " office:annotation"))
            elif element.tag == _ODF_TRACKED:
                out.append(("fail", "tracked-change", name + " text:tracked-changes"))
    return out


def _image_findings(parts, images):
    out = []
    for name, blob in parts:
        if _is_embedded(name):
            continue
        try:
            if images.handles(name, blob):
                for level, kind, where in images.findings(name, blob):
                    out.append((level, kind, name + ": " + where))
        except Exception:
            out.append(("fail", "unreadable", name))
    return out


def _zip_findings(kind, data):
    label = "OOXML zip" if kind == "ooxml" else "ODF zip"
    try:
        parts = _read_parts(data)
        out = _ooxml_findings(parts) if kind == "ooxml" else _odf_findings(parts)
        images = _images_module()
        if images is not None:
            out += _image_findings(parts, images)
        return list(dict.fromkeys(out))
    except _Unsafe:
        return [("fail", "unreadable", label)]


def _document_edits(kind, parts):
    by_name = dict(parts)
    edits = {}
    if kind == "ooxml":
        for name, table in (("docProps/core.xml", _OOXML_CORE), ("docProps/app.xml", _OOXML_APP),
                            ("docProps/custom.xml", _OOXML_CUSTOM), ("word/settings.xml", _OOXML_SETTINGS)):
            blob = by_name.get(name)
            if blob is None:
                continue
            new = _edit_xml(blob, lambda root, table=table: _remove_matching(
                root, lambda child, table=table: child.tag in table))
            if new is not None:
                edits[name] = new
        for name, blob in parts:
            if not _is_embedded(name) and name.lower().endswith(".rels"):
                new = _edit_xml(blob, _rels_clear)
                if new is not None:
                    edits[name] = new
    else:
        meta = by_name.get("meta.xml")
        if meta is not None:
            new = _edit_xml(meta, lambda root: _remove_matching(
                root, lambda child: child.tag in _ODF_META))
            if new is not None:
                edits["meta.xml"] = new
        settings = by_name.get("settings.xml")
        if settings is not None:
            new = _edit_xml(settings, lambda root: _remove_matching(
                root, lambda child: child.tag == _CONFIG_ITEM and
                child.get(_CONFIG_NAME) in _ODF_PRINTERS))
            if new is not None:
                edits["settings.xml"] = new
    return edits


def _remove_matching(root, predicate):
    removed = 0
    for parent in list(root.iter()):
        for index, child in enumerate(list(parent)):
            if predicate(child):
                _absorb_tail(parent, child, index)
                parent.remove(child)
                removed += 1
    return removed


def _absorb_tail(parent, child, index):
    if not child.tail:
        return
    if index:
        previous = parent[index - 1]
        previous.tail = (previous.tail or "") + child.tail
    else:
        parent.text = (parent.text or "") + child.tail


def _register_prefixes(blob):
    for match in re.finditer(rb"xmlns:([A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*[\"']([^\"']*)[\"']", blob):
        ET.register_namespace(match.group(1).decode("ascii", "replace"),
                              match.group(2).decode("utf-8", "replace"))
    match = re.search(rb"xmlns\s*=\s*[\"']([^\"']*)[\"']", blob)
    if match:
        ET.register_namespace("", match.group(1).decode("utf-8", "replace"))


def _edit_xml(blob, plan):
    _register_prefixes(blob)
    root = _parse_xml(blob)
    try:
        if not plan(root):
            return None
        text = ET.tostring(root, encoding="unicode")
    except RecursionError as exc:
        raise _Unsafe("xml too deep to rewrite") from exc
    return (_declaration(blob).decode("utf-8") + _restore_declarations(blob, text)).encode("utf-8")


def _declaration(blob):
    match = re.match(rb"\s*(<\?xml[^>]*\?>)([\r\n\t ]*)", blob)
    if match is None:
        return b""
    declaration = match.group(1)
    encoding = re.search(rb"encoding\s*=\s*[\"']([^\"']*)[\"']", declaration)
    if encoding and encoding.group(1).strip().lower() not in (b"utf-8", b"utf8"):
        declaration = b"<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
    return declaration + match.group(2)


def _tag_end(text, start):
    quote = None
    for index in range(start, len(text)):
        char = text[index]
        if quote is not None:
            if char == quote:
                quote = None
        elif char in "\"'":
            quote = char
        elif char == ">":
            return index
    raise _Unsafe("start tag end")


def _xmlns_by_prefix(region):
    declarations = {}
    for match in re.finditer(r"xmlns(?::([A-Za-z_][A-Za-z0-9_.-]*))?\s*=\s*(?:\"[^\"]*\"|'[^']*')",
                             region):
        declarations.setdefault(match.group(1) or "", match.group(0))
    return declarations


def _restore_declarations(blob, text):
    try:
        raw = blob.decode("utf-8")
    except UnicodeDecodeError:
        return text
    head = re.search(r"<[A-Za-z_]", raw)
    if head is None:
        return text
    original = _xmlns_by_prefix(raw[head.start():_tag_end(raw, head.start()) + 1])
    head = re.search(r"<[A-Za-z_]", text)
    if head is None:
        return text
    end = _tag_end(text, head.start())
    region = text[head.start():end]
    missing = [declaration for prefix, declaration in original.items()
               if prefix not in _xmlns_by_prefix(region)]
    if not missing:
        return text
    insert = end - 1 if region.endswith("/") else end
    return text[:insert] + " " + " ".join(missing) + text[insert:]


def _reject_zip64_extra(extra):
    index = 0
    while index + 4 <= len(extra):
        kind, size = struct.unpack_from("<HH", extra, index)
        if kind == 0x0001:
            raise _Unsafe("zip64 entries")
        index += 4 + size


def _rewrite_zip(data, edits):
    try:
        return _rewrite_zip_inner(data, edits)
    except _Unsafe as exc:
        raise ValueError("cannot safely rewrite this archive: " + str(exc)) from exc
    except (struct.error, IndexError, zlib.error) as exc:
        raise ValueError("cannot safely rewrite this archive") from exc


def _rewrite_zip_inner(data, edits):
    if data[:4] != _LOCAL_SIG:
        raise _Unsafe("local header missing")
    eocd = data.rfind(_EOCD_SIG)
    if eocd < 0:
        raise _Unsafe("end record missing")
    if eocd >= 20 and data[eocd - 20:eocd - 16] == b"PK\x06\x07":
        raise _Unsafe("zip64 archive")
    (_sig, disk, cd_disk, disk_entries, total_entries, cd_size, cd_offset,
     comment_len) = struct.unpack_from("<IHHHHIIH", data, eocd)
    if disk or cd_disk or disk_entries != total_entries:
        raise _Unsafe("multi disk archive")
    if 0xFFFF in (disk_entries, total_entries) or cd_size == 0xFFFFFFFF or cd_offset == 0xFFFFFFFF:
        raise _Unsafe("zip64 archive")
    if total_entries > MAX_PARTS:
        raise _Unsafe("too many entries")
    comment = data[eocd + 22:eocd + 22 + comment_len]
    if len(comment) != comment_len:
        raise _Unsafe("truncated comment")
    if not 0 <= cd_offset <= len(data) or cd_offset + cd_size > len(data):
        raise _Unsafe("central directory bounds")
    entries = []
    position = cd_offset
    for _entry in range(total_entries):
        if data[position:position + 4] != _CENTRAL_SIG:
            raise _Unsafe("central signature")
        (_sig, made_by, needed, flags, method, mtime, mdate, crc, csize, usize,
         name_len, extra_len, entry_comment_len, entry_disk, _iattr, _eattr,
         offset) = struct.unpack_from("<IHHHHHHIIIHHHHHII", data, position)
        if entry_disk or flags & 0x1:
            raise _Unsafe("unsupported flags")
        raw_name = data[position + 46:position + 46 + name_len]
        raw_extra = data[position + 46 + name_len:position + 46 + name_len + extra_len]
        raw_comment = data[position + 46 + name_len + extra_len:
                           position + 46 + name_len + extra_len + entry_comment_len]
        if len(raw_name) != name_len or len(raw_extra) != extra_len or len(raw_comment) != entry_comment_len:
            raise _Unsafe("central record truncated")
        _reject_zip64_extra(raw_extra)
        entries.append((flags, method, mtime, mdate, crc, csize, usize, made_by, needed,
                        raw_name, raw_extra, raw_comment, offset))
        position += 46 + name_len + extra_len + entry_comment_len
    if position != cd_offset + cd_size:
        raise _Unsafe("central directory size")
    out = bytearray()
    central = bytearray()
    for (flags, method, mtime, mdate, crc, csize, usize, made_by, needed,
         raw_name, raw_extra, raw_comment, offset) in entries:
        if not 0 <= offset < len(data) or data[offset:offset + 4] != _LOCAL_SIG:
            raise _Unsafe("local header missing")
        (_sig, lneeded, lflags, lmethod, ltime, ldate, lcrc, lcsize, lusize,
         name_len, extra_len) = struct.unpack_from("<IHHHHHIIIHH", data, offset)
        lname = data[offset + 30:offset + 30 + name_len]
        lextra = data[offset + 30 + name_len:offset + 30 + name_len + extra_len]
        if len(lname) != name_len or len(lextra) != extra_len:
            raise _Unsafe("local header truncated")
        _reject_zip64_extra(lextra)
        if lmethod != method or lname != raw_name:
            raise _Unsafe("local header mismatch")
        name = _decode_name(raw_name, flags)
        data_start = offset + 30 + name_len + extra_len
        if name in edits:
            content = edits[name]
            payload_crc = zlib.crc32(content) & 0xFFFFFFFF
            if method == 0:
                payload = content
            elif method == 8:
                engine = zlib.compressobj(6, zlib.DEFLATED, -15)
                payload = engine.compress(content) + engine.flush()
            else:
                raise _Unsafe("unsupported compression for an edited part")
            entry_flags = lflags & ~0x8
            lcrc, lcsize, lusize = payload_crc, len(payload), len(content)
            cflags = flags & ~0x8
            ccrc, ccsize, cusize = payload_crc, len(payload), len(content)
        else:
            if data_start + csize > len(data):
                raise _Unsafe("entry data bounds")
            payload = data[data_start:data_start + csize]
            if lflags & 0x8:
                after = data_start + csize
                length = 16 if data[after:after + 4] == _DESCRIPTOR_SIG else 12
                descriptor = data[after:after + length]
                if len(descriptor) != length:
                    raise _Unsafe("data descriptor bounds")
                check = descriptor[4:8] if length == 16 else descriptor[0:4]
                if check != struct.pack("<I", crc):
                    raise _Unsafe("data descriptor mismatch")
                payload += descriptor
            entry_flags = lflags
            cflags = flags
            ccrc, ccsize, cusize = crc, csize, usize
        entry_offset = len(out)
        out += struct.pack("<IHHHHHIIIHH", _LOCAL_SIG_INT, lneeded, entry_flags, method,
                           ltime, ldate, lcrc, lcsize, lusize, name_len, extra_len)
        out += lname + lextra + payload
        central += struct.pack("<IHHHHHHIIIHHHHHII", _CENTRAL_SIG_INT, made_by, needed, cflags,
                               method, mtime, mdate, ccrc, ccsize, cusize,
                               len(raw_name), len(raw_extra), len(raw_comment),
                               0, 0, 0, entry_offset)
        central += raw_name + raw_extra + raw_comment
    eocd_record = struct.pack("<IHHHHIIH", _EOCD_SIG_INT, 0, 0, total_entries, total_entries,
                              len(central), len(out), comment_len)
    return bytes(out) + bytes(central) + eocd_record + comment


def _verify_rewrite(result, edits):
    try:
        parts = _read_parts(result, strict=True)
    except _Unsafe as exc:
        raise ValueError("rewritten archive failed verification") from exc
    by_name = dict(parts)
    for name, blob in edits.items():
        if by_name.get(name) != blob:
            raise ValueError("rewritten part failed verification")


def _pdf_findings(data):
    try:
        return _pdf_scan(data)
    except Exception:
        return [("fail", "unreadable", "PDF")]


def _pdf_scan(data):
    """Marker scan of the raw bytes and every FlateDecode stream, fail closed."""
    if b"/Encrypt" in data:
        raise _Unsafe("encrypted PDF")
    objects = _pdf_objects(data)
    out = []
    if _pdf_earlier(data, objects):
        out.append(("fail", "earlier-version", "PDF"))
    out += _pdf_markers(_pdf_decode_names(data))
    images = _images_module()
    state = {"streams": 0, "inflated": 0, "scanned": False}
    packet = _XMP_PACKET in data
    image_rows = []
    for number, start, end in objects:
        body = _pdf_decode_names(data[start:end])
        content = None
        for kind, blob in _pdf_stream_blobs(data, start, end, state):
            if kind == "image":
                if images is not None:
                    image_rows += _pdf_image_findings(images, number, blob)
            else:
                packet = packet or _XMP_PACKET in blob
                decoded = _pdf_decode_names(blob)
                out += _pdf_markers(decoded)
                body += decoded
                content = blob
        if any(_pdf_annotation(part) for part in _pdf_annotation_units(data, start, end, body, content)):
            out.append(("fail", "comment", "PDF annotation /T"))
    if state["scanned"]:
        out.append(("warn", "unsupported", "scanned image not inspected"))
    if packet and not any(row in _XMP_ROWS for row in out):
        out.append(("warn", "xmp", "PDF XMP"))
    return list(dict.fromkeys(out + image_rows))


def _pdf_objects(data):
    objects = []
    for match in _PDF_OBJECT.finditer(data):
        end = data.find(b"endobj", match.end())
        objects.append((int(match.group(1)), match.start(), len(data) if end < 0 else end + 6))
        if len(objects) > MAX_PDF_OBJECTS:
            raise _Unsafe("too many objects")
    if not objects:
        raise _Unsafe("no objects")
    return objects


def _pdf_earlier(data, objects):
    # Linearization links one earlier xref section without an earlier file
    # version; only updates beyond that count as real incremental updates.
    first = data[objects[0][1]:objects[0][2]]
    return _pdf_prev_count(data, objects) > (1 if b"/Linearized" in first else 0)


def _pdf_prev_count(data, objects):
    """/Prev in trailer and xref stream dictionaries; outlines never count."""
    count = 0
    for match in _PDF_TRAILER.finditer(data):
        if _PDF_DICT_START.match(data, match.end()) is None:
            continue
        stop = data.find(b"startxref", match.end())
        window = data[match.end():] if stop < 0 else data[match.end():stop]
        if _PDF_PREV.search(window):
            count += 1
    for _number, start, end in objects:
        head = _PDF_STREAM.search(data, start, end)
        if head is None:
            continue
        dict_bytes = data[start:head.start()]
        if _PDF_XREF_TYPE.search(dict_bytes) and _PDF_PREV.search(dict_bytes):
            count += 1
    return count


def _pdf_markers(blob):
    out = []
    for marker, row in _PDF_STRING_KEYS:
        if _pdf_key(blob, marker):
            out.append(row)
    out += _pdf_info_paths(blob)
    for marker, row in _PDF_DATE_KEYS:
        if _pdf_key(blob, marker):
            out.append(row)
    if _pdf_key(blob, b"/EmbeddedFiles"):
        out.append(("fail", "embedded-file", "PDF /EmbeddedFiles"))
    for marker, row in _XMP_SPECIFIC:
        if marker in blob:
            out.append(row)
    return out


def _pdf_key(blob, marker):
    """Key presence in decoded bytes, whatever the value form."""
    return re.search(re.escape(marker) + rb"\b", blob) is not None


def _pdf_info_paths(blob):
    out = []
    for marker in _PDF_PATH_KEYS:
        for match in re.finditer(re.escape(marker) + rb"\b\s*", blob):
            value = _pdf_path_value(blob, match.end())
            level = "warn" if value is not None and not _looks_like_path(value) else "fail"
            out.append((level, "software-path", "PDF Info " + marker.decode("ascii")))
    return out


def _pdf_path_value(blob, pos):
    """A decoded direct string value, or None when it cannot be checked cheaply."""
    if _PDF_INDIRECT.match(blob, pos):
        return None
    if blob[pos:pos + 1] == b"(":
        value, _pos = _pdf_literal(blob, pos)
    elif blob[pos:pos + 1] == b"<" and blob[pos + 1:pos + 2] != b"<":
        value, _pos = _pdf_hex(blob, pos + 1)
    else:
        return None
    if value.startswith(b"\xfe\xff"):
        value = value[2:].decode("utf-16-be", "replace").encode("utf-8", "replace")
    return value


def _pdf_decode_names(blob):
    """A copy with #xx name escapes decoded, so hidden keys are still found."""
    if b"#" not in blob:
        return blob
    return _PDF_NAME_ESCAPE.sub(lambda match: bytes([int(match.group(1), 16)]), blob)


def _pdf_annotation_units(data, start, end, body, content):
    """The bodies to judge one at a time: each member of an object stream, or
    the whole object. Judging members alone keeps one member's subtype or
    /Widget from deciding about another; an unreadable stream stays whole."""
    head = _PDF_STREAM.search(data, start, end)
    if head is None or _PDF_OBJSTM.search(data, start, head.start()) is None:
        return [body]
    dict_bytes = data[start:head.start()]
    if content is None:  # no filter: the stream bytes are the content
        content = data[head.end():_stream_stop(data, dict_bytes, head.end(), end)]
    members = _pdf_objstm_members(dict_bytes, content)
    return [body] if members is None else [_pdf_decode_names(member) for member in members]


def _pdf_objstm_members(dict_bytes, content):
    first, count = _PDF_FIRST.search(dict_bytes), _PDF_COUNT.search(dict_bytes)
    if first is None or count is None:
        return None
    first, count = int(first.group(1)), int(count.group(1))
    numbers = content[:first].split()
    if first > len(content) or len(numbers) != 2 * count or not all(n.isdigit() for n in numbers):
        return None
    offsets = [int(n) for n in numbers[1:len(numbers):2]]  # every second token
    if (count < 1 or offsets[0] != 0 or offsets != sorted(offsets)
            or offsets[-1] > len(content) - first):
        return None
    bounds = offsets + [len(content) - first]
    members = [content[first + a:first + b] for a, b in zip(bounds, bounds[1:])]
    # A crafted table could cut one dictionary into pieces so that no piece
    # looks like an annotation. Trust the split only when every member is a
    # whole, balanced object; otherwise the whole stream is judged.
    if any(not member.strip() or not _pdf_whole_object(member) for member in members):
        return None
    return members


def _pdf_whole_object(blob):
    """True when dictionaries in blob open and close in order, outside
    literal strings, hex strings and comments, and nothing is left open."""
    depth, i, end = 0, 0, len(blob)
    while i < end:
        if blob.startswith(b"(", i):  # literal string, nested parentheses, escapes
            level, i = 1, i + 1
            while i < end and level:
                c = blob[i]
                i += 2 if c == 0x5C else 1  # backslash escapes the next byte
                level += (c == 0x28) - (c == 0x29)
            if level:
                return False
        elif blob.startswith(b"%", i):  # comment to end of line
            while i < end and blob[i] not in b"\r\n":
                i += 1
        elif blob.startswith(b"<<", i):
            depth, i = depth + 1, i + 2
        elif blob.startswith(b">>", i):
            depth, i = depth - 1, i + 2
            if depth < 0:
                return False
        elif blob.startswith(b"<", i):  # hex string
            close = blob.find(b">", i + 1)
            if close < 0:
                return False
            i = close + 1
        else:
            i += 1
    return depth == 0


def _pdf_annotation(body):
    """True when an object looks like an annotation with a /T title."""
    if _PDF_T_KEY.search(body) is None:
        return False
    if _PDF_ANNOT_SUBTYPES.search(body):
        return True
    # /Annots (a page's annotation list) is not an annotation.
    return b"/Widget" not in body and re.search(rb"/Annot\b", body) is not None


def _pdf_stream_blobs(data, start, end, state):
    head = _PDF_STREAM.search(data, start, end)
    if head is None:
        return []
    dict_bytes = data[start:head.start()]
    name = _pdf_filter(dict_bytes)
    if name is None:
        return []
    if name in _PDF_SCANNED_FILTERS:
        state["scanned"] = True
        return []
    if name not in _PDF_INSPECTED_FILTERS:
        raise _Unsafe("unsupported stream filter")
    state["streams"] += 1
    if state["streams"] > MAX_PDF_STREAMS:
        raise _Unsafe("too many streams")
    raw = data[head.end():_stream_stop(data, dict_bytes, head.end(), end)]
    if name == b"/DCTDecode":
        if not raw.startswith(b"\xff\xd8"):
            raise _Unsafe("DCT stream is not a JPEG")
        return [("image", raw)]
    blob = _inflate(raw)
    state["inflated"] += len(blob)
    if state["inflated"] > MAX_PDF_INFLATED:
        raise _Unsafe("stream limits")
    return [("flate", blob)]


def _pdf_filter(dict_bytes):
    """The single filter name of a stream dictionary, or None without one."""
    match = re.search(rb"/Filter\b\s*", dict_bytes)
    if match is None:
        return None
    rest = dict_bytes[match.end():]
    if rest.startswith(b"["):
        stop = rest.find(b"]")
        names = rest[1:stop].split() if stop >= 0 else []
        if len(names) != 1:
            raise _Unsafe("filter chain")
        return names[0]
    name = re.match(rb"/[^\s<>{}\[\]/()%#]*", rest)
    if name is None:
        raise _Unsafe("filter name")
    return name.group(0)


def _stream_stop(data, dict_bytes, start, obj_end):
    length = re.search(rb"/Length\s+(\d+)(?!\s*\d)", dict_bytes)
    if length is not None:
        stop = start + int(length.group(1))
        if re.match(rb"[ \t\r\n\x0c\x00]*endstream", data[stop:stop + 32]):
            return stop
    found = data.find(b"endstream", start, obj_end)
    return obj_end if found < 0 else found


def _inflate(raw):
    engine = zlib.decompressobj()
    pieces = []
    total = 0
    tail = raw
    while not engine.eof:
        chunk = engine.decompress(tail, 65536)
        pieces.append(chunk)
        total += len(chunk)
        if total > MAX_STREAM_BYTES or total > len(raw) * MAX_PDF_RATIO:
            raise _Unsafe("stream limits")
        tail = engine.unconsumed_tail
        if not tail and not engine.eof:
            raise _Unsafe("truncated stream")
    return b"".join(pieces)


def _pdf_image_findings(images, number, blob):
    part = "PDF image " + str(number)
    try:
        if not images.handles(part, blob):
            return []
        return [(level, kind, part + ": " + where)
                for level, kind, where in images.findings(part, blob)]
    except Exception:
        return [("fail", "unreadable", part)]


def _looks_like_path(value):
    if isinstance(value, str):
        value = value.encode("utf-8", "replace")
    if value.startswith(b"/") or b"/home/" in value or b"/Users/" in value or b"/root/" in value:
        return True
    return bool(re.search(rb"~[/\\]|\b[A-Za-z]:\\|\\\\", value))


_PDF_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\x08", b"f": b"\x0c",
                b"(": b"(", b")": b")", b"\\": b"\\"}


def _pdf_literal(data, pos):
    out = bytearray()
    pos += 1
    depth = 0
    while pos < len(data):
        char = data[pos:pos + 1]
        if char == b"\\":
            nxt = data[pos + 1:pos + 2]
            simple = _PDF_ESCAPES.get(nxt)
            if simple is not None:
                out += simple
                pos += 2
            elif nxt in (b"\r", b"\n"):
                pos += 2
                if nxt == b"\r" and data[pos:pos + 1] == b"\n":
                    pos += 1
            elif nxt.isdigit():
                value = 0
                used = 0
                while used < 3 and data[pos + 1 + used:pos + 2 + used].isdigit():
                    value = value * 8 + int(data[pos + 1 + used:pos + 2 + used])
                    used += 1
                out.append(value & 0xFF)
                pos += 1 + used
            elif nxt == b"":
                raise _Unsafe("string end")
            else:
                out += nxt
                pos += 2
        elif char == b"(":
            depth += 1
            out += char
            pos += 1
        elif char == b")":
            if depth == 0:
                return bytes(out), pos + 1
            depth -= 1
            out += char
            pos += 1
        else:
            out += char
            pos += 1
    raise _Unsafe("string end")


def _pdf_hex(data, pos):
    end = data.find(b">", pos)
    if end < 0:
        raise _Unsafe("hex string end")
    digits = bytes(char for char in data[pos:end] if char not in _PDF_WS)
    if len(digits) % 2:
        digits += b"0"
    try:
        return bytes.fromhex(digits.decode("ascii")), end + 1
    except (ValueError, UnicodeDecodeError) as exc:
        raise _Unsafe("hex string") from exc
