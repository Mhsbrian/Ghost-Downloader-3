# The Command Line Tool on Windows is a forwarding exe

On Windows only `{app}\bin` goes on PATH, and it contains a single console program written in C, `ghd.exe`. It finds `Ghost-Downloader-3.exe` one level up,
inserts `ghd` at the front of the command line, passes the command line and the std handles on unchanged, waits for it to exit and returns its exit code. It contains no other logic.
This is what Git for Windows does with `cmd\git.exe`. macOS and Linux use a symlink to the executable.

The forwarding exe solves two things:

- **PATH pollution**: the libcrypto, libssl and Qt6*.dll files in the App Dir must not enter other programs' DLL search path. Git rejected putting its App Dir on PATH because of OpenSSL conflicts.
- **The main program is a GUI-subsystem binary** (`--windows-console-mode=attach`): a shell does not wait for a GUI program to exit and cannot get its exit code, and the exit code is part of `ghd`'s output contract.
  The forwarding exe is a console program, and it is what the shell waits for. (Still to be confirmed by testing on Windows.)

## Considered Options

- **Put the App Dir directly on PATH**: solves neither of the above, and the command name could only be `Ghost-Downloader-3`.
- **Copy or hard-link the main program into `bin\`**: a Nuitka standalone build loads DLLs from the exe's directory, so it cannot start from `bin\`; and it is still a GUI-subsystem binary.
- **Build a second, console client with Nuitka**: that ships another copy of the Python and Qt runtimes.
- **A `.cmd` shim** (VS Code's `bin\code.cmd`): cmd.exe argument parsing cannot be escaped reliably (BatBadBut, CVE-2024-24576), and `&` and `%` in URLs are precisely `ghd`'s core input.
- **A `.ps1` shim**: works only in PowerShell and is subject to the execution policy.
- **The App Paths registry key**: only ShellExecute consults it; cmd and PowerShell do not.
- **Merge into `updater.exe` and dispatch on argv[0]**: the two programs have unrelated responsibilities.

## Consequences

- The Windows build gains one more MSVC compile step, structured like `tools/updater`. The forwarding exe is replaced by the Updater along with the App Dir and works in Portable mode too.
- The forwarding exe passes the std handles to the main program explicitly and does not rely on Nuitka's `attach` mode inheriting pipes.
- The inserted `ghd` marks the call as a subcommand; argv[0] cannot be changed because the packaged build uses it to locate itself.
- The Uninstaller uses `[Code]` to remove `{app}\bin` from the user PATH, padding both ends with `;` so that the first and last entries match.
