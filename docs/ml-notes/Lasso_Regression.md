# Lasso Regression, Explained Simply

## Intuition first

Lasso has the same starting problem as ridge: too many features, or features that don't really matter, cause the model to overfit and become unstable.

Ridge's fix was "shrink everyone a little." Lasso's fix is more aggressive: "shrink everyone, and if some features aren't pulling their weight, cut them off completely, set their coefficient to exactly zero."

Think of it like cleaning out a closet. Ridge says "let's fold everything smaller so it takes up less space, but keep every item." Lasso says "let's actually throw out the stuff we don't need." The result is a leaner model that only keeps the features that genuinely matter, everything else gets zeroed out.

This means lasso doesn't just fight overfitting, it also does **feature selection** for you, automatically.

## The math

Lasso changes the loss function similarly to ridge, but uses a different kind of penalty:

```
Loss(β) = ||y - Xβ||² + λ Σ|βᵢ|
```

Compare to ridge: `λ Σβᵢ²`

The difference looks small (squared vs absolute value) but it has a huge consequence. Let's see why.

## Why absolute value behaves so differently (the geometry)

Picture two coefficients, β₁ and β₂, on a graph.

- **Ridge's constraint** (`β₁² + β₂² ≤ t`) is a **circle**. It's smooth, no sharp corners.
- **Lasso's constraint** (`|β₁| + |β₂| ≤ t`) is a **diamond**. It has sharp corners sitting right on the axes.

Now imagine the "best fit" solution (from plain OLS) as an ellipse expanding outward from its center until it just touches the constraint shape.

- With the circle (ridge), that ellipse will almost always touch the circle at some point where both β₁ and β₂ are nonzero, because a circle has no flat edges or points that favor an axis.
- With the diamond (lasso), the ellipse is much more likely to touch a **corner** of the diamond, and the corners sit exactly on the axes (where one of the coefficients is 0).

That's the entire mechanical reason lasso can produce exact zeros and ridge can't. It's a geometric consequence of using absolute value instead of squares.

## Why there's no clean formula (the working, mechanically)

For ridge, we could take a derivative and solve directly, because squaring is smooth everywhere, you can always find its slope.

Absolute value (`|βᵢ|`) has a kink at zero. It's not differentiable there. That means you can't just take a derivative, set it to zero, and solve algebraically like we did for ridge.

So lasso is solved iteratively, most commonly with an algorithm called **coordinate descent**. Here's roughly how it works:

1. Fix all coefficients except one, say β₁.
2. Ask: "given everyone else stays fixed, what's the best value for β₁ alone?"
3. There's a neat trick here: for a single coefficient, you can compute what its "ideal" OLS value would be, then apply something called a **soft-thresholding** function:
   - If that ideal value is smaller than λ, snap it to exactly zero.
   - Otherwise, shrink it toward zero by λ.
4. Move to the next coefficient (β₂), repeat the same process.
5. Cycle through all coefficients repeatedly until nothing changes much (convergence).

This "shrink or zero it out" step (soft-thresholding) is the direct mathematical fingerprint of that diamond corner we saw geometrically. It's literally implementing "if this feature's contribution is weak, kill it."

## Putting it together

| | Ridge | Lasso |
|---|---|---|
| Penalty | β² (smooth) | \|β\| (has a kink at 0) |
| Shape of constraint | Circle | Diamond (corners on axes) |
| Can zero out coefficients? | No | Yes |
| Solvable with algebra directly? | Yes, closed-form | No, needs iterative methods (coordinate descent) |
| What it's really doing | Calming down every feature a bit | Deciding which features deserve to exist in the model at all |

## When you'd reach for lasso, in plain terms

- You suspect a lot of your features are just noise, and you want the model to figure out which ones matter
- You want a simpler, more interpretable model with fewer active features
- You're okay with a bit more computation (iterative solving) in exchange for automatic feature selection

You'd lean back toward ridge if your features are all correlated with each other and genuinely useful, since lasso tends to arbitrarily pick one from a correlated group and zero out the rest, which can feel unstable if that "winner" changes across different samples of your data.
