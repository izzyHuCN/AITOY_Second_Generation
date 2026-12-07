#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "m31_router.h"
#include "m31_holiday.h"

static int64_t now_ms = 1000;

int64_t esp_timer_get_time(void) { return now_ms * 1000; }

static void fresh(void)
{
    m31_holiday_clear();
    m31_router_init();
    now_ms += 1000;
}

static void expect(const char *input, const char *decision, const char *fragment)
{
    m31_route_t result;
    const bool routed = m31_router_handle(input, (uint64_t)++now_ms, &result);
    if (!routed || !result.decision || strcmp(result.decision, decision) ||
        result.action == M31_ACT_PLAY || result.action == M31_ACT_LIGHT ||
        (fragment && !strstr(result.speak, fragment))) {
        fprintf(stderr, "Input [%s] got [%s] [%s]\n", input,
                routed && result.decision ? result.decision : "unrouted", routed ? result.speak : "");
        exit(1);
    }
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    FILE *file = fopen(argv[1], "rb");
    assert(file && !fseek(file, 0, SEEK_END));
    const long bytes = ftell(file);
    assert(bytes > 0 && !fseek(file, 0, SEEK_SET));
    void *index = malloc((size_t)bytes);
    assert(index && fread(index, 1, (size_t)bytes, file) == (size_t)bytes);
    fclose(file);
    assert(m31_media_init(index, (size_t)bytes) && m31_holiday_init());

    fresh();
    expect("I am feeling a bit blue today.", "companion.emotion", "Thank you for telling me");
    expect("Could we take a breath?", "companion.emotion", "slow breath");
    expect("Yes, I would like to talk.", "companion.emotion", "What else");
    expect("My friend did not come today.", "companion.emotion", "Thanks for sharing");
    expect("No, thank you.", "companion.emotion", "stop here");
    fresh();
    expect("I get scared when the lights go out.", "companion.emotion", "grown-up");
    expect("I don't know.", "companion.emotion", "Take your time");
    now_ms += 52000;
    expect("I would like to talk about it.", "companion.emotion", "What happened");

    fresh();
    expect("I miss my dad at Christmas.", "expansion.christmas.scenario.CH-S01", "Missing your dad");
    expect("A green bicycle.", "expansion.christmas.scenario.CH-S01", "take our time");
    expect("Yes, I would like that.", "expansion.christmas.scenario.CH-S01", "thinking of you");
    expect("I would rather draw a picture.", "expansion.christmas.scenario.CH-S01", "picture sounds nice");
    expect("No, thank you. I want to stop.", "expansion.christmas.scenario.exit", "We can stop");
    fresh();
    expect("I miss my dad at Christmas.", "expansion.christmas.scenario.CH-S01", "Missing your dad");
    expect("Yes.", "expansion.christmas.scenario.CH-S01", "thinking of you");
    expect("I would rather say it out loud.", "expansion.christmas.scenario.CH-S01", "say it out loud");
    expect("Let's stop here.", "expansion.christmas.scenario.exit", "We can stop");

    fresh();
    expect("I cannot wait for Christmas. It is still so many days away.", "expansion.christmas.scenario.CH-S06", "Waiting");
    expect("A paper countdown sounds good.", "expansion.christmas.scenario.CH-S06", "loop for each day");
    expect("Red and green.", "expansion.christmas.scenario.CH-S06", "grown-up");
    expect("Let's stop here.", "expansion.christmas.scenario.exit", "We can stop");

    fresh();
    expect("The Halloween sounds scare me.", "expansion.halloween.scenario.hwd-s01-loud-hallway", "quieter room");
    expect("A quieter room.", "expansion.halloween.scenario.hwd-s01-loud-hallway", "ears settle");
    expect("The screaming one and the moving skeleton.", "expansion.halloween.scenario.hwd-s01-loud-hallway", "motor");
    expect("Let's give them silly names.", "expansion.halloween.scenario.hwd-s01-loud-hallway", "Mister Wobble");
    expect("Stop, please.", "expansion.halloween.scenario.exit", "We can stop");

    fresh();
    expect("Can we play a Halloween riddle?", "expansion.halloween.game.hwd-g01-riddles", "round and orange");
    expect("A pumpkin.", "expansion.halloween.game.hwd-g01-riddles", "Yes, a pumpkin");
    expect("Yes.", "expansion.halloween.game.hwd-g01-riddles", "fly at night");
    expect("A bat.", "expansion.halloween.game.hwd-g01-riddles", "real animal");
    expect("Yes.", "expansion.halloween.game.hwd-g01-riddles", "I am a bird");
    expect("An owl.", "expansion.halloween.game.hwd-g01-riddles", "Three riddles solved");

    fresh();
    expect("Which day is Christmas on?", "expansion.christmas.qa.CH-Q01", "December");
    expect("How do owls find food at night?", "knowledge.local_topic", "hearing");
    expect("I don't want a story. I just want to talk.", "companion.emotion", "We can talk");
    m31_route_t result;
    assert(!m31_router_handle("今天天气怎么样", (uint64_t)++now_ms, &result));
    assert(m31_router_handle("I do not want a story. I want music.", (uint64_t)++now_ms, &result));
    assert(!strcmp(result.decision, "media.music") && result.action == M31_ACT_PLAY &&
           result.has_media && result.media.kind == M31_KIND_MUSIC);
    puts("DIALOGUE_SEQUENCES_OK emotion, repair turns, scenario exits, six-turn Halloween riddle and local knowledge");
    free(index);
}
