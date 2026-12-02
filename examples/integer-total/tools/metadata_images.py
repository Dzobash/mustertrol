"""Photo metadata findings and a byte-preserving strip.

Values are never returned. There is one finding per metadata block: an Exif,
XMP or IPTC block, a comment, a text chunk, or data after the JPEG end marker.
A GPS IFD adds a gps finding. JPEG, PNG and WebP are stripped; the colour
profile, JFIF, Adobe APP14 and the Exif orientation stay, so the picture
looks the same. GIF and SVG are fail-only: the editor removes their metadata.
"""
import codecs
import re
import zlib
from urllib.parse import unquote
from xml.parsers import expat

_XMP = b"http://ns.adobe.com/xap/1.0/\x00"
_XMP_EXT = b"http://ns.adobe.com/xmp/extension/\x00"
_EXIF_ID = b"Exif\x00\x00"
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_STRIP_PNG = {b"eXIf", b"tEXt", b"zTXt", b"iTXt", b"tIME"}
_PNG_TEXT = {
    "Author": "author", "Artist": "author", "Copyright": "author",
    "Comment": "comment", "Description": "comment", "Software": "software-path",
    "Source": "software-path", "Creation Time": "date",
}
_BMFF_MEDIA = {
    b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"mp71",
    b"avc1", b"dash", b"msdh", b"M4V ", b"m4v ", b"qt  ", b"M4A ", b"M4B ",
    b"f4v ", b"3gp4", b"3gp5", b"3gp6",
}
_EXT = {
    ".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".gif", ".webp", ".svg", ".svgz",
    ".heic", ".heif", ".hif", ".avif", ".tif", ".tiff", ".dng", ".cr2", ".cr3",
    ".nef", ".arw", ".orf", ".rw2", ".raf",
}
_UNSUPPORTED = {"tiff": "TIFF or RAW", "bmff": "HEIC, HEIF or AVIF"}
_INKSCAPE = "http://www.inkscape.org/namespaces/inkscape"
_SODIPODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
_SVG_META = {"creator": "author", "contributor": "author", "rights": "author", "date": "date"}
_FIX = "remove the metadata in your editor, for example export as plain SVG"
_MAX_SVG = 4 * 1024 * 1024
_MAX_DEPTH = 128
_SNIFF = 65536


class _Unsafe(Exception):
    """A handled image whose container or metadata cannot be parsed safely."""


def _extension(path):
    if not isinstance(path, str):
        return ""
    slash = max(path.rfind("/"), path.rfind("\\"))
    dot = path.rfind(".")
    if dot <= slash:
        return ""
    return path[dot:].lower()


def _as_bytes(data):
    if isinstance(data, bytearray):
        return bytes(data)
    if not isinstance(data, bytes):
        raise TypeError("image data must be bytes")
    return data


def _dedupe(items):
    return list(dict.fromkeys(items))


def _text_has_home(text):
    flat = text.replace("\\", "/")
    return "~/" in flat or ("/" + "home/") in flat or ("/" + "Users/") in flat


def _looks_like_home(value):
    return _text_has_home(value) or _text_has_home(unquote(value))


def _u16(data, pos, endian):
    return int.from_bytes(data[pos:pos + 2], endian)


def _u32(data, pos, endian):
    return int.from_bytes(data[pos:pos + 4], endian)


