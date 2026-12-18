#!/bin/bash

# Slurm job options (name, compute nodes, job time)
#SBATCH --job-name=sched_phaseA
#SBATCH --time=00:20:00
#SBATCH --exclusive
#SBATCH --nodes=1
#SBATCH --tasks-per-node=1
#SBATCH --cpus-per-task=288

#SBATCH --account=m26ext-s3013670
# We use the "standard" partition as we are running on CPU nodes
#SBATCH --partition=standard
# We use the "short" QoS as our runtime is less than20 mins 
#SBATCH --qos=short

set -euo pipefail

# Submit this script from CW2/C.
cd "$SLURM_SUBMIT_DIR"

# Use the Cray compiler environment for this experiment.
# The supplied Makefile uses cc -O3 -fopenmp.
# Force a rebuild to avoid reusing objects from another compiler.
make -B solver1

export OMP_PLACES=cores
export OMP_PROC_BIND=close
export OMP_DYNAMIC=false

echo "Compiler:"
cc --version
echo "Job ID: $SLURM_JOB_ID"
echo "Allocated CPUs: $SLURM_CPUS_PER_TASK"
echo "=========================================================="
echo "Solver_1 (Recursive): Strong Scaling (1 to 36 Threads) with Cray (DEPTH)"
echo "=========================================================="
echo ""
echo ""

for depth in 4 6 8 10 12 14 16; do
    export TASK_DEPTH="$depth"

    for threads in 1 2 4 6 12 24 36; do
        export OMP_NUM_THREADS="$threads"
        echo "=========================================================="
        echo "--- Running with $OMP_NUM_THREADS Threads ---"
        echo "=========================================================="
        echo ""

        for repeat in 1 2 3; do
            echo "BEGIN depth=$depth threads=$threads repeat=$repeat"

            srun ./solver1

            echo "END depth=$depth threads=$threads repeat=$repeat"
            echo "=========================================================="
            echo ""
        done
        echo ""
    done
    echo "=========================================================="
    echo ""
done

echo "Evaluation complete."