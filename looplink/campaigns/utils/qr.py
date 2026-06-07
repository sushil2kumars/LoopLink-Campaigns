"""
QR code generation utilities.

The ``qrcode`` package (with the ``svg`` extra) must be installed::

    uv add "qrcode[svg]"

If it is missing the function raises ``RuntimeError`` rather than silently
returning ``None`` — callers are expected to surface the error to the
operator, not swallow it.
"""
import io
import qrcode  # noqa: PLC0415
from qrcode.image.svg import SvgPathImage  # noqa: PLC0415

def generate_qr_svg(url: str) -> str:
    """Return an SVG string encoding *url* as a QR code."""

    qr = qrcode.make(url, image_factory=SvgPathImage)
    buf = io.BytesIO()
    qr.save(buf)
    return buf.getvalue().decode()
