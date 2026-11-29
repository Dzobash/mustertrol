"""Photo metadata findings and a byte-preserving strip.

Values are never returned. JPEG COM, GIF comment extensions and PNG text
comments are metadata containers and are removed. Colour profiles, JFIF and
Adobe APP14 stay so the picture still shows the right colours.
"""
import re
import zlib
from urllib.parse import unquote

_XMP = b"http://ns.adobe.com/xap/1.0/\x00"
_XMP_EXT = b"http://ns.adobe.com/xmp/extension/\x00"
_EXIF_ID = b"Exif\x00\x00"
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_KEEP_PNG = {
    b"IHDR", b"PLTE", b"IDAT", b"IEND", b"cHRM", b"gAMA", b"iCCP", b"sBIT",
    b"sRGB", b"tRNS", b"bKGD", b"pHYs", b"sPLT", b"hIST", b"acTL", b"fcTL",
    b"fdAT", b"oFFs", b"pCAL", b"sCAL",
}
_STRIP_PNG = {b"eXIf", b"tEXt", b"zTXt", b"iTXt", b"tIME"}
_TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8}
_DEVICE = {
    0x010F: "EXIF Make", 0x0110: "EXIF Model", 0x013C: "EXIF HostComputer",
    0xA431: "EXIF BodySerialNumber", 0xA432: "EXIF LensSpecification",
    0xA433: "EXIF LensMake", 0xA434: "EXIF LensModel", 0xA435: "EXIF LensSerialNumber",
    0xC614: "EXIF UniqueCameraModel", 0xC62F: "EXIF CameraSerialNumber",
    0x927C: "EXIF MakerNote",
}
_DATE = {
    0x0132: "EXIF DateTime", 0x9003: "EXIF DateTimeOriginal",
    0x9004: "EXIF DateTimeDigitized", 0x9010: "EXIF OffsetTime",
    0x9011: "EXIF OffsetTimeOriginal", 0x9012: "EXIF OffsetTimeDigitized",
}
_AUTHOR = {
    0x013B: "EXIF Artist", 0x8298: "EXIF Copyright", 0x9C9D: "EXIF XPAuthor",
    0xA430: "EXIF CameraOwnerName",
}
_COMMENT = {0x010E: "EXIF ImageDescription", 0x9286: "EXIF UserComment", 0x9C9C: "EXIF XPComment"}
_SOFTWARE = {0x0131: "EXIF Software", 0x000B: "EXIF ProcessingSoftware"}
_THUMB = {0x0111, 0x0117, 0x0201, 0x0202}
_PNG_TEXT = {
    "Author": "author", "Artist": "author", "Copyright": "author",
    "Comment": "comment", "Description": "comment", "Software": "software-path",
    "Source": "software-path", "Creation Time": "date", "Title": "custom",
    "Disclaimer": "custom", "Warning": "custom",
}
_IPTC = {
    (2, 80): ("author", "IPTC By-line"), (2, 85): ("author", "IPTC By-line Title"),
    (2, 110): ("author", "IPTC Credit"), (2, 116): ("author", "IPTC Copyright"),
    (2, 122): ("author", "IPTC Writer"), (2, 115): ("organisation", "IPTC Source"),
    (2, 55): ("date", "IPTC Date Created"), (2, 60): ("date", "IPTC Time Created"),
    (2, 62): ("date", "IPTC Digital Creation Date"),
    (2, 63): ("date", "IPTC Digital Creation Time"),
    (2, 120): ("comment", "IPTC Caption"), (2, 5): ("custom", "IPTC Object Name"),
}
_HEIC = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis"}
_HEIF = {b"heif", b"mif1", b"msf1"}
_AVIF = {b"avif", b"avis"}
_MEDIA = {
    b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"mp71",
    b"avc1", b"dash", b"msdh", b"M4V ", b"m4v ", b"qt  ", b"M4A ", b"M4B ",
    b"f4v ", b"3gp4", b"3gp5", b"3gp6",
}
_EXT = {
    ".jpg": "jpeg", ".jpeg": "jpeg", ".jpe": "jpeg", ".jfif": "jpeg",
    ".png": "png", ".gif": "gif", ".webp": "webp", ".svg": "svg", ".svgz": "svg",
    ".heic": "heic", ".heif": "heif", ".hif": "heif", ".avif": "avif",
    ".tif": "tiff", ".tiff": "tiff", ".dng": "dng", ".cr2": "cr2", ".cr3": "cr3",
    ".nef": "nef", ".arw": "arw", ".orf": "orf", ".rw2": "rw2", ".raf": "raf",
}
_NAMES = {
    "heic": "HEIC", "heif": "HEIF", "avif": "AVIF", "tiff": "TIFF", "dng": "DNG",
    "cr2": "CR2", "cr3": "CR3", "nef": "NEF", "arw": "ARW", "orf": "ORF",
    "rw2": "RW2", "raf": "RAF",
}
_UNSUPPORTED = set(_NAMES)
_INKSCAPE = "http://www.inkscape.org/namespaces/inkscape"
_SODIPODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
_HOME = (b"/" + b"home/", b"/" + b"Users/")
_MAX_SVG = 4 * 1024 * 1024
_MAX_DEPTH = 128
_READ = 4096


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
    seen = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _contains_home(blob):
    return any(marker in blob for marker in _HOME) or b"~/" in blob