def _exif_report(data):
    """Return (findings, orientation). Only an orientation-only IFD0 is clean."""
    if len(data) < 8 or data[:2] not in (b"II", b"MM"):
        raise _Unsafe("EXIF header")
    endian = "little" if data[:2] == b"II" else "big"
    if _u16(data, 2, endian) != 42:
        raise _Unsafe("EXIF header")
    offset = _u32(data, 4, endian)
    if offset < 8 or offset + 2 > len(data):
        raise _Unsafe("EXIF directory")
    count = _u16(data, offset, endian)
    table = offset + 2
    if count > 1000 or table + count * 12 + 4 > len(data):
        raise _Unsafe("EXIF directory")
    orientation = None
    gps = other = False
    for index in range(count):
        pos = table + index * 12
        tag = _u16(data, pos, endian)
        if tag == 0x0112 and _u16(data, pos + 2, endian) == 3 and _u32(data, pos + 4, endian) == 1:
            orientation = _u16(data, pos + 8, endian)
            continue
        gps = gps or tag == 0x8825
        other = True
    # Clean only when it is exactly the minimal form that strip writes.
    if orientation is None or data != _minimal_tiff(orientation):
        other = True
    found = []
    if other:
        found.append(("fail", "custom", "EXIF"))
    if gps:
        found.append(("fail", "gps", "EXIF GPS"))
    return found, orientation


def _xmp(payload, where):
    found = [("fail", "xmp", where)]
    if b"GPSLatitude" in payload or b"GPSLongitude" in payload:
        found.append(("fail", "gps", where))
    return found


def _minimal_tiff(orientation):
    body = bytearray(b"II")
    body += (42).to_bytes(2, "little")
    body += (8).to_bytes(4, "little")
    body += (1).to_bytes(2, "little")
    body += (0x0112).to_bytes(2, "little")
    body += (3).to_bytes(2, "little")
    body += (1).to_bytes(4, "little")
    body += int(orientation).to_bytes(2, "little") + b"\x00\x00"
    body += (0).to_bytes(4, "little")
    return bytes(body)


def _jpeg_orient_segment(orientation):
    payload = _EXIF_ID + _minimal_tiff(orientation)
    return b"\xff\xe1" + (len(payload) + 2).to_bytes(2, "big") + payload


def _part(raw, findings=(), orientation=None, exif=False):
    return {"raw": raw, "findings": list(findings), "orientation": orientation, "exif": exif}


def _jpeg_segment(marker, payload):
    """Return (findings, orientation, is_exif) for one marker segment."""
    if marker == 0xFE:
        return [("fail", "comment", "JPEG COM")], None, False
    if marker == 0xE0 and payload.startswith(b"JFXX\x00"):
        return [("fail", "thumbnail", "JFXX thumbnail")], None, False
    if marker == 0xE0 and payload.startswith(b"JFIF\x00"):
        return [], None, False
    if marker == 0xE2 and payload.startswith(b"ICC_PROFILE\x00"):
        return [], None, False
    if marker == 0xEE and payload.startswith(b"Adobe\x00"):
        return [], None, False
    if marker == 0xE1 and payload.startswith(_EXIF_ID):
        found, orientation = _exif_report(payload[6:])
        return found, orientation, True
    if marker == 0xE1 and payload.startswith(_XMP_EXT):
        return _xmp(payload, "JPEG XMP extended"), None, False
    if marker == 0xE1 and payload.startswith(_XMP):
        return _xmp(payload, "JPEG XMP"), None, False
    if marker == 0xED:
        where = "IPTC" if payload.startswith(b"Photoshop 3.0\x00") else "JPEG APP13"
        return [("fail", "custom", where)], None, False
    if 0xE0 <= marker <= 0xEF:
        return [("fail", "custom", "JPEG APP" + str(marker - 0xE0))], None, False
    return [], None, False


