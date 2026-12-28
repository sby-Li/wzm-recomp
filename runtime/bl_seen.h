/* [chestgen] (2026-12-27) "one try for each chest" of [bo6loot] (bo6_loot.inc rt_bo6_loot_chest). The list was emptied only when the
 * level clock went back (now < last). A match left early (last chest at 100 s) and a next one whose first chest opens later (200 s)
 * kept the old list, and the engine gives the chests of a map the same numbers again: those chests got no BO6 roll in the new match.
 * Now a new match (lab_br_reset -> bl_new_match: gen) empties it too. Plain C: tools/test_bl_seen.c. */
#ifndef BL_SEEN_H
#define BL_SEEN_H
#include <stdint.h>
typedef struct { uint32_t seen[128]; int ns, last, gen; } BlSeen;
/* 1 = this chest had its try in this match already; 0 = its first time (now noted) */
static int bl_seen(BlSeen *s, uint32_t num, int now, int gen) {
    if (now < s->last || gen != s->gen) { s->ns = 0; s->gen = gen; }
    s->last = now;
    for (int i = 0; i < s->ns && i < 128; i++) if (s->seen[i] == num) return 1;
    s->seen[s->ns++ % 128] = num; return 0;
}
#endif
