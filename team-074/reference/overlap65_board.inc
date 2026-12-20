// 066 board-side quiet-tail speculative overlap (offline build only in this batch).
// Included inside app.cpp's anonymous namespace via live63.inc after globals rx/scratch/pcm exist.
// Standard/FreeRTOS headers are included at the top of app.cpp (never inside a namespace).

namespace ov65b {
static constexpr int kSnapSamples = 96000;
static constexpr int kFeatFloats = 601 * 40;
static constexpr int kSpecStack = 10240;

static TaskHandle_t task = nullptr;
static uint64_t postedGen=0;
static int16_t* snap = nullptr;
static float* feat = nullptr;
static uint8_t* scratchStore = nullptr;
static void* scratchPtr = nullptr;
static int scratchCap = 0;
static int scratchBytes = 0;
static bool enabledFlag = false;
static bool initOk = false;

static std::atomic<bool> jobPosted{false};
static std::atomic<bool> cancelReq{false};
static std::atomic<bool> invalidFlag{false};
static std::atomic<bool> timedOutFlag{false};
static std::atomic<bool> doneFlag{false};
static std::atomic<bool> busyFlag{false};
static std::atomic<bool> scrubPosted{false};
static bool scrubOk=false;
static int64_t scrubUs=0;
static bool sawCancel=false;
static bool scrubInternals();
static bool allBytesClean();
static inline bool requestObserved() {
    if(!cancelReq.load(std::memory_order_acquire))return false;
    sawCancel=true;
    return true;
}

static int token = -1;
static int seed = 0;
static int modelTag = 0;
static int prefixN = 0;
static int frames = 0;
static int workerRc = -99;
static int workerTrA = -1, workerTrB = -1, workerFloor = 0;
static int64_t workStart = 0, workEnd = 0;
// Each launch starts closed. The worker publishes after its LAST access to
// P7/FFT+hook, immediately before running KR. No other thread may rearm
// until the capture owner completes this round. Release/acquire guards the
// static front-end state. Never publish during scrub, cancellation or error.
static std::atomic<bool> frontFree70{false};
static std::atomic<bool> budgetSet70{false};
static int64_t budgetEnd70=0;
static int64_t published70=0;
static int64_t launchUs = 0, deadlineUs = 0;
static int64_t lastYieldUs = 0;
static uint32_t stackFree = 0;
static uint8_t fsha[32] = {};
static KR61 out{};
static uint64_t genCounter = 0;
static int64_t waitUs = 0;

static inline int64_t now() { return clock63(); }
static inline bool pollCancel() { return cancelReq.load(std::memory_order_relaxed) || now() >= deadlineUs; }
static bool logmelPoll() {
    int64_t t = now();
    if (requestObserved() || t >= deadlineUs) return true;
    if (t - lastYieldUs >= 32000) { vTaskDelay(1); lastYieldUs = now(); }
    return requestObserved() || lastYieldUs >= deadlineUs;
}
static int64_t clockCb(void*) { return now(); }
static inline bool stopBudget70(int64_t t){
    return budgetSet70.load(std::memory_order_acquire) && t>=budgetEnd70;
}
static int stopCb(void*) {
    if(stopBudget70(now()))return 1;
    int64_t t = now();
    if (requestObserved() || t >= deadlineUs) return 1;
    if (t - lastYieldUs >= 32000) {
        vTaskDelay(1);
        lastYieldUs = now();
        if (requestObserved() || lastYieldUs >= deadlineUs) return 1;
    }
    return 0;
}
static void workerTask(void*) {
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        if (scrubPosted.load(std::memory_order_acquire)){
            const int64_t start=now();
            clear62();ac::clear_fft68();memset(reasons64,0,sizeof(reasons64));
            scrubOk=scrubInternals() && allBytesClean();
            scrubUs=now()-start;
            scrubPosted.store(false,std::memory_order_relaxed);
            doneFlag.store(true,std::memory_order_release);
            busyFlag.store(false,std::memory_order_release);
            continue;
        }
        // Single producer and one outstanding job. Notification only wakes this task.
        if (!jobPosted.load(std::memory_order_acquire)) continue;
        workStart = now();
        sawCancel=false;
        workerRc = -99;
        frames = 0;
        workerTrA = -1; workerTrB = -1; workerFloor = 0;
        memset(&out, 0, sizeof(out));
        out.status = -1;
        memset(fsha, 0, sizeof(fsha));
        ac::set_cancel_hook(logmelPoll);
        int rc = -99; bool published=false;
        P7Trim036 tr{};
        if (requestObserved() || now() >= deadlineUs) rc = -3;
        else if (p7trim036::choose_trim(snap, prefixN, &tr) != 0 || tr.a < 0 || tr.b > prefixN || tr.b - tr.a < 400) rc = -30;
        else if (requestObserved() || now() >= deadlineUs) rc = -3;
        else {
            int fr = ac::logmel_16k(snap + tr.a, tr.b - tr.a, 0, feat, 601);
            if (fr == -3 && sawCancel) rc=-3;
            else if (fr < 1 || fr > 601) rc = -31;
            else if (requestObserved() || now() >= deadlineUs) rc = -3;
            else {
                frames = fr;
                workerTrA = tr.a; workerTrB = tr.b; workerFloor = tr.floor_x1000;
                sha65::digest(feat, size_t(fr) * 40 * sizeof(float), fsha);
                ac::set_cancel_hook(nullptr);
                published70=now();
                published=true;
                frontFree70.store(true,std::memory_order_release);
#ifdef TEST70_DELAY
                test70_delay();
#endif
                rc = kr61_run(rx.model, weights, seed, feat, fr, 1, scratchPtr, scratchCap,
                              clockCb, stopCb, nullptr, &out);
            }
        }
        if(!published)ac::set_cancel_hook(nullptr);
        workEnd = now();
        workerRc = workEnd>=deadlineUs ? -3 : rc;
        stackFree = (uint32_t)uxTaskGetStackHighWaterMark(nullptr);
        jobPosted.store(false,std::memory_order_relaxed);
        doneFlag.store(true, std::memory_order_release);
        busyFlag.store(false, std::memory_order_release);
        // No shared writes or late completion token after this publication.
    }
}

