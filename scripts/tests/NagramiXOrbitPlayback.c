#include <assert.h>
#include <math.h>

// PRODUCTION_SAMPLER

int main(void) {
    assert(NXPages == 6 && NXFrames == 96 && NXRate == 30 && NXOrbitFrames == 31);
    for (int page = 0; page < NXPages; ++page) {
        for (int n = 0; n < NXFrames; ++n) {
            NXOrbitSample sample = NXOrbitFrame(page, page, page, (n + 0.1) / NXRate, 0);
            assert(sample.index == n && sample.distance == 0);
        }
        assert(NXOrbitFrame(page, page, page, 90, 0).index == NXFrames - 1);
        assert(NXOrbitFrame(page, page, page, 0, 1).index == NXPoster);
        assert(NXOrbitFrame(NXPages, page, page, 1, 0).index == -1);
        for (int direction = -1; direction <= 1; direction += 2) {
            int next = page + direction;
            if (next < 0 || next >= NXPages) continue;
            for (int step = 0; step <= 320; ++step) {
                double position = page + direction * step / 320.0;
                int active = 0;
                for (int track = 0; track < NXPages; ++track) {
                    NXOrbitSample sample = NXOrbitFrame(track, position, page, 1.5, 0);
                    if (sample.index >= 0) {
                        ++active;
                        assert(track == next || track == page);
                        assert(fabs(sample.distance) <= 1);
                        assert(track == page ? sample.index == 45 : sample.index <= 9);
                    }
                    int still = NXOrbitFrame(track, position, page, 1.5, 1).index;
                    assert(still == (track == (int)round(position) ? NXPoster : -1));
                }
                assert(active == 1 || active == 2);
                assert(NXOrbitFrame(NXPages, position, page, 1.5, 1).index == -1);
                int arc = NXOrbitFrame(NXPages, position, page, 1.5, 0).index;
                assert(arc >= -1 && arc < NXOrbitFrames);
                if (step == 160) assert(arc == 15);
            }
            // No frame jump at handoff, or on cancelling a partial drag.
            assert(NXOrbitFrame(next, next, page, 1.5, 0).index ==
                   NXOrbitFrame(next, next, next, 9.0 / NXRate, 0).index);
            assert(NXOrbitFrame(page, page, page, 1.5, 0).index == 45);
        }
    }
}
