#include "metrics.h"

#include <limits.h>
#include <string.h>

static void insertion_sort(uint32_t *values, uint16_t count)
{
    for (uint16_t index = 1U; index < count; ++index) {
        const uint32_t candidate = values[index];
        uint16_t position = index;
        while ((position > 0U) && (values[position - 1U] > candidate)) {
            values[position] = values[position - 1U];
            --position;
        }
        values[position] = candidate;
    }
}

static uint32_t percentile(const uint32_t *sorted, uint16_t count, uint32_t numerator)
{
    uint32_t rank = ((uint32_t)count * numerator + 99U) / 100U;
    if (rank > 0U) {
        --rank;
    }
    return sorted[rank];
}

void metric_window_init(metric_window_t *window)
{
    if (window == NULL) {
        return;
    }
    memset(window, 0, sizeof(*window));
    window->minimum = UINT32_MAX;
}

void metric_window_record(metric_window_t *window, uint32_t value)
{
    if (window == NULL) {
        return;
    }
    if (window->count == METRIC_WINDOW_CAPACITY) {
        window->total -= window->samples[window->write_index];
    } else {
        ++window->count;
    }
    window->samples[window->write_index] = value;
    window->write_index = (uint16_t)((window->write_index + 1U) % METRIC_WINDOW_CAPACITY);
    window->total += value;

    if (value < window->minimum) {
        window->minimum = value;
    }
    if (value > window->maximum) {
        window->maximum = value;
    }
}

bool metric_window_snapshot(const metric_window_t *window, metric_snapshot_t *snapshot)
{
    uint32_t sorted[METRIC_WINDOW_CAPACITY];
    if ((window == NULL) || (snapshot == NULL) || (window->count == 0U)) {
        return false;
    }

    memcpy(sorted, window->samples, (size_t)window->count * sizeof(sorted[0]));
    insertion_sort(sorted, window->count);

    snapshot->minimum = sorted[0];
    snapshot->maximum = sorted[window->count - 1U];
    snapshot->mean = (uint32_t)(window->total / window->count);
    snapshot->p50 = percentile(sorted, window->count, 50U);
    snapshot->p95 = percentile(sorted, window->count, 95U);
    snapshot->p99 = percentile(sorted, window->count, 99U);
    snapshot->count = window->count;
    return true;
}