def _text_has_home(text):
    flat = text.replace("\\", "/")
    return "~/" in flat or ("/" + "home/") in flat or ("/" + "Users/") in flat


def _looks_like_home(value):
    if _text_has_home(value):
        return True
    if len(value) > 65536:
        return False
    for text in (unquote(value), _xml_unescape(value)):
        if _text_has_home(text):
            return True
    return False


def _xml_unescape(value):
    if len(value) > _READ:
        value = value[:_READ]
    out = []
    i = 0
    while i < len(value) and len(out) < _READ:
        if value[i] != "&":
            out.append(value[i])
            i += 1
            continue
        semi = value.find(";", i + 1, i + 16)
        if semi < 0:
            out.append(value[i])
            i += 1
            continue
        token = value[i + 1:semi]
        i = semi + 1
        char = None
        if token in {"amp", "lt", "gt", "quot", "apos"}:
            char = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}[token]
        elif token.startswith("#") and len(token) > 1:
            try:
                point = int(token[2:], 16) if token[1] in "xX" else int(token[1:], 10)
                if 0 <= point <= 0x10FFFF:
                    char = chr(point)
            except ValueError:
                char = None
        out.append(char if char is not None else "&" + token + ";")
    return "".join(out)


def _u16(data, pos, endian):
    return int.from_bytes(data[pos:pos + 2], endian)


def _u32(data, pos, endian):
    return int.from_bytes(data[pos:pos + 4], endian)


def _payload(data, endian, typ, count, field):
    size = _TYPE_SIZE.get(typ)
    if not size or count <= 0:
        return b""
    if count > (1 << 28):
        total = 1 << 30
    else:
        total = size * count
    if total <= 4:
        return field.to_bytes(4, endian)[:total]
    if field < 0 or field >= len(data):
        raise _Unsafe("EXIF offset")
    return data[field:field + min(total, _READ, len(data) - field)]


def _nonempty(raw):
    return bool(raw.replace(b"\x00", b"").strip())


def _exif_report(data):
    if len(data) < 8 or data[:2] not in (b"II", b"MM") or data[2:4] not in (b"\x2a\x00", b"\x00\x2a"):
        raise _Unsafe("EXIF header")
    endian = "little" if data[:2] == b"II" else "big"
    if int.from_bytes(data[2:4], endian) != 42:
        raise _Unsafe("EXIF header")
    findings = []
    orientation = None
    seen = set()

    def walk(offset, thumbnail=False, depth=0):
        nonlocal orientation
        if depth > 8 or offset in seen or offset + 2 > len(data):
            raise _Unsafe("EXIF directory")
        seen.add(offset)
        count = _u16(data, offset, endian)
        table = offset + 2
        if count > 1000 or table + count * 12 + 4 > len(data):
            raise _Unsafe("EXIF directory")
        thumb = False
        for index in range(count):
            pos = table + index * 12
            tag = _u16(data, pos, endian)
            typ = _u16(data, pos + 2, endian)
            cnt = _u32(data, pos + 4, endian)
            field = _u32(data, pos + 8, endian)
            if tag in _THUMB:
                thumb = True
            if tag == 0x0112 and not thumbnail:
                raw = _payload(data, endian, typ, cnt, field)
                if len(raw) >= 2:
                    orientation = int.from_bytes(raw[:2], endian)
                continue
            if tag == 0x8769 and not thumbnail:
                walk(field if typ == 4 and cnt == 1 else 0, depth=depth + 1)
                continue
            if tag == 0x8825 and not thumbnail:
                point = field if typ == 4 and cnt == 1 else 0
                if point == 0:
                    raise _Unsafe("EXIF offset")
                walk(point, depth=depth + 1)
                findings.append(("fail", "gps", "EXIF GPS"))
                continue
            where = _DEVICE.get(tag) or _DATE.get(tag) or _AUTHOR.get(tag) or _COMMENT.get(tag) or _SOFTWARE.get(tag)
            if where is None or thumbnail:
                continue
            raw = _payload(data, endian, typ, cnt, field)
            if tag != 0x927C and not _nonempty(raw):
                continue
            if tag in _DEVICE:
                kind = "device"
            elif tag in _DATE:
                kind = "date"
            elif tag in _AUTHOR:
                kind = "author"
            elif tag in _COMMENT:
                kind = "comment"
            else:
                kind = "software-path"
            findings.append(("fail", kind, where))
            if typ == 2 and _contains_home(raw):
                findings.append(("fail", "software-path", "EXIF path"))
        nxt = _u32(data, table + count * 12, endian)
        return nxt, thumb

    nxt, _thumb = walk(int.from_bytes(data[4:8], endian))
    if nxt:
        _nxt, thumb = walk(nxt, thumbnail=True, depth=1)
        if thumb:
            findings.append(("fail", "thumbnail", "EXIF thumbnail"))
    return _dedupe(findings), orientation


