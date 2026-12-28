from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parent
REVIEWS_PATH = ROOT / "All_Beauty.jsonl.gz"
METADATA_PATH = ROOT / "full-00000-of-00001.parquet"
OUTPUT_DIR = ROOT / "hasil_amazon_beauty"
OUTPUT_DIR.mkdir(exist_ok=True)
MIN_PRODUCT_REVIEWS = 20

TOPIC_PATTERNS = {
    "Kinerja/efektivitas": (
        r"\b(?:work(?:s|ed|ing)?|effective|effectiveness|function(?:s|ality)?|"
        r"underpowered|anemic|results?|stays? put|long.{0,15}dry)\b"
    ),
    "Kualitas/kondisi": (
        r"\b(?:quality|rough|flimsy|broken|defect(?:ive)?|poor|misspell(?:ed|ing)?|"
        r"matted|wrong|damaged|bad purchase|old product)\b"
    ),
    "Tampilan/kesesuaian": (
        r"\b(?:size|color|colour|shade|cute|design|fit|look|style|misspell(?:ed|ing)?)\b"
    ),
    "Tekstur/penggunaan": (
        r"\b(?:texture|rough|sticky|greasy|soft|smooth|dry|application|apply|"
        r"easy to style|matted|feel|consistency)\b"
    ),
    "Aroma": r"\b(?:smell(?:s|ed|ing)?|scent|fragrance|odor|odour|aroma|perfume)\b",
    "Harga/nilai": (
        r"\b(?:price|prices|expensive|cheap|cost|worth|value|affordable|overpriced)\b"
    ),
    "Kemasan/pengiriman": (
        r"\b(?:packag(?:e|ed|ing)|shipped|shipping|arrived|delivery|"
        r"leak(?:ed|ing)?|container|dispenser)\b"
    ),
}

MANUAL_AUDIT_LABELS = {
    "c74742f63f7994b280818a3f62023cdba6aabc1af5c5ae534413e91144a9c8cc": {
        "Kualitas/kondisi",
        "Tampilan/kesesuaian",
    },
    "1b5b570ea6db66ed7724a079fb81425fd6feef5a2d626bd62bde93c47c19f9f6": {
        "Kualitas/kondisi",
        "Tekstur/penggunaan",
    },
    "bf2df87d79ee5920fc9fe4f446704c0c98564a977f3f33ad27f1b85cc60b893b": {
        "Kinerja/efektivitas",
        "Kualitas/kondisi",
    },
    "26c12a71282a76c8e7b732d3151c3743dd4c8ecc3127838f7a5dd8397b3c70b2": {
        "Tampilan/kesesuaian",
    },
    "f60c115a7198b80d740baa9c7b1b352c21f1ab25bb5ac220a3ae4474a690b87a": {
        "Kinerja/efektivitas",
        "Tampilan/kesesuaian",
    },
    "9b33c6bc50437afef53dea3375c7c351cfc8a7580a15feda46b7c7871506aba1": {
        "Kualitas/kondisi",
        "Harga/nilai",
    },
    "ddac950dd09b050c5a0c2dacf7a3cb9121ddc59b3a5eb8fad1d92ac01ccb7ac0": {
        "Kinerja/efektivitas",
        "Tekstur/penggunaan",
    },
    "e2085f8d048c72eb35679d393ea32919f7bf5ea4b452d03d20e6de364a7e2aa3": {
        "Kualitas/kondisi",
        "Aroma",
        "Tekstur/penggunaan",
    },
    "a30921024356183c2dfb786c4dbbefa87718454eff5bda757c4ee6db6686267d": {
        "Tampilan/kesesuaian",
    },
    "05961a9cca41fc3680946921f48d6b614041b288c2c8ccd44aaaf2342c7f80e3": {
        "Kemasan/pengiriman",
    },
    "edefbf175e965b9516de30473368174d2118319982feecdfdc5823baaa621b1c": {
        "Kualitas/kondisi",
    },
    "468a416092bb7270abcad33bcb86fde2fdc998fd38a35c915d1e0ce548658df9": {
        "Tampilan/kesesuaian",
    },
    "f89bbddce6f9ba0c5304ae3b61517d46512c83b917fc864538c951689d5af7c5": {
        "Kualitas/kondisi",
    },
    "d4a51ceb35f7fe70629ea83c05c43dad6c95ea5f17ecc80e2234093dc89ef11d": {
        "Kinerja/efektivitas",
        "Tampilan/kesesuaian",
    },
    "58d4b6e09f43e3afb4b3b8cad3d9256558f35ab84976a1ed2a0879755ba92df6": {
        "Kinerja/efektivitas",
        "Harga/nilai",
    },
    "52db2ef5d9aa9d52ba6ea49186ba634223ad49def59ba99d983a7b7c435a07a0": {
        "Kinerja/efektivitas",
        "Tekstur/penggunaan",
    },
}


