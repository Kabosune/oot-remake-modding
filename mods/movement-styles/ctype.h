// For portable/: the one function it uses from here.
#pragma once
static inline int tolower(int c) { return c >= 'A' && c <= 'Z' ? c + 32 : c; }
