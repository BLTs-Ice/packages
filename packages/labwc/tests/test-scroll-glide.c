/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <math.h>
#include <string.h>
#include "input/scroll-glide.h"

/* A finger scroll of N moves of STEP px every 10 ms from MS; returns the end time. */
static uint32_t
swipe(struct scroll_glide_axis *a, uint32_t ms, int n, double step)
{
	for (int i = 0; i < n; i++) {
		scroll_glide_move(a, ms, step, i == 0);
		ms += 10;
	}
	return ms - 10;
}

static double
glide_distance(struct scroll_glide_axis *a)
{
	double moved = 0;
	while (a->gliding) {
		moved += scroll_glide_step(a, 0.008);
	}
	return moved;
}

int main(void)
{
	struct scroll_glide_axis a;
	memset(&a, 0, sizeof(a));

	/* 20 px every 10 ms: a 2000 px/s flick glides on at that speed, the same way. */
	uint32_t end = swipe(&a, 1000, 20, 20);
	double v = scroll_glide_release(&a, end);
	assert(fabs(v - 2000) < 1);
	assert(a.gliding);
	/* It cruises for 0.4 s: nearly all of its speed is kept. */
	double moved = 0;
	for (int i = 0; i < 50; i++) {
		moved += scroll_glide_step(&a, 0.008);
	}
	assert(a.velocity > 2000 * 0.7 && a.velocity < 2000);
	/* Then it brakes and stops below 15 px/s. */
	moved += glide_distance(&a);
	assert(!a.gliding && a.velocity == 0);
	assert(moved > 1000 && moved < 3000);

	/* The other way: negative. */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 20, -20);
	assert(scroll_glide_release(&a, end) < -1999);

	/* A finger that stopped before it lifted flicks nothing. */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 20, 20);
	scroll_glide_move(&a, end + 90, 0.5, false);
	assert(scroll_glide_release(&a, end + 100) == 0);
	assert(!a.gliding);
	/* Nor does the roll of a lifting finger after a rest. */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 20, 20);
	scroll_glide_move(&a, end + 300, 6, false);
	assert(scroll_glide_release(&a, end + 310) == 0);

	/* A finger that slowed down before it lifted flicks nothing: fast (4000 px/s), then slow. */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 10, 40);
	for (int i = 1; i <= 5; i++) {
		scroll_glide_move(&a, end + 10 * i, 3, false);
	}
	assert(scroll_glide_release(&a, end + 50) == 0);
	/* Nor one at less than half its top speed (4000, then 1500 px/s). */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 10, 40);
	for (int i = 1; i <= 5; i++) {
		scroll_glide_move(&a, end + 10 * i, 15, false);
	}
	assert(scroll_glide_release(&a, end + 50) == 0);
	/* Still fast when it leaves (4000, then 2500 px/s): it glides at its end speed. */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 10, 40);
	for (int i = 1; i <= 5; i++) {
		scroll_glide_move(&a, end + 10 * i, 25, false);
	}
	assert(fabs(scroll_glide_release(&a, end + 50) - 2500) < 1);
	/* A Magic Mouse reports no movement for its last 20-30 ms: a flick still counts... */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 20, 20);
	assert(fabs(scroll_glide_release(&a, end + 30) - 2000) < 1);
	/* ...but not a finger that rested longer before it lifted. */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 20, 20);
	assert(scroll_glide_release(&a, end + 100) == 0);
	/* Too slow to be a flick: 900 px/s. */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 20, 9);
	assert(scroll_glide_release(&a, end) == 0);

	/* Flicks in a row build speed: the second adds the first's, the third its own once more. */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 20, 20);
	assert(fabs(scroll_glide_release(&a, end) - 2000) < 1);
	end = swipe(&a, end + 300, 20, 20);
	assert(fabs(scroll_glide_release(&a, end) - 4000) < 1);
	end = swipe(&a, end + 300, 20, 20);
	assert(fabs(scroll_glide_release(&a, end) - 8000) < 1);
	/* Too late, or the other way: no chain. */
	end = swipe(&a, end + 800, 20, 20);
	assert(fabs(scroll_glide_release(&a, end) - 2000) < 1);
	end = swipe(&a, end + 300, 20, -20);
	assert(fabs(scroll_glide_release(&a, end) + 2000) < 1);

	/* No speed limit; a fast glide brakes harder. */
	memset(&a, 0, sizeof(a));
	end = swipe(&a, 1000, 10, 200);
	assert(fabs(scroll_glide_release(&a, end) - 20000) < 1);
	assert(glide_distance(&a) > 8000);
	return 0;
}
