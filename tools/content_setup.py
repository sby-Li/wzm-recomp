#!/usr/bin/env python3
"""content_setup.py - download the game's content from its own CDN once, so the game then runs offline with everything.

Step 3 of the launcher's Install (after the toolchain and the build); the launcher also offers it again as "Download
content". Run with the toolchain's Python:

    python tools/content_setup.py --game output/WZM [--langs eng] [--jobs 32] [--no-aggregates]

1. Content installer files (environment.config, the content manifest, hwc_override.ff) -> cdn_cache/ (served to the
   game by the local CDN responder, runtime/shims_io.c). The manifest is also the game's encrypted content index
   (shard_cache/abb52c86...).
2. The index is decoded with the game's own decoder: wzm.exe runs once with WZM_DUMP_INDEX=exit and writes
   abb52c86.decoded (JSON: scenarios -> files -> shards).
3. Shards of every file of every scenario (all maps), language-neutral files plus the chosen languages -> shard_cache/
   xxh64/<xhash> (the game reads its zones straight from these).
3b. Check: every shard on disk is compared with its checksum from the index (shard_id = SHA-1 of the shard) and broken
   ones are downloaded again. A crash or a cut-off download can leave a shard with the right size and wrong content;
   the game then stops with "DEV ERROR 6036 [/<zone>.ff]". --no-verify skips the check.
4. Streamed texture and model detail: every <scenario>[_device_*]_cdn.xpak (assembled in memory from its shards) lists
   its chunks as 20-byte entries from offset 0x8000 (u64 key, u32 size<<1|flag, u32 0, u32 unpacked size; filler
   0xa7..). Each chunk is http(s)://cod-assets.cdn.callofduty.com/android/wzm_2/23/<key low byte>/<key>_<size>_<flag>
   -> cdn_cache/android/wzm_2/23/pack_<xx>.dat / .idx ([cpak]: one pack per <xx> folder instead of ~400,000 files; the
   same format runtime/cdn_pack.inc reads and writes). If the game is running and packing at the same moment, chunks
   are saved as loose files and the game packs them at its next start.

[texstream] (2026-12-23) Texture download in the launcher ([network] texture_dl in wzm_settings.ini) decides about step 4:
  1  everything: all 411,752 streamed files (20.8 GB) are downloaded now; the game then runs without internet
  2  stream while playing: step 4 is left out; the game fetches each file when it first needs it and keeps it
     (runtime/shims_io.c, stream fill). Files that are here already are used and stay
  0  off: step 4 is left out and the game fetches nothing either: lower detail
The setting is also read during the download: a change stops step 4 within a few seconds. --no-streams skips it too.

Speed (2026-12-07): kept-alive HTTPS connections per download thread, the shards mostly as the CDN's ~130 MB aggregates
(their shards joined in order), 48 parallel downloads by default ([network] download_jobs, launcher > Game > Download
connections), and content_verified.txt so a later run only checks new or changed shards.

Everything already present (right size) is skipped, so an interrupted run continues where it stopped. Files are written
to a temporary name and renamed when complete. Progress lines for the launcher: "=== content <percent>% <text>".
Exit code 0 = complete, 3 = some files could not be downloaded (run again later), 2 = no content index.
"""
import argparse, errno, hashlib, http.client, json, os, shutil, struct, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request
import concurrent.futures as cf

PKG_FILES = 'fs/storage/emulated/0/Android/data/com.activision.callofduty.wzm310x/files'
CDNI = 'prod.cdni.callofduty.com'
ASSETS = 'cod-assets.cdn.callofduty.com'
MANIFEST = '/wzm/shard_cdn/android/_manifest/cdni_manifest_23701125.manifest.bb867be4'   # WZM 3.10 (frozen)
SEED = ['/wzm/shard_cdn/android/_manifest/environment.config', MANIFEST, '/wzm/ff/19854920/android/hwc_override.ff']
FIRST_START = ('35a1c64974b430b7', '95828fa3b71c53ed')   # 3.5 MB, see _main step 3
SEED_MD5 = {MANIFEST: '93f0bb331b4d6daef5f188683920e67c', SEED[2]: 'f3a4cfa8085ba071b8c6db37bfc3d369'}
AGG_SUFFIX = MANIFEST.rsplit('.', 1)[1]   # aggregates: /wzm/shard_cdn/android/_aggregate/<name>.<this>
INDEX = 'shard_cache/abb52c86314bfe23h09d1370ab70f589d1682ec5'
STREAM_DIR = 'android/wzm_2/23'     # every streamed chunk of this build lives under .../wzm_2/23/<xx>/
PAD = 0xa7a7a7a7a7a7a7a7
UA = {'User-Agent': 'Dalvik/2.1.0'}

for _s in (sys.stdout, sys.stderr):   # [utf8] the launcher reads UTF-8; Windows' own code page turned a folder name like Müller into an error that ended the install
    if hasattr(_s, 'reconfigure'): _s.reconfigure(encoding='utf-8', errors='replace')
def say(s): print(s, flush=True)
def progress(pct, text): say('=== content %d%% %s' % (max(0, min(100, int(pct))), text))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # the portable Python does not look in the script's own folder
import certs; certs.setup(lambda s: say('[content] ' + s))

# Connections (2026-12-07, faster download): every download thread keeps one open HTTPS connection per host and
# reuses it (keep-alive), instead of a new connection + TLS handshake per file. Most files are small (the streamed
# textures and models average ~45 KB, 400,000+ of them), so the handshakes were most of the time. With a proxy set in
# Windows / the environment, or after a redirect, the plain urllib path is used as before.
_tls = threading.local()
_PROXY = bool(urllib.request.getproxies().get('https'))

def _conn(host, fresh=False):
    cs = getattr(_tls, 'conns', None)
    if cs is None: cs = _tls.conns = {}
    c = cs.get(host)
    if fresh and c is not None:
        try: c.close()
        except Exception: pass
        c = None
    if c is None: c = cs[host] = http.client.HTTPSConnection(host, timeout=60)
    return c

def _open(url):
    """(status, response) on this thread's kept-alive connection; the caller reads the whole body"""
    u = urllib.parse.urlsplit(url); path = u.path + ('?' + u.query if u.query else '')
    for again in (False, True):
        c = _conn(u.netloc, fresh=again)
        try:
            c.request('GET', path, headers=dict(UA, Connection='keep-alive'))
            return c.getresponse()
        except (http.client.HTTPException, OSError):
            if again: raise   # a kept connection the server had closed: one retry on a new one

