from itertools import combinations

import pandas as pd
from geopy.distance import geodesic
from scipy import stats

from ..answer import Answer, CannotAnswer
from ..data import daily_counts, trap_locations

# One degree of latitude is at least 110.5 km, so a larger gap than this is never within 1 km.
MAX_LAT_GAP_PER_KM = 1 / 110.5


def adjacent_traps(data: pd.DataFrame, max_km: float = 1) -> pd.DataFrame:
    """Every pair of traps no further apart than `max_km`."""
    pairs = []
    for a, b in combinations(trap_locations(data).itertuples(index=False), 2):
        if abs(a.Lat - b.Lat) > max_km * MAX_LAT_GAP_PER_KM:
            continue
        distance = geodesic((a.Lat, a.Long), (b.Lat, b.Long)).kilometers
        if distance <= max_km:
            pairs.append({"Trap A": a.Name, "Trap B": b.Name, "Distance (km)": distance})
    return pd.DataFrame(pairs, columns=["Trap A", "Trap B", "Distance (km)"])


def anova_between_pairs(data: pd.DataFrame, pairs: pd.DataFrame):
    """One-way ANOVA with the pooled counts of each pair as a group."""
    counts = dict(list(data.groupby("Name")["Counts"]))
    return stats.f_oneway(
        *[pd.concat([counts[a], counts[b]]) for a, b in zip(pairs["Trap A"], pairs["Trap B"])]
    )


def compare_within_pairs(
    data: pd.DataFrame, pairs: pd.DataFrame, min_days: int = 7
) -> pd.DataFrame:
    """Wilcoxon signed-rank test on the daily catches of the two traps in each pair.

    Pairs that ran together on fewer than `min_days` days are left out.
    """
    daily = daily_counts(data).pivot(index="Date", columns="Name", values="Counts")
    rows = []
    for pair in pairs.to_dict("records"):
        shared = daily[[pair["Trap A"], pair["Trap B"]]].dropna()
        if len(shared) < min_days:
            continue
        a, b = shared[pair["Trap A"]], shared[pair["Trap B"]]
        p = stats.wilcoxon(a, b).pvalue if (a != b).any() else 1.0
        rows.append(
            pair
            | {
                "Shared days": len(shared),
                "Mean daily A": a.mean(),
                "Mean daily B": b.mean(),
                "Adjusted p": p,
            }
        )
    if not rows:
        raise CannotAnswer(f"No neighbouring traps ran together on at least {min_days} days.")
    comparison = pd.DataFrame(rows).sort_values("Adjusted p", ignore_index=True)
    comparison["Adjusted p"] = (comparison["Adjusted p"] * len(rows)).clip(upper=1)
    return comparison


def answer(data: pd.DataFrame, max_km: float = 1) -> Answer:
    pairs = adjacent_traps(data, max_km)
    if pairs.empty:
        raise CannotAnswer(f"No two traps in this dataset stand within {max_km} km of each other.")

    comparison = compare_within_pairs(data, pairs)
    different = int((comparison["Adjusted p"] < 0.05).sum())
    together = "all" if len(comparison) == len(pairs) else len(comparison)
    notes = [
        "Each pair is compared with a Wilcoxon signed-rank test on daily catches, with p-values "
        "adjusted for the number of pairs (Bonferroni). Catches on consecutive days are related, "
        "so treat the p-values as indicative."
    ]
    if len(pairs) > 1:
        anova = anova_between_pairs(data, pairs)
        p = "p < 0.001" if anova.pvalue < 0.001 else f"p = {anova.pvalue:.3f}"
        notes.append(
            f"A one-way ANOVA over the pairs gives F = {anova.statistic:.1f}, {p}. It "
            "pools the two traps of a pair, so it shows that pairs differ from one another, not "
            "that neighbours do."
        )
    silent = _silent_traps(comparison)
    if silent:
        notes.append(
            f"Traps that caught nothing on the days compared, so may have been faulty: {silent}."
        )
    return Answer(
        f"{'In some cases' if different else 'No'}. {len(pairs)} pairs of traps stand within "
        f"{max_km} km of each other, and {together} of them ran together for at least a "
        f"week. In {different or 'none'} of those the daily catches differ significantly."
        if len(pairs) > 1
        else f"{'Yes' if different else 'No'}. Only one pair of traps stands within {max_km} km "
        f"of each other, and its daily catches {'' if different else 'do not '}differ "
        "significantly.",
        notes,
        tables={"Neighbouring pairs": comparison},
    )


def _silent_traps(comparison: pd.DataFrame) -> str:
    """The traps with no catch at all among the pairs that differ significantly."""
    different = comparison[comparison["Adjusted p"] < 0.05]
    silent = {
        trap
        for side in "AB"
        for trap in different.loc[different[f"Mean daily {side}"] == 0, f"Trap {side}"]
    }
    return ", ".join(map(str, sorted(silent)))
