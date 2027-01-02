/* lxml: libxml2 opens files itself; this lets it find the data files of packages that are inside the program. */
#include "Python.h"
#include <libxml/uri.h>
#include <libxml/xmlIO.h>

typedef struct { const char* at; size_t left; } Reader;

static const char* data_of(const char* name, size_t* n) {
    if (!strncmp(name, "file://", 7)) name += name[7] == '/' && name[8] && name[9] == ':' ? 8 : 7;
    char* plain = xmlURIUnescapeString(name, 0, NULL); const char* used = name; const char* d = Viper_EmbeddedFile(name, n);
    if (!d && plain) d = Viper_EmbeddedFile(used = plain, n);
    FILE* f = d ? fopen(used, "rb") : NULL;      /* one next to the program comes first, as for open() */
    if (f) { fclose(f); d = NULL; }
    xmlFree(plain); return d;
}
static int match(const char* name) { size_t n; return data_of(name, &n) != NULL; }
static void* open_it(const char* name) {
    size_t n; const char* d = data_of(name, &n); Reader* r = d ? malloc(sizeof *r) : NULL; if (r) { r->at = d; r->left = n; } return r;
}
static int read_it(void* p, char* to, int most) {
    Reader* r = p; int n = (size_t)most < r->left ? most : (int)r->left; memcpy(to, r->at, (size_t)n); r->at += n; r->left -= (size_t)n; return n;
}
static int close_it(void* p) { free(p); return 0; }
__attribute__((constructor)) static void start(void) { xmlRegisterInputCallbacks(match, open_it, read_it, close_it); }
