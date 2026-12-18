#include <math.h> 
#include <stdio.h>
#include <stdlib.h>
#include <omp.h> 
#include "function.h" 

#define MAXQUEUE 10000

struct Interval {
    double left; // left boundary 
    double right; // right boundary
    double tol; // tolerance
    double f_left; // function value at left boundary
    double f_mid; // function value at midpoint 
    double f_right; // function value at right boundary
}; 

struct Queue { 
    struct Interval entry[MAXQUEUE];  // array of queue entries
    int top; // index of last entry 
}; 

// add an interval to the queue 
void enqueue (struct Interval interval, struct Queue *queue_p){
     
     if (queue_p->top == MAXQUEUE - 1) {
	printf("Maximum queue size exceeded - exiting\n"); 
	exit(1);
     } 
     queue_p->top++;
     queue_p->entry[queue_p->top].left = interval.left;
     queue_p->entry[queue_p->top].right = interval.right;
     queue_p->entry[queue_p->top].tol = interval.tol;
     queue_p->entry[queue_p->top].f_left = interval.f_left;
     queue_p->entry[queue_p->top].f_mid = interval.f_mid;
     queue_p->entry[queue_p->top].f_right = interval.f_right;
}

// extract last interval from queue 
struct Interval dequeue (struct Queue *queue_p) {

     if (queue_p->top == -1) {
	printf("Attempt to extract from empty queue - exiting\n"); 
	exit(1);
     } 

     struct Interval interval;

     interval.left = queue_p->entry[queue_p->top].left;
     interval.right = queue_p->entry[queue_p->top].right;
     interval.tol = queue_p->entry[queue_p->top].tol;
     interval.f_left = queue_p->entry[queue_p->top].f_left;
     interval.f_mid = queue_p->entry[queue_p->top].f_mid;
     interval.f_right = queue_p->entry[queue_p->top].f_right;
     queue_p->top--;

     return interval;
}

// initialise queue
void init (struct Queue * queue_p) {
    queue_p->top = -1;
}

// return whether queue is empty 
int isempty (struct Queue * queue_p) {
    return (queue_p->top == -1);
}

// get current number of queue entries 
int size (struct Queue * queue_p) {
    return (queue_p->top + 1);
}

int try_dequeue(struct Queue *queue_p, omp_lock_t *lock_p, struct Interval *interval_p)
{
    int found = 0;

    omp_set_lock(lock_p);

    if(!isempty(queue_p))
    {
        *interval_p = dequeue(queue_p);
        found = 1;
    }

    omp_unset_lock(lock_p);

    return found;

}


double simpson(double (*func)(double), struct Queue * queue_p)
{
   double quad = 0.0; 
   
   int capacity  = omp_get_max_threads();

   struct Queue *queues =
        malloc((size_t)capacity * sizeof(*queues));

    omp_lock_t *locks =
        malloc((size_t)capacity * sizeof(*locks));

    if (queues == NULL || locks == NULL) {
        fprintf(stderr, "Failed to allocate queues or locks\n");
        free(queues);
        free(locks);
        exit(EXIT_FAILURE);
    }
    
    for(int i=0;i<capacity;i++)
    {
        init(&queues[i]);
        omp_init_lock(&locks[i]);
    }

    queues[0] = *queue_p;

    long long outstanding = size(queue_p);

    #pragma omp parallel default(none) shared(func, queues, locks, outstanding) reduction(+:quad)
    {
        int tid = omp_get_thread_num();
        int nthreads = omp_get_num_threads();

        // keep working until queue is empty 
        while (1) {

            struct Interval interval;
            int have_work = 0;

            for(int offset=0;offset<nthreads;offset++)
            {
                int victim = (tid+offset) % nthreads;

                if(try_dequeue(&queues[victim], &locks[victim] , &interval))
                {
                    have_work=1;
                    break;
                }
            }

            if(!have_work)
            {
                long long remaining;

                #pragma omp atomic read
                remaining = outstanding;

                if(remaining == 0)
                {
                    break;
                }

                continue;
            }

        // Already have function values at left and right boundaries and midpoint 
        // Now evaluate function at one-qurter and three-quarter points 
            double h = interval.right - interval.left;   
            double c = (interval.left + interval.right)/2.0; 
            double d = (interval.left + c)/2.0; 
            double e = (c + interval.right)/2.0; 
            double fd = func(d); 
            double fe = func(e); 

        // Calculate integral estimates using 3 and 5 points respectively 
            double q1 = h/6.0 * (interval.f_left + 4.0 * interval.f_mid + interval.f_right); 
            double q2 = h/12.0 * (interval.f_left + 4.0*fd + 2.0*interval.f_mid + 4.0*fe + interval.f_right);

            int accpeted = (fabs(q2-q1) < interval.tol) || ((interval.right-interval.left) < 1.0e-12);

            
            if (accpeted){
            // Tolerance is met, add to total 
            quad +=  q2 + (q2 - q1)/15.0; 
            }
            else {
            // Tolerance is not met, split interval in two and add both halves to queue
            struct Interval i1,i2; 

            i1.left = interval.left; 
            i1.right = c; 
            i1.tol = interval.tol; 
            i1.f_left = interval.f_left; 
            i1.f_mid = fd; 
            i1.f_right = interval.f_mid; 

                
            i2.left = c; 
            i2.right = interval.right; 
            i2.tol = interval.tol; 
            i2.f_left = interval.f_mid; 
            i2.f_mid = fe; 
            i2.f_right = interval.f_right; 
            
            #pragma omp atomic update
            outstanding +=2;

                omp_set_lock(&locks[tid]);

                enqueue(i1, &queues[tid]);
                enqueue(i2, &queues[tid]);

                omp_unset_lock(&locks[tid]);

            } 

            #pragma omp atomic update
            outstanding -= 1;
        }
    }

    for (int i = 0; i < capacity; i++) {
        omp_destroy_lock(&locks[i]);
    }

    free(locks);
    free(queues);
   
   return quad; 
}

int main(void) 
{

    struct Queue queue; 
    struct Interval whole; 

// Initialise queue
    init(&queue);

    double start = omp_get_wtime(); 

// Add initial interval to the queue 
    whole.left = 0.0; 
    whole.right = 10.0; 
    whole.tol = 1e-06; 
    whole.f_left = func1(whole.left); 
    whole.f_right = func1(whole.right); 
    whole.f_mid = func1((whole.left+whole.right)/2.0); 

    enqueue(whole, &queue); 

// Call queue-based quadrature routine
    double quad = simpson(func1, &queue); 
    double time = omp_get_wtime() - start;
    printf("Work Stealing Method\n");
    printf("Result = %e\n", quad); 
    printf("Time(s) = %f\n", time); 
} 