def load_deduplicated_reviews():
    records = []
    seen_hashes = set()
    raw_count = 0
    exact_duplicates = 0
    with gzip.open(REVIEWS_PATH, "rt", encoding="utf-8") as stream:
        for line in stream:
            raw_count += 1
            raw_record = json.loads(line)
            canonical = json.dumps(
                raw_record, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            )
            review_key = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            if review_key in seen_hashes:
                exact_duplicates += 1
                continue
            seen_hashes.add(review_key)
            records.append(
                {
                    "review_key": review_key,
                    "rating": raw_record.get("rating"),
                    "review_title": raw_record.get("title"),
                    "text": raw_record.get("text"),
                    "asin": raw_record.get("asin"),
                    "parent_asin": raw_record.get("parent_asin") or raw_record.get("asin"),
                    "user_id": raw_record.get("user_id"),
                    "timestamp": raw_record.get("timestamp"),
                    "helpful_vote": raw_record.get("helpful_vote"),
                    "verified_purchase": raw_record.get("verified_purchase"),
                }
            )
    return pd.DataFrame(records), raw_count, exact_duplicates


def main():
    reviews, raw_count, exact_duplicates = load_deduplicated_reviews()
    meta = pq.read_table(
        METADATA_PATH,
        columns=[
            "parent_asin",
            "main_category",
            "title",
            "average_rating",
            "rating_number",
            "price",
            "store",
        ],
    ).to_pandas()
    meta = meta.drop_duplicates("parent_asin", keep="first")
    reviews["timestamp"] = pd.to_datetime(reviews["timestamp"], unit="ms", utc=True)
    reviews["rating"] = pd.to_numeric(reviews["rating"], errors="coerce")
    reviews["helpful_vote"] = pd.to_numeric(reviews["helpful_vote"], errors="coerce")
    reviews["negative"] = reviews["rating"].le(2)
    reviews["positive"] = reviews["rating"].ge(4)
    reviews["analysis_text"] = (
        reviews["review_title"].fillna("").astype(str)
        + ". "
        + reviews["text"].fillna("").astype(str)
    ).str.lower()
    reviews["year"] = reviews["timestamp"].dt.year
    for name, pattern in TOPIC_PATTERNS.items():
        reviews[f"topic_{name}"] = reviews["analysis_text"].str.contains(
            pattern, regex=True, na=False
        )

    review_products = set(reviews["parent_asin"].dropna())
    metadata_products = set(meta["parent_asin"].dropna())
    join_coverage = len(review_products & metadata_products) / len(review_products)
    joined = reviews.merge(meta, on="parent_asin", how="left", validate="many_to_one")
    products = aggregate_products(joined)
    products, stability = score_products(products)
    eligible = products[products["review_count"] >= MIN_PRODUCT_REVIEWS].copy()

    topics = summarize_topics(reviews)
    audit_detail = audit_manual_sample(reviews)
    audit_summary = summarize_manual_audit(reviews)
    yearly = summarize_trends(reviews)
    priority = add_priority_topics(eligible, joined)
    response_candidates = reviews.sort_values(
        ["rating", "helpful_vote", "timestamp"],
        ascending=[True, False, False],
        na_position="last",
    ).head(100)
    metrics = make_metrics(
        reviews,
        joined,
        products,
        eligible,
        raw_count,
        exact_duplicates,
        join_coverage,
        metadata_products,
        review_products,
    )

    topics.to_csv(OUTPUT_DIR / "topic_mentions.csv", index=False)
    audit_summary.to_csv(OUTPUT_DIR / "manual_topic_audit_summary.csv", index=False)
    audit_detail.to_csv(OUTPUT_DIR / "manual_topic_audit.csv", index=False)
    yearly.to_csv(OUTPUT_DIR / "yearly_trends.csv", index=False)
    metrics.to_csv(OUTPUT_DIR / "data_quality_and_key_metrics.csv", index=False)
    pd.DataFrame(stability).to_csv(OUTPUT_DIR / "stability_sensitivity.csv", index=False)
    priority.to_csv(OUTPUT_DIR / "top_10_product_priority.csv", index=False)
    products.sort_values("risk_score", ascending=False).to_csv(
        OUTPUT_DIR / "product_risk_all.csv", index=False
    )
    response_candidates[
        [
            "review_key",
            "parent_asin",
            "rating",
            "timestamp",
            "helpful_vote",
            "verified_purchase",
            "review_title",
            "text",
        ]
    ].to_csv(OUTPUT_DIR / "review_response_candidates_top100.csv", index=False)
    make_dashboard(reviews, topics, yearly, products, eligible, priority, metrics)
    write_memo(
        reviews,
        topics,
        audit_summary,
        priority,
        metrics,
        stability,
        join_coverage,
        raw_count,
        exact_duplicates,
        len(eligible),
    )
    print("Generated Amazon All Beauty outputs:", OUTPUT_DIR)
    print(topics.to_string(index=False))
    print(audit_summary.round(3).to_string(index=False))
    print(priority[["priority_rank", "parent_asin", "product_title", "negative_share", "primary_topic"]].to_string(index=False))