def _xmp_extra(payload):
    found = []
    def has(*needles):
        return any(needle in payload for needle in needles)
    if has(b"GPSLatitude", b"GPSLongitude", b"GPSAltitude"):
        found.append(("fail", "gps", "XMP GPS"))
    if has(b"tiff:Make", b"tiff:Model", b"aux:SerialNumber", b"BodySerialNumber", b"LensModel"):
        found.append(("fail", "device", "XMP device"))
    if has(b"xmp:CreateDate", b"xmp:ModifyDate", b"exif:DateTimeOriginal", b"photoshop:DateCreated"):
        found.append(("fail", "date", "XMP date"))
    if has(b"dc:creator", b"dc:rights", b"photoshop:Credit"):
        found.append(("fail", "author", "XMP author"))
    if has(b"xmp:CreatorTool"):
        found.append(("fail", "software-path", "XMP software"))
    if _contains_home(payload):
        found.append(("fail", "software-path", "XMP path"))
    return found


def _iptc(block, findings):
    pos = 0
    while pos < len(block):
        if not block[pos:].strip(b"\x00"):
            return
        if pos + 5 > len(block) or block[pos] != 0x1C:
            raise _Unsafe("JPEG APP13")
        record, dataset = block[pos + 1], block[pos + 2]
        size = int.from_bytes(block[pos + 3:pos + 5], "big")
        pos += 5
        if size > len(block) - pos:
            raise _Unsafe("JPEG APP13")
        value = block[pos:pos + size]
        pos += size
        if record != 2 or not value.strip(b"\x00 "):
            continue
        kind, where = _IPTC.get((record, dataset), ("custom", "IPTC dataset"))
        findings.append(("fail", kind, where))


def _app13(payload, findings):
    if not payload.startswith(b"Photoshop 3.0\x00"):
        findings.append(("fail", "custom", "JPEG APP13"))
        return
    data = payload[14:]
    pos = 0
    seen = 0
    try:
        while pos < len(data):
            if not data[pos:].strip(b"\x00"):
                break
            if pos + 8 > len(data) or data[pos:pos + 4] != b"8BIM":
                raise _Unsafe("JPEG APP13")
            pos += 4
            rid = int.from_bytes(data[pos:pos + 2], "big")
            pos += 2
            name_len = data[pos]
            pos += 1 + name_len
            if (1 + name_len) % 2:
                pos += 1
            if pos + 4 > len(data):
                raise _Unsafe("JPEG APP13")
            size = int.from_bytes(data[pos:pos + 4], "big")
            pos += 4
            if size > len(data) - pos:
                raise _Unsafe("JPEG APP13")
            block = data[pos:pos + size]
            pos += size
            if size % 2 and pos < len(data):
                pos += 1
            if rid == 0x0404:
                _iptc(block, findings)
            elif rid in (0x0409, 0x040C):
                findings.append(("fail", "thumbnail", "Photoshop thumbnail"))
            seen += 1
            if seen > 10000:
                raise _Unsafe("JPEG APP13")
    except _Unsafe:
        if not findings:
            findings.append(("fail", "custom", "JPEG APP13"))
        return
    if not findings:
        findings.append(("fail", "custom", "JPEG APP13"))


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


