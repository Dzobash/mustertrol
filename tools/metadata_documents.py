"""Document metadata: findings name places only; values never leave this module."""
import base64
import io
import re
import struct
import zipfile
import zlib
import xml.etree.ElementTree as ET

# Bounds keep hostile archives bounded in time and memory.
MAX_PARTS = 5000
MAX_PART_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_STREAM_BYTES = 64 * 1024 * 1024
MAX_PDF_STEPS = 200000
MAX_PDF_PAGES = 20000
MAX_PDF_CHAIN = 64
MAX_PDF_DEPTH = 64

_DC = "http://purl.org/dc/elements/1.1/"
_DCTERMS = "http://purl.org/dc/terms/"
_CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
_APP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
_WML = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_META = "urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
_CONFIG = "urn:oasis:names:tc:opendocument:xmlns:config:1.0"
_OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
_TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
_PDF_NS = "http://ns.adobe.com/pdf/1.3/"
_XMP_MM = "http://ns.adobe.com/xap/1.0/mm/"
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
_OOXML_CUSTOM = {_q(_CP, "property"): ("custom", "docProps/custom.xml cp:property", True)}
_OOXML_SETTINGS = {_q(_WML, "attachedTemplate"): ("software-path", "word/settings.xml w:attachedTemplate", True)}
_OOXML_TRACKED = {_q(_WML, "ins"): "w:ins", _q(_WML, "del"): "w:del",
                   _q(_WML, "moveFrom"): "w:moveFrom", _q(_WML, "moveTo"): "w:moveTo"}