def aggregate_products(joined):
    grouped = (
        joined.groupby("parent_asin")
        .agg(
            review_count=("review_key", "size"),
            negative_count=("negative", "sum"),
            negative_share=("negative", "mean"),
            helpful_mean=("helpful_vote", "mean"),
            helpful_total=("helpful_vote", "sum"),
            verified_share=("verified_purchase", "mean"),
            latest_review=("timestamp", "max"),
        )
        .reset_index()
    )
    product_meta = (
        joined.sort_values("timestamp")
        .groupby("parent_asin", as_index=False)
        .agg(
            main_category=("main_category", "last"),
            product_title=("title", "last"),
            metadata_average_rating=("average_rating", "last"),
            metadata_rating_number=("rating_number", "last"),
            price=("price", "last"),
            store=("store", "last"),
        )
    )
    return grouped.merge(product_meta, on="parent_asin", how="left", validate="one_to_one")


def score_products(products):
    result = products.copy()
    result["engagement_percentile"] = (
        result["helpful_mean"].fillna(0).rank(method="average", pct=True)
    )
    start = result["latest_review"].min()
    span = max((result["latest_review"].max() - start).total_seconds(), 1)
    result["recency_percentile"] = (
        (result["latest_review"] - start).dt.total_seconds() / span
    )
    scenarios = {
        "baseline": (0.50, 0.25, 0.25),
        "negativity_heavy": (0.70, 0.20, 0.10),
        "engagement_heavy": (0.40, 0.35, 0.25),
        "freshness_heavy": (0.40, 0.20, 0.40),
    }
    for name, (negative_w, helpful_w, recent_w) in scenarios.items():
        result[f"score_{name}"] = (
            negative_w * result["negative_share"]
            + helpful_w * result["engagement_percentile"]
            + recent_w * result["recency_percentile"]
        )
    result["risk_score"] = result["score_baseline"]
    baseline_rank = result["score_baseline"].rank(ascending=False, method="min")
    baseline_top = set(
        result[result["review_count"] >= MIN_PRODUCT_REVIEWS]
        .nlargest(10, "score_baseline")["parent_asin"]
    )
    sensitivity = []
    for name in scenarios:
        other_rank = result[f"score_{name}"].rank(ascending=False, method="min")
        other_top = set(
            result[result["review_count"] >= MIN_PRODUCT_REVIEWS]
            .nlargest(10, f"score_{name}")["parent_asin"]
        )
        sensitivity.append(
            {
                "scenario": name,
                "spearman_rank_correlation": baseline_rank.corr(other_rank),
                "top_10_overlap_with_baseline": len(baseline_top & other_top),
            }
        )
    return result, sensitivity


def summarize_topics(reviews):
    rows = []
    neg = reviews[reviews["negative"]]
    pos = reviews[reviews["positive"]]
    for name in TOPIC_PATTERNS:
        column = f"topic_{name}"
        negative_rate = neg[column].mean()
        positive_rate = pos[column].mean()
        rows.append(
            {
                "topic": name,
                "negative_mention_rate": negative_rate,
                "positive_mention_rate": positive_rate,
                "difference_pp": (negative_rate - positive_rate) * 100,
                "negative_mentions": int(neg[column].sum()),
                "positive_mentions": int(pos[column].sum()),
            }
        )
    return pd.DataFrame(rows).sort_values("negative_mention_rate", ascending=False)


