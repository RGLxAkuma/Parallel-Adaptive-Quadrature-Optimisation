# Makefile for Coursework Part 2

#
# C compiler and options for Cray
#
CC=     cc -O3 -fopenmp
LIB=    -lm

#
# C compiler and options for GNU 
#
#CC=     cc -O3 -fopenmp
#LIB=	-lm

#
# Object files
#

OBJ1=    solver1.o function.o

OBJ2=    solver2.o function.o

#
# Compile
#

all: solver1 solver2 

solver1:   $(OBJ1)
	$(CC) -o $@ $(OBJ1) $(LIB)

solver2:   $(OBJ2)
	$(CC) -o $@ $(OBJ2) $(LIB)

.c.o:
	$(CC) -c $<

#
# Clean out object files and the executable.
#
clean:
	rm *.o solver1 solver2
