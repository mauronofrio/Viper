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
