#include <cstdio>
int main() { long long s = 0; for (long long i = 0; i < 30000000; ++i) s = (s + i * i) % 1000003; std::printf("%lld\n", s); }