# [netwait] The connection can go away for a while (router, Wi-Fi, standby) in a download of hours. Every file then failed after 20
# seconds, counted as done, and the run ended incomplete. Now all threads wait until the connection is back, half an hour at most;
# then, or when there was none from the start, the rest is given up at once instead of 20 seconds per file.
NET_WAIT = 1800
class NoConnection(IOError): pass
_net = {'mu': threading.Lock(), 'worked': False, 'back': 0.0, 'seen': 0.0, 'gone': False, 'full': False}

def reachable(host):
    try:
        with urllib.request.urlopen(urllib.request.Request('https://%s/' % host, headers=UA), timeout=15): return True
    except urllib.error.HTTPError: return True   # any answer
    except Exception: return False

def connection_lost(url, t):
    """A try that began at t broke off. False: the server can be reached (the try counts); True: there was no connection, it is back now"""
    host = urllib.parse.urlsplit(url).netloc
    with _net['mu']:   # one thread asks, the others wait here
        if _net['gone']: raise NoConnection('no internet connection')
        if _net['back'] > t: return True
        if time.time() - _net['seen'] < 5: return False
        if reachable(host): _net['seen'] = time.time(); return False
        if _net['worked']:
            say('[content] no internet connection: waiting for it, the download then goes on by itself'); t0 = time.time()
            while time.time() - t0 < NET_WAIT:
                time.sleep(5)
                if reachable(host): _net['back'] = _net['seen'] = time.time(); say('[content] the connection is back after %d s' % (time.time() - t0)); return True
        _net['gone'] = True; say('[content] no internet connection: the rest is left for the next time')
        raise NoConnection('no internet connection')

def fetch(url, want_size=None, tries=4):
    """bytes of url, or raises; retries network errors (not 404)"""
    err = None; a = 0
    while a < tries:
        if _net['gone']: raise NoConnection('no internet connection')
        if _net['full']: raise DiskFull('the disk is full')
        t = time.time()
        try:
            if _PROXY or not url.startswith('https://'):
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                    data = r.read()
            else:
                r = _open(url)
                data = r.read()
                if r.status in (301, 302, 303, 307, 308):   # not expected from these CDNs: let urllib follow it
                    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r2:
                        data = r2.read()
                elif r.status != 200:
                    raise urllib.error.HTTPError(url, r.status, r.reason, r.headers, None)
            if want_size is not None and len(data) != want_size:
                raise IOError('size %d, expected %d' % (len(data), want_size))
            _net['worked'] = True; return data
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410): raise
            err = e
        except Exception as e:
            err = e
            try: _conn(urllib.parse.urlsplit(url).netloc, fresh=True)   # drop a broken kept-alive connection
            except Exception: pass
            if connection_lost(url, t): continue
        a += 1; time.sleep(2 * a)
    raise err

def fetch_stream(url, sink, tries=3):
    """stream a large file (an aggregate) into sink(response) on its own connection; retries network errors (not 404).
    sink reads the response itself and returns True when it got everything it wanted."""
    err = None; a = 0
    while a < tries:
        if _net['gone']: raise NoConnection('no internet connection')
        if _net['full']: raise DiskFull('the disk is full')
        t = time.time()
        try:
            if _PROXY:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                    _net['worked'] = True
                    if sink(r): return True
            else:
                u = urllib.parse.urlsplit(url); c = http.client.HTTPSConnection(u.netloc, timeout=120)
                try:
                    c.request('GET', u.path, headers=UA); r = c.getresponse()
                    if r.status != 200: raise urllib.error.HTTPError(url, r.status, r.reason, r.headers, None)
                    _net['worked'] = True
                    if sink(r): return True
                finally: c.close()
            raise IOError('incomplete')
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410): raise
            err = e
        except DiskFull: raise
        except Exception as e:
            err = e
            if connection_lost(url, t): continue
        a += 1; time.sleep(3 * a)
    raise err

def move_over(tmp, path):
    """os.replace; on Windows a virus scanner holds a file that was just written for a moment: up to 10 s"""
    for i in range(100):
        try: return os.replace(tmp, path)
        except PermissionError:
            if os.name != 'nt' or i == 99: raise
            time.sleep(0.1)

# A disk that is full ends the download at once. Every file that was left used to be downloaded, some three times, and thrown away.
class DiskFull(NoConnection): pass
def disk_full(e):
    """after an OSError of a write: raises DiskFull when it was the disk's end"""
    if e.errno not in (errno.ENOSPC, getattr(errno, 'EDQUOT', -1)) and getattr(e, 'winerror', None) not in (39, 112): return
    with _net['mu']:
        if not _net['full']: _net['full'] = True; say('[content] the disk is full: the rest is left for the next time')
    raise DiskFull('the disk is full') from e

def save(path, data):
    tmp = path + '.part'
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, 'wb') as f: f.write(data)
        move_over(tmp, path)
    except OSError as e:
        try: os.remove(tmp)
        except OSError: pass
        disk_full(e); raise

# [cpak] streamed chunks in pack files (runtime/cdn_pack.inc has the same format):
#   pack_<xx>.dat  records: u32 'CPK1', u32 size, u64 key, then the chunk's bytes
#   pack_<xx>.idx  32-byte entries: u64 key, u64 data offset, u32 size, u8 flag, 3 x 0, u32 crc32(first 24 bytes), u32 'CPKI'
# The .dat record is written and flushed before its .idx entry. Only one process writes packs (cdn_cache/pack.lock).
CPK_DMAGIC, CPK_IMAGIC = 0x314B5043, 0x494B5043

