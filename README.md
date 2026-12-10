
# CISC 3320 Final Project – PyShell OS

## Student Information

- Name: Shuojie Li
- Course: CISC 3320 – Operating Systems
- Instructor: Professor Swann Thantsin
- Semester: Fall 2026

## Project Overview

PyShell OS is a Python-based user-space shell that integrates
operating system concepts from HW2 through HW6.

The project combines process management, CPU scheduling,
concurrency, memory management, and a persistent toy file
system into one interactive command-line environment.

## Features

- Shell commands and background processes
- Job control: jobs, fg, bg, stop, and kill
- FCFS, Priority, and Round Robin scheduling
- Producer-consumer pipeline using threads
- Memory allocation and output buffer management
- Real process memory monitoring using /proc
- Toy file system with persistent storage
- Command history, aliases, and job logs

## Project Structure

| File | Description |
| --- | --- |
| pyshell.py | Main shell and subsystem integration |
| allocator.py | Memory allocation and management |
| toyfs.py | Persistent toy file system |
| test_allocator.py | Memory allocator unit tests |
| test_toyfs.py | File system unit tests |
| README.md | Project documentation |
| Design_Document.pdf | System design report |
| Reflection.pdf | Project reflection |
| Integration_Proposal.pdf | Project integration plan |
| .gitignore | Git ignore configuration |

The disk.img file is generated automatically and is not
included in the Git repository.

## Requirements

- Debian Linux
- Python 3.10 or higher
- No external Python packages required

The project was tested using Debian Linux under WSL.

## How to Run

Open a Linux terminal in the project directory and run:

```bash
python3 pyshell.py
```

To exit PyShell, enter:

```text
exit
```

## Unit Tests

Run the following command from the Linux terminal:

```bash
python3 -m unittest -v
```

All 17 allocator and file system unit tests passed.

- Memory allocator: 9 tests passed
- Toy file system: 8 tests passed

## System Architecture

The project contains three main modules:

- pyshell.py manages commands, processes, scheduling,
  concurrency, and subsystem integration.
- allocator.py manages memory allocation, memory release,
  placement policies, and fragmentation.
- toyfs.py manages files, directories, inodes, data blocks,
  and persistent storage.

The shell creates real Linux processes and collects their
output using threads. Temporary output chunks are managed
using the memory allocator. The collected output is then
stored in the toy file system as job logs.

## Concurrency Design

The shell uses threads to collect process output and
support multiple background processes.

Shared resources are protected using locks and
thread-safe queues.

- The shared job state is protected by a lock.
- The pending scheduling queue uses queue.Queue.
- Memory allocator operations are synchronized.
- File system operations are protected by a lock.
- The producer-consumer pipeline uses a bounded queue.

These mechanisms help prevent unsafe access to shared
resources.

## Reproduction Commands

The following commands demonstrate the five operating
system subsystems.

Run these commands inside PyShell unless otherwise stated.

### 1. Start PyShell

Run from the Linux terminal:

```bash
python3 pyshell.py
```

### 2. Shell and Process Management

```text
echo hello
sleep 300 &
jobs
memstat
```

Use the job ID displayed by the jobs command.

```text
stop <job_id>
bg <job_id>
kill <job_id>
jobs
```

Create another background process:

```text
sleep 20 &
jobs
fg <new_job_id>
jobs
```

Replace `<job_id>` and `<new_job_id>` with the actual
job IDs displayed by the shell.

The stop and bg commands demonstrate process suspension
and resumption. The kill command terminates a process,
and fg waits for a job in the foreground.

### 3. FCFS Scheduling

```text
queue 1 echo Job_A
queue 2 echo Job_B
queue 3 echo Job_C
schedule fcfs
```

FCFS executes jobs in their arrival order.

The scheduler reports measured initial waiting time
and turnaround time.

### 4. Priority Scheduling

```text
queue 3 echo Low
queue 1 echo High
queue 2 echo Medium
schedule priority
```

Smaller priority numbers represent higher priority.

Expected execution order:

```text
High
Medium
Low
```

### 5. Round Robin Scheduling

```text
queue 1 sleep 2
queue 2 sleep 3
schedule rr
```

Round Robin uses a time slice of 100 milliseconds.

Linux signals are used to pause and resume processes.

The scheduler reports initial waiting time and
turnaround time.

### 6. Concurrency

