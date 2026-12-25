/* Portable Windows build. Run only the local desk_rat module in isolated CPython. */
#define WIN32_LEAN_AND_MEAN
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#include <windows.h>
#include <shellapi.h>
#include <stdlib.h>

__declspec(dllimport) int __cdecl Py_Main(int, wchar_t **);

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE prev, PWSTR command, int show) {
    (void)instance;
    (void)prev;
    (void)command;
    (void)show;
    int count = 0;
    LPWSTR *original = CommandLineToArgvW(GetCommandLineW(), &count);
    if (!original || count < 1)
        return 1;
    wchar_t **args = calloc((size_t)count + 5, sizeof(*args));
    if (!args) {
        LocalFree(original);
        return 1;
    }
    args[0] = original[0];
    args[1] = L"-I";
    args[2] = L"-B";
    args[3] = L"-m";
    args[4] = L"desk_rat";
    for (int i = 1; i < count; ++i)
        args[i + 4] = original[i];
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    int result = Py_Main(count + 4, args);
    free(args);
    LocalFree(original);
    return result;
}
