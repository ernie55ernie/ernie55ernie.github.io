---
layout: post
title: "Cars on the Road: Poisson Probability Over Time"
description: "If the chance of seeing at least one car on a highway in 20 minutes is 609/625, what is it for 5 minutes? A Poisson process solution."
date: 2025-05-20
category: quantitative interview
---

### The Puzzle

You’re told that the probability of seeing **at least one** car on a highway during **any 20-minute** interval is:

\\[
p_{20} = \frac{609}{625}
\\]

Assuming car arrivals are uniform and follow a **Poisson process**, what is the probability of seeing **at least one** car in a **5-minute** interval?

<iframe title="Poisson Process: 20 Minutes to 5 Minutes" src="{{ site.baseurl }}/assets/poisson_process_from_20_minutes_to_5_minutes.html" width="100%" height="800px" style="border:none; border-radius: 12px; margin: 20px 0; overflow: hidden; box-shadow: 0 4px 12px rgba(0,0,0,0.1);"></iframe>

---

## Step 1: Use Poisson Properties

In a Poisson process, the number of arrivals in time \\( t \\) follows the distribution:

\\[
P(\text{no arrivals in } t) = e^{-\lambda t}
\\]

So:

\\[
P(\geq 1 \text{ in } t) = 1 - e^{-\lambda t}
\\]

Given:

\\[
1 - e^{-20\lambda} = \frac{609}{625}
\\]

Solve for \\( \lambda \\):

\\[
e^{-20\lambda} = 1 - \frac{609}{625} = \frac{16}{625}
\\]

Take logs:

\\[
-20\lambda = \ln\left(\frac{16}{625}\right)
\Rightarrow \lambda = -\frac{1}{20} \ln\left(\frac{16}{625}\right)
\\]

---

## Step 2: Compute \\( p_5 \\)

\\[
p_5 = 1 - e^{-5\lambda} = 1 - \left(e^{-20\lambda}\right)^{1/4}
= 1 - \left(\frac{16}{625}\right)^{1/4}
\\]

Calculate:

\\[
\left(\frac{16}{625}\right)^{1/4} = \frac{2}{5}
\\]

So:

\\[
p_5 = 1 - \frac{2}{5} = \boxed{\frac{3}{5}}
\\]

---

## Final Answer

\\[
\boxed{\frac{3}{5}}
\\]

---

## Reference

* [1] [Poisson Process in Continuous Time](https://en.wikipedia.org/wiki/Poisson_point_process)