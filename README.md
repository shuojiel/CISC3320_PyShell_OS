
# CISC 3320 Final Project – PyShell OS

## Student Information

- Name: Shuojie Li
- Course: CISC 3320 – Operating Systems
- Instructor: Professor Swann Thantsin
- Semester: Fall 2026

## Project Overview

PyShell OS is a Python-based user-space shell that integrates
operating system concepts from HW2 through HW6.

## Features

- Shell commands and background processes
- Job control: jobs, fg, bg, stop, and kill
- FCFS, Priority, and Round Robin scheduling
- Producer-consumer pipeline using threads
- Memory allocation and output buffer management
- Real process memory monitoring
- Toy file system with persistent storage
- Command history, aliases, and job logs

## Requirements

- Debian Linux
- Python 3.10 or higher
- No external Python packages required

## How to Run

```bash
python3 pyshell.py
```

## Unit Tests

```bash
python3 -m unittest -v
```

All 17 allocator and file system unit tests passed.

## Example Commands

```text
echo hello
sleep 30 &
jobs
memstat
queue 1 echo Job_A
queue 2 echo Job_B
schedule fcfs
pipeline 1000
alias hi=echo hello
hi
history
ls /logs
fsstat
fsck
exit
```

## Testing Results

- FCFS, Priority, and Round Robin completed basic execution tests.
- Multiple background processes ran concurrently.
- The pipeline produced and consumed 1000 items.
- The pipeline checksum was 332833500.
- The memory pool returned to 65536 free bytes.
- History, aliases, and job logs survived a restart.
- File system consistency checks returned True.

Testing was performed using Debian under WSL.

## Known Limitations

- Round Robin reports initial waiting time rather than
  cumulative ready-queue waiting time.
- Process startup may occur briefly before the first stop signal.
- The pipeline demonstrates producer-consumer behavior,
  not general shell pipes.
- Job logs are limited to 18944 bytes.
- The file system supports a limited number of inodes and blocks.
- Interactive external programs are not supported.
- Crash-safe disk writes are not guaranteed.

## Acknowledgments

The project reuses HW5 and HW6 modules and adapts concepts
from HW2, HW3, and HW4. ChatGPT was used to assist with
integration, debugging, testing guidance, and documentation.
