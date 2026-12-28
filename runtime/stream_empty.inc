/* [streamempty] Meshes without stream data must not wait in the game's loading list. (2026-12-27; included by rt.c)
 *
 * Every frame 0x108d018 lists the pieces (animation clips, meshes, skeletons) that are wanted and not in memory and sorts the
 * first ones; the loader (0x249f4d4) takes its next pieces from the front. A mesh that sits in the zone itself has an entry too,
 * but nothing to load: no place in a pack and size 0 (the lookup at 0x109f798 found nothing). 3.10 has 4 of those, the BO6 guns
 * 12,012. They can never load, so they stayed at the front for good and every clip and mesh behind them waited: guns, BO6 and
 * 3.10 alike, had no inspect, no empty reload or a frozen swap (seen 2026-12-27: 4,769 pieces waiting, 0 one second after the
 * empty ones were taken out). The loader does nothing for such an entry, no lookup and no download, so leaving it out loses nothing.
 *
 * tools/code_patches.txt 0x108f4b8 asks here for every word of 32 entries while the list is built. The answer comes from the
 * entry itself each time, nothing is remembered: an entry that gets a place later (pack mounted, zone loaded again) is in the
 * list from the next frame on. Entry (40 bytes, table at 0xc115560): +8 place in the pack (offset, pack, generation), +0x20 size.
 * WZM_STREAM_EMPTY=0 = as the game has it. Android: tools/android/wzm_android.js [streamempty], the same test. */
uint32_t rt_stream_empty(uint32_t missing, uint32_t word) {   /* missing: bits of this word that would go into the list -> the ones without data */
    static int on = -1;
    if (on < 0) { const char *e = getenv("WZM_STREAM_EMPTY"); on = !(e && *e == '0'); if (!on) fprintf(stderr, "[streamempty] off: pieces without data stay in the loading list\n"); }
    const uint8_t *t = *(const uint8_t *const *)(uintptr_t)(rt_img_base + 0xc115560);
    if (!on || !t) return 0;
    uint32_t none = 0;
    for (uint32_t m = missing; m; m &= m - 1) {
        const uint8_t *e = t + ((size_t)word * 32 + (size_t)__builtin_ctz(m)) * 40;
        if (!*(const uint64_t *)(e + 8) && !*(const uint32_t *)(e + 0x20)) none |= m & -m;
    }
    /* log: when the number of pieces without data changes, and how many others wait 10 s after that (one list at a time) */
    static uint32_t last = ~0u, n_none, n_wait, shown; static uint64_t due; static int lines;
    if (word <= last) {
        if (!due) { if (n_none != shown && lines < 24) due = GetTickCount64() + 10000; }
        else if (GetTickCount64() >= due) {
            due = 0; lines++; shown = n_none;
            fprintf(stderr, "[streamempty] %u pieces without data kept out of the loading list; %u others wait\n", n_none, n_wait); fflush(stderr);
        }
        n_none = n_wait = 0;
    }
    last = word; n_none += (uint32_t)__builtin_popcount(none); n_wait += (uint32_t)__builtin_popcount(missing & ~none);
    return none;
}