_ODF_META = {
    _q(_META, "initial-creator"): ("author", "meta.xml meta:initial-creator", True),
    _q(_DC, "creator"): ("author", "meta.xml dc:creator", True),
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
_PDF_STANDARD_INFO = ("Title", "Author", "Subject", "Keywords", "Creator", "Producer",
                      "CreationDate", "ModDate", "Trapped")

_MS_ZIP_SUFFIXES = (".docx", ".docm", ".dotx", ".dotm", ".xlsx", ".xlsm", ".xltx", ".xltm",
                    ".xlam", ".pptx", ".pptm", ".potx", ".potm", ".ppsx", ".ppsm", ".sldx", ".sldm")
_ODF_ZIP_SUFFIXES = (".odt", ".ods", ".odp", ".odg", ".odm", ".odi", ".odf",
                     ".ott", ".ots", ".otp", ".otg")

_LOCAL_SIG = b"PK\x03\x04"
_CENTRAL_SIG = b"PK\x01\x02"
_EOCD_SIG = b"PK\x05\x06"
_DESCRIPTOR_SIG = b"PK\x07\x08"
_LOCAL_SIG_INT = 0x04034b50
_CENTRAL_SIG_INT = 0x02014b50
_EOCD_SIG_INT = 0x06054b50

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
    return _zip_findings(kind, path, data)


def strip(path, data):
    data = bytes(data)
    kind = _document_kind(path, data)
    if kind is None:
        raise ValueError("not a document type handled here")
    if kind == "pdf":
        raise ValueError("PDF metadata is not rewritten here; export a clean copy from the PDF program")
    try:
        parts = _read_parts(data, strict=True)
        if kind == "zip-hint":
            by_name = dict(parts)
            if "[Content_Types].xml" in by_name:
                kind = "ooxml"
            elif by_name.get("mimetype", b"").startswith(_ODF_MIME):
                kind = "odf"
            else:
                return data
        edits = _document_edits(kind, parts)
        images = _images_module()
        if images is not None:
            for name, blob in parts:
                if not images.handles(name, blob):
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


def _document_kind(path, data):
    if data.startswith(b"%PDF-") or re.search(br"%PDF-[0-9]\.[0-9][\r\n]", data[:1024]):
        return "pdf"
    if data[:4] != _LOCAL_SIG:
        return None
    suffix = _suffix(path)
    hinted = suffix in _MS_ZIP_SUFFIXES or suffix in _ODF_ZIP_SUFFIXES
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        return "zip-hint" if hinted else None
    try:
        names = archive.namelist()
        if "[Content_Types].xml" in names:
            return "ooxml"
        if "mimetype" in names:
            info = archive.getinfo("mimetype")
            if info.file_size <= 4096 and archive.read("mimetype").startswith(_ODF_MIME):
                return "odf"
    except Exception:
        return "zip-hint" if hinted else None
    return "zip-hint" if hinted else None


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


def _ooxml_findings(parts):
    by_name = dict(parts)
    parsed = {}
    out = []
    core = by_name.get("docProps/core.xml")
    if core is not None:
        parsed["docProps/core.xml"] = _parse_xml(core)
        out += _table_scan(parsed["docProps/core.xml"], _OOXML_CORE)
    app = by_name.get("docProps/app.xml")
    if app is not None:
        parsed["docProps/app.xml"] = _parse_xml(app)
        out += _table_scan(parsed["docProps/app.xml"], _OOXML_APP)
    custom = by_name.get("docProps/custom.xml")
    if custom is not None:
        root = _parse_xml(custom)
        parsed["docProps/custom.xml"] = root
        if any(element.tag in _OOXML_CUSTOM for element in root.iter()):
            out.append(("fail", "custom", "docProps/custom.xml cp:property"))
    settings = by_name.get("word/settings.xml")
    if settings is not None:
        root = _parse_xml(settings)
        parsed["word/settings.xml"] = root
        if any(element.tag in _OOXML_SETTINGS for element in root.iter()):
            out.append(("fail", "software-path", "word/settings.xml w:attachedTemplate"))
    for name, _blob in parts:
        if _comment_part(name):
            out.append(("fail", "comment", name))
    for name, blob in parts:
        if not name.lower().endswith(".xml") or name in parsed:
            continue
        root = _parse_xml(blob)
        for element in root.iter():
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
        root = _parse_xml(meta)
        parsed["meta.xml"] = root
        out += _table_scan(root, _ODF_META)
    settings = by_name.get("settings.xml")
    if settings is not None:
        root = _parse_xml(settings)
        parsed["settings.xml"] = root
        for element in root.iter():
            if element.tag == _CONFIG_ITEM and element.get(_CONFIG_NAME) in _ODF_PRINTERS:
                out.append(("fail", "device", "settings.xml " + element.get(_CONFIG_NAME)))
    for name, blob in parts:
        if not name.lower().endswith(".xml") or name in parsed:
            continue
        root = _parse_xml(blob)
        for element in root.iter():
            if element.tag == _ODF_ANNOTATION:
                out.append(("fail", "comment", name + " office:annotation"))
            elif element.tag == _ODF_TRACKED:
                out.append(("fail", "tracked-change", name + " text:tracked-changes"))
    return out


def _image_findings(parts, images):
    out = []
    for name, blob in parts:
        try:
            if images.handles(name, blob):
                for level, kind, where in images.findings(name, blob):
                    out.append((level, kind, name + ": " + where))
        except Exception:
            out.append(("fail", "unreadable", name))
    return out


def _zip_findings(kind, path, data):
    try:
        parts = _read_parts(data)
    except _Unsafe:
        return [("fail", "unreadable", _zip_label(kind, path) + " zip")]
    if kind == "zip-hint":
        by_name = dict(parts)
        if "[Content_Types].xml" in by_name:
            kind = "ooxml"
        elif by_name.get("mimetype", b"").startswith(_ODF_MIME):
            kind = "odf"
        else:
            return []
    if kind == "ooxml":
        out = _ooxml_findings(parts)
    else:
        out = _odf_findings(parts)
    images = _images_module()
    if images is not None:
        out += _image_findings(parts, images)
    return list(dict.fromkeys(out))


def _zip_label(kind, path):
    if kind == "ooxml":
        return "OOXML"
    if kind == "odf":
        return "ODF"
    return "OOXML" if _suffix(path) in _MS_ZIP_SUFFIXES else "ODF"


def _document_edits(kind, parts):
    by_name = dict(parts)
    edits = {}
    if kind == "ooxml":
        for name, table in (("docProps/core.xml", _OOXML_CORE), ("docProps/app.xml", _OOXML_APP)):
            blob = by_name.get(name)
            if blob is None:
                continue
            new = _edit_xml(blob, lambda root, table=table: _remove_matching(
                root, lambda child, table=table: child.tag in table))
            if new is not None:
                edits[name] = new
        custom = by_name.get("docProps/custom.xml")
        if custom is not None:
            new = _edit_xml(custom, lambda root: _remove_matching(
                root, lambda child: child.tag in _OOXML_CUSTOM))
            if new is not None:
                edits["docProps/custom.xml"] = new
        settings = by_name.get("word/settings.xml")
        if settings is not None:
            new = _edit_xml(settings, lambda root: _remove_matching(
                root, lambda child: child.tag in _OOXML_SETTINGS))
            if new is not None:
                edits["word/settings.xml"] = new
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


def _restore_declarations(blob, text):
    try:
        raw = blob.decode("utf-8")
    except UnicodeDecodeError:
        return text
    head = re.search(r"<[A-Za-z_]", raw)
    if head is None:
        return text
    declarations = re.findall(r"xmlns(?::[A-Za-z_][A-Za-z0-9_.-]*)?\s*=\s*(?:\"[^\"]*\"|'[^']*')",
                              raw[head.start():_tag_end(raw, head.start()) + 1])
    if not declarations:
        return text
    head = re.search(r"<[A-Za-z_]", text)
    if head is None:
        return text
    end = _tag_end(text, head.start())
    region = text[head.start():end]
    missing = [item for item in declarations if item not in region]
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


_PDF_WS = b" \t\r\n\x0c\x00"
_HEX = b"0123456789ABCDEFabcdef"


def _pdf_ws(data, pos):
    while pos < len(data):
        char = data[pos:pos + 1]
        if char in _PDF_WS:
            pos += 1
        elif char == b"%":
            ends = [found for found in (data.find(b"\n", pos), data.find(b"\r", pos)) if found != -1]
            if not ends:
                return len(data)
            pos = min(ends) + 1
        else:
            return pos
    return pos


def _pdf_int(data, pos):
    pos = _pdf_ws(data, pos)
    start = pos
    if data[pos:pos + 1] in (b"+", b"-"):
        pos += 1
    while data[pos:pos + 1].isdigit():
        pos += 1
    if pos == start or (pos == start + 1 and data[start:pos] in (b"+", b"-")):
        raise _Unsafe("integer expected")
    return int(data[start:pos].decode("ascii")), pos


def _pdf_delim(data, pos):
    char = data[pos:pos + 1]
    return char == b"" or char in b" \t\r\n\x0c\x00()<>[]{}/%"


def _pdf_name(data, pos):
    out = bytearray()
    while pos < len(data):
        char = data[pos:pos + 1]
        if char == b"#" and data[pos + 1:pos + 3] in _HEX_PAIRS:
            out.append(int(data[pos + 1:pos + 3], 16))
            pos += 3
        elif char in b" \t\r\n\x0c\x00()<>[]{}/%#":
            break
        else:
            out += char
            pos += 1
    return out.decode("utf-8", "replace"), pos


_HEX_PAIRS = [bytes((first, second)) for first in _HEX for second in _HEX]


def _pdf_literal(data, pos):
    out = bytearray()
    pos += 1
    depth = 0
    while pos < len(data):
        char = data[pos:pos + 1]
        if char == b"\\":
            nxt = data[pos + 1:pos + 2]
            if nxt == b"n":
                out += b"\n"
                pos += 2
            elif nxt == b"r":
                out += b"\r"
                pos += 2
            elif nxt == b"t":
                out += b"\t"
                pos += 2
            elif nxt == b"b":
                out += b"\x08"
                pos += 2
            elif nxt == b"f":
                out += b"\x0c"
                pos += 2
            elif nxt in (b"(", b")", b"\\"):
                out += nxt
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


class _PdfValues:
    """Parser for PDF values on a byte string; raises _Unsafe on malformed input."""

    def __init__(self, data, doc=None):
        self.data = data
        self.doc = doc

    def value(self, pos, depth=0):
        if self.doc is not None:
            self.doc.step()
        if depth > 100:
            raise _Unsafe("pdf value nesting")
        data = self.data
        pos = _pdf_ws(data, pos)
        char = data[pos:pos + 1]
        if char == b"[":
            items = []
            pos += 1
            while True:
                pos = _pdf_ws(data, pos)
                if data[pos:pos + 1] == b"]":
                    return items, pos + 1
                item, pos = self.value(pos, depth + 1)
                items.append(item)
        if char == b"(":
            return _pdf_literal(data, pos)
        if char == b"<":
            if data[pos + 1:pos + 2] == b"<":
                result = {}
                pos += 2
                while True:
                    pos = _pdf_ws(data, pos)
                    if data[pos:pos + 2] == b">>":
                        return result, pos + 2
                    if data[pos:pos + 1] != b"/":
                        raise _Unsafe("dictionary key expected")
                    key, pos = _pdf_name(data, pos + 1)
                    result[key], pos = self.value(pos, depth + 1)
            return _pdf_hex(data, pos + 1)
        if char == b"/":
            return _pdf_name(data, pos + 1)
        for keyword, literal in ((b"true", True), (b"false", False), (b"null", None)):
            if data[pos:pos + len(keyword)] == keyword and _pdf_delim(data, pos + len(keyword)):
                return literal, pos + len(keyword)
        if char.isdigit() or char in (b"+", b"-", b"."):
            return self._number(data, pos)
        raise _Unsafe("pdf value expected")

    def _number(self, data, pos):
        start = pos
        if data[pos:pos + 1] in (b"+", b"-"):
            pos += 1
        integral = True
        while data[pos:pos + 1].isdigit():
            pos += 1
        if data[pos:pos + 1] == b".":
            integral = False
            pos += 1
            while data[pos:pos + 1].isdigit():
                pos += 1
        if pos == start or (pos == start + 1 and data[start:pos] in (b"+", b"-") and integral):
            raise _Unsafe("number expected")
        text = data[start:pos].decode("ascii", "replace")
        number = float(text) if "." in text else int(text)
        if integral:
            save = pos
            peek = _pdf_ws(data, pos)
            start2 = peek
            while data[peek:peek + 1].isdigit():
                peek += 1
            if peek > start2:
                generation = int(data[start2:peek].decode("ascii", "replace"))
                peek = _pdf_ws(data, peek)
                if data[peek:peek + 1] == b"R" and _pdf_delim(data, peek + 1):
                    return ("ref", number, generation), peek + 1
            pos = save
        return number, pos


class _PdfDoc:
    def __init__(self, data):
        self.data = data
        self.entries = {}
        self.trailer = {}
        self.cache = {}
        self.streams = {}
        self.steps = 0
        self.pages = 0
        self.earlier = False

    def step(self):
        self.steps += 1
        if self.steps > MAX_PDF_STEPS:
            raise _Unsafe("pdf too complex")

    def parse(self):
        marker = self.data.rfind(b"startxref")
        if marker < 0:
            raise _Unsafe("startxref missing")
        offset, _pos = _pdf_int(self.data, marker + 9)
        if not 0 <= offset < len(self.data):
            raise _Unsafe("startxref offset")
        for _round in range(MAX_PDF_CHAIN):
            entries, trailer = self._xref_section(offset)
            for number, entry in entries.items():
                self.entries.setdefault(number, entry)
            self.trailer = {**trailer, **self.trailer}
            if "Prev" in trailer:
                self.earlier = True
            previous = trailer.get("Prev")
            if not isinstance(previous, int) or not 0 <= previous < len(self.data) or previous == offset:
                break
            offset = previous
        else:
            raise _Unsafe("xref chain too long")
        if "Encrypt" in self.trailer:
            raise _Unsafe("encrypted")

    def _xref_section(self, offset):
        pos = _pdf_ws(self.data, offset)
        if self.data[pos:pos + 4] == b"xref":
            return self._classic_xref(pos + 4)
        _number, value, raw = self._object_at(offset)
        if raw is None or not isinstance(value, dict):
            raise _Unsafe("xref stream expected")
        return self._xref_stream_entries(value, raw), value

    def _classic_xref(self, pos):
        entries = {}
        while True:
            self.step()
            pos = _pdf_ws(self.data, pos)
            if self.data[pos:pos + 7] == b"trailer":
                trailer, _pos = _PdfValues(self.data, self).value(pos + 7)
                if not isinstance(trailer, dict):
                    raise _Unsafe("trailer dictionary")
                stm = trailer.get("XRefStm")
                if isinstance(stm, int):
                    _number, value, raw = self._object_at(stm)
                    for number, entry in self._xref_stream_entries(value, raw).items():
                        entries.setdefault(number, entry)
                return entries, trailer
            first, pos = _pdf_int(self.data, pos)
            count, pos = _pdf_int(self.data, pos)
            if count < 0 or count > MAX_PDF_STEPS:
                raise _Unsafe("xref count")
            for _index in range(count):
                self.step()
                start, pos = _pdf_int(self.data, pos)
                _generation, pos = _pdf_int(self.data, pos)
                pos = _pdf_ws(self.data, pos)
                kind = self.data[pos:pos + 1]
                if kind not in (b"n", b"f"):
                    raise _Unsafe("xref entry kind")
                pos += 1
                if kind == b"n" and start > 0:
                    entries.setdefault(first + _index, ("offset", start))

    def _xref_stream_entries(self, header, raw):
        widths = header.get("W")
        if not (isinstance(widths, list) and len(widths) == 3 and
                all(isinstance(width, int) and 0 <= width <= 8 for width in widths)):
            raise _Unsafe("xref stream widths")
        if sum(widths) == 0:
            raise _Unsafe("xref stream widths")
        decoded = self._apply_filters(header, raw)
        index = header.get("Index")
        if not isinstance(index, list) or len(index) % 2 or any(
                not isinstance(item, int) or item < 0 or item > MAX_PDF_STEPS for item in index):
            index = [0, header["Size"]] if isinstance(header.get("Size"), int) else [0, 0]
        entries = {}
        row = sum(widths)
        pos = 0
        for pair in range(0, len(index), 2):
            first, count = index[pair], index[pair + 1]
            for item in range(count):
                self.step()
                if pos + row > len(decoded):
                    raise _Unsafe("xref stream truncated")
                kind = int.from_bytes(decoded[pos:pos + widths[0]], "big") if widths[0] else 1
                field2 = int.from_bytes(decoded[pos + widths[0]:pos + widths[0] + widths[1]], "big")
                field3 = int.from_bytes(decoded[pos + widths[0] + widths[1]:pos + row], "big")
                pos += row
                if kind == 1:
                    entries.setdefault(first + item, ("offset", field2))
                elif kind == 2:
                    entries.setdefault(first + item, ("objstm", field2, field3))
        return entries

    def _predictor(self, parms, decoded):
        if not isinstance(parms, dict):
            return decoded
        predictor = parms.get("Predictor", 1)
        if not isinstance(predictor, int) or predictor == 1:
            return decoded
        colors = parms.get("Colors", 1)
        bits = parms.get("BitsPerComponent", 8)
        columns = parms.get("Columns", 1)
        if not all(isinstance(value, int) and value > 0 for value in (colors, bits, columns)):
            raise _Unsafe("predictor parameters")
        if bits != 8 or colors > 64 or columns > 65536:
            raise _Unsafe("unsupported predictor")
        step = colors
        if predictor == 2:
            out = bytearray(decoded)
            for start in range(step, len(out)):
                out[start] = (out[start] + out[start - step]) & 0xFF
            return bytes(out)
        if predictor < 10 or predictor > 14:
            raise _Unsafe("unsupported predictor")
        out = bytearray()
        previous = bytearray(columns)
        pos = 0
        while pos < len(decoded):
            tag = decoded[pos]
            pos += 1
            row = bytearray(decoded[pos:pos + columns])
            if len(row) < columns:
                raise _Unsafe("predictor row")
            pos += columns
            if tag == 1:
                for i in range(step, columns):
                    row[i] = (row[i] + row[i - step]) & 0xFF
            elif tag == 2:
                for i in range(columns):
                    row[i] = (row[i] + previous[i]) & 0xFF
            elif tag == 3:
                for i in range(columns):
                    left = row[i - step] if i >= step else 0
                    row[i] = (row[i] + ((left + previous[i]) >> 1)) & 0xFF
            elif tag == 4:
                for i in range(columns):
                    left = row[i - step] if i >= step else 0
                    up = previous[i]
                    upleft = previous[i - step] if i >= step else 0
                    candidate = left + up - upleft
                    pa, pb, pc = (abs(candidate - left), abs(candidate - up),
                                  abs(candidate - upleft))
                    nearest = left if pa <= pb and pa <= pc else (up if pb <= pc else upleft)
                    row[i] = (row[i] + nearest) & 0xFF
            out += row
            previous = row
        return bytes(out)

    def _apply_filters(self, header, raw):
        filters = header.get("Filter")
        if filters is None:
            filters = []
        elif isinstance(filters, str):
            filters = [filters]
        if not isinstance(filters, list):
            raise _Unsafe("stream filters")
        parms = header.get("DecodeParms")
        if parms is None:
            parms = [None] * len(filters)
        elif isinstance(parms, dict):
            parms = [parms] * len(filters)
        if not isinstance(parms, list):
            raise _Unsafe("decode parameters")
        for index, name in enumerate(filters):
            parm = parms[index] if index < len(parms) and isinstance(parms[index], dict) else None
            if name == "FlateDecode":
                raw = self._predictor(parm, self._inflate(raw))
            elif name == "ASCIIHexDecode":
                raw = _pdf_hex_bytes(raw)
            elif name == "ASCII85Decode":
                raw = self._a85(raw)
            else:
                raise _Unsafe("unsupported stream filter")
        return raw

    def _inflate(self, raw):
        engine = zlib.decompressobj()
        pieces = []
        total = 0
        tail = raw
        while tail:
            chunk = engine.decompress(tail, 65536)
            pieces.append(chunk)
            total += len(chunk)
            if total > MAX_STREAM_BYTES:
                raise _Unsafe("stream too large")
            tail = engine.unconsumed_tail
            if engine.eof or (not chunk and not tail):
                break
        return b"".join(pieces)

    def _a85(self, raw):
        body = raw.strip()
        if body.endswith(b"~>"):
            body = body[:-2]
        try:
            return base64.a85decode(body, adobe=False)
        except Exception as exc:
            raise _Unsafe("ascii85 stream") from exc

    def _object_at(self, offset):
        if not 0 <= offset < len(self.data):
            raise _Unsafe("object offset")
        pos = _pdf_ws(self.data, offset)
        number, pos = _pdf_int(self.data, pos)
        _generation, pos = _pdf_int(self.data, pos)
        pos = _pdf_ws(self.data, pos)
        if self.data[pos:pos + 3] != b"obj":
            raise _Unsafe("object header")
        pos = _pdf_ws(self.data, pos + 3)
        value, pos = _PdfValues(self.data, self).value(pos)
        raw = None
        if isinstance(value, dict):
            peek = _pdf_ws(self.data, pos)
            if self.data[peek:peek + 6] == b"stream" and self._stream_delim(peek + 6):
                pos = peek + 6
                if self.data[pos:pos + 2] == b"\r\n":
                    pos += 2
                elif self.data[pos:pos + 1] in (b"\n", b"\r"):
                    pos += 1
                start = pos
                length = value.get("Length")
                if isinstance(length, tuple) and length[0] == "ref":
                    resolved = self.object(length[1])[0]
                    length = resolved if isinstance(resolved, int) else None
                if isinstance(length, int) and 0 <= length and start + length <= len(self.data):
                    end = start + length
                    check = _pdf_ws(self.data, end)
                    if self.data[check:check + 9] == b"endstream":
                        raw = self.data[start:end]
                if raw is None:
                    found = self.data.find(b"endstream", start)
                    if found < 0:
                        raise _Unsafe("endstream missing")
                    end = found
                    while end > start and self.data[end - 1:end] in b"\r\n \t":
                        end -= 1
                    raw = self.data[start:end]
        return number, value, raw

    def _stream_delim(self, pos):
        return self.data[pos:pos + 1] in (b"", b"\r", b"\n", b" ", b"\t")

    def object(self, number):
        if number in self.cache:
            return self.cache[number]
        self.step()
        entry = self.entries.get(number)
        if entry is None:
            raise _Unsafe("object missing")
        if entry[0] == "offset":
            _number, value, raw = self._object_at(entry[1])
            self.cache[number] = (value, raw)
        elif entry[0] == "objstm":
            self._load_objstm(entry[1])
            if number not in self.cache:
                raise _Unsafe("object missing from object stream")
        else:
            raise _Unsafe("free object")
        return self.cache[number]

    def _load_objstm(self, number):
        if number in self.streams:
            return
        entry = self.entries.get(number)
        if not entry or entry[0] != "offset":
            raise _Unsafe("object stream entry")
        _number, header, raw = self._object_at(entry[1])
        if raw is None or not isinstance(header, dict):
            raise _Unsafe("object stream")
        decoded = self._apply_filters(header, raw)
        count = header.get("N")
        first = header.get("First")
        if not (isinstance(count, int) and isinstance(first, int) and
                0 <= count <= MAX_PDF_STEPS and 0 <= first <= len(decoded)):
            raise _Unsafe("object stream header")
        pairs = []
        pos = 0
        for _index in range(count):
            self.step()
            object_number, pos = _pdf_int(decoded, pos)
            relative, pos = _pdf_int(decoded, pos)
            pairs.append((object_number, relative))
        parser = _PdfValues(decoded, self)
        for index, (object_number, relative) in enumerate(pairs):
            start = first + relative
            end = first + pairs[index + 1][1] if index + 1 < len(pairs) else len(decoded)
            if not 0 <= start <= end <= len(decoded):
                raise _Unsafe("object stream bounds")
            value, _pos = parser.value(start)
            self.cache[object_number] = (value, None)
        self.streams[number] = True

    def findings(self):
        out = []
        if self.earlier:
            out.append(("fail", "earlier-version", "PDF"))
        info = self.trailer.get("Info")
        if info is not None:
            if not (isinstance(info, tuple) and info[0] == "ref"):
                raise _Unsafe("Info reference")
            value, raw = self.object(info[1])
            if raw is not None or not isinstance(value, dict):
                raise _Unsafe("Info dictionary")
            out += self._info_findings(value)
        root = self.trailer.get("Root")
        if root is None:
            raise _Unsafe("Root missing")
        if not (isinstance(root, tuple) and root[0] == "ref"):
            raise _Unsafe("Root reference")
        catalog, raw = self.object(root[1])
        if raw is not None or not isinstance(catalog, dict):
            raise _Unsafe("catalog")
        out += self._catalog_findings(catalog)
        return out

    def _info_findings(self, header):
        out = []
        for key, value in header.items():
            if key == "Author":
                out.append(("fail", "author", "PDF Info /Author"))
            elif key == "Keywords":
                out.append(("fail", "custom", "PDF Info /Keywords"))
            elif key in ("Creator", "Producer"):
                level = "fail" if isinstance(value, bytes) and _looks_like_path(value) else "warn"
                out.append((level, "software-path", "PDF Info /" + key))
            elif key in ("CreationDate", "ModDate"):
                out.append(("warn", "date", "PDF Info /" + key))
            elif key not in _PDF_STANDARD_INFO:
                out.append(("fail", "custom", "PDF Info /" + key))
        return out

    def _catalog_findings(self, catalog):
        out = []
        metadata = catalog.get("Metadata")
        if metadata is not None:
            if not (isinstance(metadata, tuple) and metadata[0] == "ref"):
                raise _Unsafe("Metadata reference")
            header, raw = self.object(metadata[1])
            if raw is None or not isinstance(header, dict):
                raise _Unsafe("metadata stream")
            out += self._xmp_findings(self._apply_filters(header, raw))
        names = catalog.get("Names")
        if isinstance(names, tuple) and names[0] == "ref":
            names = self.object(names[1])[0]
        if isinstance(names, dict) and "EmbeddedFiles" in names:
            out.append(("fail", "embedded-file", "PDF /EmbeddedFiles"))
        pages = catalog.get("Pages")
        if pages is not None:
            if not (isinstance(pages, tuple) and pages[0] == "ref"):
                raise _Unsafe("Pages reference")
            out += self._walk_pages(pages[1], {}, 0)
        return out

    def _walk_pages(self, reference, inherited, depth):
        if depth > MAX_PDF_DEPTH:
            raise _Unsafe("page tree depth")
        page, raw = self.object(reference)
        if raw is not None or not isinstance(page, dict):
            raise _Unsafe("page node")
        self.pages += 1
        if self.pages > MAX_PDF_PAGES:
            raise _Unsafe("page tree size")
        context = dict(inherited)
        if "Resources" in page:
            context["Resources"] = page["Resources"]
        kids = page.get("Kids")
        if kids is None:
            return self._page_findings(page, context)
        if not isinstance(kids, list):
            raise _Unsafe("page tree kids")
        out = []
        for kid in kids:
            if not (isinstance(kid, tuple) and kid[0] == "ref"):
                raise _Unsafe("page reference")
            out += self._walk_pages(kid[1], context, depth + 1)
        return out

    def _page_findings(self, page, context):
        out = []
        annots = page.get("Annots")
        if isinstance(annots, list):
            for item in annots:
                if not (isinstance(item, tuple) and item[0] == "ref"):
                    raise _Unsafe("annotation reference")
                annotation, raw = self.object(item[1])
                if raw is not None or not isinstance(annotation, dict):
                    raise _Unsafe("annotation")
                title = annotation.get("T")
                if title not in (None, b"") and annotation.get("Subtype") != "Widget":
                    out.append(("fail", "comment", "PDF annotation /T"))
        images = _images_module()
        resources = context.get("Resources")
        if isinstance(resources, tuple) and resources[0] == "ref":
            resources = self.object(resources[1])[0]
        xobjects = resources.get("XObject") if isinstance(resources, dict) else None
        if isinstance(xobjects, tuple) and xobjects[0] == "ref":
            xobjects = self.object(xobjects[1])[0]
        if images is not None and isinstance(xobjects, dict):
            for name, reference in xobjects.items():
                if not (isinstance(reference, tuple) and reference[0] == "ref"):
                    raise _Unsafe("xobject reference")
                header, raw = self.object(reference[1])
                if raw is None or not isinstance(header, dict):
                    raise _Unsafe("xobject stream")
                if header.get("Subtype") != "Image":
                    continue
                part = "PDF image /" + name
                try:
                    if images.handles(part, raw):
                        for level, kind, where in images.findings(part, raw):
                            out.append((level, kind, part + ": " + where))
                except Exception:
                    out.append(("fail", "unreadable", part))
        return out

    def _xmp_findings(self, decoded):
        try:
            text = decoded.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text = decoded.decode("utf-16")
            except UnicodeDecodeError as exc:
                raise _Unsafe("xmp encoding") from exc
        try:
            root = ET.fromstring(text)
        except Exception as exc:
            raise _Unsafe("xmp parse") from exc
        specific = []
        for element in root.iter():
            tag = element.tag
            if isinstance(tag, str) and tag.startswith("{"):
                uri, _, local = tag[1:].partition("}")
                if (uri, local) == (_DC, "creator"):
                    specific.append(("fail", "author", "PDF XMP dc:creator"))
                elif (uri, local) == (_PDF_NS, "Author"):
                    specific.append(("fail", "author", "PDF XMP pdf:Author"))
                elif (uri, local) == (_XMP_MM, "History"):
                    specific.append(("fail", "earlier-version", "PDF XMP xmpMM:History"))
            for name in element.keys():
                if not isinstance(name, str) or not name.startswith("{"):
                    continue
                uri, _, local = name[1:].partition("}")
                if (uri, local) in ((_DC, "creator"), (_PDF_NS, "Author")):
                    label = "dc:creator" if uri == _DC else "pdf:Author"
                    specific.append(("fail", "author", "PDF XMP " + label))
        return specific or [("warn", "xmp", "PDF XMP")]


def _looks_like_path(value):
    if value.startswith(b"/") or b"/home/" in value or b"/Users/" in value or b"/root/" in value:
        return True
    return bool(re.search(rb"~[/\\]|\b[A-Za-z]:\\|\\\\", value))


def _pdf_hex_bytes(raw):
    end = raw.find(b">")
    body = raw if end < 0 else raw[:end]
    digits = bytes(char for char in body if char not in _PDF_WS)
    if len(digits) % 2:
        digits += b"0"
    try:
        return bytes.fromhex(digits.decode("ascii"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise _Unsafe("ascii hex stream") from exc


def _pdf_findings(data):
    try:
        doc = _PdfDoc(data)
        doc.parse()
        return doc.findings()
    except Exception:
        return [("fail", "unreadable", "PDF")]