def _jpeg_parts(data):
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        raise _Unsafe("JPEG truncated")
    parts = [_part(data[:2])]
    pos = 2
    while pos < len(data):
        start = pos
        if data[pos] != 0xFF:
            raise _Unsafe("JPEG marker")
        pos += 1
        while pos < len(data) and data[pos] == 0xFF:
            pos += 1
        if pos >= len(data):
            raise _Unsafe("JPEG truncated")
        marker = data[pos]
        pos += 1
        if marker == 0xD9:
            parts.append(_part(data[start:pos]))
            if pos < len(data):
                extra = [("fail", "embedded-file", "JPEG data after end of image")]
                parts.append(_part(data[pos:], extra))
            return parts
        if marker in (0x00, 0x01) or 0xD0 <= marker <= 0xD8:
            raise _Unsafe("JPEG marker")
        if pos + 2 > len(data):
            raise _Unsafe("JPEG truncated")
        seglen = int.from_bytes(data[pos:pos + 2], "big")
        if seglen < 2 or pos + seglen > len(data):
            raise _Unsafe("JPEG length")
        payload = data[pos + 2:pos + seglen]
        pos += seglen
        if marker == 0xDA:
            while pos < len(data):
                if data[pos] != 0xFF:
                    pos += 1
                    continue
                nxt = pos + 1
                while nxt < len(data) and data[nxt] == 0xFF:
                    nxt += 1
                if nxt >= len(data):
                    raise _Unsafe("JPEG truncated")
                if data[nxt] == 0x00 or 0xD0 <= data[nxt] <= 0xD7:
                    pos = nxt + 1
                    continue
                break
            else:
                raise _Unsafe("JPEG truncated")
            parts.append(_part(data[start:pos]))
            continue
        found, orientation, exif = _jpeg_segment(marker, payload)
        parts.append(_part(data[start:pos], _dedupe(found), orientation, exif))
    raise _Unsafe("JPEG truncated")


def _jpeg_strip(data):
    parts = _jpeg_parts(data)
    findings = _dedupe([item for part in parts for item in part["findings"]])
    if not findings:
        return findings, data
    dropped = any(part["exif"] and part["findings"] for part in parts)
    orientation = next((part["orientation"] for part in parts if part["orientation"] not in (None, 1)), None)
    minimal = _jpeg_orient_segment(orientation) if dropped and orientation not in (None, 1) else None
    out = bytearray()
    placed = minimal is None
    for part in parts:
        if part["findings"]:
            if part["exif"] and not placed:
                out += minimal
                placed = True
            continue
        out += part["raw"]
    if not placed:
        out += minimal
    return findings, bytes(out)


def _png_chunk(ctype, payload):
    crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
    return len(payload).to_bytes(4, "big") + ctype + payload + crc.to_bytes(4, "big")


def _png_text(ctype, payload):
    where = "PNG " + ctype.decode("ascii")
    cut = payload.find(b"\x00")
    keyword = payload[:cut].decode("latin-1") if cut >= 0 else ""
    kind = "xmp" if "xmp" in keyword.lower() else _PNG_TEXT.get(keyword, "custom")
    return [("fail", kind, where)]


def _png_parts(data):
    if not data.startswith(_PNG_SIG):
        raise _Unsafe("PNG truncated")
    pos = len(_PNG_SIG)
    parts = []
    while pos < len(data):
        if pos + 12 > len(data):
            raise _Unsafe("PNG truncated")
        length = int.from_bytes(data[pos:pos + 4], "big")
        if length > len(data) - pos - 12:
            raise _Unsafe("PNG length")
        ctype = data[pos + 4:pos + 8]
        if not re.fullmatch(rb"[A-Za-z]{4}", ctype):
            raise _Unsafe("PNG chunk")
        payload = data[pos + 8:pos + 8 + length]
        crc = int.from_bytes(data[pos + 8 + length:pos + 12 + length], "big")
        if crc != (zlib.crc32(ctype + payload) & 0xFFFFFFFF):
            raise _Unsafe("PNG CRC")
        raw = data[pos:pos + 12 + length]
        pos += 12 + length
        found = []
        orientation = None
        if ctype == b"eXIf":
            found, orientation = _exif_report(payload)
        elif ctype == b"tIME":
            found = [("fail", "date" if len(payload) == 7 else "custom", "PNG tIME")]
        elif ctype in (b"tEXt", b"zTXt", b"iTXt"):
            found = _png_text(ctype, payload)
        parts.append({"raw": raw, "type": ctype, "findings": _dedupe(found), "orientation": orientation})
        if ctype == b"IEND":
            if pos != len(data):
                raise _Unsafe("PNG trailing")
            return parts
    raise _Unsafe("PNG truncated")


