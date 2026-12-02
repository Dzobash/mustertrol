"""Synthetic photo metadata. No real pictures and no metadata values in findings."""
import json
import sys
import time
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import metadata_images as meta

ROOT = Path(__file__).resolve().parents[1]
KINDS = {
    "gps", "device", "date", "author", "organisation", "software-path", "comment",
    "tracked-change", "earlier-version", "embedded-file", "thumbnail", "xmp",
    "custom", "unsupported", "unreadable",
}
SENTINELS = (
    "truenas-example", "Example User", "EXAMPLE-SERIAL", "0,0.0N",
    "/home/you/pictures/example.svg", "synthetic-comment", "Example Org", "Zzq",
)
XMP_ID = b"http://ns.adobe.com/xap/1.0/\x00"
XMP_EXT = b"http://ns.adobe.com/xmp/extension/\x00"
PNG_SIG = b"\x89PNG\r\n\x1a\n"
TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1}


def jpeg_segment(marker, payload):
    return bytes([0xFF, marker]) + (len(payload) + 2).to_bytes(2, "big") + payload


def png_chunk(ctype, payload):
    crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
    return len(payload).to_bytes(4, "big") + ctype + payload + crc.to_bytes(4, "big")


def build_tiff(ifd0, exif=None, gps=None, thumb=None):
    """Little-endian TIFF. Pointer tags and the thumbnail offset are filled in."""
    groups = []
    ifd0 = list(ifd0)
    if exif is not None:
        ifd0.append((0x8769, 4, b"\x00\x00\x00\x00"))
    if gps is not None:
        ifd0.append((0x8825, 4, b"\x00\x00\x00\x00"))
    groups.append(("ifd0", ifd0))
    if thumb is not None:
        groups.append(("ifd1", [(0x0201, 4, b"\x00\x00\x00\x00"), (0x0202, 4, len(thumb).to_bytes(4, "little"))]))
    if exif is not None:
        groups.append(("exif", list(exif)))
    if gps is not None:
        groups.append(("gps", list(gps)))
    cursor = 8
    placed = []
    for name, entries in groups:
        entries = sorted(entries, key=lambda item: item[0])
        placed.append((name, entries, cursor))
        cursor += 2 + len(entries) * 12 + 4
    blobs = bytearray()
    thumb_off = cursor
    if thumb is not None:
        blobs += thumb
        if len(blobs) % 2:
            blobs += b"\x00"
    positions = {name: start for name, _entries, start in placed}
    buf = bytearray(b"II" + (42).to_bytes(2, "little") + (8).to_bytes(4, "little"))
    next_of = {"ifd0": positions["ifd1"]} if "ifd1" in positions else {}
    for name, entries, start in placed:
        if len(buf) != start:
            raise RuntimeError("tiff layout drifted")
        buf += len(entries).to_bytes(2, "little")
        for tag, typ, payload in entries:
            if name == "ifd0" and tag == 0x8769:
                payload = positions["exif"].to_bytes(4, "little")
            elif name == "ifd0" and tag == 0x8825:
                payload = positions["gps"].to_bytes(4, "little")
            elif name == "ifd1" and tag == 0x0201:
                payload = thumb_off.to_bytes(4, "little")
            off = None
            if len(payload) > 4:
                off = cursor + len(blobs)
                blobs += payload
                if len(blobs) % 2:
                    blobs += b"\x00"
            count = len(payload) // TYPE_SIZE[typ]
            buf += tag.to_bytes(2, "little")
            buf += typ.to_bytes(2, "little")
            buf += count.to_bytes(4, "little")
            buf += off.to_bytes(4, "little") if off is not None else (payload + b"\x00" * 4)[:4]
        buf += next_of.get(name, 0).to_bytes(4, "little")
    buf += blobs
    return bytes(buf)


def jpeg_image(entropy=b"IMGDATA-KEEP\xff\x00\x22"):
    sof = bytes([8, 0, 1, 0, 1, 1, 1, 0x11, 0])
    sos = bytes([1, 1, 0, 0, 0x3F, 0])
    return jpeg_segment(0xC0, sof) + jpeg_segment(0xDA, sos) + entropy + b"\xff\xd9"