static bool init() {
    scratchBytes = kr61_bytes(601);
    snap = static_cast<int16_t*>(heap_caps_aligned_alloc(16, kSnapSamples * sizeof(int16_t), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    feat = static_cast<float*>(heap_caps_aligned_alloc(16, size_t(kFeatFloats) * sizeof(float), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    scratchStore = static_cast<uint8_t*>(heap_caps_aligned_alloc(16, size_t(scratchBytes), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));

    scratchPtr = scratchStore;
    scratchCap = scratchBytes;
    bool ok = snap && feat && scratchStore && scratchBytes > 0;
    if (ok) {
        memset(snap, 0, kSnapSamples * sizeof(int16_t));
        memset(feat, 0, size_t(kFeatFloats) * sizeof(float));
        memset(scratchStore, 0, size_t(scratchBytes));
        ok = (xTaskCreatePinnedToCore(workerTask, "ov65", kSpecStack, nullptr, 1, &task, 1) == pdPASS);
    }
    initOk = ok;
    enabledFlag = false; // explicit enable required for trials
    if(!ok){
        if(snap)heap_caps_free(snap);
        if(feat)heap_caps_free(feat);
        if(scratchStore)heap_caps_free(scratchStore);
        snap=nullptr;feat=nullptr;scratchStore=nullptr;scratchPtr=nullptr;
        scratchCap=0;scratchBytes=0;
    }
    printf("O66 INIT ok=%d enabled=%d snap=%d feat=%d scratch=%d stack=%d task=%d\n",
           int(ok), int(enabledFlag), int(kSnapSamples * (int)sizeof(int16_t)),
           int(kFeatFloats * (int)sizeof(float)), scratchBytes, kSpecStack, task != nullptr);
    fflush(stdout);
    return ok;
}
static bool enabled() { return enabledFlag; }
static void setEnabled(bool v) { if (initOk) enabledFlag = v; }


// 065: snapshot only the finalized 16k prefix already produced by resampler_push.
// Do NOT include resampler_finish tail here: that tail uses zero future padding and
// would differ from the continuous stream's later samples (future input dependence).
// Launch quiet=6 blocks (120 ms) guarantees the 100 ms P7 margin is inside c.n.
static bool buildSnapshot(const int16_t* pcm, int n, int* outPrefixN) {
    if (!snap || busyFlag.load() || n <= 0 || n > kSnapSamples) return false;
    memcpy(snap, pcm, size_t(n) * sizeof(int16_t));
    *outPrefixN = n;
    return true;
}
static uint64_t newGen() { return ++genCounter; }
static bool launch(uint64_t gen, int tok, int sd, int mtag, int pn) {
    if (!enabledFlag || !initOk || busyFlag.load() || !task) return false;
    if (pn <= 0 || pn > kSnapSamples) return false;
    frontFree70.store(false,std::memory_order_release);
    budgetSet70.store(false,std::memory_order_release);
    published70=0;budgetEnd70=0;
    postedGen = gen;
    token = tok; seed = sd; modelTag = mtag; prefixN = pn;
    cancelReq.store(false); invalidFlag.store(false); timedOutFlag.store(false);
    doneFlag.store(false); busyFlag.store(true);
    frames = 0; workerRc = -99; workerTrA = -1; workerTrB = -1; workerFloor = 0;
    memset(&out, 0, sizeof(out)); out.status = -1; memset(fsha, 0, sizeof(fsha));
    launchUs = now(); deadlineUs = launchUs + int64_t(ov65::kSpecTimeoutMs) * 1000;
    lastYieldUs = launchUs; workStart = 0; workEnd = 0; waitUs = 0;
    jobPosted.store(true, std::memory_order_release);
    xTaskNotifyGive(task);
    return true;
}
static void cancel() { cancelReq.store(true, std::memory_order_relaxed); }
static void invalidate() { invalidFlag.store(true); cancel(); }
static bool busy() { return busyFlag.load(); }
static bool waitDone(int timeout_ms) {
    int64_t end=now()+int64_t(timeout_ms)*1000;
    while (busyFlag.load(std::memory_order_acquire)){
        if(now()>=end)return false;
        vTaskDelay(1);
    }
    return doneFlag.load(std::memory_order_acquire);
}
// Quarantine on reap timeout. Never return to the command handler or touch worker-owned memory.
static void drainOrReset() {
    cancel();
    if(busy()&&!waitDone(ov65::kReapTimeoutMs)){
        locked=true; audio034::pa_set(0);
        puts("O66 REAP_TIMEOUT");fflush(stdout);
        esp_restart();
        for(;;)vTaskDelay(1);
    }
}
static bool scrubInternals() {
    frontFree70.store(false,std::memory_order_release);
    budgetSet70.store(false,std::memory_order_release);
    published70=0;budgetEnd70=0;
    if (snap) memset(snap, 0, kSnapSamples * sizeof(int16_t));
    if (feat) memset(feat, 0, size_t(kFeatFloats) * sizeof(float));
    if (scratchStore) memset(scratchStore, 0, size_t(scratchBytes));
    memset(fsha, 0, sizeof(fsha));
    memset(&out, 0, sizeof(out));
    workerRc = -99; frames = 0; workerTrA = -1; workerTrB = -1; workerFloor = 0;
    token = -1; seed = 0; modelTag = 0; prefixN = 0; jobPosted = false;
    cancelReq.store(false); invalidFlag.store(false); timedOutFlag.store(false);
    doneFlag.store(false); postedGen=0;
    return true;
}
static bool zeroAll() {
    if (busyFlag.load(std::memory_order_acquire))return false;
    return scrubInternals();
}
static bool allBytesClean() {
    if(!initOk)return !snap&&!feat&&!scratchStore;
    for (int i = 0; i < kSnapSamples; ++i) if (snap[i]) return false;
    for (size_t i = 0; i < kFeatFloats*sizeof(float); ++i) if (reinterpret_cast<const uint8_t*>(feat)[i]) return false;
    for (int i = 0; i < scratchBytes; ++i) if (scratchStore[i]) return false;
    return true;
}
static bool buffersZero() {return !busy() && allBytesClean();}
// Called only after the last worker-owned write is visible on the capture core.
static bool beginScrub(uint64_t gen,int tok,int sd) {
    if (busy() || !doneFlag.load() || !invalidFlag.load() || !cancelReq.load()
        || !enabledFlag || !task || jobPosted.load() || scrubPosted.load()
        || gen!=postedGen || token!=tok || sd!=seed || sd!=modelTag
        || workEnd>=deadlineUs || workEnd<workStart || workStart<launchUs
        || !((workerRc==0 && out.status==0) || (workerRc==-3 && sawCancel)))return false;
    scrubOk=false;scrubUs=0;
    doneFlag.store(false);busyFlag.store(true);
    scrubPosted.store(true,std::memory_order_release);
    xTaskNotifyGive(task);
    return true;
}
static ov65::ResultFields fields() {
    ov65::ResultFields r;
    r.status = out.status; r.winner = out.winner; r.offer = out.offer; r.call = out.call;
    r.verifier = out.verifier; r.group = out.group; r.blocked = out.blocked; r.frames = out.frames;
    r.primary_offer = out.primary_offer; r.secondary_offer = out.secondary_offer; r.reason = out.reason;
    return r;
}
static void copyOutTo(KR61& dst) { dst = out; }
static void fillKey(ov65::SpecKey& k) {
    memset(&k, 0, sizeof(k));
    k.gen = postedGen; k.token = token; k.seed = seed; k.model_tag = modelTag; k.prefix_n = prefixN;
    k.trim_a = workerTrA; k.trim_b = workerTrB; k.floor_x1000 = workerFloor; k.frames = frames;
    memcpy(k.feature_sha, fsha, 32);
}
}  // namespace ov65b
