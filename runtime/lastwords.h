/* [lastwords] (2026-12-27) The game window just disappeared when the game stopped, and a report said no more than "it closes". A message
 * names the game's own error number (or the graphics driver, if that is where it crashed) and the log to send. It is shown by a thread that
 * waits for this from the start: the one that crashed may hold locks or have no stack left. The process ends as before when the player
 * presses OK, after two minutes at the latest. Not without a visible window (a hidden server has nobody to press OK), not while closing,
 * not in dev builds (test scripts wait for the end); WZM_NO_BOX=1 / 0 switches it off / on in any build. */
static char lw_text[1500];
volatile int rt_game_over;   /* the message is up and the game's other threads still run: nothing that happens now counts for the player's raid (a raid that ends in a crash gives its gear back) */
extern void rt_message_box(const char *); extern int rt_window_shown(void); extern volatile int rt_window_closing, rt_vk_fail;   /* rt_vk_fail: VkResult of the first submit the driver refused, 0 = none */
static int lw_wanted(void) { const char *e = getenv("WZM_NO_BOX"); return e && *e ? !strcmp(e, "0") : !WZM_DEV; }
static void lw_write(int own, const char *mod, const char *dir) {   /* own: 1 the game's own stop after an engine error, 2 abort (a check of ours or of the game failed), 0 a crash; mod: file of the module it crashed in */
    char why[420] = "";
    if (rt_vk_fail) {   /* the error stop that follows a refused submit has no number of its own */
        snprintf(why, sizeof why, "%s\n\n", rt_vk_fail == -4 ? "The graphics driver stopped or was reset (VK_ERROR_DEVICE_LOST).\nThe newest driver for your graphics card may help, and running the card without overclocking." :
                 rt_vk_fail == -2 ? "The graphics memory is full.\nA lower texture quality in the launcher may help." :
                 rt_vk_fail == -1 ? "The memory is full.\nClosing other programs may help." : "The graphics driver refused the game's work.\nThe newest driver for your graphics card may help.");
        own = 1;
    } else if (own == 1 && last_engine_error[0]) {   /* "severity 5: DEV ERROR 6036 ... (caller 0x...), thread ..." */
        const char *m = strstr(last_engine_error, ": "), *e; m = m ? m + 2 : last_engine_error; e = strstr(m, " (caller "); int n = e ? (int)(e - m) : (int)strlen(m);
        snprintf(why, sizeof why, "%.*s\n%s\n", n > 300 ? 300 : n, m, strstr(m, "DEV ERROR 6036 [/code_") ? "Part of the game's content list is missing: press Repair in the launcher.\n" : "");
    } else if (!own) {
        static const char *const drv[] = { "nvoglv", "nvwgf", "nvgpucomp", "amdvlk", "atio6", "atidxx", "amdxc", "igvk", "igc", "vulkan-1", "qcvk", "libvulkan", "libnvidia", "libGLX_nvidia" };
        for (size_t i = 0; i < sizeof drv / sizeof drv[0]; i++) if (!strncasecmp(mod, drv[i], strlen(drv[i]))) { snprintf(why, sizeof why, "It happened in the graphics driver (%.60s). The newest driver for your graphics card may help.\n\n", mod); break; }
    }
    snprintf(lw_text, sizeof lw_text, "%s\n\n%sIf it happens again, please report it with this file:\n%.700s%swzm_log.txt\n\nCopy the file before you press Play: the next start writes a new one.",
             own ? why[0] ? "The game stopped because of an error:" : "The game stopped because of an error." : "The game crashed.", why, dir, dir[0] ? LW_SEP : "");
    fprintf(stderr, "[crash] the player is told\n");
}