def sample_tiff(orientation=6):
    return build_tiff(
        ifd0=[
            (0x010F, 2, b"truenas-example\x00"),
            (0x0110, 2, b"ExampleCam\x00"),
            (0x0112, 3, orientation.to_bytes(2, "little")),
            (0x0131, 2, b"ExampleSoft\x00"),
            (0x0132, 2, b"2020:01:01 00:00:00\x00"),
            (0x013B, 2, b"Example User\x00"),
        ],
        exif=[
            (0x9286, 7, b"ASCII\x00\x00\x00synthetic-comment\x00"),
            (0xA431, 2, b"EXAMPLE-SERIAL\x00"),
        ],
        gps=[(0x0000, 1, b"\x02\x03\x00\x00")],
        thumb=b"\xff\xd8\xff\xd9",
    )


def xmp_packet():
    return (
        b'<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        b'<rdf:Description exif:GPSLatitude="0,0.0N" '
        b'xmlns:exif="http://ns.adobe.com/exif/1.0/"/>'
        b"</x:xmpmeta>"
    )


def app13():
    def dataset(record, number, value):
        return bytes([0x1C, record, number]) + len(value).to_bytes(2, "big") + value

    iptc = b"".join((
        dataset(2, 80, b"Example User"),
        dataset(2, 115, b"Example Org"),
        dataset(2, 55, b"20200101"),
    ))
    thumb = b"THUMB"
    blocks = b"".join((
        b"8BIM" + (0x0404).to_bytes(2, "big") + b"\x00\x00" + len(iptc).to_bytes(4, "big") + iptc + (b"\x00" if len(iptc) % 2 else b""),
        b"8BIM" + (0x040C).to_bytes(2, "big") + b"\x00\x00" + len(thumb).to_bytes(4, "big") + thumb + b"\x00",
    ))
    return b"Photoshop 3.0\x00" + blocks


def rich_jpeg(orientation=6):
    jfif = b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    icc = b"ICC_PROFILE\x00\x01\x01icc-keep"
    adobe = b"Adobe\x00adobe-keep"
    extended = XMP_EXT + b"0123456789abcdef0123456789abcdef" + (4).to_bytes(4, "big") + (0).to_bytes(4, "big") + b"tail"
    parts = [
        jpeg_segment(0xE0, jfif),
        jpeg_segment(0xE1, b"Exif\x00\x00" + sample_tiff(orientation)),
        jpeg_segment(0xE1, XMP_ID + xmp_packet()),
        jpeg_segment(0xE1, extended),
        jpeg_segment(0xE2, icc),
        jpeg_segment(0xED, app13()),
        jpeg_segment(0xEE, adobe),
        jpeg_segment(0xFE, b"synthetic-comment"),
        jpeg_segment(0xE5, b"extra-app"),
        jpeg_segment(0xE0, b"JFXX\x00\x10\x00"),
    ]
    return b"\xff\xd8" + b"".join(parts) + jpeg_image(), jfif, icc, adobe


def ftyp(brand, compat=b""):
    payload = brand + b"\x00\x00\x00\x00" + (compat or brand)
    return (8 + len(payload)).to_bytes(4, "big") + b"ftyp" + payload


def webp_chunk(fourcc, payload):
    pad = b"\x00" if len(payload) % 2 else b""
    return fourcc + len(payload).to_bytes(4, "little") + payload + pad


