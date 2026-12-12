"""Read the 8-bit binary PPM fixtures used by the driver tools."""

from pathlib import Path


def read_ppm(path):
    data = Path(path).read_bytes()
    tokens = []
    cursor = 0
    while len(tokens) < 4:
        while data[cursor:cursor + 1].isspace():
            cursor += 1
        if data[cursor:cursor + 1] == b"#":
            end = data.find(b"\n", cursor)
            if end < 0:
                raise ValueError(f"{path}: incomplete PPM comment")
            cursor = end + 1
            continue

        start = cursor
        while cursor < len(data) and not data[cursor:cursor + 1].isspace():
            cursor += 1
        if cursor == len(data):
            raise ValueError(f"{path}: incomplete PPM header")
        tokens.append(data[start:cursor])

    magic, width, height, max_sample = tokens
    if magic != b"P6" or max_sample != b"255":
        raise ValueError(f"{path}: expected a binary P6 PPM with max sample 255")
    try:
        width, height = int(width), int(height)
    except ValueError as exc:
        raise ValueError(f"{path}: invalid PPM dimensions") from exc
    if width <= 0 or height <= 0:
        raise ValueError(f"{path}: invalid PPM dimensions")

    size = width * height * 3
    start = cursor + 1
    if data[cursor:cursor + 2] == b"\r\n" and len(data) - start == size + 1:
        start += 1
    pixels = data[start:]
    if len(pixels) != size:
        raise ValueError(f"{path}: expected {size} bytes of RGB data, got {len(pixels)}")
    return width, height, pixels
