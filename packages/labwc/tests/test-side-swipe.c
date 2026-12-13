/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdio.h>
#include "input/side-swipe.h"

int main(void)
{
    struct side_swipe s;
    struct bottom_swipe_box portrait = {0, 0, 768, 1024};
    /* From the left edge: claimed once it goes 24 pixels in, through past a sixth. */
    side_swipe_begin(&s, portrait, 5, 500, 100, true, true);
    assert(s.pending && s.edge == SIDE_SWIPE_LEFT);
    assert(side_swipe_motion(&s, portrait, 20, 502, 150, true) == BOTTOM_WAIT);
    assert(side_swipe_motion(&s, portrait, 40, 505, 200, true) == BOTTOM_CLAIM);
    assert(!side_swipe_released(&s, 100)); /* 95 < 128 */
    assert(side_swipe_released(&s, 140));
    /* From the right edge, the other way. */
    side_swipe_begin(&s, portrait, 765, 500, 100, true, true);
    assert(s.edge == SIDE_SWIPE_RIGHT);
    assert(side_swipe_motion(&s, portrait, 735, 500, 150, true) == BOTTOM_CLAIM);
    assert(side_swipe_released(&s, 600));
    /* Away from the edges, the app's touch. */
    side_swipe_begin(&s, portrait, 60, 500, 100, true, true);
    assert(!s.pending);
    /* A bottom corner is the bottom swipe's. */
    side_swipe_begin(&s, portrait, 5, 1015, 100, true, true);
    assert(!s.pending);
    /* No command for that edge. */
    side_swipe_begin(&s, portrait, 5, 500, 100, false, true);
    assert(!s.pending);
    /* Up or down first: the app scrolls. */
    side_swipe_begin(&s, portrait, 5, 500, 100, true, true);
    assert(side_swipe_motion(&s, portrait, 15, 540, 150, true) == BOTTOM_PASS);
    /* Outwards first, or too slow. */
    side_swipe_begin(&s, portrait, 15, 500, 100, true, true);
    assert(side_swipe_motion(&s, portrait, 1, 500, 150, true) == BOTTOM_PASS);
    side_swipe_begin(&s, portrait, 5, 500, 100, true, true);
    assert(side_swipe_motion(&s, portrait, 40, 500, 1700, true) == BOTTOM_PASS);
    /* Locked meanwhile, or the output changed. */
    side_swipe_begin(&s, portrait, 5, 500, 100, true, true);
    assert(side_swipe_motion(&s, portrait, 40, 500, 200, false) == BOTTOM_CANCEL);
    side_swipe_begin(&s, portrait, 5, 500, 100, true, true);
    struct bottom_swipe_box landscape = {0, 0, 1024, 768};
    assert(side_swipe_motion(&s, landscape, 40, 500, 200, true) == BOTTOM_CANCEL);
    /* An unclaimed swipe never goes through. */
    side_swipe_begin(&s, portrait, 5, 500, 100, true, true);
    assert(!side_swipe_released(&s, 400));
    puts("side swipe: ok");
    return 0;
}