def sample_webp():
    vp8x = bytes([0x3C, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    chunks = b"".join((
        webp_chunk(b"VP8X", vp8x),
        webp_chunk(b"ICCP", b"icc-keep"),
        webp_chunk(b"VP8 ", b"IMGDATA-KEEP"),
        webp_chunk(b"EXIF", sample_tiff(6)),
        webp_chunk(b"XMP ", xmp_packet()),
    ))
    body = b"WEBP" + chunks
    return b"RIFF" + len(body).to_bytes(4, "little") + body


def gif_bytes():
    header = b"GIF89a" + b"\x01\x00\x01\x00" + bytes([0x80, 0, 0]) + b"\x00\x00\x00\xff\xff\xff"
    comment = b"\x21\xfe" + bytes([len(b"synthetic-comment")]) + b"synthetic-comment" + b"\x00"
    packet = b"<x:xmpmeta>\x00Example User</x:xmpmeta>"
    trailer = bytes([0x01]) + bytes(range(255, -1, -1)) + bytes([0x00])
    xmp = b"\x21\xff\x0bXMP DataXMP" + packet + trailer
    image = bytes([0x2C, 0, 0, 0, 0, 1, 0, 1, 0, 0, 8, len(b"IMGDATA-KEEP")]) + b"IMGDATA-KEEP" + b"\x00"
    return header + comment + xmp + image + b"\x3b"


def sample_svg():
    return """<?xml version="1.0"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" width="12" sodipodi:docname="example.svg" inkscape:export-filename="/home/you/pictures/example.svg" inkscape:export-xdpi="96" height="9" data-file="&#47;home&#47;you&#47;pictures&#47;example.svg">
  <metadata>
    <dc:creator xmlns:dc="http://purl.org/dc/elements/1.1/">Example User</dc:creator>
    <dc:date xmlns:dc="http://purl.org/dc/elements/1.1/">2020-01-01</dc:date>
  </metadata>
  <rect id="IMGDATA-KEEP" width="1" height="1"/>
</svg>
""".encode("utf-8")


class MetadataImageTests(unittest.TestCase):
    def assert_values_hidden(self, found):
        self.assertTrue(found)
        for level, kind, where in found:
            self.assertIn(level, {"fail", "warn"})
            self.assertIn(kind, KINDS)
            for sentinel in SENTINELS:
                self.assertNotIn(sentinel, level + kind + where)

    def assert_stripped(self, path, data, keep, gone):
        found = meta.findings(path, data)
        self.assert_values_hidden(found)
        cleaned = meta.strip(path, data)
        self.assertEqual(meta.strip(path, cleaned), cleaned)
        self.assertEqual(meta.findings(path, cleaned), [])
        for blob in keep:
            self.assertIn(blob, cleaned)
        for blob in gone:
            self.assertNotIn(blob, cleaned)
        for sentinel in SENTINELS:
            self.assertNotIn(sentinel.encode("utf-8"), cleaned)
        return found, cleaned

    def test_jpeg_finds_each_kind_and_keeps_colour_and_image_bytes(self):
        data, jfif, icc, adobe = rich_jpeg(6)
        jfif_segment = jpeg_segment(0xE0, jfif)
        icc_segment = jpeg_segment(0xE2, icc)
        adobe_segment = jpeg_segment(0xEE, adobe)
        found, cleaned = self.assert_stripped(
            "album/photo.jpg", data,
            keep=(b"IMGDATA-KEEP", jfif_segment, icc_segment, adobe_segment, b"\x12\x01\x03\x00\x01\x00\x00\x00\x06\x00\x00\x00"),
            gone=(b"truenas-example", b"Example User", b"EXAMPLE-SERIAL", b"synthetic-comment", b"Example Org", b"0,0.0N", b"JFXX"),
        )
        kinds = {kind for _level, kind, _where in found}
        self.assertEqual(kinds, {"gps", "comment", "thumbnail", "xmp", "custom"})
        self.assertEqual(
            sorted(where for _level, _kind, where in found),
            sorted(["EXIF", "EXIF GPS", "JPEG COM", "JPEG XMP", "JPEG XMP", "JPEG XMP extended", "IPTC", "JPEG APP5", "JFXX thumbnail"]),
        )

    def test_one_finding_per_segment_and_any_unlisted_exif_tag_fails(self):
        # Tag 0x9999 is in no table. Any Exif block with more than the orientation is a finding.
        odd = build_tiff(ifd0=[(0x9999, 2, b"Zzq\x00")])
        data = b"\xff\xd8" + jpeg_segment(0xE1, b"Exif\x00\x00" + odd) + jpeg_image()
        self.assertEqual(meta.findings("a.jpg", data), [("fail", "custom", "EXIF")])
        self.assertNotIn(b"Zzq", meta.strip("a.jpg", data))
        gps_only = build_tiff(ifd0=[], gps=[(0x0000, 1, b"\x02\x03\x00\x00")])
        data = b"\xff\xd8" + jpeg_segment(0xE1, b"Exif\x00\x00" + gps_only) + jpeg_image()
        self.assertEqual(meta.findings("a.jpg", data), [("fail", "custom", "EXIF"), ("fail", "gps", "EXIF GPS")])
        keep = build_tiff(ifd0=[(0x0112, 3, (6).to_bytes(2, "little"))])
        data = b"\xff\xd8" + jpeg_segment(0xE1, b"Exif\x00\x00" + keep) + jpeg_image()
        self.assertEqual(meta.findings("a.jpg", data), [])
        self.assertEqual(meta.strip("a.jpg", data), data)
        two = b"\xff\xd8" + jpeg_segment(0xFE, b"one") + jpeg_segment(0xFE, b"two") + jpeg_image()
        self.assertEqual(meta.findings("a.jpg", two), [("fail", "comment", "JPEG COM")])
        xmp_gps = b"\xff\xd8" + jpeg_segment(0xE1, XMP_ID + xmp_packet()) + jpeg_image()
        self.assertEqual(meta.findings("a.jpg", xmp_gps), [("fail", "xmp", "JPEG XMP"), ("fail", "gps", "JPEG XMP")])

    def test_jpeg_data_after_the_end_marker_is_an_embedded_file_and_is_stripped(self):
        picture = b"\xff\xd8" + jpeg_segment(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00") + jpeg_image()
        extra = b"\xff\xd8" + jpeg_segment(0xFE, b"synthetic-comment") + jpeg_image(b"SECOND-PICTURE") + b"\xff\xd9"
        data = picture + extra
        self.assertEqual(meta.findings("motion.jpg", data), [("fail", "embedded-file", "JPEG data after end of image")])
        cleaned = meta.strip("motion.jpg", data)
        self.assertEqual(cleaned, picture)
        self.assertEqual(meta.findings("motion.jpg", cleaned), [])
        # One stray byte counts too.
        self.assertEqual(meta.findings("a.jpg", picture + b"\x00")[0][1], "embedded-file")

    def test_jpeg_orientation_one_drops_exif_and_clean_file_is_unchanged(self):
        data, _jfif, _icc, _adobe = rich_jpeg(1)
        cleaned = meta.strip("a.jpg", data)
        self.assertNotIn(b"Exif\x00\x00", cleaned)
        self.assertNotIn(b"truenas-example", cleaned)
        self.assertEqual(meta.strip("a.jpg", cleaned), cleaned)
        plain = b"\xff\xd8" + jpeg_segment(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00") + jpeg_image()
        self.assertEqual(meta.findings("plain.jpg", plain), [])
        self.assertEqual(meta.strip("plain.jpg", plain), plain)

    def test_orientation_only_exif_is_clean_only_in_the_exact_minimal_form(self):
        minimal = meta._minimal_tiff(6)
        wrap = lambda tiff: b"\xff\xd8" + jpeg_segment(0xE1, b"Exif\x00\x00" + tiff) + jpeg_image()
        self.assertEqual(meta.findings("ok.jpg", wrap(minimal)), [])
        # Same one entry, but with trailing bytes, padding before the IFD, or a next IFD.
        variants = [
            minimal + b"Zzq-trailing",
            minimal[:4] + (12).to_bytes(4, "little") + b"\x00" * 4 + minimal[8:],
            minimal[:-4] + (1).to_bytes(4, "little"),
        ]
        for tiff in variants:
            self.assertEqual(meta.findings("bad.jpg", wrap(tiff))[0], ("fail", "custom", "EXIF"), tiff)
            self.assertNotIn(b"Zzq", meta.strip("bad.jpg", wrap(tiff)))

    def test_svg_start_scan_is_linear_for_many_leading_comments(self):
        started = time.monotonic()
        self.assertTrue(meta.handles("renamed.txt", b"<!---->" * 9000 + b"<svg/>"))
        self.assertFalse(meta.handles("renamed.txt", b"<!---->" * 10000 + b"<svg/>"))  # past the sniff buffer
        self.assertLess(time.monotonic() - started, 1)
        unclosed = b"<!---->" * 9000 + b"<!-- <svg/>"
        started = time.monotonic()
        self.assertFalse(meta.handles("renamed.txt", unclosed))
        self.assertLess(time.monotonic() - started, 1)
        self.assertTrue(meta.handles("bom.txt", "\ufeff <?xml version='1.0'?><!-- c --> <svg/>".encode()))

    def test_jpeg_big_endian_orientation_and_unsafe_files(self):
        tiff = b"MM\x00\x2a\x00\x00\x00\x08" + b"\x00\x02"
        tiff += b"\x01\x0f\x00\x02\x00\x00\x00\x04" + b"Zzq\x00"
        tiff += b"\x01\x12\x00\x03\x00\x00\x00\x01" + b"\x00\x08\x00\x00"
        tiff += b"\x00\x00\x00\x00"
        data = b"\xff\xd8" + jpeg_segment(0xE1, b"Exif\x00\x00" + tiff) + jpeg_image()
        _found, cleaned = self.assert_stripped("shot.jpg", data, keep=(b"\x12\x01\x03\x00\x01\x00\x00\x00\x08\x00\x00\x00",), gone=(b"Zzq",))
        self.assertTrue(meta.handles("bad.JPG", b"not-a-jpeg"))
        self.assertEqual(meta.findings("bad.JPG", b"not-a-jpeg"), [("fail", "unreadable", "unreadable image")])
        with self.assertRaises(ValueError):
            meta.strip("bad.JPG", b"not-a-jpeg")
        truncated = b"\xff\xd8\xff\xe1" + (65535).to_bytes(2, "big") + b"\x00" * 8
        started = time.monotonic()
        self.assertEqual(meta.findings("huge.jpg", truncated)[0][1], "unreadable")
        self.assertLess(time.monotonic() - started, 1)
        with self.assertRaises(ValueError):
            meta.strip("huge.jpg", truncated)
        broken = b"\xff\xd8" + jpeg_segment(0xE1, b"Exif\x00\x00XXXX") + jpeg_image()
        self.assertEqual(meta.findings("broken.jpg", broken)[0], ("fail", "unreadable", "EXIF header"))
        with self.assertRaisesRegex(ValueError, "EXIF header"):
            meta.strip("broken.jpg", broken)

    def test_png_strips_text_and_keeps_image_orientation_and_private_chunk(self):
        tiff = sample_tiff(6)
        text = b"Author\x00Example User"
        itxt = b"XML:com.adobe.xmp\x00\x00\x00\x00\x00" + xmp_packet()
        ztxt = b"Comment\x00\x00" + zlib.compress(b"synthetic-comment")
        ihdr = png_chunk(b"IHDR", b"\x00\x00\x00\x01\x00\x00\x00\x01\x08\x00\x00\x00\x00")
        gama = png_chunk(b"gAMA", b"\x00\x00\xb1\x8f")
        private = png_chunk(b"prIV", b"private-keep")
        idat = png_chunk(b"IDAT", b"IMGDATA-KEEP")
        iend = png_chunk(b"IEND", b"")
        data = b"".join((
            PNG_SIG, ihdr, gama, private, png_chunk(b"tEXt", text), png_chunk(b"tIME", b"\x07\xe4\x01\x01\x00\x00\x00"),
            png_chunk(b"eXIf", tiff), png_chunk(b"iTXt", itxt), png_chunk(b"zTXt", ztxt), idat, iend,
        ))
        found, cleaned = self.assert_stripped(
            "Scan.PNG", data,
            keep=(ihdr, gama, private, idat, iend, b"\x12\x01\x03\x00\x01\x00\x00\x00\x06\x00\x00\x00"),
            gone=(b"Example User", b"synthetic-comment", b"truenas-example", b"0,0.0N"),
        )
        kinds = {kind for _level, kind, _where in found}
        self.assertEqual(kinds, {"author", "date", "comment", "xmp", "gps", "custom"})
        self.assertIn("PNG tEXt", {where for _level, _kind, where in found})
        self.assertIn("PNG tIME", {where for _level, _kind, where in found})
        bad = bytearray(data)
        bad[-20] ^= 0x01
        # Flip a CRC byte inside IHDR, which sits before the later chunks.
        bad[len(PNG_SIG) + len(ihdr) - 1] ^= 0x01
        self.assertEqual(meta.findings("bad.png", bytes(bad))[0][1], "unreadable")
        started = time.monotonic()
        huge = PNG_SIG + (2 ** 31).to_bytes(4, "big") + b"IDAT" + b"\x00" * 16
        self.assertEqual(meta.findings("huge.png", huge)[0], ("fail", "unreadable", "PNG length"))
        self.assertLess(time.monotonic() - started, 1)
        bomb = zlib.compress(b"\x00" * (2 * 1024 * 1024))
        zbomb = png_chunk(b"zTXt", b"Comment\x00\x00" + bomb)
        bombed = PNG_SIG + ihdr + zbomb + idat + iend
        started = time.monotonic()
        cleaned = meta.strip("bomb.png", bombed)
        self.assertLess(time.monotonic() - started, 2)
        self.assertIn(idat, cleaned)
        self.assertLess(len(cleaned), 100000)
        self.assertNotIn(bomb, cleaned)

    def test_webp_fixes_flags_and_riff_size(self):
        data = sample_webp()
        found, cleaned = self.assert_stripped(
            "clip.webp", data,
            keep=(b"IMGDATA-KEEP", b"icc-keep", b"\x12\x01\x03\x00\x01\x00\x00\x00\x06\x00\x00\x00"),
            gone=(b"truenas-example", b"0,0.0N", b"Example User"),
        )
        self.assertIn("gps", {kind for _level, kind, _where in found})
        self.assertIn("xmp", {kind for _level, kind, _where in found})
        self.assertEqual(int.from_bytes(cleaned[4:8], "little"), len(cleaned) - 8)
        vp8x = cleaned.split(b"VP8X", 1)[1]
        self.assertEqual(vp8x[4], 0x38)
        broken = bytearray(data)
        broken[4] ^= 0x01
        self.assertEqual(meta.findings("bad.webp", bytes(broken))[0][1], "unreadable")
        started = time.monotonic()
        body = b"WEBP" + b"VP8 " + (2 ** 31).to_bytes(4, "little") + b"\x00" * 4
        huge = b"RIFF" + len(body).to_bytes(4, "little") + body
        self.assertEqual(meta.findings("huge.webp", huge)[0], ("fail", "unreadable", "WebP length"))
        self.assertLess(time.monotonic() - started, 1)

    def test_gif_is_fail_only(self):
        data = gif_bytes()
        found = meta.findings("anim.gif", data)
        self.assert_values_hidden(found)
        self.assertEqual({where for _level, _kind, where in found}, {"GIF comment", "GIF XMP"})
        with self.assertRaisesRegex(ValueError, "remove the metadata in your editor, for example export as plain SVG"):
            meta.strip("anim.gif", data)
        image = bytes([0x2C, 0, 0, 0, 0, 1, 0, 1, 0, 0, 8, len(b"IMGDATA-KEEP")]) + b"IMGDATA-KEEP" + b"\x00"
        clean = b"GIF89a" + b"\x01\x00\x01\x00" + bytes([0x00, 0, 0]) + image + b"\x3b"
        self.assertEqual(meta.findings("clean.gif", clean), [])
        self.assertEqual(meta.strip("clean.gif", clean), clean)
        packet = b"<x:xmpmeta></x:xmpmeta>"
        blocks = bytes([len(packet)]) + packet + b"\x00"
        sub = b"GIF89a" + b"\x01\x00\x01\x00" + bytes([0x00, 0, 0]) + b"\x21\xff\x0bXMP DataXMP" + blocks + image + b"\x3b"
        self.assertEqual(meta.findings("sub.gif", sub), [("fail", "xmp", "GIF XMP")])
        self.assertEqual(meta.findings("cut.gif", b"GIF89a" + b"\x01\x00")[0][1], "unreadable")

    def test_svg_is_fail_only_and_reports_without_values(self):
        data = sample_svg()
        found = meta.findings("drawing.svg", data)
        self.assert_values_hidden(found)
        kinds = {kind for _level, kind, _where in found}
        self.assertTrue({"author", "date", "software-path", "custom"} <= kinds)
        self.assertIn(("fail", "software-path", "SVG inkscape:export-filename"), found)
        self.assertIn(("fail", "custom", "SVG sodipodi:docname"), found)
        with self.assertRaisesRegex(ValueError, "export as plain SVG"):
            meta.strip("drawing.svg", data)
        plain = b'<svg xmlns="http://www.w3.org/2000/svg"><rect id="IMGDATA-KEEP"/></svg>'
        self.assertEqual(meta.findings("plain.svg", plain), [])
        self.assertEqual(meta.strip("plain.svg", plain), plain)
        spaced = sample_svg().replace(b"<metadata>", b"<metadata>  ")
        self.assertTrue(meta.findings("spaced.svg", spaced))

    def test_svg_doctype_limits_and_sniff_buffer(self):
        self.assertEqual(meta.findings("t.svg", b'<!DOCTYPE svg><svg></svg>'), [])
        public = b'<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://example.com/svg11.dtd"><svg/>'
        self.assertEqual(meta.findings("t.svg", public), [])
        for subset in (b'<!DOCTYPE svg [<!ELEMENT svg ANY>]><svg/>',
                       b'<!DOCTYPE svg [<!ENTITY a "aaaa">]><svg>&a;</svg>'):
            self.assertEqual(meta.findings("t.svg", subset), [("fail", "unreadable", "SVG unreadable")])
            with self.assertRaises(ValueError):
                meta.strip("t.svg", subset)
        bomb = b'<!DOCTYPE svg [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><svg>&b;</svg>'
        started = time.monotonic()
        self.assertEqual(meta.findings("bomb.svg", bomb)[0][1], "unreadable")
        self.assertLess(time.monotonic() - started, 1)
        # A multibyte character cut at the end of the 64 KiB sniff buffer still reads as SVG.
        svg = b"<svg>" + b"a" * (65535 - 5) + b"\xc3\xa9</svg>"
        self.assertEqual(svg[:65536][-1], 0xC3)
        self.assertTrue(meta.handles("renamed.txt", svg))
        self.assertEqual(meta.findings("renamed.txt", svg), [])
        deep = ("<svg>" + "<g>" * 200 + "</g>" * 200 + "</svg>").encode()
        self.assertEqual(meta.findings("deep.svg", deep)[0], ("fail", "unreadable", "SVG depth"))
        started = time.monotonic()
        huge = b"<svg>" + b" " * ((4 * 1024 * 1024) + 1) + b"</svg>"
        self.assertEqual(meta.findings("huge.svg", huge)[0], ("fail", "unreadable", "SVG size"))
        self.assertLess(time.monotonic() - started, 1)
        for bad in (b"<svg><g></svg>", b"<svg>&undefined;</svg>", b"<svg"):
            self.assertEqual(meta.findings("bad.svg", bad)[0][1], "unreadable")

    def test_unsupported_types_are_refused(self):
        tiff = b"II*\x00" + (8).to_bytes(4, "little")
        cases = (
            ("a.heic", ftyp(b"heic"), "HEIC, HEIF or AVIF"),
            ("a.heif", ftyp(b"mif1"), "HEIC, HEIF or AVIF"),
            ("a.avif", ftyp(b"avif"), "HEIC, HEIF or AVIF"),
            ("a.cr3", ftyp(b"crx "), "HEIC, HEIF or AVIF"),
            ("a.tif", tiff, "TIFF or RAW"),
            ("a.dng", tiff, "TIFF or RAW"),
            ("a.nef", tiff + b"NIKON\x00", "TIFF or RAW"),
            ("a.cr2", b"II*\x00" + (16).to_bytes(4, "little") + b"CR", "TIFF or RAW"),
            ("a.txt", b"MM\x00*\x00\x00\x00\x08", "TIFF or RAW"),
            ("noext", ftyp(b"isom", b"heic"), "HEIC, HEIF or AVIF"),
        )
        for path, blob, name in cases:
            with self.subTest(path=path):
                self.assertTrue(meta.handles(path, blob))
                where = name + ": convert to JPEG, PNG or WebP first"
                self.assertEqual(meta.findings(path, blob), [("fail", "unsupported", where)])
                with self.assertRaisesRegex(ValueError, where):
                    meta.strip(path, blob)

    def test_content_wins_over_extension_and_media_is_ignored(self):
        jpeg, _jfif, _icc, _adobe = rich_jpeg(6)
        self.assertIn(("fail", "comment", "JPEG COM"), meta.findings("picture.png", jpeg))
        self.assertNotIn(b"synthetic-comment", meta.strip("picture.png", jpeg))
        self.assertEqual(meta.findings("clip.nef", jpeg)[0][1] != "unsupported", True)
        self.assertTrue(any(kind == "custom" for _level, kind, _where in meta.findings("clip.nef", jpeg)))
        tiff = b"II*\x00" + (8).to_bytes(4, "little")
        self.assertEqual(meta.findings("a.jpg", tiff)[0][2], "TIFF or RAW: convert to JPEG, PNG or WebP first")
        for vendor in (b"IIRO" + b"\x00" * 8, b"IIU\x00" + b"\x00" * 8, b"FUJIFILMCCD-RAW "):
            self.assertEqual(meta.findings("a.orf", vendor), [("fail", "unreadable", "unreadable image")])
            self.assertEqual(meta.findings("a.txt", vendor), [])
        self.assertTrue(meta.handles("DIR/Photo.JPEG", jpeg))
        self.assertTrue(meta.handles("notes.txt", jpeg))
        self.assertFalse(meta.handles("notes.txt", b"hello"))
        self.assertFalse(meta.handles("movie.jpg", ftyp(b"mp42")))
        self.assertFalse(meta.handles("sound.png", b"RIFF" + (4).to_bytes(4, "little") + b"WAVE"))
        self.assertFalse(meta.handles("sound.jpg", b"ID3" + b"\x00" * 10))
        self.assertFalse(meta.handles("", b""))
        self.assertEqual(meta.findings("nope.heic", b"not-heic")[0][1], "unreadable")
        with self.assertRaises(ValueError):
            meta.strip("song.wav", b"RIFF" + (4).to_bytes(4, "little") + b"WAVE")

    def test_svg_magic_requires_a_document_root(self):
        for data in (b"source = '<svg><metadata>Example User</metadata></svg>'\n",
                     b'# Example\nUse `<svg>` in XML.\n',
                     b'<html><body><svg/></body></html>'):
            with self.subTest(data=data):
                self.assertFalse(meta.handles('notes.txt', data))
                self.assertEqual(meta.findings('notes.txt', data), [])
        for data in (b'<svg/>', b'\xef\xbb\xbf<?xml version="1.0"?>\n<!-- example -->\n<svg/>',
                     b'<s:svg xmlns:s="http://www.w3.org/2000/svg"/>'):
            self.assertTrue(meta.handles('renamed.txt', data))
            self.assertEqual(meta.findings('renamed.txt', data), [])
        self.assertEqual(meta.findings('broken.svg', b'not XML')[0][1], 'unreadable')
        self.assertEqual(meta.findings('renamed.txt', b'<!DOCTYPE svg><svg/>'), [])

    def test_copies_and_manifest_entry(self):
        paths = (
            ROOT / "tools/metadata_images.py",
            ROOT / "template/files/tools/metadata_images.py",
            ROOT / "examples/integer-total/tools/metadata_images.py",
        )
        blobs = [path.read_bytes() for path in paths]
        self.assertEqual(blobs[0], blobs[1])
        self.assertEqual(blobs[0], blobs[2])
        manifest = json.loads((ROOT / "template/manifest.json").read_text(encoding='utf-8'))
        entry = next(item for item in manifest["files"] if item["target"] == "tools/metadata_images.py")
        self.assertEqual(entry["source"], "files/tools/metadata_images.py")
        self.assertNotIn("when", entry)


if __name__ == "__main__":
    unittest.main()