def _png_strip(data):
    parts = _png_parts(data)
    findings = _dedupe([item for part in parts for item in part["findings"]])
    if not findings:
        return findings, data
    drop_exif = any(part["type"] == b"eXIf" and part["findings"] for part in parts)
    orientation = next((part["orientation"] for part in parts if part["orientation"] not in (None, 1)), None)
    minimal = _minimal_tiff(orientation) if drop_exif and orientation not in (None, 1) else None
    out = bytearray(_PNG_SIG)
    placed = minimal is None
    for part in parts:
        if part["type"] == b"eXIf" and drop_exif:
            if not placed:
                out += _png_chunk(b"eXIf", minimal)
                placed = True
            continue
        if part["findings"] and part["type"] in _STRIP_PNG:
            continue
        out += part["raw"]
    if not placed:
        out += _png_chunk(b"eXIf", minimal)
    return findings, bytes(out)


def _webp_chunks(data):
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise _Unsafe("WebP truncated")
    if int.from_bytes(data[4:8], "little") != len(data) - 8:
        raise _Unsafe("WebP size")
    pos = 12
    chunks = []
    while pos < len(data):
        if pos + 8 > len(data):
            raise _Unsafe("WebP truncated")
        fourcc = data[pos:pos + 4]
        size = int.from_bytes(data[pos + 4:pos + 8], "little")
        if size > len(data) - pos - 8:
            raise _Unsafe("WebP length")
        end = pos + 8 + size
        pad = size & 1
        if end + pad > len(data):
            raise _Unsafe("WebP truncated")
        chunks.append({"fourcc": fourcc, "payload": data[pos + 8:end], "raw": data[pos:end + pad]})
        pos = end + pad
    return chunks


def _webp_strip(data):
    findings = []
    orientation = None
    drop_exif = changed = False
    kept = []
    saved_exif = []
    for chunk in _webp_chunks(data):
        fourcc = chunk["fourcc"]
        if fourcc == b"EXIF":
            payload = chunk["payload"][6:] if chunk["payload"].startswith(_EXIF_ID) else chunk["payload"]
            extra, orient = _exif_report(payload)
            if orientation is None or (orientation == 1 and orient not in (None, 1)):
                orientation = orient
            if extra:
                findings.extend(extra)
                drop_exif = changed = True
            else:
                saved_exif.append(chunk)
        elif fourcc == b"XMP ":
            findings.extend(_xmp(chunk["payload"], "WebP XMP"))
            changed = True
        else:
            kept.append(chunk)
    findings = _dedupe(findings)
    if not changed:
        return findings, data
    if drop_exif and orientation not in (None, 1):
        kept.append({"fourcc": b"EXIF", "payload": _minimal_tiff(orientation), "raw": None})
    elif not drop_exif:
        kept.extend(saved_exif)
    body = bytearray(b"WEBP")
    has_exif = any(item["fourcc"] == b"EXIF" for item in kept)
    for chunk in kept:
        payload = chunk["payload"]
        if chunk["fourcc"] == b"VP8X":
            if len(payload) != 10:
                raise _Unsafe("WebP VP8X")
            flags = payload[0] & ~0x0C
            if has_exif:
                flags |= 0x08
            body += b"VP8X" + (10).to_bytes(4, "little") + bytes([flags]) + payload[1:]
        elif chunk["raw"] is None:
            body += chunk["fourcc"] + len(payload).to_bytes(4, "little") + payload
            if len(payload) & 1:
                body += b"\x00"
        else:
            body += chunk["raw"]
    return findings, b"RIFF" + len(body).to_bytes(4, "little") + bytes(body)


def _gif_subblocks(data, pos):
    while True:
        if pos >= len(data):
            raise _Unsafe("GIF truncated")
        size = data[pos]
        pos += 1
        if size == 0:
            return pos
        if size > len(data) - pos:
            raise _Unsafe("GIF truncated")
        pos += size


