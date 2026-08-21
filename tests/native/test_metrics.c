#include <assert.h>
#include <stdint.h>

#include "metrics.h"

static void test_empty_window(void)
{
    metric_window_t window;
    metric_snapshot_t snapshot;
    metric_window_init(&window);
    assert(!metric_window_snapshot(&window, &snapshot));
}

static void test_percentiles(void)
{
    metric_window_t window;
    metric_snapshot_t snapshot;
    metric_window_init(&window);
    for (uint32_t value = 1U; value <= 100U; ++value) {
        metric_window_record(&window, value);
    }
    assert(metric_window_snapshot(&window, &snapshot));
    assert(snapshot.count == 100U);
    assert(snapshot.minimum == 1U);
    assert(snapshot.maximum == 100U);
    assert(snapshot.mean == 50U);
    assert(snapshot.p50 == 50U);
    assert(snapshot.p95 == 95U);
    assert(snapshot.p99 == 99U);
}

static void test_rolling_window(void)
{
    metric_window_t window;
    metric_snapshot_t snapshot;
    metric_window_init(&window);
    for (uint32_t value = 1U; value <= 300U; ++value) {
        metric_window_record(&window, value);
    }
    assert(metric_window_snapshot(&window, &snapshot));
    assert(snapshot.count == METRIC_WINDOW_CAPACITY);
    assert(snapshot.minimum == 45U);
    assert(snapshot.maximum == 300U);
    assert(snapshot.mean == 172U);
}

int main(void)
{
    test_empty_window();
    test_percentiles();
    test_rolling_window();
    return 0;
}
