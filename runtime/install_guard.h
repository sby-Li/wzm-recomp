/* install_guard.h - [instguard] (2026-12-25) an interrupted first install must not lock the player out.
 *
 * While the game's installer registers the content (state 0x12) its table is saved every few seconds. When the process
 * ends in the middle (window closed, crash, power cut), a half-filled table stays on the disk. At the next start the game
 * trusts it: a start file whose shards are not in the table counts as not installed (DEV ERROR 6036
 * [/code_reloadable.ff]), and the installer that would go on runs only after that file. Every later start ends there.
 *
 * So a note lies next to the tables while the installer works. It goes away when the installer leaves that state, after a
 * save that is really on the disk. A start that finds the note moves the tables aside (never deletes them), as the launcher's
 * Repair does: the installer begins again from the APK's own list, and the content files on the disk are used again.
 * When the installer gives up (state 0x1d) in a first install, the table is half-filled too and the note stays. In a later
 * start it goes away: that start got as far as the installer, so its table has what a start needs.
 *
 * Plain C on a host folder, so that it can be tested without the game (tools/test_install_guard.c). */
#ifndef INSTALL_GUARD_H
#define INSTALL_GUARD_H
#include <stdio.h>
#include <string.h>
#include <sys/types.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <windows.h>
#include <direct.h>
#include <io.h>
#else
#include <fcntl.h>
#include <unistd.h>
#endif
#define IG_NOTE "install_running.txt"
/* the same list as CONTENT_TABLES in tools/content_setup.py */
static const char *const ig_tables[3] = { "307159b538a300e6dhf24aa86d390d8gf1d81075",
    "shard_cache/d73d6e22ebd735e1fe674740ff4ce01211b26h85", "shard_cache/015c5b1b7378a16dc36cg3ed51afe938ee8f7507" };

static int ig_exists(const char *p) { struct stat st; return stat(p, &st) == 0; }
static int ig_move(const char *a, const char *b) {
#ifdef _WIN32
    return MoveFileExA(a, b, MOVEFILE_WRITE_THROUGH) ? 0 : -1;
#else
    return rename(a, b);
#endif
}
/* what was written to this file (and, on Linux, its name in the folder) is on the disk when this returns; 0 = yes */
static int ig_sync(const char *path) {
#ifdef _WIN32
    HANDLE h = CreateFileA(path, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) return -1;
    int r = FlushFileBuffers(h) ? 0 : -1; CloseHandle(h); return r;
#else
    int fd = open(path, O_RDONLY | O_CLOEXEC); if (fd < 0) return -1;
    int r = fsync(fd); close(fd); return r;
#endif
}
static void ig_sync_dir(const char *path) {   /* the folder a file lies in */
#ifdef _WIN32
    (void)path;
#else
    char d[2100]; snprintf(d, sizeof d, "%s", path); char *s = strrchr(d, '/'); if (!s) return; *s = 0; ig_sync(d);
#endif
}
/* is this path (host or guest, '/' or '\') one of the tables, its .bak copy included? */
static int ig_is_table(const char *path) {
    for (int i = 0; i < 3; i++) {
        const char *n = strrchr(ig_tables[i], '/'); n = n ? n + 1 : ig_tables[i];
        const char *b = path; for (const char *p = path; *p; p++) if (*p == '/' || *p == '\\') b = p + 1;
        size_t l = strlen(n); if (!strncmp(b, n, l) && (!b[l] || !strcmp(b + l, ".bak"))) return 1;
    }
    return 0;
}
static int ig_has_note(const char *files) { char p[2100]; snprintf(p, sizeof p, "%s/" IG_NOTE, files); return ig_exists(p); }
static int ig_write(const char *files) {
    char p[2100]; snprintf(p, sizeof p, "%s/" IG_NOTE, files);
    FILE *f = fopen(p, "wb"); if (!f) return -1;
    fprintf(f, "The game was installing its content when this file was written. If it is still here at the next start, the game's\n"
               "content list is set up again (runtime/install_guard.h).\n");
    if (fclose(f)) return -1;
    ig_sync(p); ig_sync_dir(p); return 0;
}
static int ig_clear(const char *files) { char p[2100]; snprintf(p, sizeof p, "%s/" IG_NOTE, files); int r = remove(p); ig_sync_dir(p); return r; }

/* At the start, before the game opens its tables: -1 = no note, else the number of files moved to old_tables_<stamp>.
 * *fresh = this start has no table yet (a first install, or one that starts again). The note stays: if this start ends
 * before the installer runs, the next one still knows. */
static int ig_boot(const char *files, const char *stamp, int *fresh) {
    int moved = 0, left = 0, note = ig_has_note(files);
    if (!note) { *fresh = 1; for (int i = 0; i < 3; i++) { char a[2200]; snprintf(a, sizeof a, "%s/%s", files, ig_tables[i]); if (ig_exists(a)) *fresh = 0; } return -1; }
    char dir[2100]; snprintf(dir, sizeof dir, "%s/old_tables_%s", files, stamp);
    for (int i = 0; i < 3; i++) for (int k = 0; k < 2; k++) {
        char a[2200], b[2400]; const char *nm = strrchr(ig_tables[i], '/'); nm = nm ? nm + 1 : ig_tables[i];
        snprintf(a, sizeof a, "%s/%s%s", files, ig_tables[i], k ? ".bak" : ""); if (!ig_exists(a)) continue;
        if (!moved) {
#ifdef _WIN32
            _mkdir(dir);
#else
            mkdir(dir, 0755);
#endif
        }
        snprintf(b, sizeof b, "%s/%s%s", dir, nm, k ? ".bak" : "");
        if (ig_move(a, b) == 0) moved++;
        else { left++; fprintf(stderr, "[instguard] could not move %s\n", a); }
    }
    *fresh = !left; return moved;
}
#endif
