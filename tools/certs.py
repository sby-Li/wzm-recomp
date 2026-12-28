"""certs.py - which certificates the downloads of content_setup.py, update.py and beta_client.py trust: setup() once, before the
first connection. Every connection is still checked, on all systems.

Two things stopped every download on some Windows PCs, although the browser worked:
1. A damaged certificate in the Windows store (below).
2. A missing one. Windows starts with few root certificates and fetches the others when one of its own programs meets them;
   Python only sees those that are there already. On a new or rarely used PC a server was refused with "unable to get local issuer
   certificate". The list the game itself uses (cacerts.txt, Mozilla's) is trusted as well now.
"""
import os, ssl, sys

_done = False

def _say(s): print(s, flush=True)

# Damaged certificates (#0097): Python lists the Windows certificate store before its first HTTPS connection, and one
# certificate with an unreadable key usage field makes the whole listing fail (WinError -2146881269 = 0x8009310B, "ASN1
# bad tag value met"), so nothing could be downloaded. Then the same store is read one by one and only the unreadable
# certificates are left out (= not trusted); every connection is checked as before.
def _readable_certs(store):
    """[(certificate, encoding, usages or True)] like ssl.enum_certificates(store), without the unreadable ones"""
    import ctypes
    from ctypes import wintypes as w
    class CERT_CONTEXT(ctypes.Structure):
        _fields_ = [('enc', w.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte)), ('size', w.DWORD), ('info', ctypes.c_void_p), ('store', ctypes.c_void_p)]
    class USAGE(ctypes.Structure):
        _fields_ = [('n', w.DWORD), ('oid', ctypes.POINTER(ctypes.c_char_p))]
    PCERT = ctypes.POINTER(CERT_CONTEXT); c = ctypes.WinDLL('crypt32', use_last_error=True)
    c.CertOpenStore.restype = ctypes.c_void_p
    c.CertOpenStore.argtypes = [ctypes.c_void_p, w.DWORD, ctypes.c_void_p, w.DWORD, w.LPCWSTR]
    c.CertEnumCertificatesInStore.restype = PCERT; c.CertEnumCertificatesInStore.argtypes = [ctypes.c_void_p, PCERT]
    c.CertGetEnhancedKeyUsage.argtypes = [PCERT, w.DWORD, ctypes.c_void_p, ctypes.POINTER(w.DWORD)]
    c.CertCloseStore.argtypes = [ctypes.c_void_p, w.DWORD]
    NOT_FOUND = 0x80092004   # CRYPT_E_NOT_FOUND: no key usage field = good for everything
    def usages(p, flags):
        """frozenset of OIDs, True (no restriction) or None (unreadable)"""
        n = w.DWORD(0)
        if c.CertGetEnhancedKeyUsage(p, flags, None, ctypes.byref(n)):
            buf = ctypes.create_string_buffer(n.value)
            if c.CertGetEnhancedKeyUsage(p, flags, buf, ctypes.byref(n)):
                u = USAGE.from_buffer(buf); return frozenset(u.oid[i].decode('ascii') for i in range(u.n))
        return True if ctypes.get_last_error() & 0xffffffff == NOT_FOUND else None
    # CERT_STORE_PROV_SYSTEM_W; the current user's view (it includes the computer's certificates), existing, read only
    h = c.CertOpenStore(10, 0, None, 0x10000 | 0x4000 | 0x8000, store)
    if not h: raise ctypes.WinError(ctypes.get_last_error())
    out, bad, p = [], 0, None
    try:
        while True:
            p = c.CertEnumCertificatesInStore(h, p)   # frees the previous one
            if not p: break
            use = usages(p, 4)                     # like Python: first the store's own setting for it (property only),
            if use is True: use = usages(p, 2)     # then the field in the certificate (extension only)
            if use is None: bad += 1; continue
            enc = {1: 'x509_asn', 0x10000: 'pkcs_7_asn'}.get(p.contents.enc, p.contents.enc)
            out.append((ctypes.string_at(p.contents.data, p.contents.size), enc, use))
    finally: c.CertCloseStore(h, 0)
    _say('Windows certificate store %s: %d damaged certificate(s) left out, %d used' % (store, bad, len(out)))
    return out

def tolerate_damaged_certs():
    """ssl.enum_certificates that falls back to _readable_certs when Windows cannot read one of the certificates"""
    listing_, cache = ssl.enum_certificates, {}
    def enum(store):
        if store in cache: return cache[store]
        try: return listing_(store)
        except PermissionError: raise   # ssl handles this one itself
        except OSError: cache[store] = _readable_certs(store); return cache[store]
    ssl.enum_certificates = enum

def setup(say=None):
    global _say, _done
    if say: _say = say
    if _done: return
    _done = True
    if sys.platform == 'win32': tolerate_damaged_certs()
    plain, one = ssl._create_default_https_context, []
    def context():
        if not one:   # made once: reading both lists again for each connection only cost time
            c = plain()
            try: c.load_verify_locations(cafile=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cacerts.txt'))
            except (OSError, ssl.SSLError) as e: _say('cacerts.txt could not be read (%s): only the system\'s certificates are used' % e)
            one.append(c)
        return one[0]
    ssl._create_default_https_context = context   # urllib and http.client ask here
