# Sources and reused material

## SplitMix64

The random transition in **src/simulation.cpp** uses the algorithm and constants in [Sebastiano Vigna’s SplitMix64 implementation](https://prng.di.unimi.it/splitmix64.c). Per-trial seeding, bounded draws, and simulation integration are implemented here.

Original notice:

> Written in 2015 by Sebastiano Vigna (vigna@acm.org).
>
> To the extent possible under law, the author has dedicated all copyright and related and neighboring rights to this software to the public domain worldwide.
>
> Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted.
>
> THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

## References

- [OpenMP 5.2 specification](https://www.openmp.org/wp-content/uploads/OpenMP-API-Specification-5-2.pdf): scheduling, barriers, and thread-local timer semantics. Used APIs are available in OpenMP 4.5.
- [PokerStars hand comparison rules](https://www.pokerstars.com/poker/games/rules/hand-rankings/comparing-poker-hands/): best five cards, kickers, and split pots.
- [MSYS2 environments](https://www.msys2.org/docs/environments/): Windows setup.
- The user-supplied project vision and Parallel Processing Programming Project brief define scope and course requirements.

The interface uses system fonts and suit characters. No images, icon libraries, frontend framework, or hand-evaluation package is bundled.
