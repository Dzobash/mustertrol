"""Synthetic document fixtures only: every value is documentation-grade."""
import io
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest.mock import patch

from test_metadata_images import jpeg_segment, jpeg_image, png_chunk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import metadata_documents as md

ROOT = Path(__file__).resolve().parents[1]
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
CUSTOM = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
DC = "http://purl.org/dc/elements/1.1/"
DCTERMS = "http://purl.org/dc/terms/"
APP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
VT = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
WML = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
WREL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
W14 = "http://schemas.microsoft.com/office/word/2010/wordml"
ODF = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
ODF_META = "urn:oasis:names:tc:opendocument:xmlns:meta:1.0"
ODF_TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
ODF_CONFIG = "urn:oasis:names:tc:opendocument:xmlns:config:1.0"
XLINK = "http://www.w3.org/1999/xlink"
DECL = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'


def zip_bytes(parts, stored=(), comment=b""):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, blob in parts.items():
            method = zipfile.ZIP_STORED if name in stored else zipfile.ZIP_DEFLATED
            archive.writestr(zipfile.ZipInfo(name, (2026, 1, 2, 3, 4, 5)), blob, compress_type=method)
        archive.comment = comment
    return buffer.getvalue()


def read_zip(data):
    return zipfile.ZipFile(io.BytesIO(data))


def docx_parts(**overrides):
    core_text = ('<cp:coreProperties xmlns:cp="' + CP + '" xmlns:dc="' + DC +
                 '" xmlns:dcterms="' + DCTERMS + '" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
                 "<dc:title>Synthetic Title</dc:title><dc:subject>Synthetic Subject</dc:subject>"
                 "<dc:creator>Example User</dc:creator><cp:lastModifiedBy>Example User</cp:lastModifiedBy>"
                 '<dcterms:created xsi:type="dcterms:W3CDTF">2026-11-29T10:00:00Z</dcterms:created>'
                 '<dcterms:modified xsi:type="dcterms:W3CDTF">2026-11-29T11:00:00Z</dcterms:modified>'
                 "<cp:lastPrinted>2026-11-28T09:00:00Z</cp:lastPrinted><cp:revision>3</cp:revision>"
                 "<cp:keywords>synthetic keywords</cp:keywords><cp:contentStatus>Draft</cp:contentStatus>"
                 "</cp:coreProperties>")
    core = DECL + core_text.encode()
    app_text = ('<Properties xmlns="' + APP + '" xmlns:vt="' + VT + '">'
                "<Application>Synthetic Writer</Application><AppVersion>1.0</AppVersion>"
                "<Company>Example Company</Company><Manager>Example Manager</Manager>"
                "<TotalTime>42</TotalTime><Template>synthetic.dotx</Template>"
                "<HyperlinkBase>https://example.com/base</HyperlinkBase></Properties>")
    app = DECL + app_text.encode()
    custom = ('<cust:customProperties xmlns:cust="' + CUSTOM + '" xmlns:vt="' + VT + '">'
              '<cust:property name="SynthProp" fmtid="{D5CDD505-2EB9-101B-9397-08002B2CF9AE}" pid="2">'
              '<vt:lpstr>synthetic value</vt:lpstr></cust:property>'
              '<cust:property name="Other" fmtid="{D5CDD505-2EB9-101B-9397-08002B2CF9AE}" pid="3">'
              '<vt:lpstr>other value</vt:lpstr></cust:property>'
              "</cust:customProperties>").encode()
    settings_text = ('<w:settings xmlns:w="' + WML + '" xmlns:r="' + REL + '" xmlns:mc="' + MC +
                     '" xmlns:w14="' + W14 + '" mc:Ignorable="w14">'
                     '<w:zoom w:percent="100"/><w:attachedTemplate r:id="rId1" w:templateType="normal"/></w:settings>')
    settings = DECL + settings_text.encode()
    rels = ('<Relationships xmlns="' + REL + '">'
            '<Relationship Id="rId1" Type="' + WREL + '/attachedTemplate" Target="file:///home/you/templates/example.ott"/>'
            '<Relationship Id="rId2" Type="' + WREL + '/image" Target="../media/image1.png"/>'
            '<Relationship Id="rId3" Type="' + WREL + '/hyperlink" Target="https://example.com/synthetic"/>'
            '<Relationship Id="rId4" Type="' + WREL + '/image" Target="file:///home/you/media/logo.png" TargetMode="External"/>'
            "</Relationships>").encode()
    document = ('<w:document xmlns:w="' + WML + '"><w:body><w:p>'
                '<w:ins w:id="1" w:author="Example User"><w:r><w:t>new</w:t></w:r></w:ins>'
                '<w:del w:id="2" w:author="Example User"><w:r><w:delText>old</w:delText></w:r></w:del>'
                "</w:p></w:body></w:document>").encode()
    parts = {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
        "_rels/.rels": '<Relationships xmlns="' + REL + '"/>',
        "word/_rels/settings.xml.rels": rels,
        "word/document.xml": document,
        "docProps/core.xml": core,
        "docProps/app.xml": app,
        "docProps/custom.xml": custom,
        "word/settings.xml": settings,
        "word/comments.xml": ('<w:comments xmlns:w="' + WML + '"><w:comment w:author="Example User"/></w:comments>').encode(),
    }
    parts.update(overrides)
    return {name: blob if isinstance(blob, bytes) else blob.encode() for name, blob in parts.items()}


def full_docx():
    return zip_bytes(docx_parts())


def synthetic_png(metadata=False):
    return (PNG_MAGIC + png_chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
            + (png_chunk(b'tEXt', b'Author\0Example User') if metadata else b'')
            + png_chunk(b'IDAT', zlib.compress(b'\0\0\0\0')) + png_chunk(b'IEND', b''))


def odt_parts(**overrides):
    parts = {
        "mimetype": b"application/vnd.oasis.opendocument.text",
        "META-INF/manifest.xml": '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>',
        "meta.xml": ('<office:document-meta xmlns:office="' + ODF + '" xmlns:meta="' + ODF_META + '" xmlns:dc="' + DC +
                     '" xmlns:xlink="' + XLINK + '"><office:meta><meta:generator>Synthetic/1.0</meta:generator>'
                     "<meta:initial-creator>Example User</meta:initial-creator><dc:creator>Example User</dc:creator>"
                     "<meta:printed-by>Example User</meta:printed-by>"
                     "<meta:creation-date>2026-11-29T10:00:00</meta:creation-date><dc:date>2026-11-29T11:00:00</dc:date>"
                     "<meta:print-date>2026-11-28T09:00:00</meta:print-date>"
                     "<meta:editing-cycles>3</meta:editing-cycles><meta:editing-duration>PT2H</meta:editing-duration>"
                     '<meta:user-defined meta:name="Synth">synthetic value</meta:user-defined>'
                     '<meta:template xlink:href="file:///home/you/templates/example.ott"/></office:meta></office:document-meta>').encode(),
        "settings.xml": ('<office:document-settings xmlns:office="' + ODF + '" xmlns:config="' + ODF_CONFIG + '">'
                         '<office:settings><config:config-item-set config:name="oconfiguration">'
                         '<config:config-item config:name="PrinterName">synthetic-printer.example</config:config-item>'
                         '<config:config-item config:name="PrinterSetup">c3ludGhldGlj</config:config-item>'
                         '<config:config-item config:name="Other">keep</config:config-item>'
                         "</config:config-item-set></office:settings></office:document-settings>").encode(),
        "content.xml": ('<office:document-content xmlns:office="' + ODF + '" xmlns:text="' + ODF_TEXT + '" xmlns:dc="' + DC +
                        '"><office:body><office:text><text:p>synthetic</text:p>'
                        '<office:annotation dc:creator="Example User"><dc:date>2026-11-29</dc:date></office:annotation>'
                        "<text:tracked-changes><text:insertion/></text:tracked-changes>"
                        "</office:text></office:body></office:document-content>").encode(),
        "Pictures/logo.png": synthetic_png(),
    }
    parts.update(overrides)
    return {name: blob if isinstance(blob, bytes) else blob.encode() for name, blob in parts.items()}


def full_odt():
    return zip_bytes(odt_parts(), stored=("mimetype",))


def pdf_stream(extra, blob, filters=b""):
    return (b"<< /Length " + str(len(blob)).encode() + b" " + extra + filters + b">>\nstream\n"
            + blob + b"\nendstream")


