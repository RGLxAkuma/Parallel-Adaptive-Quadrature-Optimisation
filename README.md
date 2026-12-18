# Parallel Adaptive Quadrature with OpenMP

An HPC project exploring the performance of three parallel implementations of adaptive Simpson's quadrature in C. The project investigates task granularity, thread synchronisation, dynamic load balancing and strong scaling on the Cirrus supercomputer.

**Academic context:** MSc Computer Science, Threaded Programming coursework (2026), completed under the guidance of Dr Mark Bull.

**Technologies:** C, OpenMP, GNU Make, Slurm, Cirrus HPC, Cray CCE and GCC.

## Implementations

The supplied numerical algorithm integrates a computationally expensive function over `[0, 10]`, with an interval tolerance of `1e-6`. It compares Simpson's quadrature estimates and recursively subdivides intervals that need further refinement.

| Implementation      | Source             | Parallelisation strategy                                                                                             |
| ------------------- | ------------------ | -------------------------------------------------------------------------------------------------------------------- |
| Recursive tasking   | `solver1.c`        | OpenMP tasks, `taskwait` and a configurable recursion-depth cutoff to limit task creation                            |
| Single shared queue | `solver2_Single.c` | Shared LIFO queue, critical regions, an active-work counter and an OpenMP reduction                                  |
| Work stealing       | `solver2.c`        | Per-thread queues and locks, stealing from other threads, atomic outstanding-work accounting and an OpenMP reduction |

The queue-based solvers use explicit synchronisation to coordinate work distribution and detect global completion. Function evaluation takes place outside queue locks, and the supplied function implementation in `function.c` is preserved.

## Performance results

Strong-scaling experiments were conducted on Cirrus with 1, 2, 4, 6, 12, 24 and 36 OpenMP threads using Cray CCE 19.0.0 and GCC 14.2.1, both with `-O3 -fopenmp`. Threads were bound to cores using `OMP_PLACES=cores` and `OMP_PROC_BIND=close`.

The following results use the median of three runs from the final logs. Speedup is measured against the one-thread runtime of the same implementation, compiler and cutoff.

| Implementation             | Compiler | 1 thread (s) | 36 threads (s) |    Speedup |
| -------------------------- | -------- | -----------: | -------------: | ---------: |
| Recursive tasks (depth 12) | Cray     |      18.7727 |         0.5263 | **35.67×** |
| Recursive tasks (depth 12) | GNU      |      21.5076 |         1.0721 |     20.06× |
| Single shared queue        | Cray     |      18.8324 |         2.9224 |      6.44× |
| Single shared queue        | GNU      |      21.5447 |         4.6622 |      4.62× |
| Work stealing              | Cray     |      18.7711 |         0.6549 |     28.66× |
| Work stealing              | GNU      |      21.5226 |         0.6462 | **33.31×** |

- The Cray recursive task implementation achieved approximately **99.1% parallel efficiency** at 36 threads with a cutoff of 12.
- Depth studies covered cutoffs from 4 to 16 in increments of two. Limiting task creation substantially improved high-thread-count performance compared with the experiments without a cutoff.
- The shared-queue implementation showed a scaling bottleneck at higher thread counts, consistent with contention on the queue's critical region.
- Work stealing improved 36-thread runtime over the shared queue by approximately **4.46× with Cray** and **7.21× with GNU**.
- All final runs reported the same integral at the logged precision (`-1.699471e-01`).

Raw benchmark logs and Excel summaries are available in [Solver 1 Logs](<Solver 1 Logs/Parallel/Final>) and [Solver 2 Logs](<Solver 2 Logs>), including individual repetitions, median runtimes, speedup and efficiency.

## Build and run

Use a Linux environment with an OpenMP-capable C compiler supporting the `masked` construct (OpenMP 5.1), GNU Make and the mathematics library. Build all three implementations under separate executable names from the project directory.

```bash
cc -O3 -fopenmp solver1.c function.c -lm -o solver1
cc -O3 -fopenmp solver2_Single.c function.c -lm -o solver2_single
cc -O3 -fopenmp solver2.c function.c -lm -o solver2_steal
```

The supplied Makefile also builds `solver1` and the work-stealing `solver2` executable with `make -B`.

```bash
export OMP_NUM_THREADS=36
export OMP_PLACES=cores
export OMP_PROC_BIND=close
export OMP_DYNAMIC=false

TASK_DEPTH=12 ./solver1
./solver2_single
./solver2_steal
```

`TASK_DEPTH` controls how far recursive OpenMP tasks are created. The default is 12, and setting it to 0 runs the recursive calculation without explicit tasks. Numerical subdivision continues according to the original quadrature acceptance condition.

## Reproducing the benchmarks on Cirrus

The repository includes Slurm scripts for the depth studies and strong-scaling experiments. Configure the account, resource allocation, partition and QoS for your own HPC allocation. GNU scripts switch compiler environments using `module swap PrgEnv-cray PrgEnv-gnu`.

The original solver2 scripts both build `solver2.c`. To benchmark the single-queue implementation from this repository snapshot, change their build command to `cc -O3 -fopenmp solver2_Single.c function.c -lm -o solver2_single` and their run command to `srun ./solver2_single`. The work-stealing scripts can use the existing `solver2` target. Submit the jobs from the project directory, for example:

```bash
sbatch solver1_depth_cray.slurm
sbatch solver2_steal_cray.slurm
```

Run jobs that rebuild the same executable sequentially, or use separate build directories. The archived no-cutoff logs were collected with task creation enabled throughout numerical recursion. The current `solver1.c` has a configurable cutoff, so the archived no-cutoff scripts require adjustment to reproduce that experimental condition.

## Acknowledgements

Developed as part of the Threaded Programming coursework for the MSc in Computer Science under the guidance of Dr Mark Bull. The original serial quadrature codes and function evaluation routine were supplied with the coursework. The parallel implementations and performance experiments build upon that material.