def audit_manual_sample(reviews):
    sample = reviews[reviews["review_key"].isin(MANUAL_AUDIT_LABELS)].copy()
    rows = []
    for _, row in sample.iterrows():
        labels = MANUAL_AUDIT_LABELS[row["review_key"]]
        for topic in TOPIC_PATTERNS:
            predicted = bool(row[f"topic_{topic}"])
            actual = topic in labels
            rows.append(
                {
                    "review_key": row["review_key"],
                    "rating": row["rating"],
                    "topic": topic,
                    "manual_topic_present": actual,
                    "keyword_match": predicted,
                    "match": actual == predicted,
                }
            )
    result = pd.DataFrame(rows)
    if result.empty:
        raise ValueError("Manual audit review keys were not found in the downloaded dataset.")
    return result


def summarize_manual_audit(reviews):
    detail = audit_manual_sample(reviews)
    summaries = []
    for topic, group in detail.groupby("topic", sort=False):
        tp = int((group["manual_topic_present"] & group["keyword_match"]).sum())
        fp = int((~group["manual_topic_present"] & group["keyword_match"]).sum())
        fn = int((group["manual_topic_present"] & ~group["keyword_match"]).sum())
        summaries.append(
            {
                "topic": topic,
                "sample_reviews": int(group["review_key"].nunique()),
                "manual_positive": int(group["manual_topic_present"].sum()),
                "keyword_positive": int(group["keyword_match"].sum()),
                "accuracy": group["match"].mean(),
                "precision": tp / (tp + fp) if tp + fp else float("nan"),
                "recall": tp / (tp + fn) if tp + fn else float("nan"),
            }
        )
    return pd.DataFrame(summaries)


def summarize_trends(reviews):
    trends = reviews[reviews["year"].between(2013, 2022)].groupby("year").agg(
        review_count=("review_key", "size"),
        negative_share=("negative", "mean"),
    )
    for topic in TOPIC_PATTERNS:
        trends[f"{topic}_mention_rate"] = (
            reviews[reviews["year"].between(2013, 2022)]
            .groupby("year")[f"topic_{topic}"]
            .mean()
        )
    return trends.reset_index()


def add_priority_topics(eligible, joined):
    neg = joined[joined["negative"]]
    topic_counts = neg.groupby("parent_asin")[
        [f"topic_{name}" for name in TOPIC_PATTERNS]
    ].sum()
    topic_counts.columns = list(TOPIC_PATTERNS)
    result = eligible.merge(topic_counts, on="parent_asin", how="left")
    result[list(TOPIC_PATTERNS)] = result[list(TOPIC_PATTERNS)].fillna(0)
    result["primary_topic"] = result[list(TOPIC_PATTERNS)].idxmax(axis=1)
    actions = {
        "Kinerja/efektivitas": "Inspect efficacy claims and product performance; validate review context.",
        "Kualitas/kondisi": "Check quality controls, defects, and listing accuracy.",
        "Tampilan/kesesuaian": "Review shade/size descriptions and product photos.",
        "Tekstur/penggunaan": "Review application instructions and product feel.",
        "Aroma": "Check fragrance description and scent consistency.",
        "Harga/nilai": "Review price/value positioning and listing clarity.",
        "Kemasan/pengiriman": "Check packaging integrity and delivery handling.",
    }
    result["suggested_action"] = result["primary_topic"].map(actions)
    result = result.nlargest(10, "risk_score").copy()
    result.insert(0, "priority_rank", range(1, len(result) + 1))
    fields = [
        "priority_rank",
        "parent_asin",
        "product_title",
        "main_category",
        "price",
        "review_count",
        "negative_count",
        "negative_share",
        "metadata_average_rating",
        "metadata_rating_number",
        "helpful_mean",
        "latest_review",
        "risk_score",
        "primary_topic",
        "suggested_action",
    ]
    return result[fields]


