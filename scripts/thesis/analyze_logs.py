"""
analyze_logs.py — Analiza logova za magistarski rad

Generira:
  - Deskriptivnu statistiku
  - Before vs After poređenje
  - Grafove (matplotlib)
  - Export CSV za Excel/SPSS

Pokretanje:
    python scripts/thesis/analyze_logs.py
    python scripts/thesis/analyze_logs.py --before-csv ./data/before_survey.csv --output ./results
"""

import argparse
import json
import os
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib
matplotlib.use("Agg")  # bez GUI backend-a

import numpy as np
import pandas as pd
from scipy import stats

LOG_PATH = os.getenv("LOG_PATH", "./logs")


# ── Učitavanje logova ────────────────────────────────────────────────

def load_chatbot_logs(log_path: str = LOG_PATH) -> pd.DataFrame:
    """Učitava sve JSONL logove i vraća DataFrame."""
    all_entries = []
    for jsonl_file in sorted(Path(log_path).glob("*.jsonl")):
        with open(jsonl_file, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    entry = json.loads(line)
                    # Flatten rag_metadata
                    rag = entry.pop("rag_metadata", {})
                    llm = entry.pop("llm_metadata", {})
                    entry["retrieved_chunks"] = rag.get("retrieved_chunks", 0)
                    entry["top_similarity_score"] = rag.get("top_similarity_score", 0)
                    entry["fallback_used"] = rag.get("fallback_used", False)
                    entry["model_name"] = llm.get("model_name", "")
                    entry["total_tokens"] = llm.get("total_tokens", 0)
                    all_entries.append(entry)

    if not all_entries:
        print("Nema logova za analizu.")
        return pd.DataFrame()

    df = pd.DataFrame(all_entries)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def simulate_before_data(n: int = 50) -> pd.DataFrame:
    """
    Simulira BEFORE dataset — SAMO za demonstraciju/testiranje skripte.

    UPOZORENJE: ovo su izmišljeni (nasumično generisani) podaci. Rezultati
    dobijeni s njima NE SMIJU se koristiti u magistarskom radu ni u publikaciji.
    """
    np.random.seed(42)
    return pd.DataFrame({
        "response_time_seconds": np.random.normal(600, 200, n).clip(60, 1800),  # ~10 min
        "resolved": np.random.choice([True, False], n, p=[0.60, 0.40]),
        "user_rating": np.random.choice([1, 2, 3, 4, 5], n, p=[0.05, 0.15, 0.35, 0.30, 0.15]),
        "group": ["before"] * n,
    })


# ── Statistički testovi ──────────────────────────────────────────────

def t_test_response_time(before: pd.Series, after: pd.Series) -> dict:
    """Independent samples t-test za prosječno vrijeme odgovora."""
    t_stat, p_value = stats.ttest_ind(before, after)
    return {
        "test": "Independent t-test",
        "metric": "Response time (sekunde)",
        "before_mean": round(before.mean(), 2),
        "after_mean": round(after.mean(), 2),
        "t_statistic": round(t_stat, 3),
        "p_value": round(p_value, 6),
        "significant": p_value < 0.05,
    }


def chi_square_resolution(before_resolved: pd.Series, after_resolved: pd.Series) -> dict:
    """Chi-square test za stopu riješenih upita."""
    n_before = len(before_resolved)
    n_after = len(after_resolved)
    before_res = before_resolved.sum()
    after_res = after_resolved.sum()

    table = [
        [before_res, n_before - before_res],
        [after_res, n_after - after_res],
    ]
    chi2, p_value, dof, _ = stats.chi2_contingency(table)
    return {
        "test": "Chi-square",
        "metric": "Resolution rate",
        "before_rate": round(before_res / n_before, 3),
        "after_rate": round(after_res / n_after, 3),
        "chi2_statistic": round(chi2, 3),
        "p_value": round(p_value, 6),
        "dof": dof,
        "significant": p_value < 0.05,
    }


def mann_whitney_ratings(before: pd.Series, after: pd.Series) -> dict:
    """Mann-Whitney U test za ocjene zadovoljstva."""
    u_stat, p_value = stats.mannwhitneyu(after, before, alternative="greater")
    return {
        "test": "Mann-Whitney U",
        "metric": "User rating (1–5)",
        "before_median": before.median(),
        "after_median": after.median(),
        "before_mean": round(before.mean(), 2),
        "after_mean": round(after.mean(), 2),
        "u_statistic": round(u_stat, 1),
        "p_value": round(p_value, 6),
        "significant": p_value < 0.05,
    }


# ── Grafovi ──────────────────────────────────────────────────────────

def plot_before_after(before_df: pd.DataFrame, after_df: pd.DataFrame, output_dir: str):
    """Generiše poređenje grafova BEFORE vs AFTER."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle("IBU Chatbot — Before vs After poređenje", fontsize=14, fontweight="bold")

    colors = {"before": "#e74c3c", "after": "#2ecc71"}

    # 1. Histogram response time
    axes[0].hist(
        before_df["response_time_seconds"] / 60,
        bins=20, alpha=0.7, color=colors["before"], label="BEFORE (FAQ/manual)"
    )
    axes[0].axvline(
        after_df["response_time_seconds"].mean() / 60,
        color=colors["after"], linestyle="--", linewidth=2,
        label=f"AFTER sredina ({after_df['response_time_seconds'].mean():.1f}s)"
    )
    axes[0].set_xlabel("Vrijeme odgovora (minute)")
    axes[0].set_ylabel("Frekvencija")
    axes[0].set_title("Distribucija vremena odgovora")
    axes[0].legend()

    # 2. Resolution rate
    metrics = ["BEFORE", "AFTER"]
    rates = [
        before_df["resolved"].mean() * 100,
        after_df["resolved"].mean() * 100,
    ]
    bars = axes[1].bar(metrics, rates, color=[colors["before"], colors["after"]], width=0.5)
    axes[1].set_ylabel("Resolution rate (%)")
    axes[1].set_title("Stopa riješenih upita")
    axes[1].set_ylim(0, 100)
    for bar, rate in zip(bars, rates):
        axes[1].text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1,
            f"{rate:.1f}%",
            ha="center", fontweight="bold"
        )

    # 3. Zadovoljstvo
    before_ratings = before_df["user_rating"].dropna()
    after_ratings = after_df["user_rating"].dropna()
    x = np.arange(1, 6)
    width = 0.35
    before_counts = [sum(before_ratings == i) for i in range(1, 6)]
    after_counts = [sum(after_ratings == i) for i in range(1, 6)]
    axes[2].bar(x - width / 2, before_counts, width, label="BEFORE", color=colors["before"], alpha=0.8)
    axes[2].bar(x + width / 2, after_counts, width, label="AFTER", color=colors["after"], alpha=0.8)
    axes[2].set_xlabel("Ocjena (1–5)")
    axes[2].set_ylabel("Broj odgovora")
    axes[2].set_title("Distribucija ocjena zadovoljstva")
    axes[2].set_xticks(x)
    axes[2].legend()

    plt.tight_layout()
    save_path = output_path / "before_after_comparison.png"
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Graf sačuvan: {save_path}")


def plot_response_time_series(after_df: pd.DataFrame, output_dir: str):
    """Graf response time tokom vremena."""
    if after_df.empty or "timestamp" not in after_df.columns:
        return

    output_path = Path(output_dir)
    fig, ax = plt.subplots(figsize=(12, 4))

    after_df_sorted = after_df.sort_values("timestamp")
    ax.plot(
        after_df_sorted["timestamp"],
        after_df_sorted["response_time_seconds"],
        alpha=0.5, color="#3498db", linewidth=0.8
    )
    ax.axhline(
        after_df_sorted["response_time_seconds"].mean(),
        color="#e74c3c", linestyle="--",
        label=f"Prosjek: {after_df_sorted['response_time_seconds'].mean():.2f}s"
    )
    ax.set_xlabel("Datum/Vrijeme")
    ax.set_ylabel("Response time (sekunde)")
    ax.set_title("Chatbot — Response time tokom pilota")
    ax.legend()

    plt.tight_layout()
    save_path = output_path / "response_time_series.png"
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Graf sačuvan: {save_path}")


def plot_category_distribution(after_df: pd.DataFrame, output_dir: str):
    """Pie chart kategorija pitanja."""
    output_path = Path(output_dir)

    # Pokušaj izvući kategorije iz source_documents
    categories: dict[str, int] = {}
    if "source_documents" in after_df.columns:
        for docs in after_df["source_documents"].dropna():
            if isinstance(docs, list):
                for doc in docs:
                    if isinstance(doc, dict):
                        cat = doc.get("category", "ostalo")
                        categories[cat] = categories.get(cat, 0) + 1

    if not categories:
        return

    fig, ax = plt.subplots(figsize=(8, 6))
    labels = list(categories.keys())
    sizes = list(categories.values())
    ax.pie(sizes, labels=labels, autopct="%1.1f%%", startangle=90)
    ax.set_title("Raspodjela kategorija pitanja")

    plt.tight_layout()
    save_path = output_path / "category_distribution.png"
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  Graf sačuvan: {save_path}")


# ── Glavni izvještaj ─────────────────────────────────────────────────

def print_report(before_df: pd.DataFrame, after_df: pd.DataFrame):
    """Ispisuje kompletni statistički izvještaj."""
    print("\n" + "=" * 60)
    print("  IBU CHATBOT — STATISTIČKI IZVJEŠTAJ")
    print("=" * 60)

    print(f"\nUzorak:")
    print(f"  BEFORE (baseline): {len(before_df)} interakcija")
    print(f"  AFTER (chatbot):   {len(after_df)} interakcija")

    print("\n[1] DESKRIPTIVNA STATISTIKA")
    print("-" * 40)
    for label, df in [("BEFORE", before_df), ("AFTER", after_df)]:
        rt = df["response_time_seconds"]
        print(f"\n  {label}:")
        print(f"    Response time — mean: {rt.mean():.2f}s, median: {rt.median():.2f}s, std: {rt.std():.2f}s")
        print(f"    Resolution rate: {df['resolved'].mean()*100:.1f}%")
        ratings = df["user_rating"].dropna()
        if len(ratings) > 0:
            print(f"    Zadovoljstvo — mean: {ratings.mean():.2f}, median: {ratings.median():.1f}")

    print("\n[2] STATISTIČKI TESTOVI")
    print("-" * 40)

    t_result = t_test_response_time(
        before_df["response_time_seconds"], after_df["response_time_seconds"]
    )
    print(f"\n  T-test (Response time):")
    print(f"    BEFORE mean: {t_result['before_mean']}s | AFTER mean: {t_result['after_mean']}s")
    print(f"    t = {t_result['t_statistic']}, p = {t_result['p_value']}")
    print(f"    {'✓ Statistički značajno (p < 0.05)' if t_result['significant'] else '✗ Nije statistički značajno'}")

    chi_result = chi_square_resolution(before_df["resolved"], after_df["resolved"])
    print(f"\n  Chi-square (Resolution rate):")
    print(f"    BEFORE: {chi_result['before_rate']*100:.1f}% | AFTER: {chi_result['after_rate']*100:.1f}%")
    print(f"    χ² = {chi_result['chi2_statistic']}, p = {chi_result['p_value']}")
    print(f"    {'✓ Statistički značajno (p < 0.05)' if chi_result['significant'] else '✗ Nije statistički značajno'}")

    before_ratings = before_df["user_rating"].dropna()
    after_ratings = after_df["user_rating"].dropna()
    if len(before_ratings) > 0 and len(after_ratings) > 0:
        mw_result = mann_whitney_ratings(before_ratings, after_ratings)
        print(f"\n  Mann-Whitney U (Zadovoljstvo):")
        print(f"    BEFORE median: {mw_result['before_median']} | AFTER median: {mw_result['after_median']}")
        print(f"    U = {mw_result['u_statistic']}, p = {mw_result['p_value']}")
        print(f"    {'✓ Statistički značajno (p < 0.05)' if mw_result['significant'] else '✗ Nije statistički značajno'}")

    print("\n" + "=" * 60)


def main():
    parser = argparse.ArgumentParser(description="IBU Chatbot — Analiza logova")
    parser.add_argument("--log-path", default=LOG_PATH)
    parser.add_argument("--output", default="./results", help="Direktorij za rezultate")
    parser.add_argument("--before-csv", default=None,
                        help="CSV sa stvarnim BEFORE podacima (kolone: response_time_seconds, "
                             "resolved, user_rating)")
    parser.add_argument("--simulate-before", action="store_true", default=False,
                        help="DEMO: simuliraj BEFORE dataset (izmišljeni podaci — ne za tezu!)")
    args = parser.parse_args()

    print("Učitavam chatbot logove (AFTER dataset)...")
    after_df = load_chatbot_logs(args.log_path)

    if after_df.empty:
        print("Nema logova. Pokreni chatbot i prikupi podatke prije analize.")
        return

    print(f"Pronađeno {len(after_df)} interakcija.\n")

    # BEFORE dataset — samo stvarni podaci, osim ako je simulacija eksplicitno tražena
    before_df = None
    if args.before_csv:
        print(f"Učitavam BEFORE dataset: {args.before_csv}")
        before_df = pd.read_csv(args.before_csv)
    elif args.simulate_before:
        print("!" * 60)
        print("  UPOZORENJE: BEFORE podaci su SIMULIRANI (izmišljeni).")
        print("  Ne koristiti rezultate u tezi ni u publikaciji!")
        print("!" * 60)
        before_df = simulate_before_data(n=max(50, len(after_df)))
    else:
        print("Nema BEFORE podataka — before/after poređenje se preskače.")
        print("(Za stvarno poređenje proslijedi --before-csv.)")

    Path(args.output).mkdir(parents=True, exist_ok=True)
    if before_df is not None:
        print_report(before_df, after_df)

    # Grafovi
    print("\nGeneriram grafove...")
    if before_df is not None:
        plot_before_after(before_df, after_df, args.output)
    plot_response_time_series(after_df, args.output)
    plot_category_distribution(after_df, args.output)

    # Export CSV
    csv_path = Path(args.output) / "after_dataset.csv"
    after_df.drop(columns=["source_documents"], errors="ignore").to_csv(csv_path, index=False)
    print(f"  CSV export: {csv_path}")

    print(f"\n✓ Analiza završena. Rezultati u: {args.output}/")


if __name__ == "__main__":
    main()
