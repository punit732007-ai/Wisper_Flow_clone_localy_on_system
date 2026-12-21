"""Protect saved API keys with the signed-in Windows account's DPAPI."""
import base64
import ctypes as ct
from functools import lru_cache


class Blob(ct.Structure):
    _fields_ = [("length", ct.c_uint32), ("data", ct.c_void_p)]


def _convert(data, function):
    buf = ct.create_string_buffer(data)
    source = Blob(len(data), ct.addressof(buf))
    output = Blob()
    if not function(ct.byref(source), None, None, None, None, 1, ct.byref(output)):
        raise ct.WinError()
    try:
        return ct.string_at(output.data, output.length)
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(output.data))


@lru_cache(maxsize=8)
def protect(key):
    raw = _convert(key.encode(), ct.windll.crypt32.CryptProtectData)
    return "dpapi:" + base64.b64encode(raw).decode("ascii")


def restore(value):
    if not value.startswith("dpapi:"):
        return value
    raw = base64.b64decode(value[6:], validate=True)
    return _convert(raw, ct.windll.crypt32.CryptUnprotectData).decode()