def _jpeg_parts(data):
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        raise _Unsafe("JPEG truncated")
    parts = [{"raw": data[:2], "findings": [], "orientation": None, "exif": False}]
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
            parts.append({"raw": data[start:pos], "findings": [], "orientation": None, "exif": False})
            if pos < len(data):
                parts.append({"raw": data[pos:], "findings": [], "orientation": None, "exif": False})
            return parts
        if marker in (0x00, 0x01) or 0xD0 <= marker <= 0xD7 or marker == 0xD8:
            raise _Unsafe("JPEG marker")
        if pos + 2 > len(data):
            raise _Unsafe("JPEG truncated")
        seglen = int.from_bytes(data[pos:pos + 2], "big")
        if seglen < 2 or pos + seglen > len(data):
            raise _Unsafe("JPEG length")
        payload = data[pos + 2:pos + seglen]
        header_end = pos + seglen
        if marker == 0xDA:
            ent = header_end
            while ent < len(data):
                if data[ent] != 0xFF:
                    ent += 1
                    continue
                nxt = ent + 1
                while nxt < len(data) and data[nxt] == 0xFF:
                    nxt += 1
                if nxt >= len(data):
                    raise _Unsafe("JPEG truncated")
                code = data[nxt]
                if code == 0x00 or 0xD0 <= code <= 0xD7:
                    ent = nxt + 1
                    continue
                break
            else:
                raise _Unsafe("JPEG truncated")
            parts.append({"raw": data[start:ent], "findings": [], "orientation": None, "exif": False})
            pos = ent
            continue
        raw = data[start:header_end]
        pos = header_end
        findings = []
        orientation = None
        exif = False
        if marker == 0xFE:
            findings.append(("fail", "comment", "JPEG COM"))
        elif marker == 0xE0 and payload.startswith(b"JFIF\x00"):
            pass
        elif marker == 0xE0 and payload.startswith(b"JFXX\x00"):
            findings.append(("fail", "thumbnail", "JFXX thumbnail"))
        elif marker == 0xE2 and payload.startswith(b"ICC_PROFILE\x00"):
            pass
        elif marker == 0xEE and payload.startswith(b"Adobe\x00"):
            pass
        elif marker == 0xE1 and payload.startswith(_EXIF_ID):
            exif = True
            extra, orientation = _exif_report(payload[6:])
            findings.extend(extra)
        elif marker == 0xE1 and payload.startswith(_XMP_EXT):
            findings.append(("fail", "xmp", "JPEG XMP extended"))
            findings.extend(_xmp_extra(payload))
        elif marker == 0xE1 and payload.startswith(_XMP):
            findings.append(("fail", "xmp", "JPEG XMP"))
            findings.extend(_xmp_extra(payload))
        elif marker == 0xED:
            _app13(payload, findings)
        elif 0xE0 <= marker <= 0xEF:
            findings.append(("fail", "custom", "JPEG APP" + str(marker - 0xE0)))
        parts.append({"raw": raw, "findings": _dedupe(findings), "orientation": orientation, "exif": exif})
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


def _inflate_cap(data):
    try:
        stream = zlib.decompressobj()
        out = stream.decompress(data, _READ)
    except zlib.error:
        return None
    if stream.unconsumed_tail or not stream.eof:
        return None
    return out


def _png_text_kind(keyword, where, text):
    kind = _PNG_TEXT.get(keyword, "xmp" if "xmp" in keyword.lower() else "custom")
    if keyword == "XML:com.adobe.xmp":
        kind = "xmp"
    found = [("fail", kind, where)]
    if kind == "xmp" and text:
        found.extend(_xmp_extra(text if isinstance(text, bytes) else text.encode("latin-1", "ignore")))
    if isinstance(text, bytes) and _contains_home(text):
        found.append(("fail", "software-path", where))
    return found


