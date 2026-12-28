#!/usr/bin/env python3
"""[autorepair] The Windows launcher against a game that stops with DEV ERROR 6036 at every start (test_table_repair.c), in a temporary folder, with
stand-ins for the game and the content setup.   python tools/launcher/test_table_repair.py"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
LLVM = next(p for p in (os.environ.get('LLVM', ''), os.path.join(ROOT, '_toolchain/llvm-mingw/bin'), os.path.join(ROOT, '../wzm-recomp/_toolchain/llvm-mingw/bin')) if p and os.path.isdir(p))
CC = os.path.join(LLVM, 'x86_64-w64-mingw32-clang.exe'); LIBS = ['-luser32', '-lgdi32', '-ldwmapi', '-lshell32', '-lcomdlg32', '-lwinhttp', '-lole32', '-luuid']
GAME = '#include <stdio.h>\n#include <windows.h>\nint main(int c, char **v) { (void)v; if (c > 1 && v[1][0] == \'s\') Sleep(20000); else fclose(fopen("started.txt", "w")); return 0; }\n'
PY = r'''#include <stdio.h>
#include <string.h>
#include <windows.h>
int main(int c, char **v) { int s = 0, r = 0; for (int i = 1; i < c; i++) { s |= !!strstr(v[i], "content_setup.py"); r |= !strcmp(v[i], "--repair"); } if (!s || !r) return 9;
    int ok = 0; Sleep(200); FILE *f = fopen("output/WZM/reset_rc.txt", "r"); fscanf(f, "%d", &ok); fclose(f); f = fopen("output/WZM/runs.txt", "a"); fputc('r', f); fclose(f);
    remove("output/WZM/content_repair.txt"); if (ok) { f = fopen("output/WZM/content_repair.txt", "w"); fputs("reset", f); fclose(f); } return 0; }
'''
tmp = tempfile.mkdtemp(prefix='wzm_6036_'); G = os.path.join(tmp, 'output', 'WZM'); PD = os.path.join(tmp, '_toolchain', 'python'); os.makedirs(G); os.makedirs(PD)
def cc(out, src, *a): subprocess.run([CC, '-O1', *a, '-o', out, src], check=True)
def w(n, t):
    with open(os.path.join(tmp, n), 'w') as f: f.write(t)
    return os.path.join(tmp, n)
try:
    cc(os.path.join(G, 'wzm.exe'), w('g.c', GAME), '-w'); cc(os.path.join(PD, 'python.exe'), w('p.c', PY), '-w')
    exe = os.path.join(tmp, 't.exe'); subprocess.run([CC, '-O1', '-Wall', '-Wno-unused-function', '-municode', '-I', HERE, '-o', exe, os.path.join(HERE, 'test_table_repair.c'), *LIBS], check=True)
    rc = subprocess.run([exe], cwd=tmp, timeout=90).returncode
finally: shutil.rmtree(tmp, ignore_errors=True)
sys.exit(rc)