def cpk_index(ns_dir, check=False):
    """{(bucket, key, size, flag)} of every valid pack entry below ns_dir (e.g. cdn_cache/android/wzm_2/23)
    check (--repair): also compare each entry with the head of its record. An entry that points at the wrong place is left out, so its
    chunk is downloaded again (the game reads it as missing: runtime/cdn_pack.inc cpk_get)."""
    import zlib
    out = set(); wrong = 0
    try: names = os.listdir(ns_dir)
    except OSError: return out
    for nm in names:
        if not (len(nm) == 11 and nm.startswith('pack_') and nm.endswith('.idx')): continue
        try: b = int(nm[5:7], 16)
        except ValueError: continue
        dp = os.path.join(ns_dir, nm[:7] + '.dat')
        dlen = os.path.getsize(dp) if os.path.exists(dp) else 0
        data = open(os.path.join(ns_dir, nm), 'rb').read(); ents = []
        for i in range(0, len(data) - 31, 32):
            e = data[i:i + 32]
            key, off, size, flag = struct.unpack_from('<QQIB', e)
            crc, mg = struct.unpack_from('<II', e, 24)
            if mg != CPK_IMAGIC or crc != zlib.crc32(e[:24]) or off < 16 or off + size > dlen: continue
            ents.append((off, key, size, flag))
        if check and ents:
            ents.sort(); ok = []
            with open(dp, 'rb') as fd:
                for t in ents:
                    fd.seek(t[0] - 16)
                    if fd.read(16) == struct.pack('<IIQ', CPK_DMAGIC, t[2], t[1]): ok.append(t)
            wrong += len(ents) - len(ok); ents = ok
        out.update((b, key, size, flag) for _, key, size, flag in ents)
    if wrong: say('[content] repair: %d entries of the texture packs point at the wrong place, those files are downloaded again' % wrong)
    return out

def _pid_alive(pid):
    if os.name == 'nt':
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h: return False
        code = ctypes.c_ulong(0); ok = k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
        return bool(ok) and code.value == 259     # STILL_ACTIVE
    try: os.kill(pid, 0); return True
    except PermissionError: return True
    except OSError: return False