def _gif_findings(data):
    if not data.startswith((b"GIF87a", b"GIF89a")) or len(data) < 13:
        raise _Unsafe("GIF truncated")
    pos = 13 + (3 * (2 ** ((data[10] & 7) + 1)) if data[10] & 0x80 else 0)
    trailer = bytes([0x01]) + bytes(range(255, -1, -1)) + bytes([0x00])
    found = []
    while pos < len(data):
        code = data[pos]
        if code == 0x3B:
            return found
        if code == 0x2C:
            if pos + 10 > len(data):
                raise _Unsafe("GIF truncated")
            local = data[pos + 9]
            pos += 10 + (3 * (2 ** ((local & 7) + 1)) if local & 0x80 else 0)
            if pos >= len(data):
                raise _Unsafe("GIF truncated")
            pos = _gif_subblocks(data, pos + 1)
            continue
        if code != 0x21 or pos + 2 > len(data):
            raise _Unsafe("GIF block")
        label = data[pos + 1]
        if label == 0xFF and data[pos + 2:pos + 14] == b"\x0bXMP DataXMP":
            at = data.find(trailer, pos + 14)
            end = at + len(trailer) if at != -1 else _gif_subblocks(data, pos + 14)
            found.extend(_xmp(data[pos + 14:end], "GIF XMP"))
            pos = end
            continue
        if label == 0xFE:
            found.append(("fail", "comment", "GIF comment"))
        pos = _gif_subblocks(data, pos + 2)
    raise _Unsafe("GIF truncated")


class _SvgScan:
    """Collect findings from the expat events. No tree, no entity expansion."""

    def __init__(self):
        self.found = []
        self.depth = 0
        self.meta = 0

    def start(self, name, attrs):
        self.depth += 1
        if self.depth > _MAX_DEPTH:
            raise _Unsafe("SVG depth")
        local = name.rpartition(" ")[2]
        if self.meta == 0 and local == "metadata":
            self.meta = self.depth
            self.found.append(("fail", "custom", "SVG metadata"))
        elif self.meta and local in _SVG_META:
            self.found.append(("fail", _SVG_META[local], "SVG metadata"))
        for attr, value in attrs.items():
            space, _, local = attr.rpartition(" ")
            home = _looks_like_home(value)
            if space == _INKSCAPE and local == "export-filename":
                self.found.append(("fail", "software-path", "SVG inkscape:export-filename"))
            elif space == _INKSCAPE and local in ("export-xdpi", "export-ydpi"):
                self.found.append(("fail", "custom", "SVG inkscape:" + local))
            elif space == _SODIPODI and local == "docname":
                self.found.append(("fail", "software-path" if home else "custom", "SVG sodipodi:docname"))
            elif home:
                self.found.append(("fail", "software-path", "SVG attribute"))

    def end(self, _name):
        if self.meta == self.depth:
            self.meta = 0
        self.depth -= 1

    def text(self, value):
        if self.meta and _looks_like_home(value):
            self.found.append(("fail", "software-path", "SVG metadata"))

    def doctype(self, _name, _system, _public, has_subset):
        if has_subset:
            raise _Unsafe("SVG unreadable")

    def entity(self, *_args):
        raise _Unsafe("SVG unreadable")


def _svg_findings(data):
    if len(data) > _MAX_SVG:
        raise _Unsafe("SVG size")
    scan = _SvgScan()
    parser = expat.ParserCreate(namespace_separator=" ")
    parser.buffer_text = True
    parser.StartElementHandler = scan.start
    parser.EndElementHandler = scan.end
    parser.CharacterDataHandler = scan.text
    parser.StartDoctypeDeclHandler = scan.doctype
    parser.EntityDeclHandler = scan.entity
    try:
        parser.Parse(data, True)
    except expat.ExpatError:
        raise _Unsafe("SVG unreadable") from None
    return _dedupe(scan.found)