def _png_text_findings(ctype, payload):
    where = {b"tEXt": "PNG tEXt", b"zTXt": "PNG zTXt", b"iTXt": "PNG iTXt"}[ctype]
    if ctype == b"tEXt":
        cut = payload.find(b"\x00")
        if cut < 0:
            return [("fail", "custom", where)]
        keyword = payload[:cut].decode("latin-1", "replace")
        return _png_text_kind(keyword, where, payload[cut + 1:])
    if ctype == b"zTXt":
        cut = payload.find(b"\x00")
        if cut < 0 or cut + 2 > len(payload):
            return [("fail", "custom", where)]
        keyword = payload[:cut].decode("latin-1", "replace")
        text = _inflate_cap(payload[cut + 2:]) if payload[cut + 1] == 0 else None
        return _png_text_kind(keyword, where, text if text is not None else b"")
    cut = payload.find(b"\x00")
    if cut < 0 or cut + 2 > len(payload):
        return [("fail", "custom", where)]
    keyword = payload[:cut].decode("latin-1", "replace")
    flag, method = payload[cut + 1], payload[cut + 2]
    rest = payload[cut + 3:]
    lang = rest.find(b"\x00")
    if lang < 0:
        return [("fail", "custom", where)]
    rest = rest[lang + 1:]
    trans = rest.find(b"\x00")
    if trans < 0 or flag not in (0, 1):
        return [("fail", "custom", where)]
    text = rest[trans + 1:]
    if flag == 1:
        text = _inflate_cap(text) if method == 0 else None
        text = b"" if text is None else text
    return _png_text_kind(keyword, where, text)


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
        if len(ctype) != 4 or any(c not in range(65, 91) and c not in range(97, 123) for c in ctype):
            raise _Unsafe("PNG chunk")
        payload = data[pos + 8:pos + 8 + length]
        crc = int.from_bytes(data[pos + 8 + length:pos + 12 + length], "big")
        if crc != (zlib.crc32(ctype + payload) & 0xFFFFFFFF):
            raise _Unsafe("PNG CRC")
        raw = data[pos:pos + 12 + length]
        pos += 12 + length
        findings = []
        orientation = None
        if ctype == b"eXIf":
            findings, orientation = _exif_report(payload)
        elif ctype == b"tIME":
            findings = [("fail", "date" if len(payload) == 7 else "custom", "PNG tIME")]
        elif ctype in (b"tEXt", b"zTXt", b"iTXt"):
            findings = _png_text_findings(ctype, payload)
        parts.append({"raw": raw, "type": ctype, "findings": _dedupe(findings), "orientation": orientation})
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
    chunks = _webp_chunks(data)
    findings = []
    orientation = None
    changed = False
    drop_exif = False
    kept = []
    saved_exif = []
    for chunk in chunks:
        fourcc = chunk["fourcc"]
        if fourcc == b"EXIF":
            payload = chunk["payload"][6:] if chunk["payload"].startswith(_EXIF_ID) else chunk["payload"]
            extra, orient = _exif_report(payload)
            if orientation is None or (orientation == 1 and orient not in (None, 1)):
                orientation = orient
            if extra:
                findings.extend(extra)
                drop_exif = True
                changed = True
            else:
                saved_exif.append(chunk)
            continue
        if fourcc == b"XMP ":
            findings.append(("fail", "xmp", "WebP XMP"))
            findings.extend(_xmp_extra(chunk["payload"]))
            changed = True
            continue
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
        if chunk["fourcc"] == b"VP8X":
            payload = chunk["payload"]
            if len(payload) != 10:
                raise _Unsafe("WebP VP8X")
            flags = payload[0] & ~0x0C
            if has_exif:
                flags |= 0x08
            payload = bytes([flags]) + payload[1:]
            body += b"VP8X" + (10).to_bytes(4, "little") + payload
            continue
        if chunk["raw"] is None:
            payload = chunk["payload"]
            body += chunk["fourcc"] + len(payload).to_bytes(4, "little") + payload
            if len(payload) & 1:
                body += b"\x00"
            continue
        body += chunk["raw"]
    return findings, b"RIFF" + len(body).to_bytes(4, "little") + bytes(body)


def _gif_subblocks(data, pos):
    steps = 0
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
        steps += 1
        if steps > len(data):
            raise _Unsafe("GIF block")


def _gif_strip(data):
    if not (data.startswith(b"GIF87a") or data.startswith(b"GIF89a")) or len(data) < 13:
        raise _Unsafe("GIF truncated")
    packed = data[10]
    gct = 3 * (2 ** ((packed & 7) + 1)) if packed & 0x80 else 0
    if 13 + gct > len(data):
        raise _Unsafe("GIF truncated")
    pos = 13 + gct
    out = bytearray(data[:pos])
    findings = []
    trailer = bytes([0x01]) + bytes(range(255, -1, -1)) + bytes([0x00])
    while pos < len(data):
        code = data[pos]
        if code == 0x3B:
            out += data[pos:]
            if pos + 1 != len(data):
                # Bytes after the trailer are not a GIF block. Keep them only
                # when the file otherwise parsed; they are not a known segment.
                pass
            return _dedupe(findings), (bytes(out) if findings else data)
        if code == 0x2C:
            start = pos
            if pos + 10 > len(data):
                raise _Unsafe("GIF truncated")
            local = data[pos + 9]
            pos += 10
            if local & 0x80:
                pos += 3 * (2 ** ((local & 7) + 1))
            if pos >= len(data):
                raise _Unsafe("GIF truncated")
            pos = _gif_subblocks(data, pos + 1)
            out += data[start:pos]
            continue
        if code != 0x21 or pos + 2 > len(data):
            raise _Unsafe("GIF block")
        label = data[pos + 1]
        if label == 0xFF and pos + 14 <= len(data) and data[pos + 2] == 11 and data[pos + 3:pos + 14] == b"XMP DataXMP":
            at = data.find(trailer, pos + 14)
            if at != -1:
                end = at + len(trailer)
            else:
                end = _gif_subblocks(data, pos + 14)
            findings.append(("fail", "xmp", "GIF XMP"))
            findings.extend(_xmp_extra(data[pos + 14:end]))
            pos = end
            continue
        end = _gif_subblocks(data, pos + 2)
        if label == 0xFE:
            findings.append(("fail", "comment", "GIF comment"))
            pos = end
            continue
        out += data[pos:end]
        pos = end
    raise _Unsafe("GIF truncated")