def make_metrics(
    reviews,
    joined,
    products,
    eligible,
    raw_count,
    exact_duplicates,
    join_coverage,
    metadata_products,
    review_products,
):
    raw_ratings = reviews["rating"].value_counts().sort_index()
    rows = [
        ("source", "Amazon Reviews 2023 All_Beauty"),
        ("downloaded_review_rows", raw_count),
        ("exact_duplicate_rows_removed", exact_duplicates),
        ("unique_review_rows_analyzed", len(reviews)),
        ("users", reviews["user_id"].nunique()),
        ("products_with_reviews", len(review_products)),
        ("metadata_products", len(metadata_products)),
        ("review_products_matched_to_metadata_share", join_coverage),
        ("metadata_products_without_reviews", len(metadata_products - review_products)),
        (
            "metadata_main_category_counts",
            json.dumps(
                joined.drop_duplicates("parent_asin")["main_category"]
                .value_counts()
                .to_dict(),
                ensure_ascii=False,
            ),
        ),
        (
            "reviews_without_body_text",
            int(
                (
                    reviews["text"].isna()
                    | reviews["text"].fillna("").str.strip().eq("")
                ).sum()
            ),
        ),
        ("negative_review_share_rating_1_2", reviews["rating"].le(2).mean()),
        ("one_star_share", reviews["rating"].eq(1).mean()),
        ("positive_review_share_rating_4_5", reviews["rating"].ge(4).mean()),
        ("helpful_votes_total", int(reviews["helpful_vote"].sum())),
        ("verified_purchase_share", reviews["verified_purchase"].mean()),
        (f"products_with_at_least_{MIN_PRODUCT_REVIEWS}_reviews", len(eligible)),
        (
            f"high_risk_products_80pct_negative_min_{MIN_PRODUCT_REVIEWS}_reviews",
            int((eligible["negative_share"] >= 0.8).sum()),
        ),
        ("review_timestamp_min_utc", reviews["timestamp"].min()),
        ("review_timestamp_max_utc", reviews["timestamp"].max()),
        ("rating_1_count", int(raw_ratings.get(1.0, 0))),
        ("rating_2_count", int(raw_ratings.get(2.0, 0))),
        ("rating_3_count", int(raw_ratings.get(3.0, 0))),
        ("rating_4_count", int(raw_ratings.get(4.0, 0))),
        ("rating_5_count", int(raw_ratings.get(5.0, 0))),
    ]
    return pd.DataFrame(rows, columns=["metric", "value"])


