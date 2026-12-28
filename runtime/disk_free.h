/* disk_free.h - [diskfree] (2026-12-27) statfs / statvfs tell the game the real free space of the drive with its data.
 *
 * Until now the shims always said 64 GB free (4 KB blocks, 1 << 24 of them). libgame.so asks in three places:
 *  - the content installer (CDNI, the game's own download at the first start and for new language or map packs):
 *    statfs on the app's files folder, f_bsize * f_bavail; if that is smaller than what the running download still
 *    needs, it stops with CDN_INSTALL_INSUFFICIENT_DISKSPACE and the "CDNICheckDiskSpaceFailed" dialog (0 counts as
 *    "unknown" and is let through);
 *  - the stream prefetch (checkStreamPrefetchDiskSpace, StreamPrefetchDiskFreeSize): statvfs, f_bsize * f_bavail,
 *    a dialog when that is not larger than what is still to be prefetched;
 *  - the xpak image cache: statvfs on its folder, min(free, 75 MB dvar) as the room it keeps.
 * With 64 GB always, a drive that is really full lets the installer write until a write fails, and the game cannot
 * warn. Large drives keep today's numbers: the value is never more than 64 GB, so nothing can overflow and nothing that
 * worked with 64 GB changes. A failed query gives today's 64 GB.
 *
 * Plain C, so that it can be tested without the game (tools/test_disk_free.c); the drive query can be replaced there. */
#ifndef DISK_FREE_H
#define DISK_FREE_H
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <sys/statvfs.h>
#endif

#define DF_BLOCK      4096ull
#define DF_CAP_BYTES  (DF_BLOCK << 24)          /* 64 GB: what the game always got before */
#define DF_LOW_BYTES  (2ull << 30)              /* below this: one log line (and one more when it is above again) */
#define DF_CACHE_MS   3000                      /* the xpak cache asks often: one drive query every 3 s at most */

/* The drive behind dir: bytes this user may still write, and the drive's size. 0 = ok. */
static int df_query_real(const char *dir, uint64_t *avail, uint64_t *total) {
#ifdef _WIN32
    /* dir comes from getenv / a relative "fs": narrow text in the ANSI code page, as everywhere in shims_io.c.
     * The full path is made in UTF-16, so a game folder with letters outside that code page (the current folder)
     * still works. */
    wchar_t w[1024], full[2048]; ULARGE_INTEGER fr, tot;
    if (!MultiByteToWideChar(CP_ACP, 0, dir, -1, w, 1024)) return -1;
    DWORD n = GetFullPathNameW(w, 2048, full, NULL); if (!n || n >= 2048) return -1;
    if (!GetDiskFreeSpaceExW(full, &fr, &tot, NULL)) return -1;   /* fr: free for this user (quotas included) */
    *avail = fr.QuadPart; *total = tot.QuadPart; return 0;
#else
    struct statvfs s; if (statvfs(dir, &s) != 0) return -1;
    uint64_t u = s.f_frsize ? s.f_frsize : s.f_bsize;
    *avail = (uint64_t)s.f_bavail * u; *total = (uint64_t)s.f_blocks * u; return 0;   /* f_bavail: what a normal user may use */
#endif
}
#ifndef DF_QUERY
#define DF_QUERY df_query_real
#endif

/* What the game is told, in 4 KB blocks: never more than 64 GB, total never below free. */
typedef struct { uint64_t avail, total; int ok; } df_blocks_t;
static df_blocks_t df_blocks(uint64_t avail_b, uint64_t total_b, int ok) {
    df_blocks_t r;
    if (!ok) { r.avail = r.total = DF_CAP_BYTES / DF_BLOCK; r.ok = 0; return r; }   /* today's numbers */
    if (avail_b > DF_CAP_BYTES) avail_b = DF_CAP_BYTES;
    if (total_b > DF_CAP_BYTES) total_b = DF_CAP_BYTES;
    r.avail = avail_b / DF_BLOCK; r.total = total_b / DF_BLOCK; if (r.total < r.avail) r.total = r.avail; r.ok = 1; return r;
}

/* ARM64 bionic struct statfs (120 bytes): f_type, f_bsize, f_blocks, f_bfree, f_bavail, f_files, f_ffree, f_fsid,
 * f_namelen, f_frsize, f_flags, f_spare[4]. Free and available are the same: nothing is kept for root here. */
static void df_fill_statfs(uint8_t *b, df_blocks_t k) {
    uint64_t v[15] = {0}; v[0] = 0xEF53; v[1] = DF_BLOCK; v[2] = k.total; v[3] = k.avail; v[4] = k.avail;
    v[8] = 255; v[9] = DF_BLOCK; memcpy(b, v, 120);
}
/* ARM64 bionic struct statvfs (112 bytes): f_bsize, f_frsize, f_blocks, f_bfree, f_bavail, f_files, f_ffree, f_favail,
 * f_fsid, f_flag, f_namemax, __f_reserved[6] (uint32). */
static void df_fill_statvfs(uint8_t *b, df_blocks_t k) {
    uint64_t v[14] = {0}; v[0] = DF_BLOCK; v[1] = DF_BLOCK; v[2] = k.total; v[3] = k.avail; v[4] = k.avail;
    v[10] = 255; memcpy(b, v, 112);
}

/* The cached answer for dir. now_ms: a steady clock. The caller holds a lock (or is single-threaded, in the test). */
typedef struct { uint64_t at_ms, avail_b, total_b; int have, ok, logged, low; } df_state_t;
static df_blocks_t df_get(df_state_t *st, const char *dir, uint64_t now_ms) {
    if (!st->have || now_ms - st->at_ms >= DF_CACHE_MS) {
        uint64_t a = 0, t = 0; st->ok = DF_QUERY(dir, &a, &t) == 0; st->avail_b = a; st->total_b = t; st->at_ms = now_ms; st->have = 1;
        df_blocks_t k = df_blocks(a, t, st->ok);
        if (!st->logged) {
            st->logged = 1;
            if (st->ok) fprintf(stderr, "[diskfree] game data folder \"%s\": %llu MB free for this user of %llu MB; the game is told %llu MB\n", dir,
                                (unsigned long long)(a >> 20), (unsigned long long)(t >> 20), (unsigned long long)(k.avail * DF_BLOCK >> 20));
            else fprintf(stderr, "[diskfree] game data folder \"%s\": the drive cannot be asked, the game is told 65536 MB as before\n", dir);
        }
        int low = st->ok && a < DF_LOW_BYTES;
        if (low != st->low) {
            st->low = low;
            if (low) fprintf(stderr, "[diskfree] only %llu MB free on the drive with the game data: downloads the game makes may stop with a space message\n",
                             (unsigned long long)(a >> 20));
            else fprintf(stderr, "[diskfree] %llu MB free again on the drive with the game data\n", (unsigned long long)(a >> 20));
        }
    }
    return df_blocks(st->avail_b, st->total_b, st->ok);
}
#endif
