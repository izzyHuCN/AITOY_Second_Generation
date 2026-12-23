#include <stdint.h>
#include <time.h>
static int polls,fail;
int cancelled83(void){return ++polls==fail;}
int64_t clock83(void){return (int64_t)clock()*1000000/CLOCKS_PER_SEC;}
__declspec(dllexport) void shim_cancel(int at){polls=0;fail=at;}
__declspec(dllexport) int shim_polls(void){return polls;}