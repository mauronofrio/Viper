// What OpenSSL asks of Windows, for each file that uses it.
#pragma once
#ifdef _WIN32
#include <winsock2.h>
#include <windows.h>
#include <wincrypt.h>
// Windows would look for crypt32.dll in the folder of the program first: these, for our files and for OpenSSL, come from the system's folder.
#define CRYPT32(F) F(CertCloseStore) F(CertEnumCertificatesInStore) F(CertFindCertificateInStore) F(CertFreeCertificateContext) F(CertGetEnhancedKeyUsage) F(CertOpenStore) F(CertOpenSystemStoreA) F(CertOpenSystemStoreW)
#define F(n) extern "C" { __attribute__((selectany)) void* __imp_##n = nullptr; }
CRYPT32(F)
#undef F
#define F(n) __imp_##n = (void*)GetProcAddress(h, #n);
extern "C" inline __attribute__((used)) LONG WINAPI BCryptGenRandom(void* a, unsigned char* b, ULONG n, ULONG f) {        // asked by OpenSSL 4, for the same reason
    static const auto g = (LONG(WINAPI*)(void*, unsigned char*, ULONG, ULONG))(void*)GetProcAddress(LoadLibraryExA("bcrypt.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32), "BCryptGenRandom"); return g ? g(a, b, n, f) : -1;
}
static const bool crypt32 = [] { HMODULE h = LoadLibraryExA("crypt32.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32); CRYPT32(F) return true; }();
#undef F
#endif