def _svg_start(data):
    """True when the start of the file is an XML prolog and an svg root or doctype."""
    sample = data[:_SNIFF]
    if b"\x00" in sample[:1024] or data.startswith(b"\x1f\x8b"):
        return False
    try:
        # A multibyte character may be cut at the end of the sample.
        text = codecs.getincrementaldecoder("utf-8")().decode(sample, False).lower()
    except UnicodeError:
        return False
    # Only an XML root identifies SVG; source and documentation can quote tags.
    # Linear scan: each prolog item is skipped with one str.find, never a backtracking regex.
    pos = 0
    while True:
        while pos < len(text) and (text[pos] == "\ufeff" or text[pos].isspace()):
            pos += 1
        if text.startswith("<?", pos):
            end = text.find("?>", pos + 2)
            step = 2
        elif text.startswith("<!--", pos):
            end = text.find("-->", pos + 4)
            step = 3
        else:
            break
        if end < 0:
            return False
        pos = end + step
    rest = text[pos:]
    return bool(re.match(r'<(?:[a-z_][\w.-]*:)?svg(?=[\s/>]|$)', rest)
                or re.match(r'<!doctype\s+svg\b', rest))


def _bmff_kind(data):
    if len(data) < 12 or data[4:8] != b"ftyp":
        return None
    size = int.from_bytes(data[:4], "big")
    end = min(len(data), size) if size >= 16 else len(data)
    brands = {data[8:12]} | {data[i:i + 4] for i in range(16, min(end, 16 + 4 * 31), 4) if i + 4 <= end}
    if brands & _BMFF_MEDIA and not brands & {b"heic", b"heix", b"hevc", b"hevx", b"heif", b"mif1", b"avif", b"avis"}:
        return "media"
    return "bmff"


def _magic(data):
    if data.startswith(b"\xff\xd8"):
        return "jpeg"
    if data.startswith(_PNG_SIG):
        return "png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if len(data) >= 12 and data[:4] == b"RIFF":
        return "webp" if data[8:12] == b"WEBP" else ("media" if data[8:12] in (b"WAVE", b"AVI ") else None)
    if data.startswith((b"ID3", b"fLaC", b"OggS")):
        return "media"
    kind = _bmff_kind(data)
    if kind:
        return kind
    if data.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff"
    return "svg" if _svg_start(data) else None


def _detect(path, data):
    kind = _magic(data)
    if kind == "media":
        return None
    if kind is None and _extension(path) in _EXT:
        return "claimed"
    return kind


def _process(kind, data):
    """Return (findings, cleaned bytes). GIF and SVG are fail-only: cleaned is None."""
    if kind == "jpeg":
        return _jpeg_strip(data)
    if kind == "png":
        return _png_strip(data)
    if kind == "webp":
        return _webp_strip(data)
    if kind == "gif":
        return _gif_findings(data), None
    if kind == "svg":
        return _svg_findings(data), None
    raise _Unsafe("unreadable image")


def _unsupported_where(kind):
    return _UNSUPPORTED[kind] + ": convert to JPEG, PNG or WebP first"


def handles(path: str, data: bytes) -> bool:
    """True when the bytes are a handled or recognised-unsupported image."""
    return _detect(path, _as_bytes(data)) is not None


def findings(path: str, data: bytes) -> list[tuple[str, str, str]]:
    """Return (level, kind, where) for metadata. Where never holds a value."""
    data = _as_bytes(data)
    kind = _detect(path, data)
    if kind is None:
        return []
    if kind in _UNSUPPORTED:
        return [("fail", "unsupported", _unsupported_where(kind))]
    try:
        return _process(kind, data)[0]
    except _Unsafe as error:
        return [("fail", "unreadable", str(error))]


def strip(path: str, data: bytes) -> bytes:
    """Remove strippable metadata. Raise ValueError when that is not safe."""
    data = _as_bytes(data)
    kind = _detect(path, data)
    if kind is None:
        raise ValueError("not an image")
    if kind in _UNSUPPORTED:
        raise ValueError(_unsupported_where(kind))
    try:
        found, cleaned = _process(kind, data)
    except _Unsafe as error:
        raise ValueError(str(error)) from None
    if cleaned is None:
        if found:
            raise ValueError(_FIX)
        return data
    return cleaned
