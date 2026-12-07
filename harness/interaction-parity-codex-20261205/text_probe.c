#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "m31_holiday.h"
#include "m31_router.h"

static int64_t now_ms = 1000;

int64_t esp_timer_get_time(void)
{
    return now_ms * 1000;
}

static void print_reply(const char *s)
{
    for (; *s; ++s) putchar(*s == '\t' || *s == '\r' || *s == '\n' ? ' ' : *s);
}

int main(int argc, char **argv)
{
    if (argc < 4 || (argc - 2) % 2) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f || fseek(f, 0, SEEK_END)) return 2;
    const long bytes = ftell(f);
    if (bytes <= 0 || fseek(f, 0, SEEK_SET)) return 2;
    unsigned char *data = malloc((size_t)bytes);
    if (!data || fread(data, 1, (size_t)bytes, f) != (size_t)bytes) return 2;
    fclose(f);
    if (!m31_media_init(data, (size_t)bytes) || !m31_holiday_init()) return 2;

    for (int i = 2; i < argc; i += 2) {
        const char *id = argv[i];
        const char *utterance = argv[i + 1];
        m31_holiday_clear();
        m31_router_init();
        m31_route_t route = {0};
        const char *setup = "";
        if (!strcmp(id, "P08") || !strcmp(id, "P09")) setup = "play a winter riddle";
        if (!strcmp(id, "P15")) setup = "track ninety one";
        if (*setup && !m31_router_handle(setup, (uint64_t)++now_ms, &route)) return 2;
        memset(&route, 0, sizeof(route));
        if (!strcmp(id, "P20")) {
            m31_light_cmd_t light = {0};
            const m31_play_control_t control = m31_router_play_control(utterance, &light);
            printf("PROBE\t%s\tplayback\t%d\t-\t-\n", id, (int)control);
            continue;
        }
        const bool ok = m31_router_handle(utterance, (uint64_t)++now_ms, &route);
        printf("PROBE\t%s\t%s\t%d\t%u\t", id, ok && route.decision ? route.decision : "-",
               (int)route.action, route.has_media ? (unsigned)route.media.number : 0);
        print_reply(route.speak);
        putchar('\n');
    }
    free(data);
    return 0;
}
