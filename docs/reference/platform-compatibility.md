# Platform compatibility and safety


| Platform | Rename primitive | Hidden entries |
| --- | --- | --- |
| Windows | `os.rename` (no overwrite) | Dot prefix and Hidden attribute |
| Linux | `renameat2(RENAME_NOREPLACE)` | Dot prefix |
| Android / Termux | `renameat2(RENAME_NOREPLACE)` | Dot prefix |

Android storage permissions, filesystem drivers and external microSD support
vary. Test on disposable files on the actual volume before a real run. Other
platforms are not supported by the safe rename implementation.

Python 3.10 or later is required. No third-party runtime packages are needed.
See [rename safety](../technical/rename-safety.md) for the protocol and recovery.
