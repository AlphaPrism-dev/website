// Browser host for the upstream MLV2 menu. Only the UI part is compiled.
// The loader supplies the parser, folder and submenu rules, selection and labels.
#include "mlv2.h"
#include "types.inc"
#include "utility.inc"

static Ctx state;
static uint32_t menu[0x10000/4];
static uint8_t staging[2048];
static uint32_t cursor, limit, close_requested;

static int ml_read(int fd, void *dst, uint32_t n) {
    if (n > limit - cursor) return -1;
    ml_memcpy(dst, staging + cursor, n);
    cursor += n;
    return n;
}
static Ctx *ctx_get(void) { return &state; }
static int sd_disabled(Ctx *c) { return 0; }
static void ml_log(const char *event, uint32_t val) {}
static int post_menu_key(Ctx *c) { return close_requested = 1; }
static void set_label(void *address, const char *str) { *(const char **)address = str; }
#define VIEW(address) set_label
#define MLV2_NO_MENU_REFRESH
// Save logical state here. The host dispatches lifecycle calls to a separate ARM guest.
static void toggle(Mod *m) { m->enabled = !m->enabled; }
static void sync_sub_config(Mod *m) {}
static void call_entry(uint32_t address, int reason) {}
#include "menu.inc"

#define FIELD(f) menu[MLV2_MENU_##f / 4]
uint8_t *buffer(void) { return staging; }
int add(uint32_t length) {
    if (state.mod_count >= MAX_MODS || length < 92 || length > sizeof staging) return 0;
    Mod *m = &state.mods[state.mod_count];
    ml_memcpy(m->name, staging + 12, 31);
    ml_memcpy(m->folder, staging + 68, 23);
    m->kind = KIND_V2;
    m->present = 1;
    m->flags = staging[8];
    m->enabled = !!(m->flags & SMOD_V2_FLAG_AUTO_ON);
    ml_memcpy(&m->code_size, staging + 44, 4);
    ml_memcpy(&m->extra_size, staging + 52, 4);
    ml_memcpy(&m->off_off, staging + 60, 4);
    limit = length;
    cursor = 92;
    if (m->flags & SMOD_V2_FLAG_SUBMENU && (!submenu_parse(0,m) || cursor != limit)) return 0;
    state.mod_count++;
    return 1;
}
void root(void) {
    FIELD(TAB) = 7;
    FIELD(ROW) = 0;
    FIELD(PAGE) = 1;
    state.in_folder = 0;
    state.sub_mod = -1;
    rebuild_view(&state);
    build_tree(&state);
}
int page(void) { return FIELD(PAGE) - 1; }
int pages(void) { return state.page_count; }
int count(void) { return state.pages[page()].child_count; }
int row(void) { return FIELD(ROW); }
void focus(uint32_t p, uint32_t r) {
    if (p < state.page_count) FIELD(PAGE) = p + 1;
    FIELD(ROW) = r < count() ? r : 0;
}
void draw(void) { refresh_rows(&state, (uint32_t)menu, 1); }
uint32_t title(void) { return FIELD(TITLE); }
uint32_t cell(int r, int val) {
    return menu[(MLV2_MENU_ROWS + MLV2_MENU_ROW_STRIDE*r + (val ? MLV2_ROW_VALUE : MLV2_ROW_LABEL))/4];
}
int sub(void) { return state.sub_mod; }
int folder(void) { return state.in_folder; }
int entry(int r) { return sub() >= 0 ? sub() : state.view_map[6*page()+r]; }
int enabled(int i) { return state.mods[i].enabled; }
uint8_t *options(int i) { return state.mods[i].sub_vals; }
int enter(void) {
    close_requested = 0;
    core_before_enter((uint32_t)menu, (uint32_t)&state.items[6*page()+row()]);
    focus(page(), row());
    return close_requested;
}
