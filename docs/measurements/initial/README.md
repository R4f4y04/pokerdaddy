# Initial measurement record

These files contain the first complete benchmark matrix from the Windows development machine. There are 42 measured runs with matching integer outcomes, using the command recorded in **metadata.json**.

Hardware is an Intel Core i7-6820HQ with four physical cores and eight logical processors. The build used GCC 15.2.0, OpenMP 4.5, and Release optimization.

The browser automation had finished before this matrix ran. The local HTTP server was idle. CPU affinity, power mode, battery/AC state, and unrelated background activity were not controlled. Preserve all raw samples, including unusual measurements, when writing the report.

The first implementation was uncommitted when measured. **git_head_before_run** identifies the preceding vision-document commit. SHA-256 hashes identify the engine source used; the later header change only added a precondition comment. Command paths are normalized for portability.

These files record measurements and their provenance. The team should write its own comparisons and interpretation in the final report.
