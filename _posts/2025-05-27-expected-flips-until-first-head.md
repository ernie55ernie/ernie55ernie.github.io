---
layout: post
title: "Expected Flips Until First Head"
description: "How many flips does it take on average to get the first head, with a fair coin and with a coin that lands heads with probability p? The geometric distribution."
date: 2025-05-27
category: quantitative interview
---

We consider two versions of the problem:

1. The coin is **fair**.
2. The coin is **biased**, with probability \\( p \\) of heads.

<iframe title="Expected Flips Until First Head" src="{{ site.baseurl }}/assets/expected_flips_until_first_head.html" width="100%" height="800px" style="border:none; border-radius: 12px; margin: 20px 0; overflow: hidden; box-shadow: 0 4px 12px rgba(0,0,0,0.1);"></iframe>

---

### Part 1: Fair Coin

Let \\( X \\) be the number of flips until the first head. Since the coin is fair:

\\[
P(\text{Head}) = \frac{1}{2}
\\]

Then \\( X \sim \text{Geometric}(p = \frac{1}{2}) \\). The expectation is:

\\[
\mathbb{E}[X] = \frac{1}{p} = \frac{1}{1/2} = \boxed{2}
\\]

---

### Part 2: Biased Coin (Probability of Head = \\( p \\))

Now \\( X \sim \text{Geometric}(p) \\), where:

\\[
P(X = k) = (1 - p)^{k - 1} p
\\]

Then the expected number of flips is:

\\[
\mathbb{E}[X] = \frac{1}{p}
\\]

So the smaller \\( p \\) is, the longer you expect to wait for a head.

---

## Conclusion

- For a fair coin: \\( \boxed{2} \\) expected flips
- For a biased coin with \\( P(\text{Head}) = p \\): \\( \boxed{\frac{1}{p}} \\) expected flips

# Reference

* [1] [Geometric distribution](https://en.wikipedia.org/wiki/Geometric_distribution)