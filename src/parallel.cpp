#include "poker.hpp"

#include <omp.h>

namespace poker {
Result parallel(const Prepared& prepared, const Options& options) {
    struct alignas(64) Partial { Tally tally; Worker worker; };
    std::vector<Partial> partials(static_cast<std::size_t>(options.workers));
    const auto count = static_cast<std::int64_t>(prepared.scenario.trials);
    const auto previous_dynamic = omp_get_dynamic();
    omp_sched_t previous_schedule;
    int previous_chunk = 0;
    omp_get_schedule(&previous_schedule, &previous_chunk);
    omp_set_dynamic(0);
    omp_set_schedule(options.mode == Mode::dynamic_schedule ? omp_sched_dynamic : omp_sched_static,
                     options.mode == Mode::dynamic_schedule ? options.chunk : 0);
    int actual_workers = 0;
    #pragma omp parallel num_threads(options.workers) shared(partials, actual_workers, prepared)
    {
        const int id = omp_get_thread_num();
        #pragma omp single
        actual_workers = omp_get_num_threads();
        Tally local;
        const double start = omp_get_wtime();
        #pragma omp for schedule(runtime) nowait
        for (std::int64_t index = 0; index < count; ++index)
            trial(prepared, static_cast<std::uint64_t>(index), local);
        const double loop_end = omp_get_wtime();
        #pragma omp barrier
        const double barrier_end = omp_get_wtime();
        partials[id].tally = local;
        partials[id].worker = {id, local.completed, (loop_end - start) * 1000,
                              (barrier_end - loop_end) * 1000};
    }
    omp_set_schedule(previous_schedule, previous_chunk);
    omp_set_dynamic(previous_dynamic);
    Result result;
    for (int id = 0; id < actual_workers; ++id) {
        result.tally.add(partials[id].tally);
        result.workers.push_back(partials[id].worker);
    }
    return result;
}
} // namespace poker