class CpkWriter:
    """appends chunks to the packs; None from open() when another process (the game) packs right now"""
    def __init__(self, cdn, ns_dir):
        self.cdn, self.ns, self.locks, self.files, self.mu = cdn, ns_dir, {}, {}, threading.Lock()
    @classmethod
    def open(cls, cdn, ns_dir):
        lp = os.path.join(cdn, 'pack.lock'); os.makedirs(ns_dir, exist_ok=True)
        for _ in range(2):
            try:
                fd = os.open(lp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
                os.write(fd, b'%d\n' % os.getpid()); w = cls(cdn, ns_dir); w.lockfd = fd; return w
            except FileExistsError:
                try: pid = int(open(lp).read().split()[0])
                except (OSError, ValueError, IndexError): pid = 0
                if pid > 0 and _pid_alive(pid): return None
                try: os.remove(lp)
                except OSError: pass
        return None
    def _pack(self, b):
        with self.mu:
            if b not in self.locks:
                dp = os.path.join(self.ns, 'pack_%02x.dat' % b); ip = os.path.join(self.ns, 'pack_%02x.idx' % b)
                fd, fi = open(dp, 'ab', buffering=0), open(ip, 'ab', buffering=0)   # unbuffered: nothing of a failed write comes out later
                isz = os.path.getsize(ip)
                if isz % 32: self._write(fi, b'\0' * (32 - isz % 32), isz)   # a torn last entry: keep the next ones aligned
                self.files[b] = [fd, fi, os.path.getsize(dp)]; self.locks[b] = threading.Lock()
            return self.locks[b], self.files[b]
    @staticmethod
    def _write(f, data, end):
        """append data to a file that is `end` bytes long. A write that fails in the middle (full disk) is taken back: what is left of it
        would shift every later record, and those were then counted as downloaded although the game cannot read them."""
        try:
            v = memoryview(data)
            while len(v): v = v[f.write(v):]
        except OSError:
            f.truncate(end); raise   # the caller tells a full disk apart
    def put(self, key, size, flag, data):
        import zlib
        b = key & 0xff; lk, st = self._pack(b)
        with lk:
            fd, fi, dlen = st; off = dlen + 16
            self._write(fd, struct.pack('<IIQ', CPK_DMAGIC, size, key) + data, dlen); st[2] = off + size
            e = struct.pack('<QQIB3x', key, off, size, flag); e += struct.pack('<II', zlib.crc32(e), CPK_IMAGIC)
            self._write(fi, e, os.fstat(fi.fileno()).st_size)
    def close(self):
        for fd, fi, _ in self.files.values():
            try: fd.close(); fi.close()
            except OSError: pass
        try: os.close(self.lockfd); os.remove(os.path.join(self.cdn, 'pack.lock'))
        except OSError: pass

def cpk_unpack(cdn):
    """every pack below cdn_cache/android/wzm_*/* back to loose files <xx>/<key>_<size>_<flag>; the packs are deleted"""
    import zlib
    lp = os.path.join(cdn, 'pack.lock')
    w = CpkWriter.open(cdn, cdn)   # takes the lock (the game must not pack meanwhile)
    if w is None: say('[content] the game is running and packing: close it first'); return 1
    n = nb = 0
    try:
        base = os.path.join(cdn, 'android')
        for v in (os.listdir(base) if os.path.isdir(base) else []):
            if not v.startswith('wzm_'): continue
            for sub in os.listdir(os.path.join(base, v)):
                ns = os.path.join(base, v, sub)
                if not os.path.isdir(ns): continue
                for nm in sorted(os.listdir(ns)):
                    if not (len(nm) == 11 and nm.startswith('pack_') and nm.endswith('.idx')): continue
                    dp, ip = os.path.join(ns, nm[:7] + '.dat'), os.path.join(ns, nm)
                    idx = open(ip, 'rb').read(); dlen = os.path.getsize(dp) if os.path.exists(dp) else 0
                    with open(dp, 'rb') as fd:
                        for i in range(0, len(idx) - 31, 32):
                            e = idx[i:i + 32]; key, off, size, flag = struct.unpack_from('<QQIB', e); crc, mg = struct.unpack_from('<II', e, 24)
                            if mg != CPK_IMAGIC or crc != zlib.crc32(e[:24]) or off < 16 or off + size > dlen: continue
                            fd.seek(off - 16); h = fd.read(16); data = fd.read(size)
                            if struct.unpack('<IIQ', h) != (CPK_DMAGIC, size, key) or len(data) != size: continue
                            out = os.path.join(ns, nm[5:7], '%016x_%08x_%d' % (key, size, flag))
                            if not (os.path.exists(out) and os.path.getsize(out) == size): save(out, data)
                            n += 1; nb += size
                    os.remove(ip); os.remove(dp)
        say('[content] unpacked %d streamed files (%.2f GB) into loose files' % (n, nb / 1e9)); return 0
    finally: w.close()

def ini_value(game, sec, key, default):
    """one value of output/WZM/wzm_settings.ini (the launcher and the game write it)"""
    try:
        cur = ''
        for line in open(os.path.join(game, 'wzm_settings.ini'), encoding='utf-8', errors='replace'):
            line = line.split('#')[0].split(';')[0].strip()
            if line.startswith('[') and ']' in line: cur = line[1:line.index(']')].strip()
            elif '=' in line and cur == sec and line.split('=', 1)[0].strip() == key: return line.split('=', 1)[1].strip()
    except OSError: pass
    return default

_tex = {'t': 0.0, 'mode': 'all'}
def texture_mode(game):
    """[texstream] 'all', 'stream' or 'off': Texture download (launcher > Install / Game, in game PC SETTINGS > DETAIL); read again every 2 s"""
    if time.time() - _tex['t'] > 2:
        _tex['t'] = time.time(); _tex['mode'] = {'0': 'off', '2': 'stream'}.get(ini_value(game, 'network', 'texture_dl', '1'), 'all')
    return _tex['mode']
def textures_wanted(game): return texture_mode(game) == 'all'
STREAM_ALL = 20.8e9   # bytes of all streamed files (the exact number is known only once the lists are here)
def gb(n): return '%.1f GB' % (n / 1e9)

def run_pool(items, work, jobs, lo, hi, label):
    """items: [(key, size)]; work(item) -> True/False; progress from lo to hi % by bytes"""
    total = sum(s for _, s in items) or 1; done = [0, 0, 0]; lock = threading.Lock(); last = [0.0]
    def one(it):
        ok = False
        try: ok = work(it)
        except NoConnection: pass   # said once
        except Exception as e: say('[content] %s: %s' % (it[0], e))
        with lock:
            done[0] += it[1]; done[1 if ok else 2] += 1
            if time.time() - last[0] > 2 or done[1] + done[2] == len(items):
                last[0] = time.time()
                progress(lo + (hi - lo) * done[0] / total, '%s: %d of %d (%.0f of %.0f MB)%s' % (label, done[1] + done[2], len(items),
                         done[0] / 1e6, total / 1e6, ', %d failed' % done[2] if done[2] else ''))
    with cf.ThreadPoolExecutor(jobs) as ex: list(ex.map(one, items))
    return done[2]

def sha1_file(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b: break
            h.update(b)
    return h.hexdigest()

# Checked shards (2026-12-07): content_verified.txt in the game folder remembers every shard that matched its checksum
# (name, size, modification time). The next run (Update game content, a second Install) checks only new or changed
# files instead of reading all ~10 GB again. Shards downloaded in this run are checked in memory before they are saved.
VCACHE = 'content_verified.txt'
_vlock = threading.Lock()

def vcache_load(game):
    out = {}
    try:
        for line in open(os.path.join(game, VCACHE), encoding='ascii', errors='replace'):
            p = line.split()
            if len(p) == 3: out[p[0]] = (int(p[1]), int(p[2]))
    except (OSError, ValueError): pass
    return out

def vcache_save(game, vc):
    try:
        tmp = os.path.join(game, VCACHE + '.part')
        with open(tmp, 'w', encoding='ascii') as f:
            for x, (n, m) in vc.items(): f.write('%s %d %d\n' % (x, n, m))
        os.replace(tmp, os.path.join(game, VCACHE))
    except OSError as e: say('[content] %s not saved: %s' % (VCACHE, e))

def vcache_mark(vc, shard_dir, x):
    try:
        st = os.stat(os.path.join(shard_dir, x))
        with _vlock: vc[x] = (st.st_size, st.st_mtime_ns)
    except OSError: pass

def vcache_ok(vc, shard_dir, x):
    e = vc.get(x)
    if not e: return False
    try: st = os.stat(os.path.join(shard_dir, x))
    except OSError: return False
    return e == (st.st_size, st.st_mtime_ns)

def verify_shards(shard_dir, need, ids, get_shard, jobs, lo, hi, vc=None, repair=False):
    """Compare every shard on disk with its checksum, download the broken ones again. Returns the number still broken."""
    present = sorted(x for x in need if os.path.exists(os.path.join(shard_dir, x))); before = 0
    if not present: return 0
    if vc is not None:
        known = [x for x in present if vcache_ok(vc, shard_dir, x)]
        if known:
            before = len(known); ks = set(known); present = [x for x in present if x not in ks]
            say('[content] check: %d shards were checked before and are unchanged, %d to check' % (len(known), len(present)))
        if not present: return 0
    # the index does not say what shard_id is: test the SHA-1 reading on a sample before trusting it
    sample = present[::max(1, len(present) // 24)][:24]
    hits = sum(1 for x in sample if sha1_file(os.path.join(shard_dir, x)) == ids[x])
    if not hits and len(sample) >= 8 and not before:   # some match = it is SHA-1 and the others are damaged (a fifth of them was enough to skip the check)
        say('[content] check skipped: the shard checksums are not SHA-1 (%d of %d samples match)' % (hits, len(sample))); return 0
    bad = []; lock = threading.Lock()
    def check(it):
        x, n = it
        if sha1_file(os.path.join(shard_dir, x)) != ids[x]:
            with lock: bad.append(x)
        elif vc is not None: vcache_mark(vc, shard_dir, x)
        return True
    run_pool([(x, need[x]) for x in present], check, min(jobs, 8), lo, lo + (hi - lo) * 0.8, 'checking content')
    if not bad: say('[content] check: all %d shards are intact' % len(present)); return 0
    # (until 2026-12-25 more than 5 % broken files were left as they are and not counted. The sample above has shown that the checksums
    # are read right, so these files are really broken: they are downloaded again too, and what stays broken is counted.)
    if len(bad) * 20 > len(present): say('[content] check: %d of %d shards do not match their checksum, a lot of damage (disk full or failing?)' % (len(bad), len(present)))
    say('[content] check: %d broken shard(s), downloading again: %s%s' % (len(bad), ', '.join(sorted(bad)[:8]), ' ...' if len(bad) > 8 else ''))
    left = []
    def fix(it):
        x, n = it
        get_shard(it)
        if sha1_file(os.path.join(shard_dir, x)) != ids[x]:
            with lock: left.append(x)
            return False
        if vc is not None: vcache_mark(vc, shard_dir, x)
        return True
    run_pool([(x, need[x]) for x in bad], fix, jobs, lo + (hi - lo) * 0.8, hi, 'repairing content')
    say('[content] check: %d shard(s) repaired%s' % (len(bad) - len(left), ', %d still broken' % len(left) if left else ''))
    return len(left)

def seed_ok(path, f):   # the manifest and hwc_override.ff never change for this version: size + MD5 (the CDN's ETag)
    try: b = open(f, 'rb').read()
    except OSError: return False
    if path.endswith('.config'): return b[:1] == b'{' and b.rstrip()[-1:] == b'}'
    return hashlib.md5(b).hexdigest() == SEED_MD5[path]
# [idxlend] (2026-12-27, DEV ERROR 6036) the index in the game's folder means "the install is finished": the game deletes it
# at the first start and puts it back at the end of its install. A copy of ours in between (Install, Update or Download
# content after a first start that was cut short) makes the game trust its half-filled table: code_reloadable.ff counts as
# not installed, and every start stops there. So the index is only lent for reading it, and taken back afterwards.
def lent_note(game): return os.path.join(game, 'content_index_lent.txt')

def lend_index(game, man, idx):
    """-> False = no index. One that is already there stays; if it is damaged it gets the good copy, as before."""
    if seed_ok(MANIFEST, idx): return True
    if not seed_ok(MANIFEST, man): return os.path.exists(idx)
    if not os.path.exists(idx):
        tmp = idx + '.lent'; os.makedirs(os.path.dirname(idx), exist_ok=True); shutil.copyfile(man, tmp)
        with open(lent_note(game), 'w') as fh: fh.write('%d\n' % os.stat(tmp).st_mtime_ns)   # first the note: a copy without one would stay for ever
        os.replace(tmp, idx)   # keeps the time
    else: shutil.copyfile(man, idx)
    return True

def take_index_back(game, idx):
    """also after a run that was stopped in the middle; an index the game itself wrote since then has another time and stays"""
    try: os.remove(idx + '.lent')
    except OSError: pass
    try:
        with open(lent_note(game)) as fh: t = int(fh.read().split()[0])
    except OSError: return
    except (ValueError, IndexError): t = 0   # stopped while writing the note: the copy was not in its place yet
    try:
        if t and abs(os.stat(idx).st_mtime_ns - t) < 2500000000: os.remove(idx)   # 2.5 s: exFAT rounds the time
    except FileNotFoundError: pass
    except OSError as e: say('[content] the index could not be taken back: %s' % e); return   # the note stays: next run
    os.remove(lent_note(game))

def manifest_path(game): return os.path.join(game, 'cdn_cache', CDNI, *MANIFEST.lstrip('/').split('/'))

def decode_index(game, files_dir):
    out = os.path.join(game, 'abb52c86.decoded'); idx = os.path.join(files_dir, INDEX); man = manifest_path(game)
    take_index_back(game, idx)
    src = man if seed_ok(MANIFEST, man) else idx
    if os.path.exists(out) and os.path.exists(src) and os.path.getmtime(out) >= os.path.getmtime(src): return out
    try: return _decode_index(game, out, idx) if lend_index(game, man, idx) else None
    finally: take_index_back(game, idx)

def _decode_index(game, out, idx):
    exe = os.path.join(game, 'wzm.exe' if os.name == 'nt' else 'wzm')   # Linux build: wzm
    if not os.path.exists(exe): say('[content] %s not found: build the game first' % os.path.basename(exe)); return None
    env = dict(os.environ, WZM_DUMP_INDEX='exit', WZM_OFFLINE='1', WZM_NO_BOX='1', WZM_RUN_SECONDS='300', WZM_ZONE_SURVIVE='1', WZM_NET_BLOCK='codefusion',
               WZM_APP_TASKS='1', WZM_NO_EXIT='1', WZM_UNKNOWN_CALL='skip', WZM_CONSOLE='0')
    progress(3, 'reading the content index (the game starts briefly)')
    with open(os.path.join(game, 'content_index_log.txt'), 'wb') as log:
        p = subprocess.Popen([exe, 'libgame.so'], cwd=game, env=env, stdout=log, stderr=log,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        t0 = time.time()
        while p.poll() is None and time.time() - t0 < 300:
            if os.path.exists(out) and os.path.getmtime(out) >= t0 - 1 and time.time() - os.path.getmtime(out) > 5: break
            time.sleep(1)
        if p.poll() is None: p.kill(); p.wait()   # it has the index open
    return out if os.path.exists(out) and os.path.getmtime(out) >= t0 - 3 else None

def listing(top):
    """{relative path with '/': size} of every file below top (one directory walk; on Windows scandir has the sizes)"""
    out = {}
    for r, ds, fs in os.walk(top):
        rel = os.path.relpath(r, top).replace(os.sep, '/')
        with os.scandir(r) as it:
            for e in it:
                if e.is_file(): out[(e.name if rel == '.' else rel + '/' + e.name)] = e.stat().st_size
    return out

def content_state(game, text):   # for the launcher; a full disk must not end the run here
    try:
        with open(os.path.join(game, 'content_state.txt'), 'w') as fh: fh.write(text)
    except OSError as e: say('[content] content_state.txt not written: %s' % e)

def xpak_entries(data):
    out, i = [], 0x8000
    while i + 20 <= len(data):
        k, s1, z, s2 = struct.unpack_from('<QIII', data, i)
        if k in (0, PAD) or z: break
        out.append((k, s1)); i += 20
    return out

def plan_aggregates(d, todo):
    """Aggregates (2026-12-07): the index lists 332 aggregates, each its shards joined in order (checked byte for byte
    against single shards), ~130 MB each - the same files the game itself downloads. Pick, greedily, the aggregates of
    which at least 60 % (and 8 MB) is still missing; the rest of the missing shards are fetched one by one as before.
    Returns ([(name, [(xhash, size), ...], wanted bytes)], {xhash: size} left for single downloads)."""
    SH = d['shards']; left = dict(todo); plan = []; aggs = []
    for a in d.get('aggregates') or []:
        items = [(SH[i]['shard_xhash'], SH[i]['shard_size']) for i in a.get('shards', [])]
        total = sum(n for _, n in items)
        if total: aggs.append((a['aggregate_name'], items, total))
    while aggs:
        best = None
        for k, (name, items, total) in enumerate(aggs):
            want = sum(n for x, n in dict(items).items() if x in left)
            if want >= 8e6 and want >= 0.6 * total and (best is None or want > best[0]): best = (want, k)
        if best is None: break
        name, items, total = aggs.pop(best[1])
        plan.append((name, items, best[0]))
        for x, _ in items: left.pop(x, None)
    return plan, left

# [repair] (2026-12-11, ticket #0049) the game's own content tables: which files it has and where their shards are. After
# crashes during the first starts they can lose entries: a zone that is on disk is then "not found" (DEV ERROR 6036
# [/code_reloadable.ff], game closes before the menu) and the game does not repair it, since it thinks it is complete.
# Moved aside (never deleted) into files/old_tables_<time>/, the game's installer runs again at the next start and
# rebuilds them (the shards already on disk are kept; it fetches what it misses from its CDN).
CONTENT_TABLES = ['307159b538a300e6dhf24aa86d390d8gf1d81075', 'shard_cache/d73d6e22ebd735e1fe674740ff4ce01211b26h85',
                  'shard_cache/015c5b1b7378a16dc36cg3ed51afe938ee8f7507']

# [autorepair] Why this gets past the error (libgame 0x157a6c0): with one of the two shard_cache tables missing the game does not load the
# downloaded index (0x157b754) and starts from the one inside the .apks, whose code_reloadable.ff is in the .apks too; its installer runs later.
REPAIR_DONE = 'content_repair.txt'   # in the game folder: written when the tables are out of the way (the launchers read it; a repair that was stopped leaves none)

def repair_tables(files_dir, game=None):
    """Moves the tables aside; True when none is left. The .bak goes first: a repair cut off in between leaves the table itself in place."""
    base = dst = os.path.join(files_dir, 'old_tables_' + time.strftime('%Y%m%d-%H%M%S')); moved = left = n = 0
    while os.path.exists(dst): n += 1; dst = '%s-%d' % (base, n)   # never into an older backup
    for rel in CONTENT_TABLES:
        for suf in ('.bak', ''):
            src = os.path.join(files_dir, *(rel + suf).split('/'))
            if not os.path.isfile(src): continue
            os.makedirs(dst, exist_ok=True)
            try: shutil.move(src, os.path.join(dst, os.path.basename(src))); moved += 1
            except OSError as e: left += 1; say('[content] repair: could not move %s: %s' % (rel + suf, e))
    if moved: say('[content] repair: %d content table file(s) moved to %s; the game rebuilds them at its next start (online, can take a while and download a few GB)' % (moved, dst))
    elif not left: say('[content] repair: no content tables found (nothing to move)')
    if game and not left:
        with open(os.path.join(game, REPAIR_DONE), 'w') as f: f.write('reset %s files=%d\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), moved))
    return not left

LANG_ALIAS = {'ger': 'deu', 'fre': 'fra', 'deu': 'ger', 'fra': 'fre'}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', required=True, help='the game folder (output/WZM)')
    ap.add_argument('--langs', default='eng', help='languages besides the language-neutral files, comma separated (eng, deu, fra, ...)')
    ap.add_argument('--jobs', type=int, default=None, help='parallel downloads (default: launcher > Game > Download connections, [network] download_jobs, else 48)')
    ap.add_argument('--no-aggregates', action='store_true', help='fetch every shard on its own (no aggregates)')
    ap.add_argument('--no-verify', action='store_true', help='do not check the shards on disk against their checksums')
    ap.add_argument('--no-streams', action='store_true', help='skip step 4 (streamed texture and model detail)')
    ap.add_argument('--unpack', action='store_true', help='[cpak] only turn the streamed-file packs back into loose files (for an older build) and stop')
    ap.add_argument('--repair', action='store_true', help='also move the game\'s own content tables aside, so its installer rebuilds them on the next start (DEV ERROR 6036)')
    a = ap.parse_args()
    if a.unpack: return cpk_unpack(os.path.join(os.path.abspath(a.game), 'cdn_cache'))
    if a.repair:   # [repair] after the download and check, whatever their outcome
        game = os.path.abspath(a.game)
        try: os.remove(os.path.join(game, REPAIR_DONE))
        except OSError: pass
        try: return _main(a)
        finally:
            if _net['gone'] or _net['full']:   # the game could not rebuild its tables: without them it would not start at all. No REPAIR_DONE: the launchers say so
                say('[content] repair: the game\'s content list was not reset, because %s. Press Repair again when that is solved' %
                    ('there is no internet connection' if _net['gone'] else 'the disk is full'))
            else: repair_tables(os.path.join(game, PKG_FILES), game)
    return _main(a)

def _main(a):
    game = os.path.abspath(a.game); files_dir = os.path.join(game, PKG_FILES); cdn = os.path.join(game, 'cdn_cache')
    shard_dir = os.path.join(files_dir, 'shard_cache', 'xxh64'); os.makedirs(shard_dir, exist_ok=True)
    langs = set(l.strip() for l in a.langs.split(',') if l.strip())
    if a.jobs is None:
        try: a.jobs = int(ini_value(game, 'network', 'download_jobs', '48'))
        except ValueError: a.jobs = 48
    a.jobs = max(4, min(96, a.jobs))
    say('[content] game folder %s, languages: neutral + %s' % (game, ', '.join(sorted(langs)) or 'none'))

    # 1. content installer files
    progress(0, 'content installer files')
    for path in SEED:
        dst = os.path.join(cdn, CDNI, *path.lstrip('/').split('/'))
        if not seed_ok(path, dst):   # missing, or damaged (a damaged manifest = "Connecting to the update server" for ever)
            try: save(dst, fetch('https://' + CDNI + path)); say('[content] saved %s' % path)
            except Exception as e: say('[content] %s: %s' % (path, e))
    man = manifest_path(game); idx = os.path.join(files_dir, INDEX)
    if os.path.exists(idx) and not seed_ok(MANIFEST, idx) and seed_ok(MANIFEST, man): shutil.copyfile(man, idx)   # damaged: the good copy
    if not os.path.exists(idx) and not seed_ok(MANIFEST, man):
        say('[content] the content index could not be downloaded (no internet, or the CDN is gone)'); return 2

    # 2. decode it with the game
    dec = decode_index(game, files_dir)
    if not dec: say('[content] the content index could not be decoded (see content_index_log.txt)'); return 2
    def load_dec():   # closed before a damaged one is removed: Windows cannot remove a file that is still open
        with open(dec, encoding='utf-8') as f: return json.load(f)
    try: d = load_dec()
    except ValueError:   # written in part (full disk, power cut): it looked finished, and every later run ended here
        say('[content] the decoded index is damaged: reading it again'); os.remove(dec); dec = decode_index(game, files_dir)
        if not dec: say('[content] the content index could not be decoded (see content_index_log.txt)'); return 2
        d = load_dec()
    SH = d['shards']
    has = {f.get('file_lang') for s in d['scenarios'] for f in s['files']} - {None}
    for x in sorted(langs - has):   # the Linux launcher wrote eng,ger and eng,fre, the game's names are deu and fra: nothing was downloaded for them
        y = LANG_ALIAS.get(x)
        if y in has: langs.discard(x); langs.add(y)
        elif has: say('[content] no files for the language "%s"; the game has: %s' % (x, ', '.join(sorted(has))))
    files = {}
    for s in d['scenarios']:
        for f in s['files']:
            lang = f.get('file_lang')
            if lang is None or lang in langs: files[f['file_name']] = f
    need = {}; ids = {}
    for f in files.values():
        for i in f['shards']: need[SH[i]['shard_xhash']] = SH[i]['shard_size']; ids[SH[i]['shard_xhash']] = SH[i].get('shard_id', '')
    # [cdnagg] the game's first start asks for these too (they lie between two parts of a package that it needs). Not in
    # shard_cache: the game's installer clears files it does not know out of there before it asks for them.
    for s in SH:
        x, n = s['shard_xhash'], s['shard_size']; dst = os.path.join(cdn, 'parts', x)
        if x not in FIRST_START or (os.path.exists(dst) and os.path.getsize(dst) == n): continue
        try: save(dst, fetch('https://%s/wzm/shard_cdn/android/%s/%s.shard' % (CDNI, x[:2], x), n)); say('[content] saved parts/%s' % x)
        except Exception as e: say('[content] parts/%s: %s' % (x, e))
    have = listing(shard_dir)
    def have_shard(x, n): return have.get(x) == n
    todo = [(x, n) for x, n in need.items() if not have_shard(x, n)]
    say('[content] %d files in %d scenarios: %d shards (%.2f GB), %d to download (%.2f GB)' % (len(files), len(d['scenarios']), len(need),
        sum(need.values()) / 1e9, len(todo), sum(n for _, n in todo) / 1e9))
    free = shutil.disk_usage(game).free
    base = sum(n for _, n in todo) + 2e9   # + room for the game's own files
    if todo and base > free:
        say('[content] not enough disk space: %s needed, %s free' % (gb(base), gb(free)))
        _net['full'] = True; content_state(game, 'incomplete %s shards=%d maps=no_space\n' % (time.strftime('%Y-%m-%d %H:%M'), len(need)))
        progress(100, 'not enough disk space for the maps (%s needed, %s free)' % (gb(base), gb(free))); return 3
    if not a.no_streams and textures_wanted(game):   # [texstream] say it now, not after hours: the maps are downloaded all the same
        nd = os.path.join(cdn, *STREAM_DIR.split('/')); here = 0
        if base + STREAM_ALL > free: here = sum(e[2] for e in cpk_index(nd)) + sum(n for p, n in listing(nd).items() if '/' in p)   # packs + loose files
        if base + max(0, STREAM_ALL - here) > free:
            say('[content] There is not enough disk space for all textures: %s needed, %s free. The maps are downloaded now. For the textures make room, '
                'or set Texture download to "Stream while playing".' % (gb(base + max(0, STREAM_ALL - here)), gb(free)))

    if os.name == 'nt' and todo:
        say('[content] Tip: Windows Defender checks every new file. The launcher\'s \u2026 menu > "Faster loading (Defender '
            'exclusion)" excludes the game folder, which makes this download of many small files (and the game\'s loading) faster.')
    say('[content] %d parallel downloads' % a.jobs)
    vc = {} if a.repair else vcache_load(game)   # Repair reads every file again: damage does not always change size and time

    # 3. shards: big aggregates first where most of one is missing, then the rest one by one (kept-alive connections)
    def keep_shard(x, n, data):
        save(os.path.join(shard_dir, x), data); have[x] = n
        if hashlib.sha1(data).hexdigest() == ids.get(x): vcache_mark(vc, shard_dir, x)   # checked already
    def get_shard(it):
        x, n = it
        keep_shard(x, n, fetch('https://%s/wzm/shard_cdn/android/%s/%s.shard' % (CDNI, x[:2], x), n)); return True
    plan, single = ([], dict(todo)) if a.no_aggregates or not todo else plan_aggregates(d, todo)
    bad = 0; lo3 = 5
    if plan:
        agg_items = {name: items for name, items, _ in plan}; todo_set = dict(todo); retry = []; rlock = threading.Lock()
        pk = {'got': 0, 't': 0.0, 'all': sum(sum(n for _, n in it) for _, it, _ in plan)}   # live progress inside the ~130 MB packs
        def pack_progress(n):
            with rlock:
                pk['got'] += n
                if time.time() - pk['t'] > 2:
                    pk['t'] = time.time()
                    progress(5 + 50 * pk['got'] / pk['all'], 'content packs: %.0f of %.0f MB' % (pk['got'] / 1e6, pk['all'] / 1e6))
        say('[content] %d aggregates (%.2f GB) instead of %d single shards, %d shards one by one' % (len(plan),
            sum(sum(n for _, n in it) for _, it, _ in plan) / 1e9, len(todo) - len(single), len(single)))
        def get_aggregate(it):
            name = it[0]; items = agg_items[name]
            def sink(r):
                for x, n in items:
                    buf = bytearray()
                    while len(buf) < n:
                        b = r.read(min(n - len(buf), 1 << 20))
                        if not b: return False
                        buf += b
                    pack_progress(n)
                    if x in todo_set and not have_shard(x, n): keep_shard(x, n, bytes(buf))
                return True
            try: fetch_stream('https://%s/wzm/shard_cdn/android/_aggregate/%s.%s' % (CDNI, name, AGG_SUFFIX), sink)
            except NoConnection: pass
            except Exception as e: say('[content] aggregate %s: %s (its shards one by one)' % (name, e))
            miss = [(x, n) for x, n in items if x in todo_set and not have_shard(x, n)]
            with rlock: retry.extend(miss)
            return not miss
        run_pool([(name, want) for name, _, want in plan], get_aggregate, max(2, min(8, a.jobs // 4)), 5, 55, 'content packs')
        for x, n in retry: single[x] = n
        lo3 = 55
    single = [(x, n) for x, n in single.items() if not have_shard(x, n)]
    bad = run_pool(single, get_shard, a.jobs, lo3, 68, 'shards') if single else 0
    if not a.no_verify:
        try: bad += verify_shards(shard_dir, need, ids, get_shard, a.jobs, 68, 75, vc, a.repair)
        except Exception as e: say('[content] check failed: %s' % e)
    vcache_save(game, vc)
    if _net['full']:
        content_state(game, 'incomplete %s shards=%d maps=no_space\n' % (time.strftime('%Y-%m-%d %H:%M'), len(need)))
        progress(100, 'the disk is full: %d map files are missing' % bad); return 3

    # 4. streamed texture / model detail listed by the *_cdn.xpak files
    def without_streams():   # [texstream] streams=streamed / skipped: the launcher tells the three cases apart
        stream = not a.no_streams and texture_mode(game) == 'stream'
        again = not a.no_streams and textures_wanted(game)   # changed to off / stream and back during the download: files are missing
        complete = not bad and not again
        say('[content] textures and models are fetched while you play, each one once (Texture download: stream while playing)' if stream else
            '[content] streamed textures and models skipped (Texture download is off): the game shows them at lower detail')
        content_state(game, '%s %s shards=%d streams=%s failed_shards=%d\n' % ('complete' if complete else 'incomplete', time.strftime('%Y-%m-%d %H:%M'),
                     len(need), 'streamed' if stream else 'skipped', bad))
        progress(100, ('content complete (textures and models %s)' % ('stream while you play' if stream else 'skipped')) if complete else
                 'content incomplete: %s (run it again later)' % ('%d shards failed' % bad if bad else 'textures are missing'))
        return 0 if complete else 3
    if a.no_streams or not textures_wanted(game): return without_streams()
    progress(75, 'listing streamed textures and models')
    chunks = {}; unread = 0
    for name, f in sorted(files.items()):
        if not name.endswith('_cdn.xpak'): continue
        parts = [SH[i] for i in f['shards']]
        if not all(have_shard(p['shard_xhash'], p['shard_size']) for p in parts): unread += 1; continue
        data = b''.join(open(os.path.join(shard_dir, p['shard_xhash']), 'rb').read() for p in parts)
        for k, s1 in xpak_entries(data): chunks[(k, s1)] = 1
    def chunk_path(k, s1): return '%s/%02x/%016x_%08x_%d' % (STREAM_DIR, k & 0xff, k, s1 >> 1, s1 & 1)
    ns_dir = os.path.join(cdn, *STREAM_DIR.split('/'))
    cached = listing(ns_dir)
    packed = cpk_index(ns_dir, a.repair)   # [cpak]
    ctodo = [((k, s1), s1 >> 1) for k, s1 in chunks if cached.get(chunk_path(k, s1)[len(STREAM_DIR) + 1:]) != s1 >> 1
             and (k & 0xff, k, s1 >> 1, s1 & 1) not in packed]
    say('[content] %d streamed files already in packs, %d loose' % (len(packed), sum(1 for x in cached if '/' in x)))
    say('[content] streamed files: %d listed (%.2f GB), %d to download (%.2f GB)%s' % (len(chunks), sum(s >> 1 for _, s in chunks) / 1e9,
        len(ctodo), sum(n for _, n in ctodo) / 1e9, '; %d lists not readable yet' % unread if unread else ''))
    room = sum(n for _, n in ctodo) + 1e9; free = shutil.disk_usage(game).free
    if ctodo and room > free:   # [texstream] a full disk in the middle would also hurt the game's own files
        say('[content] not enough disk space for all textures: %s needed, %s free. Make room and continue, or set Texture download to '
            '"Stream while playing".' % (gb(room), gb(free)))
        content_state(game, 'incomplete %s shards=%d streams=no_space failed_shards=%d\n' % (time.strftime('%Y-%m-%d %H:%M'), len(need), bad))
        progress(100, 'not enough disk space for all textures (%s needed)' % gb(room)); return 3
    skipped = [0]
    pw = CpkWriter.open(cdn, ns_dir) if ctodo else None
    if ctodo and pw is None: say('[content] the game is packing its streamed files right now: new ones are saved as loose files (packed at the next game start)')
    def get_chunk(it):
        (k, s1), n = it; rel = chunk_path(k, s1)
        if not textures_wanted(game): skipped[0] += 1; return True   # turned off in the launcher during the download
        data = fetch('https://%s/%s' % (ASSETS, rel), n)
        if pw:
            try: pw.put(k, s1 >> 1, s1 & 1, data)
            except OSError as e: disk_full(e); raise
        else: save(os.path.join(cdn, *rel.split('/')), data)
        return True
    try: cbad = run_pool(ctodo, get_chunk, a.jobs, 76, 100, 'textures and models') if ctodo else 0
    finally:
        if pw: pw.close()

    if _net['full']:
        content_state(game, 'incomplete %s shards=%d streams=no_space failed_shards=%d\n' % (time.strftime('%Y-%m-%d %H:%M'), len(need), bad))
        progress(100, 'the disk is full: %d textures and models are missing' % cbad); return 3
    if skipped[0]:
        say('[content] Texture download was changed during the download: %d streamed files left out' % skipped[0])
        _tex['t'] = 0.0; return without_streams()
    complete = not bad and not cbad and not unread
    content_state(game, '%s %s shards=%d streams=%d failed_shards=%d failed_streams=%d\n' % ('complete' if complete else 'incomplete',
                 time.strftime('%Y-%m-%d %H:%M'), len(need), len(chunks), bad, cbad))
    progress(100, 'content complete' if complete else 'content incomplete: %d shards and %d streamed files failed (run it again later)' % (bad, cbad))
    return 0 if complete else 3

if __name__ == '__main__':
    sys.exit(main())
