#ifndef METRICS_H
#define METRICS_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define METRIC_WINDOW_CAPACITY 256U

typedef struct {
    uint32_t samples[METRIC_WINDOW_CAPACITY];
    uint64_t total;
    uint32_t minimum;
    uint32_t maximum;
    uint16_t count;
    uint16_t write_index;
} metric_window_t;

typedef struct {
    uint32_t minimum;
    uint32_t maximum;
    uint32_t mean;
    uint32_t p50;
    uint32_t p95;
    uint32_t p99;
    uint16_t count;
} metric_snapshot_t;

void metric_window_init(metric_window_t *window);
void metric_window_record(metric_window_t *window, uint32_t value);
bool metric_window_snapshot(const metric_window_t *window, metric_snapshot_t *snapshot);

#endif
