// Use the stable CPython API shipped next to the player. python312._pth
// limits imports to the bundled standard library and installation directory.
#include <windows.h>

__declspec(dllimport) int Py_Main(int argc, wchar_t **argv);

int wmain(int argc, wchar_t **argv) {
    SetDllDirectoryW(L"");
    // Only the fixed player module is executable. Explorer passes one path.
    wchar_t *args[] = {argv[0], L"-I", L"-B", L"-m", L"player",
                       argc > 1 ? argv[1] : NULL, NULL};
    return Py_Main(argc > 1 ? 6 : 5, args);
}
