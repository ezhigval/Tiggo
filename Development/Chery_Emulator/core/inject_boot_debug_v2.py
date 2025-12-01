"""
One-off helper script to inject extra BOOT_DEBUG logs into QEMU's
`hw/arm/boot.c` for debugging `arm_setup_direct_kernel_boot`.

It operates on the *real* project tree (outside Cursor worktrees):
    /Users/valentinezov/Projects/Tiggo/Development/Chery_Emulator/qemu_g6sh/qemu-src/hw/arm/boot.c

You can override the target path via the BOOT_C_PATH environment variable.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


DEFAULT_BOOT_C_PATH = Path(
    "/Users/valentinezov/Projects/Tiggo/Development/Chery_Emulator/qemu_g6sh/qemu-src/hw/arm/boot.c"
)


def load_boot_c(path: Path) -> list[str]:
    try:
        with path.open("r", encoding="utf-8") as f:
            return f.readlines()
    except FileNotFoundError:
        print(f"Error: boot.c not found at {path}")
        sys.exit(1)


def save_boot_c(path: Path, lines: list[str]) -> None:
    with path.open("w", encoding="utf-8") as f:
        f.writelines(lines)


def inject_logs(lines: list[str]) -> tuple[list[str], int]:
    """
    Inject BOOT logs into:
      - arm_setup_direct_kernel_boot: after entry set, before early returns,
        around info->is_linux and qemu_register_reset(do_cpu_reset, ...).
      - do_cpu_reset(): log when called.
    """
    file_text = "".join(lines)

    new_lines: list[str] = []
    inserted = 0

    inside_arm_setup = False
    arm_brace_depth = 0

    inside_do_cpu_reset = False
    do_cpu_brace_depth = 0

    for line in lines:
        stripped = line.lstrip()

        # Detect arm_setup_direct_kernel_boot function start
        if not inside_arm_setup and "arm_setup_direct_kernel_boot" in line and "(" in line:
            inside_arm_setup = True
            arm_brace_depth = 0

        # Detect do_cpu_reset function start
        if not inside_do_cpu_reset and "do_cpu_reset" in line and "(" in line and "static" in line:
            inside_do_cpu_reset = True
            do_cpu_brace_depth = 0

        # ----- Inside arm_setup_direct_kernel_boot -----
        if inside_arm_setup:
            # Track brace depth to know when function ends
            arm_brace_depth += line.count("{")
            arm_brace_depth -= line.count("}")

            indent = line[: len(line) - len(stripped)]

            # 1) After info->entry assignment: add BOOT log with entry and is_linux
            if "info->entry = entry;" in stripped:
                new_lines.append(line)
                marker = ('error_report("BOOT: arm_setup_direct_kernel_boot: '
                          'SET info->entry = 0x%" HWADDR_PRIx ", is_linux=%d", '
                          "entry, is_linux);\n")
                if marker not in file_text:
                    new_lines.append(f"{indent}{marker}")
                    inserted += 1
                continue

            # 2) Instrument all plain `return;` inside the function as early returns
            if stripped == "return;\n":
                marker = ('error_report("BOOT: arm_setup_direct_kernel_boot: '
                          'EARLY return");\n')
                if marker not in file_text:
                    new_lines.append(f"{indent}{marker}")
                    inserted += 1

            # 3) When we touch info->is_linux, log its final value
            if "info->is_linux" in line and "=" in line:
                new_lines.append(line)
                marker = ('error_report("BOOT: arm_setup_direct_kernel_boot: '
                          'FINAL is_linux=%d, entry=0x%" HWADDR_PRIx, '
                          "is_linux, entry);\n")
                if marker not in file_text:
                    new_lines.append(f"{indent}{marker}")
                    inserted += 1
                continue

            # 4) Around qemu_register_reset(do_cpu_reset, ...)
            if "qemu_register_reset" in line and "do_cpu_reset" in line:
                marker = ('error_report("BOOT: arm_load_kernel: Registering '
                          'do_cpu_reset");\n')
                if marker not in file_text:
                    new_lines.append(f"{indent}{marker}")
                    inserted += 1

            # Detect end of function
            if arm_brace_depth <= 0 and "}" in line:
                inside_arm_setup = False

        # ----- Inside do_cpu_reset -----
        if inside_do_cpu_reset:
            do_cpu_brace_depth += line.count("{")
            do_cpu_brace_depth -= line.count("}")

            stripped_do = line.lstrip()
            indent_do = line[: len(line) - len(stripped_do)]

            # Immediately after opening brace of do_cpu_reset, inject call log once
            if "{" in line and do_cpu_brace_depth == 1:
                marker = 'error_report("BOOT: do_cpu_reset called");\n'
                if marker not in file_text:
                    new_lines.append(line)
                    new_lines.append(f"{indent_do}    {marker}")
                    inserted += 1
                    # Already appended current line, continue loop
                    continue

            if do_cpu_brace_depth <= 0 and "}" in line:
                inside_do_cpu_reset = False

        new_lines.append(line)

    return new_lines, inserted


def main() -> None:
    target = os.environ.get("BOOT_C_PATH", str(DEFAULT_BOOT_C_PATH))
    path = Path(target)
    print(f"Injecting BOOT_DEBUG logs into: {path}")

    lines = load_boot_c(path)
    new_lines, inserted = inject_logs(lines)

    if inserted == 0:
        print("No new BOOT_DEBUG logs were inserted (they may already exist).")
    else:
        save_boot_c(path, new_lines)
        print(f"Successfully inserted {inserted} BOOT_DEBUG logs.")


if __name__ == "__main__":
    main()