def assemble_pdf(objects, trailer=b"", root=b"1 0 R", prefix=b""):
    out = bytearray(prefix + b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = {}
    for number, body in objects:
        offsets[number] = len(out)
        out += ("%d 0 obj\n" % number).encode() + body + b"\nendobj\n"
    xref = len(out)
    highest = max(offsets) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % highest
    for number in range(1, highest):
        out += b"%010d 00000 n \n" % offsets[number]
    out += b"trailer\n<< /Size %d /Root " % highest + root + b" " + trailer + b">>\n"
    out += b"startxref\n%d\n%%%%EOF\n" % xref
    return bytes(out)


def minimal_pdf_pages(extra_catalog=b"", page_extra=b"", trailer=b"", extra_objects=()):
    objects = [
        (1, b"<< /Type /Catalog /Pages 2 0 R " + extra_catalog + b">>"),
        (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"),
        (3, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] " + page_extra + b">>"),
    ]
    objects.extend(extra_objects)
    return assemble_pdf(objects, trailer)


def object_stream_pdf(members, compress=False):
    """PDF 1.5 with the given (number, body) objects packed in one object stream."""
    out = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    for number, body in [(1, b"<< /Type /Catalog /Pages 2 0 R >>"),
                         (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")]:
        out += ("%d 0 obj\n" % number).encode() + body + b"\nendobj\n"
    bodies, offsets, position = b"", [], 0
    for number, body in members:
        offsets.append(b"%d %d" % (number, position))
        bodies += body + b"\n"
        position = len(bodies)
    header = b" ".join(offsets) + b"\n"
    payload = header + bodies
    if compress:
        payload = zlib.compress(payload)
    flate = b"/Filter /FlateDecode " if compress else b""
    xref_offset = len(out)
    out += (b"5 0 obj\n<< /Type /ObjStm /N %d /First %d %s/Length %d >>\nstream\n"
            % (len(members), len(header), flate, len(payload)))
    out += payload + b"\nendstream\nendobj\n"
    out += b"trailer\n<< /Root 1 0 R /Size 7 >>\nstartxref\n%d\n%%%%EOF\n" % xref_offset
    return bytes(out)


def assemble_pdf_modern(info=b"<< /Author (Example User) >>", compress=False):
    """PDF 1.5 layout: xref stream plus the Info object inside an object stream."""
    out = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    offsets = {}
    for number, body in [(1, b"<< /Type /Catalog /Pages 2 0 R >>"),
                         (2, b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"),
                         (3, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 10 10] >>")]:
        offsets[number] = len(out)
        out += ("%d 0 obj\n" % number).encode() + body + b"\nendobj\n"
    header = b"4 0 "
    payload = header + info
    offsets[5] = len(out)
    if compress:
        packed = zlib.compress(payload)
        out += (b"5 0 obj\n<< /Type /ObjStm /N 1 /First %d /Filter /FlateDecode /Length %d >>\nstream\n"
                % (len(header), len(packed)))
        out += packed + b"\nendstream\nendobj\n"
    else:
        out += b"5 0 obj\n<< /Type /ObjStm /N 1 /First %d /Length %d >>\nstream\n" % (len(header), len(payload))
        out += payload + b"\nendstream\nendobj\n"
    entries = [(0, 0, 0)]
    for number in (1, 2, 3):
        entries.append((1, offsets[number], 0))
    entries.append((2, 5, 0))
    entries.append((1, offsets[5], 0))
    entries.append((1, len(out), 0))
    xref_offset = len(out)
    table = bytearray()
    for kind, field2, field3 in entries:
        table.append(kind)
        table += field2.to_bytes(4, "big") + field3.to_bytes(2, "big")
    out += b"6 0 obj\n<< /Type /XRef /Size 7 /W [1 4 2] /Root 1 0 R /Info 4 0 R /Length %d >>\nstream\n" % len(table)
    out += table + b"\nendstream\nendobj\n"
    out += b"startxref\n%d\n%%%%EOF\n" % xref_offset
    return bytes(out)


def assemble_linearized(extra_update=False):
    """A linearized one-revision PDF, optionally with one incremental update."""
    out = bytearray(b"%PDF-1.5\n")
    out += b"1 0 obj\n<< /Linearized 1 /L 1000 /H [100 200] /O 2 0 R /E 300 /N 1 /T 400 >>\nendobj\n"
    second = len(out)
    out += b"2 0 obj\n<< /Type /Catalog /Pages 3 0 R >>\nendobj\n"
    third = len(out)
    out += b"3 0 obj\n<< /Type /Pages /Kids [4 0 R] /Count 1 >>\nendobj\n"
    fourth = len(out)
    out += b"4 0 obj\n<< /Type /Page /Parent 3 0 R /MediaBox [0 0 10 10] >>\nendobj\n"
    first_xref = len(out)
    out += b"xref\n0 5\n0000000000 65535 f \n"
    out += b"%010d 00000 n \n%010d 00000 n \n%010d 00000 n \n%010d 00000 n \n" % (second - 9, second, third, fourth)
    out += b"trailer\n<< /Size 5 /Root 2 0 R /Prev 0 >>\n"
    out += b"startxref\n%d\n%%%%EOF\n" % first_xref
    main_xref = len(out)
    out += b"xref\n0 5\n0000000000 65535 f \n"
    out += b"%010d 00000 n \n%010d 00000 n \n%010d 00000 n \n%010d 00000 n \n" % (second - 9, second, third, fourth)
    out += b"trailer\n<< /Size 5 /Root 2 0 R /Prev %d >>\n" % first_xref
    out += b"startxref\n%d\n%%%%EOF\n" % main_xref
    if extra_update:
        updated = len(out)
        out += b"xref\n0 1\n0000000000 65535 f \n"
        out += b"trailer\n<< /Size 5 /Root 2 0 R /Prev %d >>\n" % main_xref
        out += b"startxref\n%d\n%%%%EOF\n" % updated
    return bytes(out)


def raw_entries(data):
    """Independent local-header view of a zip: name -> (header, payload, flags)."""
    eocd = data.rfind(b"PK\x05\x06")
    (_sig, _disk, _cdd, _de, count, _cds, cd_offset, _cl) = struct.unpack_from("<IHHHHIIH", data, eocd)
    entries = {}
    position = cd_offset
    for _ in range(count):
        (_s, _vm, _vn, flags, method, _mt, _md, crc, csize, usize, name_len, extra_len,
         comment_len, _ds, _ia, _ea, offset) = struct.unpack_from("<IHHHHHHIIIHHHHHII", data, position)
        name = data[position + 46:position + 46 + name_len].decode()
        (_s2, _vn2, lflags, _lm, _lt, _ld, _lcrc, _lcs, _lu, lname_len, lextra_len) = struct.unpack_from(
            "<IHHHHHIIIHH", data, offset)
        start = offset + 30 + lname_len + lextra_len
        length = csize
        if lflags & 0x8:
            length += 16 if data[start + csize:start + csize + 4] == b"PK\x07\x08" else 12
        entries[name] = (data[offset:start], data[start:start + length], lflags, crc, usize, method)
        position += 46 + name_len + extra_len + comment_len
    return entries


def lying_zip(entries):
    """Craft a zip whose declared uncompressed sizes or entry count misbehave."""
    out = bytearray()
    records = []
    for name, blob, declared, method in entries:
        engine = zlib.compressobj(6, zlib.DEFLATED, -15) if method == 8 else None
        payload = engine.compress(blob) + engine.flush() if engine else blob
        offset = len(out)
        name_bytes = name.encode()
        crc = zlib.crc32(blob) & 0xFFFFFFFF
        out += struct.pack("<IHHHHHIIIHH", 0x04034b50, 20, 0, method, 0, 0, crc,
                           len(payload), declared, len(name_bytes), 0)
        out += name_bytes + payload
        records.append((name_bytes, crc, len(payload), declared, method, offset))
    central = len(out)
    for name_bytes, crc, csize, declared, method, offset in records:
        out += struct.pack("<IHHHHHHIIIHHHHHII", 0x02014b50, 20, 20, 0, method, 0, 0,
                           crc, csize, declared, len(name_bytes), 0, 0, 0, 0, 0, offset)
        out += name_bytes
    out += struct.pack("<IHHHHIIH", 0x06054b50, 0, 0, len(records), len(records),
                       len(out) - central, central, 0)
    return bytes(out)


def streamed_zip(parts):
    """Craft a zip whose last entry uses flag bit 3 with a 16-byte data descriptor."""
    out = bytearray()
    offsets = []
    records = []
    for name, blob, method, flags in parts:
        engine = zlib.compressobj(6, zlib.DEFLATED, -15) if method == 8 else None
        payload = engine.compress(blob) + engine.flush() if engine else blob
        crc = zlib.crc32(blob) & 0xFFFFFFFF
        name_bytes = name.encode()
        offsets.append(len(out))
        header = (0, 0, 0) if flags & 0x8 else (crc, len(payload), len(blob))
        out += struct.pack("<IHHHHHIIIHH", 0x04034b50, 20, flags, method, 0, 0,
                           header[0], header[1], header[2], len(name_bytes), 0)
        out += name_bytes + payload
        if flags & 0x8:
            out += b"PK\x07\x08" + struct.pack("<III", crc, len(payload), len(blob))
        records.append((name_bytes, crc, len(payload), len(blob), method, flags, offsets.pop()))
    central = len(out)
    for name_bytes, crc, csize, usize, method, flags, offset in records:
        out += struct.pack("<IHHHHHHIIIHHHHHII", 0x02014b50, 20, 20, flags, method, 0, 0,
                           crc, csize, usize, len(name_bytes), 0, 0, 0, 0, 0, offset)
        out += name_bytes
    out += struct.pack("<IHHHHIIH", 0x06054b50, 0, 0, len(records), len(records),
                       len(out) - central, central, 0)
    return bytes(out)


class HandlesTests(unittest.TestCase):
    def test_content_decides_the_type(self):
        docx = full_docx()
        odt = full_odt()
        pdf = minimal_pdf_pages(extra_objects=[(4, b"<< /Author (Example User) >>")],
                                trailer=b"/Info 4 0 R ")
        for data, name in ((docx, "synthetic.docx"), (docx, "renamed.png"),
                           (docx, "UPPER.DOCX"), (odt, "renamed.docx"), (odt, "b.ods"),
                           (pdf, "renamed.docx"), (pdf, "c.pdf")):
            with self.subTest(name=name):
                self.assertTrue(md.handles(name, data))
        for data, name in ((b"plain text", "synthetic.txt"), (b"\xff\xd8\xff\xe0jpeg", "renamed.bin"),
                           (b"", "synthetic.bin"), (b"PK\x03\x04", "plain.zip"),
                           (docx[:40], "plain.zip")):
            with self.subTest(name=name):
                self.assertFalse(md.handles(name, data))

    def test_claimed_document_with_other_content_fails_closed(self):
        for data, name, label in ((b"plain text", "synthetic.docx", "OOXML zip"),
                                  (b"plain text", "synthetic.xlsm", "OOXML zip"),
                                  (b"\xff\xd8\xff\xe0jpeg", "synthetic.odt", "ODF zip"),
                                  (b"", "synthetic.ods", "ODF zip"),
                                  (b"markdown text", "synthetic.pdf", "PDF"),
                                  (b"PK\x03\x04 broken", "synthetic.docx", "OOXML zip"),
                                  (b"not a zip", "legacy.doc", "OOXML zip"),
                                  (b"markdown text", "notes.md", None)):
            with self.subTest(name=name):
                rows = md.findings(name, data)
                if label is None:
                    self.assertFalse(md.handles(name, data))
                    self.assertEqual(rows, [])
                    continue
                self.assertTrue(md.handles(name, data))
                self.assertEqual(rows, [("fail", "unreadable", label)])
                with self.assertRaises(ValueError):
                    md.strip(name, data)

    def test_pdf_magic_is_a_header_not_a_source_literal(self):
        for data in (b"OPENINGS = (b'%PDF-1.7', b'other')\n",
                     b"# PDF example\nUse `%PDF-1.7` as a header.\n",
                     b"# header\n\nAn example PDF header in prose:\n\n%PDF-1.7\nmore text\n"):
            with self.subTest(data=data):
                self.assertFalse(md.handles('notes.md', data))
                self.assertEqual(md.findings('notes.md', data), [])
        self.assertEqual(md.findings('renamed.bin', b'%PDF-1.7\nbroken\n'),
                         [('fail', 'unreadable', 'PDF')])
        markdown = b"# header\n\nAn example PDF header in prose:\n\n%PDF-1.7\nmore text\n"
        self.assertEqual(md.findings('synthetic.pdf', markdown),
                         [('fail', 'unreadable', 'PDF')])

    def test_prefixed_pdf_headers_still_identify_documents(self):
        for prefix in (b'\xef\xbb\xbf', b'example preamble\n', b'\0example'):
            pdf = assemble_pdf([(1, b'<< /Type /Catalog >>'), (2, b'<< /Author (Example User) >>')],
                               trailer=b'/Info 2 0 R', prefix=prefix)
            with self.subTest(prefix=prefix):
                self.assertTrue(md.handles('renamed.bin', pdf))
                self.assertEqual(md.findings('renamed.bin', pdf), [('fail', 'author', 'PDF Info /Author')])

    def test_truncated_document_is_unreadable(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("[Content_Types].xml", b"<Types/>")
            archive.writestr("word/document.xml", b"<w/>")
        truncated = buffer.getvalue()[:60]
        self.assertTrue(md.handles("synthetic.docx", truncated))
        self.assertEqual(md.findings("synthetic.docx", truncated),
                         [("fail", "unreadable", "OOXML zip")])
        with self.assertRaises(ValueError):
            md.strip("synthetic.docx", truncated)
        self.assertFalse(md.handles("synthetic.zip", truncated))
        self.assertTrue(md.handles("SYNTHETIC.DOCX", truncated))
        self.assertEqual(md.findings("SYNTHETIC.DOCX", truncated),
                         [("fail", "unreadable", "OOXML zip")])

    def test_unhandled_content_without_claimed_name_is_empty(self):
        self.assertEqual(md.findings("notes.txt", b"plain text"), [])
        with self.assertRaises(ValueError):
            md.strip("notes.txt", b"plain text")

    def test_odf_mimetype_content_decides(self):
        for mime in (b"application/vnd.oasis.opendocument.spreadsheet",
                     b"application/vnd.oasis.opendocument.presentation",
                     b"application/vnd.oasis.opendocument.graphics",
                     b"application/vnd.oasis.opendocument.text-template"):
            data = zip_bytes({"mimetype": mime, "meta.xml": '<m xmlns:dc="' + DC +
                              '"><dc:creator>Example User</dc:creator></m>'}, stored=("mimetype",))
            with self.subTest(mime=mime):
                self.assertTrue(md.handles("anything.bin", data))
                self.assertIn(("fail", "author", "meta.xml dc:creator"),
                              md.findings("anything.bin", data))

    def test_old_office_magic_is_unsupported(self):
        ole2 = OLE2_MAGIC + b"\x00" * 8
        row = ("fail", "unsupported", "old Office format: save as .docx/.xlsx/.pptx or PDF first")
        for name in ("legacy.doc", "legacy.xls", "legacy.ppt", "renamed.bin", "renamed.docx"):
            with self.subTest(name=name):
                self.assertTrue(md.handles(name, ole2))
                self.assertEqual(md.findings(name, ole2), [row])
        with self.assertRaises(ValueError):
            md.strip("legacy.doc", ole2)


class OoxmlTests(unittest.TestCase):
    def test_reports_every_planned_finding(self):
        expected = [
            ("fail", "author", "docProps/core.xml dc:creator"),
            ("fail", "author", "docProps/core.xml cp:lastModifiedBy"),
            ("fail", "date", "docProps/core.xml dcterms:created"),
            ("fail", "date", "docProps/core.xml dcterms:modified"),
            ("fail", "date", "docProps/core.xml cp:lastPrinted"),
            ("fail", "custom", "docProps/core.xml cp:revision"),
            ("fail", "custom", "docProps/core.xml cp:keywords"),
            ("fail", "custom", "docProps/core.xml cp:contentStatus"),
            ("fail", "organisation", "docProps/app.xml Company"),
            ("fail", "organisation", "docProps/app.xml Manager"),
            ("fail", "custom", "docProps/app.xml TotalTime"),
            ("fail", "custom", "docProps/app.xml Template"),
            ("fail", "custom", "docProps/app.xml HyperlinkBase"),
            ("fail", "custom", "docProps/custom.xml cp:property"),
            ("fail", "software-path", "word/settings.xml w:attachedTemplate"),
            ("fail", "comment", "word/comments.xml"),
            ("fail", "software-path", "word/_rels/settings.xml.rels attachedTemplate"),
            ("fail", "software-path", "word/_rels/settings.xml.rels external target"),
            ("fail", "tracked-change", "word/document.xml w:ins"),
            ("fail", "tracked-change", "word/document.xml w:del"),
        ]
        self.assertEqual(md.findings("synthetic.docx", full_docx()), expected)

    def test_title_subject_and_application_stay(self):
        for row in md.findings("synthetic.docx", full_docx()):
            self.assertNotIn("Title", row[2])
            self.assertNotIn("Subject", row[2])
            self.assertNotIn("Application", row[2])

    def test_strip_removes_only_strippable_findings(self):
        stripped = md.strip("synthetic.docx", full_docx())
        self.assertEqual(md.findings("synthetic.docx", stripped), [
            ("fail", "comment", "word/comments.xml"),
            ("fail", "tracked-change", "word/document.xml w:ins"),
            ("fail", "tracked-change", "word/document.xml w:del"),
        ])
        archive = read_zip(stripped)
        self.assertIn(b"Synthetic Title", archive.read("docProps/core.xml"))
        self.assertIn(b"Synthetic Writer", archive.read("docProps/app.xml"))
        self.assertNotIn(b"Example User", archive.read("docProps/core.xml"))
        self.assertNotIn(b"Example Company", archive.read("docProps/app.xml"))

    def test_strip_preserves_the_container(self):
        original = full_docx()
        stripped = md.strip("synthetic.docx", original)
        first, second = read_zip(original), read_zip(stripped)
        self.assertEqual(first.namelist(), second.namelist())
        edited = {"docProps/core.xml", "docProps/app.xml", "docProps/custom.xml",
                  "word/settings.xml", "word/_rels/settings.xml.rels"}
        for name in first.namelist():
            self.assertEqual(first.getinfo(name).compress_type, second.getinfo(name).compress_type, name)
            if name not in edited:
                self.assertEqual(first.read(name), second.read(name), name)
        before, after = raw_entries(original), raw_entries(stripped)
        for name, entry in before.items():
            if name in edited:
                continue
            self.assertEqual(entry, after[name], name)
        core = second.read("docProps/core.xml")
        self.assertTrue(core.startswith(DECL))
        self.assertIn(b"xmlns:dc=", core)
        custom = second.read("docProps/custom.xml")
        self.assertIn(b'xmlns:vt="' + VT.encode() + b'"', custom)
        self.assertNotIn(b"SynthProp", custom)

    def test_strip_is_idempotent(self):
        original = full_docx()
        once = md.strip("synthetic.docx", original)
        self.assertEqual(md.strip("synthetic.docx", once), once)
        clean = zip_bytes({
            "[Content_Types].xml": "<Types/>",
            "docProps/core.xml": '<cp:coreProperties xmlns:cp="' + CP + '"/>',
            "word/document.xml": '<w:document xmlns:w="' + WML + '"><w:body/></w:document>',
        })
        self.assertEqual(md.findings("synthetic.docx", clean), [])
        self.assertEqual(md.strip("synthetic.docx", clean), clean)

    def test_settings_keeps_declarations_and_ignorable(self):
        stripped = md.strip("synthetic.docx", full_docx())
        settings = read_zip(stripped).read("word/settings.xml")
        self.assertNotIn(b"attachedTemplate", settings)
        self.assertIn(b"mc:Ignorable=", settings)
        self.assertIn(b"xmlns:w14=", settings)
        self.assertIn(b"<w:zoom", settings)

    def test_custom_properties_use_the_real_namespace(self):
        real = ('<cust:customProperties xmlns:cust="' + CUSTOM + '" xmlns:vt="' + VT + '">'
                '<cust:property name="SynthProp"><vt:lpstr>synthetic value</vt:lpstr></cust:property>'
                "</cust:customProperties>").encode()
        rebound = ('<z:customProperties xmlns:z="' + CUSTOM + '" xmlns:vt="' + VT + '">'
                   '<z:property name="SynthProp"><vt:lpstr>synthetic value</vt:lpstr></z:property>'
                   "</z:customProperties>").encode()
        for part in (real, rebound):
            data = zip_bytes(docx_parts(**{"docProps/custom.xml": part}))
            with self.subTest(prefix=part[:5]):
                self.assertIn(("fail", "custom", "docProps/custom.xml cp:property"),
                              md.findings("synthetic.docx", data))
                stripped = md.strip("synthetic.docx", data)
                self.assertNotIn(b"SynthProp", read_zip(stripped).read("docProps/custom.xml"))
        wrong = ('<cp:customProperties xmlns:cp="' + CP + '" xmlns:vt="' + VT + '">'
                 '<cp:property name="X"><vt:lpstr>value</vt:lpstr></cp:property>'
                 "</cp:customProperties>").encode()
        data = zip_bytes(docx_parts(**{"docProps/custom.xml": wrong}))
        self.assertNotIn(("fail", "custom", "docProps/custom.xml cp:property"),
                         md.findings("synthetic.docx", data))

    def test_each_external_rels_target_form_is_judged_alone(self):
        cases = [("C:/you/templates/logo.png", "External", True), ("d:\\you\\logo.png", "External", True),
                 ("file:///home/you/logo.png", "external", True), ("ftp://example.com/logo.png", "External", False),
                 ("https://example.com/c:/logo.png", "External", False), ("-c:\\you\\logo.png", "External", True),
                 ("a_c:/you/logo.png", "External", True), ("_c:\\you\\logo.png", "External", True)]
        for target, mode, flagged in cases:
            rels = ('<Relationships xmlns="' + REL + '"><Relationship Id="rId1" Type="' + WREL
                    + '/image" Target="' + target + '" TargetMode="' + mode + '"/></Relationships>').encode()
            data = zip_bytes(docx_parts(**{"xl/_rels/workbook.xml.rels": rels}))
            rows = [row for row in md.findings("synthetic.xlsx", data) if row[2].startswith("xl/_rels/")]
            with self.subTest(target=target, mode=mode):
                self.assertEqual(bool(rows), flagged)
                if flagged:  # Cleanup uses the same rule as the finding.
                    stripped = md.strip("synthetic.xlsx", data)
                    self.assertNotIn(target, read_zip(stripped).read("xl/_rels/workbook.xml.rels").decode())

    def test_rels_targets_are_flagged_and_emptied(self):
        external = ('<Relationships xmlns="' + REL + '">'
                    '<Relationship Id="rId1" Type="' + WREL + '/image" Target="FILE:///HOME/YOU/logo.png" TargetMode="External"/>'
                    '<Relationship Id="rId2" Type="' + WREL + '/image" Target="\\\\server.example\\share\\synthetic" TargetMode="External"/>'
                    '<Relationship Id="rId3" Type="' + WREL + '/image" Target="c:\\Users\\you\\logo.png" TargetMode="External"/>'
                    '<Relationship Id="rId4" Type="' + WREL + '/image" Target="~/templates/logo.png" TargetMode="External"/>'
                    '<Relationship Id="rId5" Type="' + WREL + '/hyperlink" Target="mailto:someone@example.com" TargetMode="External"/>'
                    '<Relationship Id="rId6" Type="' + WREL + '/hyperlink" Target="https://example.com/home/you/page" TargetMode="External"/>'
                    "</Relationships>").encode()
        data = zip_bytes(docx_parts(**{"xl/_rels/workbook.xml.rels": external}))
        rows = [row for row in md.findings("synthetic.xlsx", data) if row[2].startswith("xl/_rels/")]
        self.assertEqual(rows, [("fail", "software-path", "xl/_rels/workbook.xml.rels external target")])
        stripped = md.strip("synthetic.xlsx", data)
        rels = read_zip(stripped).read("xl/_rels/workbook.xml.rels").decode()
        self.assertEqual(rels.count('Target=""'), 4)
        self.assertNotIn("logo.png", rels)
        self.assertIn("mailto:someone@example.com", rels)
        self.assertIn("https://example.com/home/you/page", rels)
        self.assertFalse([row for row in md.findings("synthetic.xlsx", stripped)
                          if row[2].startswith("xl/_rels/")])
        settings_rels = read_zip(stripped).read("word/_rels/settings.xml.rels").decode()
        self.assertIn('Target=""', settings_rels)
        self.assertIn("../media/image1.png", settings_rels)
        self.assertIn("https://example.com/synthetic", settings_rels)

    def test_internal_rels_targets_pass_and_stay(self):
        workbook = ('<Relationships xmlns="' + REL + '">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/spreadsheetml/2006/worksheet" '
                    'Target="/xl/worksheets/sheet1.xml"/>'
                    "</Relationships>").encode()
        data = zip_bytes(docx_parts(**{"xl/_rels/workbook.xml.rels": workbook}))
        self.assertFalse(any("sheet1.xml" in row[2] for row in md.findings("synthetic.xlsx", data)))
        stripped = md.strip("synthetic.xlsx", data)
        self.assertEqual(read_zip(stripped).read("xl/_rels/workbook.xml.rels"), workbook)

    def test_embedded_packages_are_flagged_and_not_recursed(self):
        data = zip_bytes(docx_parts(**{
            "word/embeddings/oleObject1.xlsx": b"PK\x03\x04 synthetic embedded package",
            "xl/embeddings/Microsoft_Excel_Sheet1.xlsx": b"PK\x03\x04 synthetic",
            "ppt/embeddings/oleObject1.bin": OLE2_MAGIC + b" synthetic",
        }))
        expected = [
            ("fail", "embedded-file", "word/embeddings/oleObject1.xlsx"),
            ("fail", "embedded-file", "xl/embeddings/Microsoft_Excel_Sheet1.xlsx"),
            ("fail", "embedded-file", "ppt/embeddings/oleObject1.bin"),
        ]
        self.assertEqual([row for row in md.findings("synthetic.docx", data)
                          if row[1] == "embedded-file"], expected)
        stripped = md.strip("synthetic.docx", data)
        self.assertEqual(read_zip(stripped).read("word/embeddings/oleObject1.xlsx"),
                         b"PK\x03\x04 synthetic embedded package")
        self.assertEqual([row for row in md.findings("synthetic.docx", stripped)
                          if row[1] == "embedded-file"], expected)

    def test_odf_embedded_objects_are_flagged_and_not_recursed(self):
        data = zip_bytes(odt_parts(**{
            "Object 1/content.xml": ('<office:document-content xmlns:office="' + ODF + '" xmlns:text="' + ODF_TEXT +
                                     '"><office:body><office:text><text:p>embedded</text:p>'
                                     "<office:annotation/><text:tracked-changes/></office:text></office:body>"
                                     "</office:document-content>").encode(),
            "Object 2/content.xml": b"<office:document-content/>",
        }), stored=("mimetype",))
        rows = md.findings("synthetic.odt", data)
        self.assertEqual([row for row in rows if row[1] == "embedded-file"],
                         [("fail", "embedded-file", "Object 1/"),
                          ("fail", "embedded-file", "Object 2/")])
        self.assertFalse(any("Object 1" in row[2] and row[1] != "embedded-file" for row in rows))
        stripped = md.strip("synthetic.odt", data)
        self.assertIn(b"office:annotation", read_zip(stripped).read("Object 1/content.xml"))

    def test_malformed_xml_fails_as_unreadable(self):
        for part in ("docProps/core.xml", "word/document.xml", "word/_rels/settings.xml.rels",
                     "word/comments.xml"):
            with self.subTest(part=part):
                data = zip_bytes(docx_parts(**{part: b"<unclosed"}))
                self.assertEqual(md.findings("synthetic.docx", data),
                                [("fail", "unreadable", "OOXML zip")])
                try:
                    md.strip("synthetic.docx", data)
                except ValueError:
                    pass
        odf = zip_bytes(odt_parts(**{"content.xml": b"<unclosed"}), stored=("mimetype",))
        self.assertEqual(md.findings("synthetic.odt", odf), [("fail", "unreadable", "ODF zip")])

    def test_strip_deduplicates_xmlns_declarations_by_prefix(self):
        custom = ("<z:customProperties xmlns:z='" + CUSTOM + "' xmlns:vt='" + VT + "'>"
                  "<z:property name='SynthProp'><vt:lpstr>synthetic value</vt:lpstr></z:property>"
                  "</z:customProperties>").encode()
        data = zip_bytes(docx_parts(**{"docProps/custom.xml": custom}))
        stripped = md.strip("synthetic.docx", data)
        blob = read_zip(stripped).read("docProps/custom.xml")
        self.assertEqual(blob.count(b"xmlns:vt="), 1)
        self.assertEqual(blob.count(b"xmlns:z="), 1)
        self.assertNotIn(b"SynthProp", blob)
        self.assertEqual(md.findings("synthetic.docx", stripped), [
            ("fail", "comment", "word/comments.xml"),
            ("fail", "tracked-change", "word/document.xml w:ins"),
            ("fail", "tracked-change", "word/document.xml w:del"),
        ])

    def test_compression_of_each_entry_is_preserved(self):
        original = zip_bytes(docx_parts(), stored=("docProps/custom.xml",))
        stripped = md.strip("synthetic.docx", original)
        archive = read_zip(stripped)
        self.assertEqual(archive.getinfo("docProps/custom.xml").compress_type, zipfile.ZIP_STORED)
        self.assertEqual(archive.getinfo("docProps/core.xml").compress_type, zipfile.ZIP_DEFLATED)
        self.assertEqual(md.findings("synthetic.docx", stripped), [
            ("fail", "comment", "word/comments.xml"),
            ("fail", "tracked-change", "word/document.xml w:ins"),
            ("fail", "tracked-change", "word/document.xml w:del"),
        ])

    def test_matching_is_namespace_based_not_prefix_based(self):
        core = ('<z:root xmlns:z="' + CP + '" xmlns:d="' + DC + '"><d:creator>Example User</d:creator>'
                '<z:lastModifiedBy>Example User</z:lastModifiedBy></z:root>').encode()
        data = zip_bytes(docx_parts(**{"docProps/core.xml": core}))
        self.assertIn(("fail", "author", "docProps/core.xml dc:creator"), md.findings("synthetic.docx", data))
        self.assertIn(("fail", "author", "docProps/core.xml cp:lastModifiedBy"), md.findings("synthetic.docx", data))
        stripped = md.strip("synthetic.docx", data)
        self.assertNotIn(b"creator", read_zip(stripped).read("docProps/core.xml"))

    def test_comment_part_variants(self):
        parts = ("word/comments.xml", "word/commentsExtended.xml", "word/commentsIds.xml",
                 "word/people.xml", "xl/comments1.xml", "xl/threadedComments/threadedComment1.xml",
                 "ppt/comments/comment1.xml", "ppt/commentAuthors.xml")
        for part in parts:
            data = zip_bytes(docx_parts(**{part: "<empty/>"}))
            with self.subTest(part=part):
                self.assertIn(("fail", "comment", part), md.findings("synthetic.docx", data))

    def test_tracked_change_variants_in_any_part(self):
        data = zip_bytes(docx_parts(**{
            "word/document.xml": ('<w:document xmlns:w="' + WML + '"><w:body/></w:document>').encode(),
            "word/header1.xml": ('<w:hdr xmlns:w="' + WML + '"><w:del w:id="9"/></w:hdr>').encode(),
            "word/footnotes.xml": ('<w:footnotes xmlns:w="' + WML + '"><w:moveFrom w:id="8"/><w:moveTo w:id="7"/>'
                                   "</w:footnotes>").encode(),
        }))
        self.assertIn(("fail", "tracked-change", "word/header1.xml w:del"),
                      md.findings("synthetic.docx", data))
        self.assertIn(("fail", "tracked-change", "word/footnotes.xml w:moveFrom"),
                      md.findings("synthetic.docx", data))
        self.assertIn(("fail", "tracked-change", "word/footnotes.xml w:moveTo"),
                      md.findings("synthetic.docx", data))

    def test_streamed_entry_is_copied_byte_for_byte(self):
        core = ('<cp:coreProperties xmlns:cp="' + CP + '" xmlns:dc="' + DC +
                '"><dc:creator>Example User</dc:creator></cp:coreProperties>').encode()
        document = ('<w:document xmlns:w="' + WML + '"><w:body/></w:document>').encode()
        data = streamed_zip([("[Content_Types].xml", b"<Types/>", 8, 0),
                            ("word/document.xml", document, 8, 0x8),
                            ("docProps/core.xml", core, 8, 0)])
        self.assertTrue(md.handles("synthetic.docx", data))
        stripped = md.strip("synthetic.docx", data)
        before, after = raw_entries(data), raw_entries(stripped)
        self.assertEqual(before["word/document.xml"], after["word/document.xml"])
        self.assertEqual(md.findings("synthetic.docx", stripped), [])

    def test_unchanged_bzip2_part_and_zip_comment_survive(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("[Content_Types].xml", b"<Types/>")
            archive.writestr("docProps/core.xml", ('<cp:coreProperties xmlns:cp="' + CP + '" xmlns:dc="' +
                                                  DC + '"><dc:creator>Example User</dc:creator></cp:coreProperties>').encode())
            archive.writestr("word/document.xml", b"<w/>", compress_type=zipfile.ZIP_BZIP2)
            archive.comment = b"synthetic zip comment"
        original = buffer.getvalue()
        stripped = md.strip("synthetic.docx", original)
        first, second = read_zip(original), read_zip(stripped)
        self.assertEqual(second.comment, b"synthetic zip comment")
        self.assertEqual(second.getinfo("word/document.xml").compress_type, zipfile.ZIP_BZIP2)
        self.assertEqual(first.read("word/document.xml"), second.read("word/document.xml"))


class OdfTests(unittest.TestCase):
    def test_reports_every_planned_finding(self):
        expected = [
            ("fail", "author", "meta.xml meta:initial-creator"),
            ("fail", "author", "meta.xml dc:creator"),
            ("fail", "author", "meta.xml meta:printed-by"),
            ("fail", "date", "meta.xml meta:creation-date"),
            ("fail", "date", "meta.xml dc:date"),
            ("fail", "date", "meta.xml meta:print-date"),
            ("fail", "custom", "meta.xml meta:editing-cycles"),
            ("fail", "custom", "meta.xml meta:editing-duration"),
            ("fail", "custom", "meta.xml meta:user-defined"),
            ("fail", "software-path", "meta.xml meta:template"),
            ("fail", "device", "settings.xml PrinterName"),
            ("fail", "device", "settings.xml PrinterSetup"),
            ("fail", "comment", "content.xml office:annotation"),
            ("fail", "tracked-change", "content.xml text:tracked-changes"),
        ]
        self.assertEqual(md.findings("synthetic.odt", full_odt()), expected)

    def test_strip_keeps_content_and_container_rules(self):
        original = full_odt()
        stripped = md.strip("synthetic.odt", original)
        self.assertEqual(md.findings("synthetic.odt", stripped), [
            ("fail", "comment", "content.xml office:annotation"),
            ("fail", "tracked-change", "content.xml text:tracked-changes"),
        ])
        archive = read_zip(stripped)
        self.assertEqual(archive.namelist(), read_zip(original).namelist())
        self.assertEqual(archive.namelist()[0], "mimetype")
        self.assertEqual(archive.getinfo("mimetype").compress_type, zipfile.ZIP_STORED)
        self.assertIn(b"Synthetic/1.0", archive.read("meta.xml"))
        self.assertNotIn(b"printed-by", archive.read("meta.xml"))
        self.assertIn(b"keep", archive.read("settings.xml"))
        self.assertNotIn(b"PrinterName", archive.read("settings.xml"))
        self.assertEqual(md.strip("synthetic.odt", stripped), stripped)

    def test_clean_document_is_returned_unchanged(self):
        clean = zip_bytes({"mimetype": b"application/vnd.oasis.opendocument.text"},
                          stored=("mimetype",))
        self.assertEqual(md.findings("synthetic.odt", clean), [])
        self.assertEqual(md.strip("synthetic.odt", clean), clean)


class PdfTests(unittest.TestCase):
    def test_info_dictionary_findings(self):
        info = (b"<< /Title (Synthetic) /Author (Example User) /Subject (Synthetic)"
                b" /Keywords (synthetic keywords) /Creator (Synthetic Writer 1.0)"
                b" /Producer (Synthetic PDF library)"
                b" /CreationDate (D:20261129100000Z) /ModDate (D:20261129110000Z)"
                b" /Company (Example Company) >>")
        pdf = minimal_pdf_pages(trailer=b"/Info 4 0 R ", extra_objects=[(4, info)])
        expected = [
            ("fail", "author", "PDF Info /Author"),
            ("fail", "custom", "PDF Info /Keywords"),
            ("warn", "software-path", "PDF Info /Creator"),
            ("warn", "software-path", "PDF Info /Producer"),
            ("warn", "date", "PDF Info /CreationDate"),
            ("warn", "date", "PDF Info /ModDate"),
        ]
        self.assertEqual(md.findings("synthetic.pdf", pdf), expected)

    def test_path_like_creator_and_producer_fail(self):
        info = b"<< /Producer (/home/you/bin/synthetic) /Creator (C:\\\\Users\\\\you\\\\Synthetic) >>"
        pdf = minimal_pdf_pages(trailer=b"/Info 4 0 R ", extra_objects=[(4, info)])
        self.assertIn(("fail", "software-path", "PDF Info /Producer"), md.findings("synthetic.pdf", pdf))
        self.assertIn(("fail", "software-path", "PDF Info /Creator"), md.findings("synthetic.pdf", pdf))

    def test_utf16_producer_path_is_decoded_before_the_path_check(self):
        path_value = b"\xfe\xff" + "/home/you/bin/synthetic".encode("utf-16-be")
        plain_value = b"\xfe\xff" + "Synthetic PDF library".encode("utf-16-be")
        info = b"<< /Producer (" + path_value + b") /Creator (" + plain_value + b") >>"
        pdf = minimal_pdf_pages(trailer=b"/Info 4 0 R ", extra_objects=[(4, info)])
        rows = md.findings("synthetic.pdf", pdf)
        self.assertIn(("fail", "software-path", "PDF Info /Producer"), rows)
        self.assertIn(("warn", "software-path", "PDF Info /Creator"), rows)

    def test_widget_field_names_are_not_comments(self):
        pdf = minimal_pdf_pages(
            page_extra=b"/Annots [4 0 R]",
            extra_objects=[(4, b"<< /Type /Annot /Subtype /Widget /T (FieldName) /Rect [0 0 5 5] >>")])
        self.assertEqual(md.findings("synthetic.pdf", pdf), [])

    def test_widget_sharing_an_object_stream_with_a_page_is_not_a_comment(self):
        # /ProcSet [/PDF /Text] on the page is not an annotation subtype.
        for compress in (False, True):
            members = [(3, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 10 10] /Annots [4 0 R] "
                           b"/Resources << /ProcSet [/PDF /Text] >> >>"),
                       (4, b"<< /Type /Annot /Subtype /Widget /T (FieldName) /Rect [0 0 5 5] >>")]
            with self.subTest(compress=compress):
                self.assertEqual(md.findings("synthetic.pdf", object_stream_pdf(members, compress)), [])
                members.append((6, b"<< /Type /Annot /Subtype /Text /T (Example User) >>"))
                self.assertIn(("fail", "comment", "PDF annotation /T"),
                              md.findings("synthetic.pdf", object_stream_pdf(members, compress)))
                # Comments, escapes and no whitespace still give a subtype.
                for body in (b"<< /Subtype % note\n/Text /T (Example User) >>",
                             b"<< /Subtyp#65 /Text /T (Example User) >>",
                             b"<< /Subtype/#54ext /T (Example User) >>"):
                    members[-1] = (6, body)
                    self.assertIn(("fail", "comment", "PDF annotation /T"),
                                  md.findings("synthetic.pdf", object_stream_pdf(members, compress)))
        # An empty /Annots list next to a tagged-PDF /T is not an annotation.
        tagged = [(3, b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 10 10] /Annots [] >>"),
                  (4, b"<< /Type /StructElem /S /P /T (Heading) >>")]
        self.assertEqual(md.findings("synthetic.pdf", object_stream_pdf(tagged)), [])
        # A link without /T beside a form field or tagged title is no comment:
        # object-stream members are judged one at a time.
        for neighbour in ((4, b"<< /Type /Annot /Subtype /Widget /T (City) /Rect [0 0 5 5] >>"),
                          (4, b"<< /Type /StructElem /S /H1 /T (Heading) >>")):
            for compress in (False, True):
                members = [tagged[0], neighbour, (6, b"<< /Subtype /Link /Rect [0 0 5 5] >>")]
                with self.subTest(neighbour=neighbour[1][:30], compress=compress):
                    self.assertEqual(md.findings("synthetic.pdf", object_stream_pdf(members, compress)), [])
        # A crafted member table cannot cut an annotation into harmless pieces.
        annotation = b"<< /Type /Annot /Subtype /Link /T (Example User) /Rect [0 0 5 5] >>"
        cut = annotation.index(b"/T (")
        header = b"3 0 4 %d 5 %d\n" % (cut, len(annotation) - 2)
        body = annotation
        objstm = (b"5 0 obj\n<< /Type /ObjStm /N 3 /First %d /Length %d >>\nstream\n"
                  % (len(header), len(header) + len(body))) + header + body + b"\nendstream\nendobj\n"
        pdf = (b"%PDF-1.5\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
               b"2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n" + objstm
               + b"trailer\n<< /Root 1 0 R >>\n%%EOF\n")
        self.assertIn(("fail", "comment", "PDF annotation /T"), md.findings("synthetic.pdf", pdf))
        empty = pdf.replace(b"/N 3 /First %d" % len(header), b"/N 0 /First 0")
        self.assertIn(("fail", "comment", "PDF annotation /T"), md.findings("synthetic.pdf", empty))
        self.assertIsNone(md._pdf_objstm_members(b"/N 3 /First %d" % len(header), header + annotation))
        # Brackets inside strings do not make a whole member look broken.
        field = (4, b"<< /Type /Annot /Subtype /Widget /T (City) /Rect [0 0 5 5] >>")
        for text in (b"a>>b<<c", b"a>>b", b"a\\)>>b", b"(a)>>b"):
            uri = (6, b"<< /Subtype /Link /A << /S /URI /URI (https://example.com/" + text + b") >> >>")
            for compress in (False, True):
                with self.subTest(text=text, compress=compress):
                    self.assertEqual(md.findings("synthetic.pdf",
                                                 object_stream_pdf([tagged[0], field, uri], compress)), [])
        for whole, ok in ((b"<< /A (x>>) >>", True), (b"<< /A <3E3E> >>", True), (b"<< /A % >>\n >>", True),
                          (b"<< /A (x", False), (b"<", False), (b">> <<", False), (b"<< /A", False)):
            self.assertEqual(md._pdf_whole_object(whole), ok, whole)
        # Without /Type /Annot, a listed subtype is still needed: Link and 3D count.
        for body in (b"<< /Subtype /Link /T (Example User) /Rect [0 0 5 5] >>",
                     b"<< /Subtype /3D /T (Example User) >>"):
            self.assertIn(("fail", "comment", "PDF annotation /T"),
                          md.findings("synthetic.pdf", object_stream_pdf(tagged + [(6, body)])))

    def test_annotation_titles_are_comments_in_any_layout(self):
        indirect = minimal_pdf_pages(
            page_extra=b"/Annots [4 0 R]",
            extra_objects=[(4, b"<< /Type /Annot /Subtype /Text /T (Example User) /Rect [0 0 10 10] >>")])
        self.assertIn(("fail", "comment", "PDF annotation /T"),
                      md.findings("synthetic.pdf", indirect))
        hexed = minimal_pdf_pages(
            page_extra=b"/Annots [4 0 R]",
            extra_objects=[(4, b"<< /Type /Annot /Subtype /FreeText /T <4578616D706C65> >>")])
        self.assertIn(("fail", "comment", "PDF annotation /T"),
                      md.findings("synthetic.pdf", hexed))
        inline = minimal_pdf_pages(
            page_extra=b"/Annots [<< /Subtype /Text /T (Example User) /Rect [0 0 9 9] >>]")
        self.assertIn(("fail", "comment", "PDF annotation /T"),
                      md.findings("synthetic.pdf", inline))
        nearby_widget = minimal_pdf_pages(
            page_extra=b"/Annots [<< /Subtype /Text /T (Example User) >> << /Subtype /Widget /T (Field) >>]")
        self.assertIn(("fail", "comment", "PDF annotation /T"),
                      md.findings("synthetic.pdf", nearby_widget))

    def test_xmp_specific_and_generic(self):
        packet = (b"<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'"
                  b" xmlns:dc='" + DC.encode() + b"'><rdf:Description rdf:about=''>"
                  b"<dc:creator>Example User</dc:creator></rdf:Description></rdf:RDF></x:xmpmeta>")
        pdf = minimal_pdf_pages(extra_catalog=b"/Metadata 4 0 R ",
                                extra_objects=[(4, pdf_stream(b"/Type /Metadata /Subtype /XML ", packet))])
        self.assertIn(("fail", "author", "PDF XMP dc:creator"), md.findings("synthetic.pdf", pdf))
        self.assertNotIn(("warn", "xmp", "PDF XMP"), md.findings("synthetic.pdf", pdf))
        plain = (b"<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>"
                 b"<rdf:Description rdf:about=''/></rdf:RDF></x:xmpmeta>")
        pdf2 = minimal_pdf_pages(extra_catalog=b"/Metadata 4 0 R ",
                                  extra_objects=[(4, pdf_stream(b"/Type /Metadata /Subtype /XML ", plain))])
        self.assertEqual(md.findings("synthetic.pdf", pdf2), [("warn", "xmp", "PDF XMP")])

    def test_compressed_xmp_is_inflated_and_scanned(self):
        packet = (b"<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'"
                  b" xmlns:pdf='http://ns.adobe.com/pdf/1.3/' xmlns:xmpMM='http://ns.adobe.com/xap/1.0/mm/'>"
                  b"<rdf:Description rdf:about='' pdf:Author='Example User' xmpMM:History=''/></rdf:RDF></x:xmpmeta>")
        packed = zlib.compress(packet)
        pdf = minimal_pdf_pages(extra_catalog=b"/Metadata 4 0 R ",
                                extra_objects=[(4, pdf_stream(b"/Type /Metadata /Subtype /XML /Filter /FlateDecode ",
                                                              packed))])
        self.assertEqual(md.findings("synthetic.pdf", pdf), [
            ("fail", "author", "PDF XMP pdf:Author"),
            ("fail", "earlier-version", "PDF XMP xmpMM:History"),
        ])

    def test_annotation_author_and_embedded_files(self):
        pdf = minimal_pdf_pages(
            page_extra=b"/Annots [4 0 R]",
            extra_catalog=b"/Names << /EmbeddedFiles << /Names [(attachment.bin) 5 0 R] >> >>",
            extra_objects=[(4, b"<< /Type /Annot /Subtype /Text /T (Example User) /Rect [0 0 10 10] >>"),
                           (5, b"<< /Type /EmbeddedFile /Length 4 >>")])
        findings = md.findings("synthetic.pdf", pdf)
        self.assertIn(("fail", "comment", "PDF annotation /T"), findings)
        self.assertIn(("fail", "embedded-file", "PDF /EmbeddedFiles"), findings)

    def test_incremental_update_reports_earlier_version(self):
        original = minimal_pdf_pages(extra_objects=[(4, b"<< /Author (Example User) >>")],
                                     trailer=b"/Info 4 0 R ")
        old_xref = int(original[original.rfind(b"startxref") + 9:].split()[0])
        addition = bytearray(b"5 0 obj\n<< /Author (Second Example) >>\nendobj\n")
        new_xref = len(original) + len(addition)
        addition += b"xref\n5 1\n%010d 00000 n \n" % (len(original))
        addition += b"trailer\n<< /Size 6 /Root 1 0 R /Info 5 0 R /Prev %d >>\n" % old_xref
        addition += b"startxref\n%d\n%%%%EOF\n" % new_xref
        updated = original + bytes(addition)
        findings = md.findings("synthetic.pdf", updated)
        self.assertIn(("fail", "earlier-version", "PDF"), findings)
        self.assertIn(("fail", "author", "PDF Info /Author"), findings)
        self.assertNotIn(("fail", "unreadable", "PDF"), findings)

    def test_linearized_pdfs_without_updates_are_not_earlier_versions(self):
        pdf = assemble_linearized()
        self.assertEqual(md.findings("synthetic.pdf", pdf), [])
        updated = assemble_linearized(extra_update=True)
        self.assertIn(("fail", "earlier-version", "PDF"), md.findings("synthetic.pdf", updated))

    def test_encrypted_and_unparsable_are_unreadable(self):
        encrypted = minimal_pdf_pages(trailer=b"/Info 4 0 R /Encrypt 5 0 R ",
                                       extra_objects=[(4, b"<< /Author (Example User) >>")])
        self.assertEqual(md.findings("synthetic.pdf", encrypted),
                         [("fail", "unreadable", "PDF")])
        with self.assertRaises(ValueError):
            md.strip("synthetic.pdf", encrypted)
        self.assertEqual(md.findings("synthetic.pdf", b"%PDF-1.7\ngarbage\n"),
                         [("fail", "unreadable", "PDF")])

    def test_unknown_stream_filters_are_unreadable(self):
        packed = zlib.compress(b"synthetic")
        bodies = [b"<< " + filters + b"/Length 5 >>\nstream\naaaaa\nendstream"
                  for filters in (b"/Filter /LZWDecode ", b"/Filter /ASCII85Decode ",
                                  b"/Filter /Crypt ", b"/Filter [/ASCII85Decode /DCTDecode] ")]
        bodies.append(b"<< /Filter [/FlateDecode /ASCIIHexDecode] /Length " + str(len(packed)).encode()
                      + b" >>\nstream\n" + packed + b"\nendstream")
        for body in bodies:
            with self.subTest(body=body):
                pdf = minimal_pdf_pages(extra_objects=[(4, body)])
                self.assertEqual(md.findings("synthetic.pdf", pdf),
                                 [("fail", "unreadable", "PDF")])

    def test_singleton_filter_arrays_are_inspected(self):
        packet = (b"<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'"
                  b" xmlns:dc='" + DC.encode() + b"'><rdf:Description rdf:about=''>"
                  b"<dc:creator>Example User</dc:creator></rdf:Description></rdf:RDF></x:xmpmeta>")
        pdf = minimal_pdf_pages(extra_catalog=b"/Metadata 4 0 R ",
                                 extra_objects=[(4, pdf_stream(b"/Type /Metadata /Subtype /XML /Filter [/FlateDecode] ",
                                                               zlib.compress(packet)))])
        self.assertIn(("fail", "author", "PDF XMP dc:creator"), md.findings("synthetic.pdf", pdf))
        image = b"\xff\xd8" + jpeg_segment(0xFE, b"synthetic-comment") + jpeg_image()
        pdf2 = minimal_pdf_pages(page_extra=b"/Resources << /XObject << /Im1 4 0 R >> >>",
                                 extra_objects=[(4, pdf_stream(b"/Type /XObject /Subtype /Image /Filter [/DCTDecode] "
                                                               b"/Width 1 /Height 1 ", image))])
        rows = md.findings("synthetic.pdf", pdf2)
        self.assertTrue(any(row[0] == "fail" and row[2].startswith("PDF image 4:") for row in rows))

    def test_scanned_image_filters_get_a_warning(self):
        for name in (b"/JBIG2Decode", b"/CCITTFaxDecode"):
            body = pdf_stream(b"/Type /XObject /Subtype /Image /Filter " + name + b" /Width 1 /Height 1 ",
                              b"\x00\x01\x02\x03")
            pdf = minimal_pdf_pages(extra_objects=[(4, body)])
            with self.subTest(name=name):
                self.assertEqual(md.findings("synthetic.pdf", pdf),
                                 [("warn", "unsupported", "scanned image not inspected")])

    def test_dct_streams_must_be_jpegs(self):
        body = pdf_stream(b"/Type /XObject /Subtype /Image /Filter /DCTDecode /Width 1 /Height 1 ",
                          b"not a jpeg")
        pdf = minimal_pdf_pages(extra_objects=[(4, body)])
        self.assertEqual(md.findings("synthetic.pdf", pdf), [("fail", "unreadable", "PDF")])

    def test_truncated_flate_stream_fails_closed(self):
        packed = zlib.compress(b"synthetic data")[:-3]
        pdf = minimal_pdf_pages(extra_objects=[(4, pdf_stream(b"/Filter /FlateDecode ", packed))])
        self.assertEqual(md.findings("synthetic.pdf", pdf), [("fail", "unreadable", "PDF")])

    def test_info_keys_flag_every_value_form(self):
        info = b"<< /Author 5 0 R /A#75thor (hidden) /K#65ywords (hidden) /EmbeddedFiles 7 0 R >>"
        pdf = minimal_pdf_pages(trailer=b"/Info 4 0 R ", extra_objects=[(4, info)])
        rows = md.findings("synthetic.pdf", pdf)
        self.assertIn(("fail", "author", "PDF Info /Author"), rows)
        self.assertIn(("fail", "custom", "PDF Info /Keywords"), rows)
        self.assertIn(("fail", "embedded-file", "PDF /EmbeddedFiles"), rows)

    def test_indirect_creator_and_producer_fail(self):
        info = b"<< /Creator 5 0 R /Producer 6 0 R >>"
        pdf = minimal_pdf_pages(trailer=b"/Info 4 0 R ", extra_objects=[(4, info)])
        rows = md.findings("synthetic.pdf", pdf)
        self.assertIn(("fail", "software-path", "PDF Info /Creator"), rows)
        self.assertIn(("fail", "software-path", "PDF Info /Producer"), rows)

    def test_every_occurrence_of_creator_and_producer_is_checked(self):
        info = (b"<< /Creator (Synthetic Writer) /Producer (Synthetic PDF library) >>"
                b"<< /Producer (/home/you/bin/synthetic) >>")
        pdf = minimal_pdf_pages(trailer=b"/Info 4 0 R ", extra_objects=[(4, info)])
        self.assertIn(("fail", "software-path", "PDF Info /Producer"),
                      md.findings("synthetic.pdf", pdf))

    def test_large_annotation_titles_are_found(self):
        annot = (b"<< /Type /Annot /Subtype /Text /Contents (" + b"C" * 6000 +
                 b") /T (Example User) /Rect [0 0 10 10] >>")
        pdf = minimal_pdf_pages(page_extra=b"/Annots [4 0 R]", extra_objects=[(4, annot)])
        self.assertIn(("fail", "comment", "PDF annotation /T"), md.findings("synthetic.pdf", pdf))

    def test_bookmarks_are_not_earlier_versions(self):
        pdf = minimal_pdf_pages(
            extra_catalog=b"/Outlines 4 0 R ",
            extra_objects=[(4, b"<< /Type /Outlines /First 5 0 R /Last 6 0 R /Count 2 >>"),
                           (5, b"<< /Title (First) /Parent 4 0 R /Next 6 0 R >>"),
                           (6, b"<< /Title (Second) /Parent 4 0 R /Prev 5 0 R >>")])
        self.assertEqual(md.findings("synthetic.pdf", pdf), [])

    def test_stream_limits_fail_closed(self):
        objects = [(number, pdf_stream(b"/Filter /FlateDecode ", zlib.compress(b"synthetic" * 4)))
                   for number in range(4, 4 + md.MAX_PDF_STREAMS + 1)]
        pdf = minimal_pdf_pages(extra_objects=objects)
        self.assertEqual(md.findings("synthetic.pdf", pdf), [("fail", "unreadable", "PDF")])
        ratio = minimal_pdf_pages(extra_objects=[
            (4, pdf_stream(b"/Filter /FlateDecode ", zlib.compress(b"\x00" * (md.MAX_PDF_RATIO * 1000 + 1))))])
        self.assertEqual(md.findings("synthetic.pdf", ratio), [("fail", "unreadable", "PDF")])
        size = minimal_pdf_pages(extra_objects=[
            (4, pdf_stream(b"/Filter /FlateDecode ", zlib.compress(b"\x00" * (md.MAX_STREAM_BYTES + 1))))])
        self.assertEqual(md.findings("synthetic.pdf", size), [("fail", "unreadable", "PDF")])

    def test_object_stream_info_is_found(self):
        pdf = assemble_pdf_modern()
        self.assertEqual(md.findings("synthetic.pdf", pdf), [
            ("fail", "author", "PDF Info /Author"),
        ])
        compressed = assemble_pdf_modern(compress=True)
        self.assertEqual(md.findings("synthetic.pdf", compressed), [
            ("fail", "author", "PDF Info /Author"),
        ])
        with self.assertRaises(ValueError):
            md.strip("synthetic.pdf", pdf)

    def test_embedded_jpeg_streams_go_to_image_findings(self):
        image = b'\xff\xd8' + jpeg_segment(0xFE, b'synthetic-comment') + jpeg_image()
        pdf = minimal_pdf_pages(
            page_extra=b"/Resources << /XObject << /Fm1 4 0 R /Im2 5 0 R >> >>",
            extra_objects=[
                (4, pdf_stream(b"/Type /XObject /Subtype /Form /BBox [0 0 10 10] ", b"q Q")),
                (5, pdf_stream(b"/Type /XObject /Subtype /Image /Filter /DCTDecode "
                               b"/Width 1 /Height 1 ", image)),
            ])
        findings = md.findings("synthetic.pdf", pdf)
        self.assertTrue(any(row[0] == "fail" and row[2].startswith("PDF image 5:") for row in findings))

    def test_strip_refuses_with_clean_copy_hint(self):
        pdf = minimal_pdf_pages(extra_objects=[(4, b"<< /Author (Example User) >>")],
                                trailer=b"/Info 4 0 R ")
        with self.assertRaisesRegex(ValueError, "export a clean copy"):
            md.strip("synthetic.pdf", pdf)
        with self.assertRaisesRegex(ValueError, "export a clean copy"):
            md.strip("renamed.docx", pdf)

    def test_huge_declared_stream_length_stays_bounded(self):
        packet = (b"<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>"
                  b"<rdf:Description rdf:about=''/></rdf:RDF></x:xmpmeta>")
        body = b"<< /Type /Metadata /Subtype /XML /Length 1000000000000000 >>\nstream\n" + packet + b"\nendstream"
        pdf = minimal_pdf_pages(extra_catalog=b"/Metadata 4 0 R ", extra_objects=[(4, body)])
        self.assertEqual(md.findings("synthetic.pdf", pdf), [("warn", "xmp", "PDF XMP")])

    def test_clean_pdf_has_no_findings(self):
        pdf = minimal_pdf_pages()
        self.assertEqual(md.findings("synthetic.pdf", pdf), [])


class SafetyTests(unittest.TestCase):
    def test_declared_size_bomb_is_refused(self):
        bomb = lying_zip([("[Content_Types].xml", b"<Types/>", 100, 8),
                          ("word/document.xml", b"<w/>", 0xFFFFFFFF, 8)])
        self.assertTrue(md.handles("synthetic.docx", bomb))
        self.assertEqual(md.findings("synthetic.docx", bomb),
                         [("fail", "unreadable", "OOXML zip")])
        with self.assertRaises(ValueError):
            md.strip("synthetic.docx", bomb)

    def test_entry_count_bomb_is_refused(self):
        entries = [("[Content_Types].xml", b"<Types/>", 100, 8)]
        entries += [("part%d.xml" % index, b"<a/>", 10, 8) for index in range(5001)]
        self.assertEqual(md.findings("synthetic.docx", lying_zip(entries)),
                         [("fail", "unreadable", "OOXML zip")])

    def test_encrypted_entry_is_refused(self):
        out = bytearray()
        blob = b"<Types/>"
        name = b"[Content_Types].xml"
        engine = zlib.compressobj(6, zlib.DEFLATED, -15)
        payload = engine.compress(blob) + engine.flush()
        crc = zlib.crc32(blob) & 0xFFFFFFFF
        out += struct.pack("<IHHHHHIIIHH", 0x04034b50, 20, 0x1, 8, 0, 0, crc,
                           len(payload), len(blob), len(name), 0) + name + payload
        central = len(out)
        out += struct.pack("<IHHHHHHIIIHHHHHII", 0x02014b50, 20, 20, 0x1, 8, 0, 0, crc,
                           len(payload), len(blob), len(name), 0, 0, 0, 0, 0, 0) + name
        out += struct.pack("<IHHHHIIH", 0x06054b50, 0, 0, 1, 1, len(out) - central, central, 0)
        encrypted = bytes(out)
        self.assertEqual(md.findings("synthetic.docx", encrypted),
                         [("fail", "unreadable", "OOXML zip")])
        with self.assertRaises(ValueError):
            md.strip("synthetic.docx", encrypted)

    def test_duplicate_entry_names_stop_strip(self):
        data = lying_zip([("[Content_Types].xml", b"<A/>", 100, 8),
                         ("[Content_Types].xml", b"<B/>", 100, 8)])
        self.assertTrue(md.handles("synthetic.docx", data))
        with self.assertRaises(ValueError):
            md.strip("synthetic.docx", data)

    def test_deeply_nested_input_is_bounded(self):
        deep = zip_bytes({"[Content_Types].xml": b"<Types/>",
                          "word/document.xml": b"<a>" * 30000 + b"</a>" * 30000})
        self.assertEqual(md.findings("synthetic.docx", deep), [])
        core = (b"<x>" * 30000 +
                ('<cp:coreProperties xmlns:cp="' + CP + '" xmlns:dc="' + DC +
                 '"><dc:creator>Example User</dc:creator></cp:coreProperties>').encode() +
                b"</x>" * 30000)
        nested = zip_bytes({"[Content_Types].xml": b"<Types/>", "docProps/core.xml": core})
        self.assertIn(("fail", "author", "docProps/core.xml dc:creator"),
                      md.findings("synthetic.docx", nested))
        with self.assertRaises(ValueError):
            md.strip("synthetic.docx", nested)

    def test_no_finding_ever_carries_a_value(self):
        kinds = {"gps", "device", "date", "author", "organisation", "software-path", "comment",
                 "tracked-change", "earlier-version", "embedded-file", "thumbnail", "xmp",
                 "custom", "unsupported", "unreadable"}
        for data, name in ((full_docx(), "synthetic.docx"), (full_odt(), "synthetic.odt"),
                           (full_odt(), "renamed.docx")):
            for level, kind, where in md.findings(name, data):
                self.assertIn(level, ("fail", "warn"))
                self.assertIn(kind, kinds)
                self.assertIsInstance(where, str)
                self.assertNotIn("Example User", where)
                self.assertNotIn("Example Company", where)
                self.assertNotIn("synthetic-printer", where)
                self.assertNotIn("example.ott", where)
        pdf = minimal_pdf_pages(extra_objects=[(4, b"<< /Author (Example User) >>")],
                                 trailer=b"/Info 4 0 R ")
        for level, kind, where in md.findings("synthetic.pdf", pdf):
            self.assertNotIn("Example User", where)

    def test_three_copies_are_byte_equal(self):
        module = md.__file__
        for copy in (ROOT / "template/files/tools/metadata_documents.py",
                     ROOT / "examples/integer-total/tools/metadata_documents.py"):
            self.assertEqual(Path(module).read_bytes(), copy.read_bytes(), str(copy))


class EmbeddedImagesTests(unittest.TestCase):
    def setUp(self):
        self.space = tempfile.TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.previous = md._IMAGES
        self.previous_module = sys.modules.get("metadata_images")
        self.addCleanup(self._restore)

    def _restore(self):
        entry = str(Path(self.space.name))
        if entry in sys.path:
            sys.path.remove(entry)
        sys.modules.pop("metadata_images", None)
        if self.previous_module is not None:
            sys.modules["metadata_images"] = self.previous_module
        md._IMAGES = self.previous

    def _install_stub(self):
        stub = Path(self.space.name) / "metadata_images.py"
        stub.write_text(
            "def handles(path, data):\n"
            "    return bytes(data).startswith((b'\\x89PNG', b'\\xff\\xd8'))\n"
            "def findings(path, data):\n"
            "    return [('fail', 'custom', 'PNG tEXt')]\n"
            "def strip(path, data):\n"
            "    return b'cleaned png' if bytes(data) != b'cleaned png' else bytes(data)\n", encoding='utf-8'
        )
        md._IMAGES = None
        sys.modules.pop("metadata_images", None)
        sys.path.insert(0, self.space.name)

    def test_stub_findings_and_strip_for_every_format(self):
        self._install_stub()
        docx = zip_bytes(docx_parts(**{"word/media/image1.png": PNG_MAGIC + b" synthetic"}))
        self.assertIn(("fail", "custom", "word/media/image1.png: PNG tEXt"),
                      md.findings("synthetic.docx", docx))
        stripped = md.strip("synthetic.docx", docx)
        self.assertEqual(read_zip(stripped).read("word/media/image1.png"), b"cleaned png")
        self.assertEqual(md.strip("synthetic.docx", stripped), stripped)
        odt = full_odt()
        self.assertIn(("fail", "custom", "Pictures/logo.png: PNG tEXt"),
                      md.findings("synthetic.odt", odt))
        odt_stripped = md.strip("synthetic.odt", odt)
        archive = read_zip(odt_stripped)
        self.assertEqual(archive.read("Pictures/logo.png"), b"cleaned png")
        self.assertEqual(archive.namelist()[0], "mimetype")
        self.assertEqual(archive.getinfo("mimetype").compress_type, zipfile.ZIP_STORED)
        pdf = minimal_pdf_pages(
            page_extra=b"/Resources << /XObject << /Im1 4 0 R >> >>",
            extra_objects=[(4, pdf_stream(b"/Type /XObject /Subtype /Image /Filter /DCTDecode "
                                           b"/Width 1 /Height 1 /ColorSpace /DeviceGray /BitsPerComponent 8 ",
                                           b"\xff\xd8" + jpeg_image()))])
        self.assertIn(("fail", "custom", "PDF image 4: PNG tEXt"),
                      md.findings("synthetic.pdf", pdf))

    def test_real_embedded_png_findings_and_strip(self):
        import metadata_images
        md._IMAGES = metadata_images
        image = synthetic_png(metadata=True)
        for name, parts, part, stored in (
                ('synthetic.docx', docx_parts(**{'word/media/image1.png': image}),
                 'word/media/image1.png', ()),
                ('synthetic.odt', odt_parts(**{'Pictures/logo.png': image}),
                 'Pictures/logo.png', ('mimetype',))):
            with self.subTest(name=name):
                original = zip_bytes(parts, stored=stored)
                self.assertTrue(any(row[0] == 'fail' and row[2].startswith(part + ':')
                                    for row in md.findings(name, original)))
                cleaned = md.strip(name, original)
                self.assertEqual(read_zip(cleaned).read(part), synthetic_png())
                self.assertFalse(any(row[2].startswith(part + ':') for row in md.findings(name, cleaned)))
                self.assertEqual(md.strip(name, cleaned), cleaned)
                before, after = raw_entries(original), raw_entries(cleaned)
                for entry in (part, '[Content_Types].xml' if name.endswith('docx') else 'mimetype'):
                    self.assertEqual(read_zip(original).getinfo(entry).compress_type,
                                     read_zip(cleaned).getinfo(entry).compress_type)
                for entry in ('word/document.xml', 'word/comments.xml') if name.endswith('docx') else ('content.xml', 'mimetype'):
                    self.assertEqual(before[entry], after[entry])
                self.assertEqual(read_zip(original).namelist(), read_zip(cleaned).namelist())

    def test_real_embedded_pdf_image_is_detected(self):
        import metadata_images
        md._IMAGES = metadata_images
        image = b'\xff\xd8' + jpeg_segment(0xFE, b'synthetic-comment') + jpeg_image()
        pdf = minimal_pdf_pages(
            page_extra=b'/Resources << /XObject << /Im1 4 0 R >> >>',
            extra_objects=[(4, pdf_stream(b'/Type /XObject /Subtype /Image /Filter /DCTDecode '
                                         b'/Width 1 /Height 1 /ColorSpace /DeviceRGB /BitsPerComponent 8 ', image))])
        self.assertTrue(any(row[0] == 'fail' and row[2].startswith('PDF image')
                            for row in md.findings('synthetic.pdf', pdf)))

    def test_malformed_embedded_image_fails_closed(self):
        import metadata_images
        md._IMAGES = metadata_images
        original = zip_bytes(odt_parts(**{'Pictures/logo.png': PNG_MAGIC + b' broken'}), stored=('mimetype',))
        self.assertTrue(any(kind == 'unreadable' for _, kind, _ in md.findings('synthetic.odt', original)))
        with self.assertRaises(ValueError):
            md.strip('synthetic.odt', original)

    def test_absent_image_module_is_tolerated(self):
        md._IMAGES = None
        absent = patch.dict(sys.modules, {"metadata_images": None})
        absent.start()
        self.addCleanup(absent.stop)
        docx = zip_bytes(docx_parts(**{"word/media/image1.png": PNG_MAGIC + b" synthetic"}))
        findings = md.findings("synthetic.docx", docx)
        self.assertFalse(any(": " in row[2] and row[2].startswith("word/media/") for row in findings))
        stripped = md.strip("synthetic.docx", docx)
        self.assertEqual(read_zip(stripped).read("word/media/image1.png"), PNG_MAGIC + b" synthetic")


if __name__ == "__main__":
    unittest.main()