def _qname(name):
    if ":" in name:
        prefix, local = name.split(":", 1)
        return prefix, local
    return "", name


def _tag_end(text, start):
    quote = ""
    i = start
    while i < len(text):
        char = text[i]
        if quote:
            if char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char == ">":
            return i
        i += 1
    return -1


def _parse_tag(raw):
    if len(raw) < 3 or raw[0] != "<" or raw[-1] != ">":
        return None
    if raw.startswith("<?") or raw.startswith("<!"):
        return {"kind": "other", "raw": raw}
    body_end = len(raw) - 1
    if raw.startswith("</"):
        return {"kind": "end", "name": raw[2:-1].strip(), "raw": raw}
    empty = raw.endswith("/>")
    i = 1
    while i < body_end and not raw[i].isspace() and raw[i] not in "/>":
        i += 1
    name = raw[1:i]
    if not name:
        return None
    attrs = []
    while i < body_end:
        while i < body_end and raw[i].isspace():
            i += 1
        if i >= body_end or raw[i] == "/":
            break
        ws = i
        while ws > 1 and raw[ws - 1].isspace():
            ws -= 1
        start = i
        while i < body_end and not raw[i].isspace() and raw[i] not in "=/>":
            i += 1
        aname = raw[start:i]
        if not aname:
            return None
        while i < body_end and raw[i].isspace():
            i += 1
        if i >= body_end or raw[i] != "=":
            return None
        i += 1
        while i < body_end and raw[i].isspace():
            i += 1
        if i >= body_end or raw[i] not in "\"'":
            return None
        quote = raw[i]
        i += 1
        value_at = i
        while i < body_end and raw[i] != quote:
            i += 1
        if i >= body_end:
            return None
        value = raw[value_at:i]
        i += 1
        attrs.append({"name": aname, "value": value, "raw": raw[ws:i]})
        if len(attrs) > 1000:
            return None
    return {"kind": "empty" if empty else "start", "name": name, "attrs": attrs, "raw": raw}


def _svg_attr_drop(attr, lookup):
    prefix, local = _qname(attr["name"])
    ns = lookup(prefix) if prefix else ""
    ink = prefix == "inkscape" or ns == _INKSCAPE
    sodi = prefix == "sodipodi" or ns == _SODIPODI
    home = _looks_like_home(attr["value"])
    if ink and local == "export-filename":
        return ("fail", "software-path", "SVG inkscape:export-filename")
    if ink and local in {"export-xdpi", "export-ydpi"}:
        return ("fail", "custom", "SVG inkscape:" + local)
    if sodi and local == "docname":
        kind = "software-path" if home else "custom"
        return ("fail", kind, "SVG sodipodi:docname")
    if home and not attr["name"].startswith("xmlns"):
        return ("fail", "software-path", "SVG attribute")
    return None


def _has_svg_elem(inner, local):
    for token in ("<" + local, ":" + local):
        start = 0
        while True:
            at = inner.find(token, start)
            if at < 0:
                break
            after = at + len(token)
            if after >= len(inner) or inner[after] in " \t\r\n/>":
                return True
            start = at + 1
    return False


def _metadata_findings(inner, attrs, lookup):
    found = []
    for attr in attrs:
        item = _svg_attr_drop(attr, lookup)
        if item:
            found.append(item)
    if _has_svg_elem(inner, "creator") or _has_svg_elem(inner, "contributor") or _has_svg_elem(inner, "rights"):
        found.append(("fail", "author", "SVG metadata"))
    if _has_svg_elem(inner, "date"):
        found.append(("fail", "date", "SVG metadata"))
    if "xmpmeta" in inner or "adobe:ns:meta" in inner:
        found.append(("fail", "xmp", "SVG metadata"))
    if _looks_like_home(inner):
        found.append(("fail", "software-path", "SVG metadata"))
    if not found:
        found.append(("fail", "custom", "SVG metadata"))
    return found


