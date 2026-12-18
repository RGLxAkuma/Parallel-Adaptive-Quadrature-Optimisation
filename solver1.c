#include <math.h> 
#include <omp.h> 
#include <stdio.h>
#include "function.h" 

#include <stdlib.h>
#include <errno.h>
#include <limits.h>


struct Interval {
    double left; // left boundary 
    double right; // right boundary 
    double tol; // tolerance 
    double f_left; // function value at left boundary  
    double f_mid; // function value at midpoint 
    double f_right; //function value at right boundary 
}; 


double simpson(double (*func)(double), struct Interval interval, int depth, int max_depth)
{

// Already have function evaluations at each end of the interval and in the middle
// Now get function values at one-quarter and three-quarter points 
      double h = interval.right - interval.left;   
      double c = (interval.left + interval.right)/2.0; 
      double d = (interval.left + c)/2.0; 
      double e = (c + interval.right)/2.0; 
      double fd = func(d); 
      double fe = func(e); 

// Compute integral estimates using 3 and 5 points respectively
      double q1 = h/6.0 * (interval.f_left + 4.0 * interval.f_mid + interval.f_right); 
      double q2 = h/12.0 * (interval.f_left + 4.0 * fd + 2.0 * interval.f_mid + 4.0 * fe + interval.f_right);


      if ( (fabs(q2-q1) < interval.tol) || ((interval.right-interval.left) < 1.0e-12) ){
	 // Tolerance is met, return 
	 return  q2 + (q2 - q1)/15.0; 
      }
      else {
	 // Tolerance is not met, split interval in two and make recursive calls
	 struct Interval i1,i2; 
	 double quad1, quad2; 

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

     if (depth < max_depth) {
        #pragma omp task default(none) firstprivate(func, i1, depth, max_depth) shared(quad1)
        quad1 = simpson(func, i1, depth + 1, max_depth);  

        #pragma omp task default(none) firstprivate(func, i2, depth, max_depth) shared(quad2)
        quad2 = simpson(func, i2, depth + 1, max_depth);  

        #pragma omp taskwait
     }
     else
     {
        quad1 = simpson(func, i1, depth + 1, max_depth);
        quad2 = simpson(func, i2, depth + 1, max_depth);
     }
	 
     
	 return quad1 + quad2; 
    } 
}



int main(void) 
{
    int max_depth = 12;  /* Default cutoff */
    const char *setting = getenv("TASK_DEPTH");

    if (setting != NULL) {
        char *end;
        errno = 0;
        long value = strtol(setting, &end, 10);

        if (errno != 0 || end == setting || *end != '\0' ||
            value < 0 || value > INT_MAX) {
            fprintf(stderr, "TASK_DEPTH must be a non-negative integer\n");
            return EXIT_FAILURE;
        }

        max_depth = (int)value;
    }

    struct Interval whole; 
    double quad; 

    double start = omp_get_wtime(); 

// Create initial interval 
    whole.left = 0.0; 
    whole.right = 10.0; 
    whole.tol = 1e-06; 
    whole.f_left = func1(whole.left); 
    whole.f_right = func1(whole.right); 
    whole.f_mid = func1((whole.left+whole.right)/2.0); 

    #pragma omp parallel default(none) shared(whole, quad, max_depth)
    {
//  Call recursive quadrature routine
        #pragma omp masked
        quad = simpson(func1, whole, 0 , max_depth); 
    }
    double time = omp_get_wtime() - start; 

    printf("Task depth = %d\n", max_depth);
    printf("Result = %e\n", quad); 
    printf("Time(s) = %f\n", time); 
} 
