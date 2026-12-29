"""Candidate V22 image input contract. Validates bounded metadata without changing image bytes.
Worker must additionally decode the image using Pillow/ComfyUI before GPU inference.
No network or GPU calls are performed here.
"""
import base64, binascii, hashlib, struct

MAX_BYTES = 2_000_000
MAX_PIXELS = 16_000_000
MAX_DIMENSION = 8192
MIN_DIMENSION = 64
PNG = b'\x89PNG\r\n\x1a\n'

class ImageReferenceError(ValueError):
    pass

def png_dimensions(data):
    if len(data) < 45 or data[8:16] != b'\x00\x00\x00\x0dIHDR':
        raise ImageReferenceError('Invalid PNG structure.')
    w, h = struct.unpack('>II',data[16:24])
    # Walk bounded chunks and require IEND. Reject APNG rather than silently selecting a frame.
    offset = 8
    seen_idat = False
    while offset + 12 <= len(data):
        n = int.from_bytes(data[offset:offset+4],'big')
        kind = data[offset+4:offset+8]
        end = offset + 12 + n
        if end > len(data):
            break
        if binascii.crc32(data[offset+4:end-4]) & 0xffffffff != int.from_bytes(data[end-4:end],'big'):
            raise ImageReferenceError('PNG checksum mismatch.')
        if kind == b'acTL':
            raise ImageReferenceError('Animated PNG not supported.')
        if kind == b'IDAT':
            seen_idat = True
        if kind == b'IEND' and n == 0 and seen_idat and end == len(data):
            return w, h
        offset = end
    raise ImageReferenceError('Incomplete PNG.')

def jpeg_dimensions(data):
    if not data.endswith(b'\xff\xd9'):
        raise ImageReferenceError('Incomplete JPEG.')
    pos=2
    while pos + 4 <= len(data):
        if data[pos] != 255:
            break
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos >= len(data):
            break
        marker=data[pos]; pos += 1
        if marker in (0xDA,0xD9):
            break
        if marker in (0x01,*range(0xD0,0xD8)):
            continue
        if pos+2>len(data):
            break
        n=int.from_bytes(data[pos:pos+2],'big')
        if n<2 or pos+n>len(data):
            break
        if marker in (0xC0,0xC1,0xC2):
            if n<8 or data[pos+2]!=8:
                raise ImageReferenceError('Unsupported JPEG encoding.')
            h,w=struct.unpack('>HH',data[pos+3:pos+7])
            return w,h
        pos+=n
    raise ImageReferenceError('Invalid JPEG structure.')

def inspect_image(data):
    if not isinstance(data,bytes) or not 0 < len(data) <= MAX_BYTES:
        raise ImageReferenceError('Use PNG or JPEG under 2 MB.')
    if data.startswith(PNG):
        mime='image/png'; w,h=png_dimensions(data)
    elif data.startswith(b'\xff\xd8'):
        mime='image/jpeg'; w,h=jpeg_dimensions(data)
    else:
        raise ImageReferenceError('Only PNG and JPEG are supported.')
    if not MIN_DIMENSION<=w<=MAX_DIMENSION or not MIN_DIMENSION<=h<=MAX_DIMENSION or w*h>MAX_PIXELS:
        raise ImageReferenceError('Image dimensions exceed limits (64–8192 pixels each; up to 16 MP).')
    return {'mime':mime,'width':w,'height':h,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

def encode_reference(data):
    return {**inspect_image(data),'base64':base64.b64encode(data).decode('ascii')}

def decode_reference(obj):
    if not isinstance(obj,dict) or not isinstance(obj.get('base64'),str) or len(obj['base64'])>4*((MAX_BYTES+2)//3):
        raise ImageReferenceError('Invalid or oversized image reference.')
    try:
        raw=base64.b64decode(obj['base64'],validate=True)
    except (ValueError,binascii.Error):
        raise ImageReferenceError('Invalid image base64.') from None
    meta=inspect_image(raw)
    if any(obj.get(k)!=v for k,v in meta.items()):
        raise ImageReferenceError('Image metadata/hash mismatch.')
    return raw,meta