def _svg_strip(data):
    if len(data) > _MAX_SVG:
        raise _Unsafe("SVG size")
    if b"\x00" in data or b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise _Unsafe("SVG unreadable")
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        raise _Unsafe("SVG unreadable") from None
    findings = []
    out = []
    stack = []
    ns_stack = []
    meta = 0
    meta_at = 0
    meta_attrs = None
    pos = 0
    tags = 0

    def lookup(prefix):
        for frame in reversed(ns_stack):
            if prefix in frame:
                return frame[prefix]
        return ""

    while pos < len(text):
        if text[pos] != "<":
            nxt = text.find("<", pos)
            if nxt < 0:
                nxt = len(text)
            if meta == 0:
                out.append(text[pos:nxt])
            pos = nxt
            continue
        if text.startswith("<!--", pos):
            end = text.find("-->", pos + 4)
            if end < 0:
                raise _Unsafe("SVG unreadable")
            if meta == 0:
                out.append(text[pos:end + 3])
            pos = end + 3
            continue
        if text.startswith("<![CDATA[", pos):
            end = text.find("]]>", pos + 9)
            if end < 0:
                raise _Unsafe("SVG unreadable")
            if meta == 0:
                out.append(text[pos:end + 3])
            pos = end + 3
            continue
        if text.startswith("<?", pos):
            end = text.find("?>", pos + 2)
            if end < 0:
                raise _Unsafe("SVG unreadable")
            if meta == 0:
                out.append(text[pos:end + 2])
            pos = end + 2
            continue
        if text.startswith("<!", pos):
            raise _Unsafe("SVG unreadable")
        end = _tag_end(text, pos)
        if end < 0:
            raise _Unsafe("SVG unreadable")
        raw = text[pos:end + 1]
        tag = _parse_tag(raw)
        if tag is None:
            raise _Unsafe("SVG unreadable")
        tags += 1
        if tags > 100000:
            raise _Unsafe("SVG size")
        if tag["kind"] == "other":
            if meta == 0:
                out.append(raw)
            pos = end + 1
            continue
        if tag["kind"] == "end":
            prefix, local = _qname(tag["name"])
            if not stack or stack[-1] != local:
                raise _Unsafe("SVG unreadable")
            frame_open = ns_stack.pop()
            stack.pop()
            if meta and local == "metadata":
                meta -= 1
                if meta == 0:
                    inner = text[meta_at:pos]

                    def remember(prefix, frame=frame_open):
                        if prefix in frame:
                            return frame[prefix]
                        return lookup(prefix)

                    findings.extend(_metadata_findings(inner, meta_attrs or [], remember))
                    meta_attrs = None
            elif meta == 0:
                out.append(raw)
            pos = end + 1
            continue
        prefix, local = _qname(tag["name"])
        frame = {}
        for attr in tag["attrs"]:
            if attr["name"] == "xmlns":
                frame[""] = _xml_unescape(attr["value"])
            elif attr["name"].startswith("xmlns:"):
                frame[attr["name"][6:]] = _xml_unescape(attr["value"])
        ns_stack.append(frame)
        if meta == 0 and local == "metadata":
            if tag["kind"] == "empty":
                findings.extend(_metadata_findings("", tag["attrs"], lookup))
                ns_stack.pop()
            else:
                meta = 1
                meta_at = end + 1
                meta_attrs = tag["attrs"]
                stack.append(local)
                if len(stack) > _MAX_DEPTH:
                    raise _Unsafe("SVG depth")
            pos = end + 1
            continue
        if meta:
            ns_stack.pop()
            if tag["kind"] == "start":
                if local == "metadata":
                    meta += 1
                stack.append(local)
                ns_stack.append(frame)
                if len(stack) > _MAX_DEPTH:
                    raise _Unsafe("SVG depth")
            pos = end + 1
            continue
        if tag["kind"] == "start":
            stack.append(local)
            if len(stack) > _MAX_DEPTH:
                raise _Unsafe("SVG depth")
        decisions = [_svg_attr_drop(attr, lookup) for attr in tag["attrs"]]
        if tag["kind"] != "start":
            ns_stack.pop()
        dropped = [item for item in decisions if item]
        if not dropped:
            out.append(raw)
        else:
            findings.extend(dropped)
            kept = [attr["raw"] for attr, item in zip(tag["attrs"], decisions) if item is None]
            rebuilt = "<" + tag["name"] + "".join(kept) + ("/>" if tag["kind"] == "empty" else ">")
            out.append(rebuilt)
        pos = end + 1
    if stack or meta:
        raise _Unsafe("SVG unreadable")
    findings = _dedupe(findings)
    if not findings:
        return findings, data
    return findings, "".join(out).encode("utf-8")