```text
sleep 30 &
sleep 40 &
sleep 50 &
jobs
pipeline 1000
```

Multiple background processes can run concurrently.

The pipeline uses a producer and a consumer connected
through a bounded thread-safe queue.

The observed pipeline results were:

```text
Produced: 1000
Consumed: 1000
Checksum: 332833500
```

The checksum is calculated by adding the squares of
the numbers from 0 through 999.

### 7. Memory Management

While the background processes are still running, enter:

```text
memstat
```

The memstat command displays:

- Total memory pool size
- Used memory
- Free memory
- Number of free memory holes
- Memory fragmentation
- Real process memory usage from /proc

The simulated memory pool contains 65536 bytes.

Temporary process output chunks are allocated from the
memory pool and released after being copied into the
collected output buffer.

The memory pool returned to 65536 free bytes during
testing.

### 8. Toy File System

```text
ls /logs
cat /logs/job<job_id>
alias hi=echo hello
hi
cat /etc/aliases
history
fsstat
fsck
```

Replace `<job_id>` with the ID of an existing completed
job that has a saved log.

The toy file system stores real information generated
by the shell.

| Path | Description |
| --- | --- |
| /history | Command history |
| /logs | Process output logs |
| /etc/aliases | User-defined aliases |

The virtual disk contains:

- Total disk size: 65536 bytes
- Block size: 256 bytes
- Total blocks: 256
- Total inodes: 64

The fsstat command displays file system statistics.

The fsck command checks file system consistency.

### 9. Persistence After Restart

First, create and verify an alias and a job log:

```text
alias hi=echo hello
hi
echo Persistence_Test
history
ls /logs
cat /etc/aliases
fsstat
fsck
exit
```

Restart PyShell from the Linux terminal:

```bash
python3 pyshell.py
```

Verify the previously saved information:

```text
history
hi
cat /etc/aliases
ls /logs
cat /logs/job<job_id>
fsstat
fsck
exit
```

Replace `<job_id>` with the ID of a completed job
created before restarting PyShell.

Command history, aliases, and job logs should remain
available after restarting the program.

Process IDs, job IDs, memory usage, scheduling times,
and file system statistics may vary between runs.

## Testing Results

The project was tested using Debian Linux under WSL.

| Test | Observed Result |
| --- | --- |
| Allocator unit tests | 9 passed |
| File system unit tests | 8 passed |
| Background processes | Multiple processes running |
| Foreground job | Completed |
| Process termination | Completed |
| FCFS scheduling | Basic execution completed |
| Priority scheduling | Correct priority order |
| Round Robin scheduling | Basic execution completed |
| Pipeline produced | 1000 items |
| Pipeline consumed | 1000 items |
| Pipeline checksum | 332833500 |
| Free memory pool | 65536 bytes |
| Command history persistence | Verified |
| Alias persistence | Verified |
| Job log persistence | Verified |
| File system consistency | True |

The project passed all 17 unit tests.

Basic integration testing was completed for all five
operating system subsystems.

The complete stop-and-resume sequence is provided as
a reproduction example but was not separately verified
during the recorded integration tests.

## Known Limitations

- PyShell runs in user space rather than kernel space.
- Round Robin reports initial waiting time rather than
  cumulative ready-queue waiting time.
- Processes may run briefly before receiving their
  first stop signal.
- The pipeline demonstrates producer-consumer behavior
  rather than general shell pipes.
- Temporary output allocations are released after each
  chunk is copied, rather than being retained until the
  entire job log is written.
- Individual job logs are limited to 18944 bytes.
- The file system supports a limited number of inodes
  and data blocks.
- File system writes may fail when the disk is full.
- Interactive external programs are not supported.
- Crash-safe disk writes are not guaranteed.
- Testing was performed under WSL Debian rather than
  a VirtualBox Debian virtual machine.
- Exhaustive concurrency stress testing was not performed.

## Conclusion

PyShell OS demonstrates how different operating system
components can work together in a single system.

The project integrates real process execution, scheduling,
concurrency, memory management, and persistent storage.

It provides a practical demonstration of the operating
system concepts covered throughout CISC 3320.

## Acknowledgments

This project reuses HW5 and HW6 modules and adapts
operating system concepts from HW2, HW3, and HW4.

Course lectures and homework materials provided the
foundation for the project.

ChatGPT was used to assist with code integration,
debugging, testing guidance, and documentation.
