/* psutil declares an enumeration that the Windows headers of Microsoft lack and those of MinGW have: MinGW's gets other names. */
#include <winsock2.h>
#include <windows.h>
#define Executive mingw_Executive
#define FreePage mingw_FreePage
#define PageIn mingw_PageIn
#define PoolAllocation mingw_PoolAllocation
#define DelayExecution mingw_DelayExecution
#define Suspended mingw_Suspended
#define UserRequest mingw_UserRequest
#define WrExecutive mingw_WrExecutive
#define WrFreePage mingw_WrFreePage
#define WrPageIn mingw_WrPageIn
#define WrPoolAllocation mingw_WrPoolAllocation
#define WrDelayExecution mingw_WrDelayExecution
#define WrSuspended mingw_WrSuspended
#define WrUserRequest mingw_WrUserRequest
#define WrEventPair mingw_WrEventPair
#define WrQueue mingw_WrQueue
#define WrLpcReceive mingw_WrLpcReceive
#define WrLpcReply mingw_WrLpcReply
#define WrVirtualMemory mingw_WrVirtualMemory
#define WrPageOut mingw_WrPageOut
#define WrRendezvous mingw_WrRendezvous
#define Spare2 mingw_Spare2
#define Spare3 mingw_Spare3
#define Spare4 mingw_Spare4
#define Spare5 mingw_Spare5
#define Spare6 mingw_Spare6
#define WrKernel mingw_WrKernel
#define MaximumWaitReason mingw_MaximumWaitReason
#define _KWAIT_REASON mingw__KWAIT_REASON
#define KWAIT_REASON mingw_KWAIT_REASON
#include <winternl.h>
#undef Executive
#undef FreePage
#undef PageIn
#undef PoolAllocation
#undef DelayExecution
#undef Suspended
#undef UserRequest
#undef WrExecutive
#undef WrFreePage
#undef WrPageIn
#undef WrPoolAllocation
#undef WrDelayExecution
#undef WrSuspended
#undef WrUserRequest
#undef WrEventPair
#undef WrQueue
#undef WrLpcReceive
#undef WrLpcReply
#undef WrVirtualMemory
#undef WrPageOut
#undef WrRendezvous
#undef Spare2
#undef Spare3
#undef Spare4
#undef Spare5
#undef Spare6
#undef WrKernel
#undef MaximumWaitReason
#undef _KWAIT_REASON
#undef KWAIT_REASON
/* psutil asks for the name of a handle in a thread of its own and ends that by force after 100 ms, for some handles never answer. On a busy machine the thread may still be starting by then,
   or leaving: it would die with the lock of the loader, and the program would hang at its exit. So the time counts from when the thread runs psutil's function, and not once that is over. */
static LPTHREAD_START_ROUTINE viper_begun;
static volatile LONG viper_state;                 /* 1: in psutil's function, 2: out of it */
static HANDLE viper_thread;
__attribute__((unused)) static DWORD WINAPI viper_run(void *p) {
    InterlockedExchange(&viper_state, 1);
    DWORD r = viper_begun((LPVOID)p);
    InterlockedExchange(&viper_state, 2);
    return r;
}
__attribute__((unused)) static HANDLE viper_create(LPSECURITY_ATTRIBUTES s, SIZE_T n, LPTHREAD_START_ROUTINE f, LPVOID p, DWORD how, LPDWORD id) {
    viper_begun = f; viper_state = 0;
    return viper_thread = CreateThread(s, n, viper_run, p, how, id);
}
__attribute__((unused)) static DWORD viper_wait(HANDLE h, DWORD ms) {
    if (!viper_thread || h != viper_thread) return WaitForSingleObject(h, ms);
    for (;;) {
        LONG before = viper_state;
        DWORD r = WaitForSingleObject(h, before == 2 ? INFINITE : before == 1 ? ms * 5 : 1);
        if (r != WAIT_TIMEOUT || (before == 1 && viper_state == 1)) { viper_thread = NULL; return r; }
    }
}
#define CreateThread viper_create
#define WaitForSingleObject viper_wait
