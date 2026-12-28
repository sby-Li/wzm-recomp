/* test_table_repair.c - [autorepair] DEV ERROR 6036 at every start: the launcher must repair by itself, once, and never loop.
 * No window, no network, no game; the content setup is a stand-in. Built and run by test_table_repair.py. */
#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <commdlg.h>
static int asked; static wchar_t last_q[1200];
static int fake_box(HWND h, LPCWSTR t, LPCWSTR c, UINT f) { (void)h; (void)c; asked++; wcsncpy(last_q, t, 1199); return (f & 0xf) == MB_OK ? IDOK : IDOK; }
#define MessageBoxW fake_box
#define wWinMain launcher_wWinMain
#include "wzm_launcher.c"
#undef wWinMain
static int fails; static void ok(int c, const char *m) { printf("%s %s\n", c ? "ok  " : "FAIL", m); fflush(stdout); fails += !c; }
static void put_file(const wchar_t *n, const char *t, int pad, int pad_first) {
    wchar_t p[MAX_PATH]; path_join(p, g_game, n); FILE *f = _wfopen(p, L"wb"); if (!pad_first) fputs(t, f); for (int i = 0; i < pad; i++) fputs("yyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy\n", f); if (pad_first) fputs(t, f); fclose(f); }
static int has(const wchar_t *n) { wchar_t p[MAX_PATH]; path_join(p, g_game, n); return file_exists(p); }
static void del(const wchar_t *n) { wchar_t p[MAX_PATH]; path_join(p, g_game, n); DeleteFileW(p); }
static int runs(void) { wchar_t p[MAX_PATH]; path_join(p, g_game, L"runs.txt"); WIN32_FILE_ATTRIBUTE_DATA d; return GetFileAttributesExW(p, GetFileExInfoStandard, &d) ? (int)d.nFileSizeLow : 0; }
static int logged(const wchar_t *w) { int r = 0; EnterCriticalSection(&g_logcs); for (int i = 0; i < g_nlog; i++) if (wcsstr(g_log[i], w)) r = 1; LeaveCriticalSection(&g_logcs); return r; }
static void wait_repair(void) { for (int i = 0; i < 200 && g_repair; i++) Sleep(25); wndproc(NULL, WM_APP_DONE, 0, 0); }
static void newlog(const char *t) { Sleep(30); put_file(L"wzm_log.txt", t, 0, 0); check_installed(); }
static int wait_file(const wchar_t *n) { for (int i = 0; i < 100 && !has(n); i++) Sleep(50); return has(n); }
int wmain(void) {
    GetCurrentDirectoryW(MAX_PATH, g_root); path_join(g_game, g_root, L"output\\WZM"); path_join(g_ini, g_game, L"wzm_settings.ini"); InitializeCriticalSection(&g_logcs); load_settings(); g_upd = 3;
    const char *BAD = "[boot] stage 4\n[engine error] \x1f" "DEV ERROR 6036 [/code_reloadable.ff]\nmore\n", *GOOD = "[boot] stage 4\n[cdni] state 0 (ver cur 0)\n";
    #define NOTE ini_int(L"launcher", L"auto_repair", 0)
    newlog(GOOD); wndproc(NULL, WM_APP_UPDCHECK, 0, 0); ok(!g_need_repair && !g_building, "no error in the log: nothing happens");
    play(); ok(wait_file(L"started.txt"), "and PLAY starts the game"); Sleep(300); del(L"started.txt");
    newlog(BAD); g_upd = 1; auto_repair(0); ok(g_need_repair && !g_building, "error, update check still running: it waits"); g_upd = 3;
    { wchar_t e[MAX_PATH], c[MAX_PATH + 20]; path_join(e, g_game, L"wzm.exe"); swprintf(c, MAX_PATH + 20, L"\"%ls\" stay", e); STARTUPINFOW si; ZeroMemory(&si, sizeof si); si.cb = sizeof si; PROCESS_INFORMATION pi;
      ok(!game_running(), "the game is not running"); CreateProcessW(NULL, c, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, g_game, &si, &pi); Sleep(300);
      ok(game_running(), "the game is running (a real process)"); auto_repair(0); ok(!g_building && !NOTE, "the game is still open: it waits");
      nhots = 0; hot(0, 0, 1, 1, H_REPAIR, 0); click(0); ok(!g_building && asked == 1 && wcsstr(last_q, L"still running"), "Repair while the game runs: asks to close it");
      TerminateProcess(pi.hProcess, 0); WaitForSingleObject(pi.hProcess, 5000); CloseHandle(pi.hProcess); CloseHandle(pi.hThread); Sleep(100); }
    put_file(L"reset_rc.txt", "1", 0, 0); wndproc(NULL, WM_ACTIVATE, WA_ACTIVE, 0); ok(g_building && g_repair && NOTE == 1, "error: the repair starts by itself, the note is written first"); wait_repair();
    ok(!g_need_repair && !g_building && runs() == 1 && logged(L"list was reset"), "repaired: the error of that log is dealt with"); wndproc(NULL, WM_ACTIVATE, WA_ACTIVE, 0); ok(!g_building && runs() == 1, "and it does not start again");
    newlog(BAD); auto_repair(0); auto_repair(1); ok(g_need_repair && !g_building && runs() == 1, "the error comes back: no second try by itself, the card asks for Repair");
    del(L"started.txt"); play(); ok(wait_file(L"started.txt") && !g_building, "PLAY is not blocked"); Sleep(300);
    newlog("[boot] stage 4\n"); ok(NOTE == 1, "a start that has not come far yet does not count as a good one"); newlog(GOOD); ok(!NOTE, "a good start: the next error may be repaired by itself again");
    /* stopped half way */
    g_nlog = 0; put_file(L"reset_rc.txt", "0", 0, 0); newlog(BAD); auto_repair(0); ok(g_building, "which it is"); wait_repair(); ok(g_need_repair && logged(L"not finished") && !logged(L"list was reset"), "repair stopped half way: still \"Repair needed\", not \"reset\"");
    auto_repair(0); ok(!g_building, "and it waits for the button"); put_file(L"reset_rc.txt", "1", 0, 0); nhots = 0; hot(0, 0, 1, 1, H_REPAIR, 0); click(0); ok(g_building, "the button starts it"); wait_repair(); ok(!g_need_repair, "and finishes it");
    /* PLAY right after the error, long logs, other files */
    ini_set(L"launcher", L"auto_repair", NULL); newlog(BAD); del(L"started.txt"); g_upd = 1; play(); ok(g_building && g_repair && !has(L"started.txt"), "PLAY right after the error repairs first"); wait_repair(); g_upd = 3;
    Sleep(30); put_file(L"wzm_log.txt", BAD, 150000, 0); check_installed(); ok(g_need_repair, "the error is found in a long log too"); Sleep(30); put_file(L"wzm_log.txt", BAD, 150000, 1); check_installed(); ok(g_need_repair, "also at its end");
    newlog("DEV ERROR 6036 [/mp_mgl_favela_alt.ff]\n"); ok(!g_need_repair, "another file (a classic map): not this repair");
    del(L"wzm_log.txt"); check_installed(); ok(!g_need_repair, "no log"); newlog(BAD); del(L"wzm.exe"); check_installed(); ok(!g_need_repair, "no game installed");
    printf("%s content table repair launcher\n", fails ? "FAILED" : "PASSED"); return fails;
}