def make_dashboard(reviews, topics, yearly, products, eligible, priority, metrics):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig = plt.figure(figsize=(16, 11), facecolor="#f6f7f9")
    grid = fig.add_gridspec(
        4, 2, height_ratios=[0.45, 0.62, 1.55, 1.65], hspace=0.45, wspace=0.25
    )
    title = fig.add_subplot(grid[0, :])
    title.axis("off")
    title.text(
        0,
        0.8,
        "Review All Beauty menyorot kinerja produk—indikator eksploratif, bukan kausalitas",
        fontsize=17,
        weight="bold",
        color="#18212b",
    )
    title.text(
        0,
        0.25,
        f"Review produk Amazon 2000–Sep 2023 | duplikat persis dibuang | kandidat produk ≥{MIN_PRODUCT_REVIEWS} review",
        fontsize=10,
        color="#59636e",
    )

    cards = fig.add_subplot(grid[1, :])
    cards.axis("off")
    negative_share = reviews["rating"].le(2).mean()
    risk_count = int((eligible["negative_share"] >= 0.8).sum())
    top_topic = topics.iloc[0]
    cards.text(
        0.02, 0.55, f"{negative_share:.1%}\nreview rating 1–2",
        fontsize=16, weight="bold", color="#b5473c", va="center",
    )
    cards.text(
        0.36, 0.55, f"{risk_count:,}\nproduk ≥80% negatif (min. {MIN_PRODUCT_REVIEWS} review)",
        fontsize=15, weight="bold", color="#b5473c", va="center",
    )
    cards.text(
        0.74, 0.55, f"{top_topic['topic']}\ntopik paling disebut di review negatif",
        fontsize=12, weight="bold", color="#244c66", va="center",
    )

    ax_topics = fig.add_subplot(grid[2, 0])
    plot = topics.sort_values("negative_mention_rate")
    y = list(range(len(plot)))
    ax_topics.barh(
        [v - 0.18 for v in y],
        plot["negative_mention_rate"] * 100,
        height=0.34,
        color="#b5473c",
        label="Negatif (1–2)",
    )
    ax_topics.barh(
        [v + 0.18 for v in y],
        plot["positive_mention_rate"] * 100,
        height=0.34,
        color="#9aa6b2",
        label="Positif (4–5)",
    )
    ax_topics.set_yticks(y, plot["topic"])
    ax_topics.set_title("Penyebutan topik: rating 1–2 vs 4–5")
    ax_topics.set_xlabel("% review dalam kelompok yang menyebut topik")
    ax_topics.legend(frameon=False, fontsize=8)
    ax_topics.grid(axis="x", alpha=0.2)

    ax_trend = fig.add_subplot(grid[2, 1])
    for name in TOPIC_PATTERNS:
        ax_trend.plot(
            yearly["year"],
            yearly[f"{name}_mention_rate"] * 100,
            marker="o",
            markersize=2,
            linewidth=1.4,
            label=name,
        )
    ax_trend.set_title("Penyebutan tema per tahun (2013–2022)")
    ax_trend.set_ylabel("% review tahun itu")
    ax_trend.set_xlabel("2023 tidak ditampilkan: data sampai 9 September")
    ax_trend.legend(frameon=False, fontsize=6, ncol=2)
    ax_trend.grid(alpha=0.2)

    ax_scatter = fig.add_subplot(grid[3, 0])
    eligible = eligible.copy()
    eligible["log_helpful_mean"] = eligible["helpful_mean"].fillna(0).map(math.log1p)
    x_mid = eligible["negative_share"].median()
    y_mid = eligible["log_helpful_mean"].median()
    ax_scatter.axvline(x_mid, color="#89939e", linestyle="--", linewidth=1)
    ax_scatter.axhline(y_mid, color="#89939e", linestyle="--", linewidth=1)
    points = ax_scatter.scatter(
        eligible["negative_share"],
        eligible["log_helpful_mean"],
        c=eligible["risk_score"],
        cmap="OrRd",
        s=15,
        alpha=0.5,
        edgecolors="none",
    )
    ax_scatter.set_title("Prioritas produk: rating negatif vs helpful votes")
    ax_scatter.set_xlabel(f"Porsi rating 1–2 (produk ≥{MIN_PRODUCT_REVIEWS} review)")
    ax_scatter.set_ylabel("log(1 + rata-rata helpful_vote)")
    ax_scatter.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.0%}"))
    fig.colorbar(points, ax=ax_scatter, label="Skor risiko eksploratif")

    ax_table = fig.add_subplot(grid[3, 1])
    ax_table.axis("off")
    ax_table.set_title("10 kandidat produk (perlu validasi manual)", loc="left")
    table_rows = [
        [
            str(int(row.priority_rank)),
            row.parent_asin,
            (row.product_title or "")[:31] + ("…" if len(row.product_title or "") > 31 else ""),
            f"{row.negative_share:.0%}",
        ]
        for row in priority.itertuples()
    ]
    table = ax_table.table(
        cellText=table_rows,
        colLabels=["#", "ASIN", "Produk", "Negatif"],
        colLoc="left",
        cellLoc="left",
        loc="upper left",
        colWidths=[0.06, 0.20, 0.55, 0.14],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(7)
    table.scale(1, 1.12)
    ax_table.text(
        0,
        -0.1,
        "Skor mencampur rating, helpful votes, dan kebaruan historis; bukan estimasi finansial.",
        transform=ax_table.transAxes,
        fontsize=7,
        color="#59636e",
    )
    fig.savefig(OUTPUT_DIR / "dashboard_awal.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def write_memo(
    reviews,
    topics,
    audit,
    priority,
    metrics,
    stability,
    join_coverage,
    raw_count,
    exact_duplicates,
    eligible_count,
):
    get_metric = metrics.set_index("metric")["value"].to_dict()
    top_topic = topics.iloc[0]
    priority_rows = "\n".join(
        f"| {int(row.priority_rank)} | `{row.parent_asin}` | {row.product_title} | "
        f"{int(row.review_count)} | {row.negative_share:.1%} | {row.primary_topic} |"
        for row in priority.itertuples()
    )
    theme_rows = "\n".join(
        f"| {row.topic} | {row.negative_mention_rate:.1%} | {row.positive_mention_rate:.1%} |"
        for row in topics.itertuples()
    )
    audit_rows = "\n".join(
        f"| {row['topic']} | {row['manual_positive']} | {row['keyword_positive']} | "
        f"{row['precision']:.1%} | {row['recall']:.1%} | {row['accuracy']:.1%} |"
        for row in audit.to_dict("records")
    )
    stability_rows = "\n".join(
        f"- `{row['scenario']}`: rank correlation {row['spearman_rank_correlation']:.3f}; "
        f"top-10 overlap {row['top_10_overlap_with_baseline']}/10."
        for row in stability
    )
    median_one = reviews.loc[reviews["rating"].eq(1), "helpful_vote"].median()
    median_three_four = reviews.loc[reviews["rating"].isin([3, 4]), "helpful_vote"].median()
    text = f"""# Memo rekomendasi awal: Amazon All Beauty

## Kesimpulan

Analisis ini menggunakan **{len(reviews):,} review unik** setelah menghapus {exact_duplicates:,} salinan baris identik dari {raw_count:,} baris sumber. Rating 1–2 mencakup {float(get_metric['negative_review_share_rating_1_2']):.1%} dari data; rating bintang satu {float(get_metric['one_star_share']):.1%}. Ini rating produk Amazon, bukan rating bisnis Yelp.

Topik kata kunci yang paling sering ditemukan pada rating 1–2 adalah **{top_topic['topic']}** ({top_topic['negative_mention_rate']:.1%}). Penyebutan kata bukan bukti bahwa review berisi keluhan; hasil keyword dibandingkan dengan label manual pilot di bawah.

## Perbandingan topik

| Topik | Disebut pada rating 1–2 | Disebut pada rating 4–5 |
|---|---:|---:|
{theme_rows}

Audit manual pilot 16 review (8 rating 1–2 dan 8 rating 4–5) mengukur apakah topik disebut, bukan sentimen atau kepuasan. Hasil kecil ini tidak mewakili seluruh korpus dan bukan evaluasi model NLP.

| Topik | Manual positif | Keyword positif | Precision | Recall | Agreement |
|---|---:|---:|---:|---:|---:|
{audit_rows}

## Prioritas produk eksploratif

Skor = 50% porsi rating 1–2 + 25% persentil rata-rata `helpful_vote` + 25% tanggal review terbaru relatif pada periode data. Daftar dibatasi ke produk dengan minimal {MIN_PRODUCT_REVIEWS} review ({eligible_count:,} produk memenuhi batas ini) agar skor tidak ditentukan oleh sampel yang sangat kecil. ASIN dan judul berasal dari metadata yang cocok pada {join_coverage:.1%} produk yang direview.

| # | ASIN | Produk | Review | Rating 1–2 | Topik indikatif |
|---:|---|---|---:|---:|---|
{priority_rows}

Sensitivitas bobot:
{stability_rows}

Median `helpful_vote` adalah {median_one:g} untuk review bintang satu dan {median_three_four:g} untuk bintang 3–4. Voting helpful mengukur keterlibatan pembaca, bukan respons penjual. Berkas kandidat respons diurutkan menurut rating terendah, helpful votes tertinggi, lalu tanggal terbaru; data tidak memuat status/riwayat balasan.

## Rekomendasi

1. Gunakan skor hanya untuk memilih produk yang perlu diperiksa; telaah review lengkap dan listing produk sebelum tindakan.
2. Perluas label manual yang berstrata dan perbaiki aturan keyword; jangan klaim akurasi model dari pilot 16 review.
3. Untuk metrik tren, grafik menampilkan 2013–2022. Tahun awal memiliki cakupan kecil, sedangkan 2023 berakhir 9 September dan tidak dibandingkan sebagai tahun penuh.
4. Data penjualan, retur, biaya, dan respons penjual belum tersedia; jangan simpulkan ROI, churn, sebab-akibat, atau SLA balasan.

## Kualitas dan hubungan data

- Review: {raw_count:,} baris sumber; {exact_duplicates:,} duplikat baris identik dibuang; {len(reviews):,} baris dianalisis.
- Isi teks review kosong: {int((reviews['text'].isna() | reviews['text'].fillna('').str.strip().eq('')).sum()):,}; pencocokan topik tetap menggunakan judul jika tersedia.
- Rentang waktu: {reviews['timestamp'].min()} hingga {reviews['timestamp'].max()} (UTC).
- Produk review terhubung ke metadata melalui `parent_asin`: {join_coverage:.1%}; 25 produk pada metadata tidak memiliki review.
- Sumber adalah Amazon Reviews 2023 All_Beauty, bukan data bisnis Yelp. Tidak ada kunci join yang cocok dengan `business_id` Yelp.
"""
    (OUTPUT_DIR / "memo_rekomendasi_awal.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