def _brands(data):
    if len(data) < 12 or data[4:8] != b"ftyp":
        return None
    brands = [data[8:12]]
    size = int.from_bytes(data[:4], "big")
    end = min(len(data), size) if size >= 16 else len(data)
    pos = 16
    while pos + 4 <= end and len(brands) < 32:
        brands.append(data[pos:pos + 4])
        pos += 4
    return brands


def _tiff_family(data, ext):
    specific = {
        ".dng": "dng", ".nef": "nef", ".arw": "arw", ".orf": "orf", ".rw2": "rw2",
        ".cr2": "cr2", ".cr3": "cr3", ".raf": "raf",
    }
    if ext in specific:
        return specific[ext]
    head = data[:_READ]
    if b"NIKON" in head:
        return "nef"
    if b"SONY" in head:
        return "arw"
    if b"OLYMP" in head:
        return "orf"
    if b"Adobe DNG" in head:
        return "dng"
    return "tiff"


def _magic(data, ext):
    if data.startswith(b"\xff\xd8"):
        return "jpeg"
    if data.startswith(_PNG_SIG):
        return "png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] in (b"WAVE", b"AVI "):
        return "media"
    if data.startswith((b"ID3", b"fLaC", b"OggS")):
        return "media"
    brands = _brands(data)
    if brands is not None:
        if any(brand in _HEIC for brand in brands):
            return "heic"
        if any(brand in _HEIF for brand in brands):
            return "heif"
        if any(brand in _AVIF for brand in brands):
            return "avif"
        if any(brand == b"crx " for brand in brands):
            return "cr3"
        if any(brand in _MEDIA for brand in brands):
            return "media"
    if data.startswith(b"FUJIFILMCCD-RAW"):
        return "raf"
    if data.startswith((b"IIRO", b"MMOR", b"IIRS")):
        return "orf"
    if data.startswith(b"IIU\x00"):
        return "rw2"
    if data.startswith((b"II*\x00", b"MM\x00*")):
        if len(data) >= 10 and data[8:10] == b"CR":
            return "cr2"
        return _tiff_family(data, ext)
    sample = data[:65536]
    if b"\x00" not in sample[:1024] and not data.startswith(b"\x1f\x8b"):
        try:
            text = sample.decode("utf-8").lower()
        except UnicodeError:
            text = ""
        # Only an XML root identifies SVG; source/documentation can quote tags.
        prolog = r'\A[\ufeff\s]*(?:(?:<\?.*?\?>|<!--.*?-->)\s*)*'
        if (re.match(prolog + r'<(?:[a-z_][\w.-]*:)?svg(?=[\s/>]|$)', text, re.S)
                or re.match(prolog + r'<!doctype\s+svg\b', text, re.S)):
            return "svg"
    return None


def _detect(path, data):
    ext = _extension(path)
    kind = _magic(data, ext)
    if kind == "media":
        return None
    if kind is not None:
        return kind
    if ext in _EXT:
        return "claimed"
    return None


def _process(kind, data):
    if kind == "jpeg":
        return _jpeg_strip(data)
    if kind == "png":
        return _png_strip(data)
    if kind == "webp":
        return _webp_strip(data)
    if kind == "gif":
        return _gif_strip(data)
    if kind == "svg":
        return _svg_strip(data)
    raise _Unsafe("unreadable image")


def _unsupported_where(kind):
    return _NAMES[kind] + ": convert to JPEG, PNG or WebP first"


def handles(path: str, data: bytes) -> bool:
    """True when the bytes are a handled or recognised-unsupported image."""
    data = _as_bytes(data)
    return _detect(path, data) is not None


def findings(path: str, data: bytes) -> list[tuple[str, str, str]]:
    """Return (level, kind, where) for metadata. Where never holds a value."""
    data = _as_bytes(data)
    kind = _detect(path, data)
    if kind is None:
        return []
    if kind in _UNSUPPORTED:
        return [("fail", "unsupported", _unsupported_where(kind))]
    if kind == "claimed":
        return [("fail", "unreadable", "unreadable image")]
    try:
        found, _cleaned = _process(kind, data)
    except _Unsafe as error:
        return [("fail", "unreadable", str(error))]
    return found


def strip(path: str, data: bytes) -> bytes:
    """Remove strippable metadata. Raise ValueError when that is not safe."""
    data = _as_bytes(data)
    kind = _detect(path, data)
    if kind is None:
        raise ValueError("not an image")
    if kind in _UNSUPPORTED:
        raise ValueError(_unsupported_where(kind))
    if kind == "claimed":
        raise ValueError("unreadable image")
    try:
        found, cleaned = _process(kind, data)
    except _Unsafe as error:
        raise ValueError(str(error)) from None
    if any(item[1] in {"unreadable", "unsupported"} for item in found):
        raise ValueError("unreadable image")
    return cleaned
